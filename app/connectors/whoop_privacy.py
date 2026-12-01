"""WHOOP's privacy export (what WHOOP sends back to a personal-data access
request, a GDPR "right of access" one), read into plain rows.

WHOOP answers such a request with a zip of a few hundred CSV files, in folders
(`Health/`, `Unassigned/`, `Survey data/`...), the long ones split into
numbered parts (`Health/metrics(12).csv`). Most of it is outside Tributary's
scope: the account, payments, orders, support cases, messages, locations and
GPS routes, the coach's recommendations. This module opens only the files of
TABLES, found by their name without the folder or the part number, and never
reads another member of the zip.

Unlike the app's export (whoop_export.py), the files carry WHOOP's own ids --
the API's (a sleep's, a workout's UUID, a cycle's number) -- and UTC times;
spans are PostgreSQL ranges, `['2026-05-08T20:50:33.820Z','2026-05-09T05:29:32.990Z')`.

It imports nothing of Tributary's. Errors name files, lines and columns, never
a cell's value.
"""
import csv
import io
import json
import posixpath
import re
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, NamedTuple, Optional, Tuple

from app.connectors.whoop_export import BY_FILENAME as APP_FILES, MAX_FILE_BYTES, ExportFormatError

# What a check may read out of the zip in all, uncompressed: the minute-by-
# minute heart rate of two years is about 60 MB.
MAX_TOTAL_BYTES = 1024 * 1024 * 1024

_PART = re.compile(r"\(\d+\)(?=\.csv$)", re.IGNORECASE)
_RANGE = re.compile(r"^\[\s*'?([^',\[\]()]*)'?\s*,\s*'?([^',\[\]()]*)'?\s*[)\]]$")
_OFFSET = re.compile(r"^(?P<sign>[+-])(?P<hours>\d{2}):?(?P<minutes>\d{2})$")


# Converters receive a non-empty CSV value.
def _time(value: str) -> datetime:
    """'2025-06-10T19:06:23.047+0000', '2026-10-03T05:58:48.37Z': aware UTC."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    elif len(text) > 5 and text[-5] in "+-" and text[-4:].isdigit():
        text = text[:-2] + ":" + text[-2:]
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("not a date and time") from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_range(value: str) -> Tuple[datetime, Optional[datetime]]:
    """A PostgreSQL range of times, its end open while it runs: (start, end)."""
    match = _RANGE.match(value.strip())
    if not match or not match[1]:
        raise ValueError("not a range of times")
    return _time(match[1]), _time(match[2]) if match[2] else None


def _date(value: str) -> date:
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ValueError("not a date") from None


def _float(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        raise ValueError("not a number") from None


def _int(value: str) -> int:
    return round(_float(value))


def _bool(value: str) -> bool:
    lowered = value.strip().lower()
    if lowered not in ("true", "false"):
        raise ValueError("not true or false")
    return lowered == "true"


def _text(value: str) -> str:
    return value


def _offset(value: str) -> int:
    """'+0200', '-05:30': minutes east of UTC."""
    match = _OFFSET.match(value.strip())
    if not match:
        raise ValueError("not an offset like +0200")
    minutes = int(match["hours"]) * 60 + int(match["minutes"])
    return -minutes if match["sign"] == "-" else minutes


def _json(value: str) -> Any:
    try:
        return json.loads(value)
    except ValueError:
        raise ValueError("not JSON") from None


class Table(NamedTuple):
    """One kind of file: its name (folder and part number left out), its
    columns (attribute -> (CSV header, converter)) and the attributes a row
    cannot go without (a row missing one is refused; the others are None when
    empty, or when WHOOP left the column out)."""
    name: str
    filename: str
    columns: Dict[str, Tuple[str, Callable]]
    required: Tuple[str, ...]


TABLES = (
    # One row per cycle: sleep onset to the next one (`during`), the API's id.
    Table("cycles", "cycles.csv", {
        "id": ("id", _text), "during": ("during", parse_range), "offset": ("timezone_offset", _offset),
        "strain": ("scaled_strain", _float), "kilojoules": ("day_kilojoules", _float),
        "avg_hr": ("day_avg_heart_rate", _int), "max_hr": ("day_max_heart_rate", _int),
        "state": ("data_state", _text),
    }, ("id", "during")),
    # Every activity: sleeps and naps (type `sleep`, `nap`) and workouts, by the
    # API's id; `type` is the API's sport name.
    Table("activities", "Activities.csv", {
        "id": ("id", _text), "type": ("type", _text), "during": ("during", parse_range),
        "zone": ("timezone", _text), "offset": ("timezone_offset", _offset),
        "state": ("score_state", _text), "gps_enabled": ("gps_enabled", _bool),
    }, ("id", "type", "during")),
    # A sleep's score, by its activity id. Durations in milliseconds.
    Table("sleep_scores", "Sleep Scores.csv", {
        "id": ("activity_id", _text), "score": ("score", _float), "nap": ("nap", _bool),
        "asleep_ms": ("quality_duration", _float), "latency_ms": ("latency", _float),
        "debt_pre_ms": ("debt_pre", _float), "debt_post_ms": ("debt_post", _float),
        "need_strain_ms": ("need_from_strain", _float), "need_ms": ("sleep_need", _float),
        "need_baseline_ms": ("habitual_sleep_need", _float), "disturbances": ("disturbances", _int),
        "in_bed_ms": ("time_in_bed", _float), "light_ms": ("light_sleep_duration", _float),
        "deep_ms": ("slow_wave_sleep_duration", _float), "rem_ms": ("rem_sleep_duration", _float),
        "cycles": ("cycles_count", _int), "awake_ms": ("wake_duration", _float),
        "no_data_ms": ("no_data_duration", _float), "efficiency": ("in_sleep_efficiency", _float),
        "need_nap_ms": ("credit_from_naps", _float), "respiratory_rate": ("respiratory_rate", _float),
        "consistency": ("sleep_consistency", _float), "optimal": ("optimal_sleep_times", parse_range),
    }, ("id",)),
    # The recovery scored from a sleep, by the sleep's activity id. HRV in
    # seconds.
    Table("recovery_scores", "Recovery Scores.csv", {
        "id": ("activity_id", _text), "recovery_score": ("recovery_score", _float),
        "resting_hr": ("resting_heart_rate", _float), "hrv_rmssd_s": ("hrv_rmssd", _float),
        "skin_temp_c": ("skin_temp_celsius", _float), "spo2": ("spo2", _float),
    }, ("id",)),
    # A workout's heart-rate score, by its activity id: strain, energy, the
    # time in each zone (a JSON object, per share of the max heart rate).
    Table("cardio_scores", "Cardio Scores.csv", {
        "id": ("activity_id", _text), "percent_recorded": ("percent_recorded", _float),
        "strain": ("scaled_intensity_score", _float), "kilojoules": ("kilojoules", _float),
        "max_hr": ("max_heart_rate", _float), "avg_hr": ("average_heart_rate", _float),
        "zones": ("zone_durations", _json), "steps": ("total_steps", _int),
    }, ("id",)),
    Table("gps_scores", "Gps Scores.csv", {
        "id": ("activity_id", _text), "distance_m": ("distance_meters", _float),
        "altitude_gain_m": ("altitude_gain_meters", _float),
        "altitude_change_m": ("altitude_change_meters", _float),
    }, ("id",)),
    # A strength workout's share of strain from the heart (the rest is
    # muscular), 0..1.
    Table("msk_scores", "Msk Scores.csv", {
        "id": ("activity_id", _text), "cardio_share": ("cardio_strain_contribution_percent", _float),
    }, ("id",)),
    # A cycle's step count, stamped when the cycle after it was scored.
    Table("steps", "Steps.csv", {"steps": ("step_count", _int), "at": ("created_at", _time)}, ("steps", "at")),
    # Time in each stress zone over a cycle: all of it, asleep, awake at rest.
    *(Table(f"stress_{scope}", filename, {
        "cycle_id": ("cycle_id", _text), "high_ms": ("millis_in_high_zone", _float),
        "medium_ms": ("millis_in_medium_zone", _float), "low_ms": ("millis_in_low_zone", _float),
    }, ("cycle_id",)) for scope, filename in (("day", "Total Day Stress.csv"), ("sleep", "Sleep Stress.csv"),
                                               ("non_activity", "Non Activity Stress.csv"))),
    # The day's strain target, per cycle.
    Table("strain_targets", "Optimal Strain Recommendation.csv", {
        "cycle_id": ("cycle_id", _text), "low": ("lower_optimal_strain", _float),
        "target": ("optimal_strain", _float), "high": ("upper_optimal_strain", _float),
    }, ("cycle_id",)),
    # Sleep stages and events (disturbances, the time to fall asleep), by time
    # only: no sleep id.
    Table("sleep_events", "sleep_events.csv", {"during": ("during", parse_range), "type": ("type", _text)},
          ("during", "type")),
    Table("vo2_max", "Vo 2 Max.csv", {
        "day": ("score_date", _date), "score": ("score", _float), "percentile": ("cardio_fitness_percentile", _float),
        "passive": ("passive_vo2max_prediction", _float), "active": ("active_vo2max_prediction", _float),
        "updated": ("updated_at", _time),
    }, ("day", "score")),
    Table("healthspan", "Healthspan.csv", {
        "day": ("date", _date), "whoop_age": ("whoop_age", _float), "pace_of_aging": ("pace_of_aging", _float),
        "calibrating": ("calibrating", _bool),
    }, ("day",)),
    # Weigh-ins WHOOP holds: typed in, or from a linked scale (`reporter`).
    Table("weight", "Weight.csv", {
        "at": ("created_at", _time), "weight_kg": ("weight_kg", _float), "kind": ("source", _text),
        "reporter": ("reporter", _text), "lean_kg": ("lean_body_mass_kg", _float),
        "bone_kg": ("bone_body_mass_kg", _float), "muscle_kg": ("muscle_body_mass_kg", _float),
        "fat_kg": ("fat_body_mass_kg", _float),
    }, ("at", "weight_kg")),
    # One row per answer; `notes` (free text) is never read.
    Table("journal", "journal_answers.csv", {
        "question": ("question_text", _text), "answered_yes": ("answered_yes", _bool),
        "magnitude": ("magnitude_input_value", _float), "time": ("time_input_value", _time),
        "cycle_id": ("cycle_id", _text),
    }, ("question",)),
    # The answers to the member's own questions (made with the coach), and
    # those questions: `logging_question` is the wording the app's export gives.
    Table("custom_answers", "Journal Custom Behavior Cycle Answers.csv", {
        "behavior_id": ("custom_behavior_id", _text), "answered_yes": ("answered_yes", _bool),
        "magnitude": ("magnitude_input_value", _float), "time": ("time_input_value", _time),
        "cycle_id": ("cycle_id", _text),
    }, ("behavior_id",)),
    Table("custom_questions", "Journal Custom Behaviors.csv", {
        "id": ("id", _text), "question": ("logging_question", _text), "title": ("title", _text),
    }, ("id",)),
    # Strength Trainer: a workout's exercises and their sets (a JSON array).
    Table("lifting", "Weightlifting Workout.csv", {
        "groups": ("workout_groups", _json), "during": ("during", parse_range),
    }, ("groups", "during")),
    Table("one_rep_max", "One Rep Max Estimate.csv", {
        "exercise": ("exercise_name", _text), "day": ("score_date", _date), "kg": ("one_rm_kg", _float),
    }, ("exercise", "day", "kg")),
)
BY_FILENAME = {table.filename.lower(): table for table in TABLES}
# The minute-by-minute samples, read apart: a million rows, kept as tuples.
METRICS = "metrics.csv"
METRICS_HEADERS = ("hr", "skin_temp", "ts")


def basename(member: str) -> str:
    """A member's file name, its folder and part number left out:
    'Health/metrics(12).csv' -> 'metrics.csv'."""
    return _PART.sub("", posixpath.basename(member)).lower()


def is_privacy_export(path: Path) -> bool:
    """Whether the upload is the privacy export's zip: one of its files, and
    none of the app's export."""
    if not zipfile.is_zipfile(path):
        return False
    try:
        with zipfile.ZipFile(path) as archive:
            names = {basename(name) for name in archive.namelist() if not name.startswith("__MACOSX/")}
    except zipfile.BadZipFile:
        return False
    return bool(names & (set(BY_FILENAME) | {METRICS})) and not names & {name.lower() for name in APP_FILES}


def is_privacy_file(data: bytes) -> bool:
    """Whether a lone CSV is one of the privacy export's (to say: upload the
    whole zip), by its header line."""
    first = data[:4096].decode("utf-8-sig", errors="replace").splitlines()[:1]
    headers = set(next(csv.reader(first), [])) if first else set()
    return (any({table.columns[attr][0] for attr in table.required} <= headers for table in TABLES)
            or set(METRICS_HEADERS) <= headers)


def _rows(table: Table, member: str, text: str) -> Iterator[Dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(text, newline=""))
    headers = reader.fieldnames or []
    missing = [table.columns[attr][0] for attr in table.required if table.columns[attr][0] not in headers]
    if missing:
        raise ExportFormatError(f"{member}: no column {', '.join(map(repr, missing))}.")
    present = {attr: spec for attr, spec in table.columns.items() if spec[0] in headers}
    for row in reader:
        values: Dict[str, Any] = {attr: None for attr in table.columns}
        for attr, (header, convert) in present.items():
            raw = (row.get(header) or "").strip()
            if raw:
                try:
                    values[attr] = convert(raw)
                except ValueError as exc:
                    raise ExportFormatError(f"{member} line {reader.line_num}: column {header!r}: {exc}.") from None
        empty = [table.columns[attr][0] for attr in table.required if values[attr] is None]
        if empty:
            raise ExportFormatError(f"{member} line {reader.line_num}: column {empty[0]!r} is empty.")
        yield values


def _metrics(member: str, text: str) -> Iterator[Tuple[int, int, Optional[float]]]:
    """(epoch second, heart rate, the raw skin temperature) per sample. A
    sample with no heart rate (the strap off) is skipped."""
    reader = csv.reader(io.StringIO(text, newline=""))
    headers = next(reader, [])
    missing = [h for h in METRICS_HEADERS if h not in headers]
    if missing:
        raise ExportFormatError(f"{member}: no column {', '.join(map(repr, missing))}.")
    hr, skin, ts = (headers.index(h) for h in METRICS_HEADERS)
    for line, row in enumerate(reader, start=2):
        if len(row) <= max(hr, skin, ts) or not row[hr].strip() or not row[ts].strip():
            continue
        try:
            at = int(_time(row[ts]).timestamp())
            rate = _int(row[hr])
            raw = _float(row[skin]) if row[skin].strip() else None
        except ValueError as exc:
            raise ExportFormatError(f"{member} line {line}: {exc}.") from None
        yield at, rate, raw


def read_privacy_export(path: Path) -> Dict[str, List]:
    """{table name: rows} for each file of TABLES the zip holds, and
    `metrics`, the samples (epoch, heart rate, raw skin temperature). A file
    split in parts gives one table."""
    tables: Dict[str, List] = {}
    total = 0
    try:
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if info.is_dir() or info.filename.startswith("__MACOSX/"):
                    continue
                name = basename(info.filename)
                table = BY_FILENAME.get(name)
                if table is None and name != METRICS:
                    continue  # outside Tributary's scope: never opened
                if info.file_size > MAX_FILE_BYTES:
                    raise ExportFormatError(f"{info.filename} is larger than {MAX_FILE_BYTES // 2**20} MB.")
                total += info.file_size
                if total > MAX_TOTAL_BYTES:
                    raise ExportFormatError(f"the files to read are larger than {MAX_TOTAL_BYTES // 2**20} MB "
                                            "uncompressed.")
                try:
                    text = archive.read(info).decode("utf-8-sig")
                except UnicodeDecodeError:
                    raise ExportFormatError(f"{info.filename}: not a UTF-8 CSV file.") from None
                if table is None:
                    tables.setdefault("metrics", []).extend(_metrics(info.filename, text))
                else:
                    tables.setdefault(table.name, []).extend(_rows(table, info.filename, text))
    except zipfile.BadZipFile as exc:
        raise ExportFormatError(f"unreadable zip ({exc}).") from None
    if not tables:
        raise ExportFormatError("no file of WHOOP's privacy export Tributary reads in the zip.")
    return tables
