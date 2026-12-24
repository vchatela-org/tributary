# Portions adapted from kryoseu/whoops (https://github.com/kryoseu/whoops),
# Apache License 2.0; modified. See NOTICE and LICENSES/Apache-2.0.txt.
"""WHOOP (a strap): sleeps with their recovery, physiological cycles and
workouts from the WHOOP developer API v2 (OAuth: connected once on the
source's page), and the journal -- plus what the API lacks -- from the app's
data export and from WHOOP's privacy export, uploaded in the UI. Into
SleepStats and BodyStats.

Built on kryoseu's Whoops (https://github.com/kryoseu/whoops, Apache-2.0),
which this replaces for Tributary's users: its field mapping (the models'
`from_json`, the API's JSON paths and units), its `score_state` handling
(`score` absent unless SCORED, `data.get("score") or {}`), its WHOOP client
(app/connectors/whoop_api.py) and its fork's export parser
(app/connectors/whoop_export.py). Thank you, kryoseu.

API (whoop_api.py; scopes `offline read:recovery read:cycles read:sleep
read:workout`, never the profile nor the body measurements):
  sleep_session  SleepStats. One point per sleep, at its **end** (the wake),
                 tag kind = night / nap. The contract's fields (start, in_bed_s,
                 awake_s, light_s, deep_s = slow wave, rem_s, asleep_s = light
                 + deep + REM, cycles, awakenings, score = sleep performance %,
                 respiration_rate, tz_offset_min, bedtime_min, wake_min) and
                 WHOOP's (efficiency_pct, consistency_pct, no_data_s,
                 need_baseline_s, need_debt_s, need_strain_s, need_nap_s).
                 The recovery scored from that sleep (its `sleep_id`) lands on
                 the same point: recovery_score, resting_hr, hrv_rmssd_ms,
                 avg_spo2_pct, skin_temp_c, calibrating (0/1).
  daily_activity BodyStats. One point per cycle, at its start: strain,
                 energy_kcal (kJ / 4.184), avg_hr, max_hr, steps
                 (`step_count`), duration_s (absent while the cycle is open).
  exercise       BodyStats, shared with MyFitnessPal. One point per workout,
                 at its start, tag category (MyFitnessPal's words: run,
                 bike, strength...): activity (WHOOP's sport name), duration_s,
                 energy_kcal, strain, avg_hr, max_hr, distance_m,
                 altitude_gain_m, altitude_change_m, percent_recorded,
                 zone0_s ... zone5_s (seconds per heart-rate zone).
Rules:
  - score_state: a SCORED record carries its score; PENDING_SCORE is not
    written yet -- the cursor stays before it, and a later run writes it once
    scored; UNSCORABLE writes what needs no score (times, steps, the sport),
    never a score field.
  - a missing value is no field, never a 0.
  - times must not move: a sleep edited in the app moves its end, which would
    leave a second point behind. The cursor pins each sleep, cycle and
    workout to the time -- and the `kind` or `category` tag -- it was first
    written with ({id: [time, start, tag]}, the start following edits), and
    a full resync keeps them.

Cursor: per resource, the newest start read (never past a record still
awaiting its score, unless it has waited over 30 days). A run reads from
there minus TRIBUTARY_WHOOP_LOOKBACK_DAYS (default 7: rescoring and edits),
25 a page, and rewrites it; the same keys overwrite themselves. A first run
or a *Full resync* reads the whole history (no `start`).

Export (whoop_export.py: the zip, or one of its CSV files):
  - every row is matched to the API record whose start is within 60 s (the
    pins above). Matched, it adds only what the API lacks, on the API's point
    (same time, same tags): sleep_need_s, sleep_debt_s on a sleep;
    zone1_pct ... zone5_pct and gps_enabled on a workout. An API field is
    never overwritten by an export value. A row older than every record the
    API returned (history before its reach) is written whole at its own
    time; a newer unmatched one is left out: the API's to write, at its own
    time. Once the API is connected, an import waits for its first run.
  - journal (SleepStats, export only): one point per answer, at 12:00 local
    on the day it is about (the day before the morning it was given: the
    cycle's start, its bedtime, minus 12 hours), tag question =
    WHOOP's wording, custom questions included; fields answered_yes (0/1),
    count (1), and the cycle's recovery, sleep and strain (recovery_score,
    hrv_rmssd_ms, asleep_s, strain — so a panel can compare them on yes-days
    against no-days without a join).
    Notes are never read. An answer the export gives no cycle at all (some
    custom questions are answered outside a journal) has no date: it is
    counted and left out. Every export holds the whole
    history, so an import replaces this source's journal over the days it
    covers (FileImport.spans); nothing else is ever dropped.

Privacy export (whoop_privacy.py: the zip WHOOP sends back to a request for a
copy of one's personal data, told from the app's by its files; only the files
in Tributary's scope are opened):
  - sleeps, cycles and workouts carry the API's own ids: matched by id (by
    start within 60 s otherwise), they add only what the API lacks; older
    than the API's first record, they are written whole, through the API's
    own mapping (privacy_sleep and the rest put them in the API's shape);
    newer unmatched ones are left out, as above.
  - added on the API's points: latency_s, debt_after_s, optimal_start,
    optimal_end, sleep_need_s, sleep_debt_s on a sleep; strain_target(_low,
    _high) on a cycle; steps, cardio_strain_pct, gps_enabled on a workout.
  - its own: heart_rate (a sample a minute, skin temperature), sleep_stage
    (the hypnogram, disturbances counted awake), stress (per cycle and
    scope), vo2_max, healthspan, body_composition (the weigh-ins typed into
    WHOOP; another app's are that app's to write), strength_set and
    strength_estimate (Strength Trainer).
  - the journal, as from the app's export (rebuilt over its days), with the
    custom questions' answers, the amount (`magnitude`) and time (`time_min`)
    given with an answer.

Tokens are app/oauth.py's: encrypted at rest, refreshed a minute before they
expire or once after a 401, never logged, returned or shown.
"""
import bisect
import math
import zipfile
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from app import oauth, secretbox
from app.__version__ import __version__
from app.config import settings as app_settings
from app.connectors import sleep_as_android, whoop_api, whoop_export, whoop_privacy
from app.connectors.base import (Connector, ConnectorError, ConnectorSettings, DataOption, FileImport, Span,
                                 SyncResult)
from app.points import Measurement, Point, epoch_seconds
from app.schema import (BODY_COMPOSITION, DAILY_ACTIVITY, EXERCISE, HEALTHSPAN, HEART_RATE, SLEEP_SESSION,
                        SLEEP_STAGE, STRENGTH_ESTIMATE, STRENGTH_SET, STRESS, VO2_MAX)

PREFIX = "TRIBUTARY_WHOOP_"
SOURCE = "whoop"
KJ_PER_KCAL = 4.184
# An export row and an API record are the same when their starts are this
# close (the export is to the second, in local time; the API to the
# millisecond, in UTC).
MATCH_SECONDS = 60
# A journal answer is about the day before the morning it is given, and WHOOP
# keys it to the cycle that starts with that night's sleep: the day is the
# local date of that bedtime minus this, so 23:10 and 00:22 both name the
# evening's day.
JOURNAL_DAY_SHIFT = timedelta(hours=12)
JOURNAL_HOUR = time(12)
# A record awaiting its score holds the cursor back (the next run reads it
# again), but not one older than this: WHOOP left it unscored for good, and
# re-reading from it every day would only grow the window.
PENDING_HOLD = timedelta(days=30)
# Where WHOOP sends the browser back (app/routers/connections.py): the redirect
# URI to register is https://<Tributary's host> followed by this.
CALLBACK_PATH = "/connectors/whoop/callback"

JOURNAL = Measurement(
    database="SleepStats", name="journal", tags=("question",),
    fields={"answered_yes": int, "count": int, "recovery_score": float, "hrv_rmssd_ms": float,
            "asleep_s": int, "strain": float,
            # From the privacy export only: the amount the member gave with the
            # answer (drinks, hours outdoors...), and the time they gave
            # (local minutes after midnight).
            "magnitude": float, "time_min": int},
)

# WHOOP's sport name -> MyFitnessPal's category words, first match wins (the
# name lower-cased, "-" and "_" read as spaces). Anything else is `other`.
CATEGORIES = (
    ("elliptical", "elliptical"),
    ("cycling", "bike"), ("biking", "bike"), ("spin", "bike"), ("bike", "bike"),
    ("running", "run"),
    ("weightlifting", "strength"), ("powerlifting", "strength"), ("strength", "strength"),
    ("functional fitness", "strength"), ("crossfit", "strength"),
    ("walking", "walk"),
    ("hiking", "hike"), ("rucking", "hike"),
    ("swimming", "swim"),
    ("climbing", "climb"),
    ("rowing", "paddle"), ("kayaking", "paddle"), ("canoeing", "paddle"), ("paddle", "paddle"),
    ("rafting", "paddle"),
    ("hiit", "aerobic"), ("aerobic", "aerobic"), ("dance", "aerobic"), ("zumba", "aerobic"),
    ("cardio", "aerobic"),
)

# What the export adds to a point the API already wrote (rule: an API field is
# never overwritten by an export value).
SLEEP_EXPORT_ONLY = ("sleep_need_s", "sleep_debt_s")
WORKOUT_EXPORT_ONLY = tuple(f"zone{n}_pct" for n in range(1, 6)) + ("gps_enabled",)


class WhoopSettings(ConnectorSettings):
    model_config = SettingsConfigDict(env_prefix=PREFIX, env_file=".env", extra="ignore")

    # Your WHOOP app's (developer-dashboard.whoop.com): every user registers
    # their own, and none ships with Tributary.
    client_id: Optional[str] = None
    client_secret: Optional[SecretStr] = None
    # The redirect URI registered with the app: Tributary's
    # https://<host>/connectors/whoop/callback, or, for a plain http:// local
    # install, an https:// address whose page you paste back (docs).
    redirect_uri: Optional[str] = None
    # Days read again before the newest record of the last run (rescoring,
    # edits made in the app).
    lookback_days: int = 7


# ────────────────────────────────────────────────
# Mapping, adapted from Whoops' models (from_json)
# ────────────────────────────────────────────────

def parse_time(raw: Any) -> Optional[datetime]:
    """A WHOOP time ("2026-10-02T06:15:30.120Z"): aware UTC, or None."""
    if not raw or not isinstance(raw, str):
        return None
    try:
        moment = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


# A point's second, as the core keys it.
epoch = epoch_seconds


def offset_minutes(raw: Any) -> Optional[int]:
    """A record's `timezone_offset` ("+01:00", "-05:30"), in minutes."""
    if not isinstance(raw, str) or len(raw) < 6 or raw[0] not in "+-" or raw[3] != ":":
        return None
    try:
        minutes = int(raw[1:3]) * 60 + int(raw[4:6])
    except ValueError:
        return None
    return -minutes if raw[0] == "-" else minutes


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _seconds(milli: Any) -> Optional[int]:
    value = _number(milli)
    return None if value is None else round(value / 1000)


def _kcal(kilojoule: Any) -> Optional[float]:
    value = _number(kilojoule)
    return None if value is None else round(value / KJ_PER_KCAL, 1)


def _put(fields: Dict[str, Any], name: str, value: Any, kind: type = float) -> None:
    """A field when the value is there: never a 0 standing for "missing"."""
    if value is None:
        return
    if kind is int:
        number = _number(value)
        if number is not None:
            fields[name] = int(round(number))
    elif kind is float:
        number = _number(value)
        if number is not None:
            fields[name] = number
    else:
        fields[name] = value


def scored(record: Dict) -> Dict:
    """The record's score, when WHOOP scored it ("Only present if the score
    state is SCORED"); {} otherwise (Whoops: `data.get("score") or {}`)."""
    score = record.get("score")
    return score if record.get("score_state") == "SCORED" and isinstance(score, dict) else {}


def pending(record: Dict) -> bool:
    return record.get("score_state") == "PENDING_SCORE"


def _offset_at(moment: datetime, zone: Any) -> int:
    return int(moment.astimezone(zone).utcoffset().total_seconds() // 60)


def local_offsets(start: datetime, end: Optional[datetime], offset: Optional[int], home: Optional[ZoneInfo],
                  now: datetime) -> Tuple[Optional[int], Optional[int]]:
    """(the UTC offset at a record's start, at its end), in minutes. The API's
    `timezone_offset` is the one its zone has when it is **read**, not when it
    was recorded: read in summer, every winter night comes with +02:00 in
    Paris, and the week before a clock change is rewritten an hour off by the
    first run after it. An offset that is the one TRIBUTARY_TZ (`home`) has now
    is a record made at home: its zone gives the true ones. Any other (a trip)
    is kept, as the API doesn't name the zone."""
    if offset is None or home is None or offset != _offset_at(now, home):
        return offset, offset
    return _offset_at(start, home), None if end is None else _offset_at(end, home)


def local_fields(start: datetime, end: Optional[datetime], offset: Optional[int],
                 end_offset: Optional[int] = None) -> Dict[str, int]:
    """tz_offset_min, and the contract's bedtime_min (local start, signed
    minutes from midnight: 23:30 = -30, 00:45 = 45) and wake_min (local end,
    minutes after midnight), in the record's own offset (`end_offset`: the one
    at its end, when the clocks changed that night)."""
    if offset is None:
        return {}
    zone = timezone(timedelta(minutes=offset))
    begin = start.astimezone(zone)
    minutes = begin.hour * 60 + begin.minute
    fields = {"tz_offset_min": offset, "bedtime_min": minutes - 1440 if minutes >= 12 * 60 else minutes}
    if end is not None:
        wake = end.astimezone(zone if end_offset is None else timezone(timedelta(minutes=end_offset)))
        fields["wake_min"] = wake.hour * 60 + wake.minute
    return fields


def sleep_fields(sleep: Dict, home: Optional[ZoneInfo] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    """A sleep's fields (Whoops' `WhoopSleep.from_json`): its times always,
    its stages, performance and need when scored. `home`, `now`: for a sleep
    the API gave, TRIBUTARY_TZ and when it was read (local_offsets)."""
    start, end = parse_time(sleep.get("start")), parse_time(sleep.get("end"))
    fields: Dict[str, Any] = {"start": epoch(start)}
    offsets = local_offsets(start, end, offset_minutes(sleep.get("timezone_offset")), home, now or _now())
    fields.update(local_fields(start, end, *offsets))
    score = scored(sleep)
    stage = score.get("stage_summary") or {}
    need = score.get("sleep_needed") or {}
    for name, key in (("in_bed_s", "total_in_bed_time_milli"), ("awake_s", "total_awake_time_milli"),
                      ("no_data_s", "total_no_data_time_milli"), ("light_s", "total_light_sleep_time_milli"),
                      ("deep_s", "total_slow_wave_sleep_time_milli"), ("rem_s", "total_rem_sleep_time_milli")):
        _put(fields, name, _seconds(stage.get(key)), int)
    stages = [_number(stage.get(key)) for key in ("total_light_sleep_time_milli", "total_slow_wave_sleep_time_milli",
                                                  "total_rem_sleep_time_milli")]
    if all(value is not None for value in stages):
        fields["asleep_s"] = round(sum(stages) / 1000)
    _put(fields, "cycles", stage.get("sleep_cycle_count"), int)
    _put(fields, "awakenings", stage.get("disturbance_count"), int)
    _put(fields, "score", score.get("sleep_performance_percentage"))
    _put(fields, "respiration_rate", score.get("respiratory_rate"))
    _put(fields, "efficiency_pct", score.get("sleep_efficiency_percentage"))
    _put(fields, "consistency_pct", score.get("sleep_consistency_percentage"))
    for name, key in (("need_baseline_s", "baseline_milli"), ("need_debt_s", "need_from_sleep_debt_milli"),
                      ("need_strain_s", "need_from_recent_strain_milli"),
                      ("need_nap_s", "need_from_recent_nap_milli")):
        _put(fields, name, _seconds(need.get(key)), int)
    return fields


def recovery_fields(recovery: Dict) -> Dict[str, Any]:
    """A recovery's fields (Whoops' `WhoopRecovery.from_json`), scored only."""
    score = scored(recovery)
    fields: Dict[str, Any] = {}
    _put(fields, "recovery_score", score.get("recovery_score"))
    _put(fields, "resting_hr", score.get("resting_heart_rate"))
    _put(fields, "hrv_rmssd_ms", score.get("hrv_rmssd_milli"))
    _put(fields, "avg_spo2_pct", score.get("spo2_percentage"))
    _put(fields, "skin_temp_c", score.get("skin_temp_celsius"))
    if isinstance(score.get("user_calibrating"), bool):
        fields["calibrating"] = int(score["user_calibrating"])
    return fields


def cycle_fields(cycle: Dict) -> Dict[str, Any]:
    """A cycle's fields (Whoops' `WhoopCycle.from_json`, plus the steps it
    left out): steps and duration always, strain, energy and heart rate when
    scored."""
    start, end = parse_time(cycle.get("start")), parse_time(cycle.get("end"))
    score = scored(cycle)
    fields: Dict[str, Any] = {}
    steps = cycle.get("step_count")
    _put(fields, "steps", steps if steps is not None else (cycle.get("score") or {}).get("step_count"), int)
    if end is not None and end > start:
        fields["duration_s"] = epoch(end) - epoch(start)
    _put(fields, "strain", score.get("strain"))
    _put(fields, "energy_kcal", _kcal(score.get("kilojoule")))
    _put(fields, "avg_hr", score.get("average_heart_rate"))
    _put(fields, "max_hr", score.get("max_heart_rate"))
    return fields


def category(sport: Any) -> str:
    """MyFitnessPal's category word for a WHOOP sport name."""
    name = " ".join(str(sport or "").lower().replace("-", " ").replace("_", " ").split())
    return next((word for key, word in CATEGORIES if key in name), "other")


def sport_name(raw: Any) -> Optional[str]:
    """WHOOP's sport name as the `sport` tag: trimmed and bounded, or None."""
    if not isinstance(raw, str):
        return None
    return raw.strip()[:64] or None


def workout_tags(pin: list, sport: Optional[str]) -> Dict[str, Optional[str]]:
    """A workout point's tags: the shared `category`, plus WHOOP's own `sport`
    (pinned like `category`, so editing the sport in the app does not move the
    point). A pin written before the tag existed (3 elements) is extended."""
    if len(pin) <= 3:
        pin.append(sport)
    tags: Dict[str, Optional[str]] = {"category": pin[2]}
    if pin[3]:
        tags["sport"] = pin[3]
    return tags


def workout_fields(workout: Dict) -> Dict[str, Any]:
    """A workout's fields (Whoops' `WhoopWorkout.from_json`): the sport and
    duration always, the score's when scored."""
    start, end = parse_time(workout.get("start")), parse_time(workout.get("end"))
    score = scored(workout)
    zones = score.get("zone_durations") or {}
    fields: Dict[str, Any] = {}
    sport = workout.get("sport_name")
    if isinstance(sport, str) and sport.strip():
        fields["activity"] = sport.strip()[:64]
    if end is not None and end > start:
        fields["duration_s"] = epoch(end) - epoch(start)
    _put(fields, "energy_kcal", _kcal(score.get("kilojoule")))
    _put(fields, "strain", score.get("strain"))
    _put(fields, "avg_hr", score.get("average_heart_rate"))
    _put(fields, "max_hr", score.get("max_heart_rate"))
    _put(fields, "percent_recorded", score.get("percent_recorded"))
    _put(fields, "distance_m", score.get("distance_meter"))
    _put(fields, "altitude_gain_m", score.get("altitude_gain_meter"))
    _put(fields, "altitude_change_m", score.get("altitude_change_meter"))
    for n, word in enumerate(("zero", "one", "two", "three", "four", "five")):
        _put(fields, f"zone{n}_s", _seconds(zones.get(f"zone_{word}_milli")), int)
    return fields


def journal_day(cycle_start: datetime, zone: Any) -> date:
    """The day a journal answer is about, from the start (the bedtime) of the
    cycle WHOOP keys it to, read in the cycle's own time zone."""
    return (cycle_start.astimezone(zone) - JOURNAL_DAY_SHIFT).date()


def _at(seconds: int) -> datetime:
    return datetime.fromtimestamp(seconds, timezone.utc)


def _now() -> datetime:
    """Now (tests fix it)."""
    return datetime.now(timezone.utc)


def collapse(points: List[Point]) -> List[Point]:
    """One point per key (measurement, time, tags), the later one's fields
    winning: the core would sum two points sharing a key."""
    merged: Dict[Tuple, Point] = {}
    for point in points:
        key = (point.measurement.name, epoch(point.time), tuple(sorted(point.tags.items())))
        if key in merged:
            merged[key].fields.update(point.fields)
        else:
            merged[key] = Point(point.measurement, point.time, dict(point.tags), dict(point.fields))
    return list(merged.values())


# ────────────────────────────────────────────────
# The cursor: where each resource stopped, and the pins
# ────────────────────────────────────────────────

RESOURCES = ("sleep", "cycle", "workout")


def _state(cursor: Any) -> Dict[str, Any]:
    cursor = cursor if isinstance(cursor, dict) else {}
    since = cursor.get("since") if isinstance(cursor.get("since"), dict) else {}
    pinned = cursor.get("pinned") if isinstance(cursor.get("pinned"), dict) else {}
    return {"since": {r: since[r] for r in RESOURCES if isinstance(since.get(r), int)},
            "pinned": {r: dict(pinned.get(r) or {}) for r in RESOURCES}}


def _pin(pinned: Dict[str, list], key: str, at: int, start: int, *tag: Any) -> list:
    """[time, start, (tag)]: the time and tag a record was first written with,
    kept; its start, the latest WHOOP gave (what an export row is matched on,
    an edit included)."""
    pin = pinned.setdefault(key, [at, start, *tag])
    pin[1] = start
    return pin


def api_points(sleeps: List[Dict], recoveries: List[Dict], cycles: List[Dict], workouts: List[Dict],
               state: Dict[str, Any], now: Optional[datetime] = None, home: Optional[ZoneInfo] = None
               ) -> Tuple[List[Point], Dict[str, Any], Dict[str, int]]:
    """(points, the new cursor, counts) for what a run read, at `now`, for
    someone living in `home` (TRIBUTARY_TZ)."""
    now = now or _now()
    pinned = state["pinned"]
    since = dict(state["since"])
    counts = {"sleep": 0, "nap": 0, "recovery": 0, "cycle": 0, "workout": 0, "pending": 0}
    points: List[Point] = []
    waiting: Dict[str, List[int]] = {r: [] for r in RESOURCES}
    newest: Dict[str, List[int]] = {r: [] for r in RESOURCES}
    hold_from = epoch(now - PENDING_HOLD)

    def wait_for(resource: str, start: datetime) -> None:
        if epoch(start) >= hold_from:
            waiting[resource].append(epoch(start))

    def unique(records: List[Dict]) -> List[Dict]:
        by_id = {}
        for record in records:
            if record.get("id") is not None and parse_time(record.get("start")) is not None:
                by_id[str(record["id"])] = record
        return list(by_id.values())

    recovery_of = {str(r["sleep_id"]): r for r in recoveries if r.get("sleep_id") and recovery_fields(r)}
    for sleep in unique(sleeps):
        key, start, end = str(sleep["id"]), parse_time(sleep["start"]), parse_time(sleep.get("end"))
        newest["sleep"].append(epoch(start))
        if pending(sleep) or end is None:
            wait_for("sleep", start)
            counts["pending"] += 1
            continue
        pin = _pin(pinned["sleep"], key, epoch(end), epoch(start), int(bool(sleep.get("nap"))))
        fields = sleep_fields(sleep, home, now)
        recovery = recovery_of.pop(key, None)
        if recovery is not None:
            fields.update(recovery_fields(recovery))
            counts["recovery"] += 1
        counts["nap" if pin[2] else "sleep"] += 1
        points.append(Point(SLEEP_SESSION, _at(pin[0]), {"kind": "nap" if pin[2] else "night"}, fields))
    # A recovery scored after its sleep was read (the sleep outside this run's
    # window): on the point that sleep was written at.
    for key, recovery in recovery_of.items():
        pin = pinned["sleep"].get(key)
        if pin is not None:
            points.append(Point(SLEEP_SESSION, _at(pin[0]), {"kind": "nap" if pin[2] else "night"},
                                recovery_fields(recovery)))
            counts["recovery"] += 1

    for cycle in unique(cycles):
        key, start = str(cycle["id"]), parse_time(cycle["start"])
        newest["cycle"].append(epoch(start))
        if pending(cycle) or parse_time(cycle.get("end")) is None:
            # Not final yet: read again by the next runs.
            wait_for("cycle", start)
        if pending(cycle):
            counts["pending"] += 1
            continue
        pin = _pin(pinned["cycle"], key, epoch(start), epoch(start))
        fields = cycle_fields(cycle)
        if fields:
            counts["cycle"] += 1
            points.append(Point(DAILY_ACTIVITY, _at(pin[0]), {}, fields))

    for workout in unique(workouts):
        key, start = str(workout["id"]), parse_time(workout["start"])
        newest["workout"].append(epoch(start))
        if pending(workout):
            wait_for("workout", start)
            counts["pending"] += 1
            continue
        pin = _pin(pinned["workout"], key, epoch(start), epoch(start),
                   category(workout.get("sport_name")), sport_name(workout.get("sport_name")))
        counts["workout"] += 1
        points.append(Point(EXERCISE, _at(pin[0]),
                            workout_tags(pin, sport_name(workout.get("sport_name"))),
                            workout_fields(workout)))

    for resource in RESOURCES:
        if newest[resource]:
            since[resource] = max([since.get(resource, 0), *newest[resource]])
        if waiting[resource]:
            since[resource] = min(since[resource], *waiting[resource])
    return collapse(points), {"since": since, "pinned": pinned}, counts


# ────────────────────────────────────────────────
# The export, merged onto the API's points
# ────────────────────────────────────────────────

class Matcher:
    """The API records the runs pinned, by their latest start: an export row
    is the record whose start is within MATCH_SECONDS of its own."""

    def __init__(self, pins: Dict[str, Dict[str, list]]):
        self._sorted: Dict[str, List[Tuple[int, list]]] = {}
        for resource in RESOURCES:
            rows = [(pin[1], pin) for pin in (pins.get(resource) or {}).values()
                    if isinstance(pin, list) and len(pin) >= 3 - (resource == "cycle")]
            self._sorted[resource] = sorted(rows, key=lambda row: row[0])

    def match(self, resource: str, start: datetime) -> Optional[list]:
        rows = self._sorted.get(resource) or []
        at = epoch(start)
        index = bisect.bisect_left(rows, at, key=lambda row: row[0])
        near = [rows[i] for i in (index - 1, index) if 0 <= i < len(rows)]
        near = [row for row in near if abs(row[0] - at) <= MATCH_SECONDS]
        return min(near, key=lambda row: abs(row[0] - at))[1] if near else None

    def before_the_api(self, resource: str, start: datetime) -> bool:
        """Whether a row is older than every record the API returned: history
        the API never had, which only the export can write. A row the API
        should have (newer: the API's next run brings it) is left out instead
        of written at a time the API's point may not share."""
        rows = self._sorted.get(resource) or []
        return not rows or epoch(start) < rows[0][0] - MATCH_SECONDS


def _offset(row: Dict) -> int:
    return int(row["tz"].utcoffset(None).total_seconds() // 60)


def _export_sleep_fields(row: Dict) -> Dict[str, Any]:
    """Every field an export sleep row carries (sleeps.csv, or the main
    sleep's columns of physiological_cycles.csv)."""
    fields: Dict[str, Any] = {"start": epoch(row["sleep_onset"])}
    fields.update(local_fields(row["sleep_onset"], row.get("wake_onset"), _offset(row)))
    for name, attr in (("in_bed_s", "total_in_bed_ms"), ("awake_s", "total_awake_ms"),
                       ("light_s", "total_light_sleep_ms"), ("deep_s", "total_slow_wave_sleep_ms"),
                       ("rem_s", "total_rem_sleep_ms"), ("asleep_s", "asleep_ms"),
                       ("sleep_need_s", "sleep_need_ms"), ("sleep_debt_s", "sleep_debt_ms")):
        _put(fields, name, _seconds(row.get(attr)), int)
    _put(fields, "score", row.get("performance_perc"))
    _put(fields, "respiration_rate", row.get("respiratory_rate"))
    _put(fields, "efficiency_pct", row.get("efficiency_perc"))
    _put(fields, "consistency_pct", row.get("consistency_perc"))
    return fields


def _export_recovery_fields(row: Dict) -> Dict[str, Any]:
    fields: Dict[str, Any] = {}
    _put(fields, "recovery_score", row.get("recovery_score"))
    _put(fields, "resting_hr", row.get("resting_heart_rate"))
    _put(fields, "hrv_rmssd_ms", row.get("hrv_rmssd_ms"))
    _put(fields, "skin_temp_c", row.get("skin_temp_celsius"))
    _put(fields, "avg_spo2_pct", row.get("spo2_perc"))
    return fields


def _export_workout_fields(row: Dict) -> Dict[str, Any]:
    fields: Dict[str, Any] = {}
    sport = row.get("sport_name")
    if isinstance(sport, str) and sport.strip():
        fields["activity"] = sport.strip()[:64]
    _put(fields, "duration_s", _seconds(row.get("duration_ms")), int)
    _put(fields, "strain", row.get("strain"))
    _put(fields, "energy_kcal", row.get("energy_kcal"))
    _put(fields, "avg_hr", row.get("avg_heart_rate"))
    _put(fields, "max_hr", row.get("max_heart_rate"))
    for n, word in enumerate(("one", "two", "three", "four", "five"), start=1):
        _put(fields, f"zone{n}_pct", row.get(f"zone_{word}_perc"))
    if isinstance(row.get("gps_enabled"), bool):
        fields["gps_enabled"] = int(row["gps_enabled"])
    return fields


def export_points(tables: Dict[str, List[Dict]], pins: Dict[str, Dict[str, list]], tz: ZoneInfo
                  ) -> Tuple[List[Point], Optional[Span], List[str]]:
    """(points, the days the journal covers, the summary) of an export, merged
    onto the API's points."""
    matcher = Matcher(pins)
    points: List[Point] = []
    # Per resource: on the API's points, written whole (before the API's
    # first record), left out (the API's own to write).
    told = {"sleep": [0, 0, 0], "cycle": [0, 0, 0], "workout": [0, 0, 0]}

    # Sleeps: sleeps.csv, and the main sleep of each cycle (its recovery, and
    # the sleep itself when sleeps.csv isn't in the upload).
    sleeps: Dict[int, Dict[str, Any]] = {}
    for row in tables.get("sleeps", []):
        sleeps[epoch(row["sleep_onset"])] = {"row": row, "nap": bool(row.get("nap")), "recovery": {}}
    onsets = sorted(sleeps)
    for row in tables.get("cycles", []):
        if row.get("sleep_onset") is None:
            continue
        at = epoch(row["sleep_onset"])
        index = bisect.bisect_left(onsets, at)
        near = [onsets[i] for i in (index - 1, index) if 0 <= i < len(onsets) and abs(onsets[i] - at) <= MATCH_SECONDS]
        key = min(near, key=lambda onset: abs(onset - at)) if near else at
        entry = sleeps.setdefault(key, {"row": row, "nap": False, "recovery": {}})
        entry["recovery"] = _export_recovery_fields(row)
    for entry in sleeps.values():
        row = entry["row"]
        pin = matcher.match("sleep", row["sleep_onset"])
        if pin is not None:
            told["sleep"][0] += 1
            fields = {name: value for name, value in _export_sleep_fields(row).items() if name in SLEEP_EXPORT_ONLY}
            points.append(Point(SLEEP_SESSION, _at(pin[0]), {"kind": "nap" if pin[2] else "night"}, fields))
        elif not matcher.before_the_api("sleep", row["sleep_onset"]):
            told["sleep"][2] += 1
        elif row.get("wake_onset") is not None:
            told["sleep"][1] += 1
            fields = {**_export_sleep_fields(row), **entry["recovery"]}
            points.append(Point(SLEEP_SESSION, row["wake_onset"], {"kind": "nap" if entry["nap"] else "night"},
                                fields))

    # Cycles: the API has every field the export does; the export's own only
    # for the days before the API's first one.
    for row in tables.get("cycles", []):
        if matcher.match("cycle", row["cycle_start"]) is not None:
            told["cycle"][0] += 1
            continue
        if not matcher.before_the_api("cycle", row["cycle_start"]):
            told["cycle"][2] += 1
            continue
        fields: Dict[str, Any] = {}
        _put(fields, "strain", row.get("strain"))
        _put(fields, "energy_kcal", row.get("energy_kcal"))
        _put(fields, "avg_hr", row.get("avg_heart_rate"))
        _put(fields, "max_hr", row.get("max_heart_rate"))
        if row.get("cycle_end") is not None and row["cycle_end"] > row["cycle_start"]:
            fields["duration_s"] = epoch(row["cycle_end"]) - epoch(row["cycle_start"])
        if fields:
            told["cycle"][1] += 1
            points.append(Point(DAILY_ACTIVITY, row["cycle_start"], {}, fields))

    for row in tables.get("workouts", []):
        pin = matcher.match("workout", row["workout_start"])
        if pin is not None:
            told["workout"][0] += 1
            fields = {name: value for name, value in _export_workout_fields(row).items()
                      if name in WORKOUT_EXPORT_ONLY}
            points.append(Point(EXERCISE, _at(pin[0]),
                                workout_tags(pin, sport_name(row.get("sport_name"))), fields))
        elif not matcher.before_the_api("workout", row["workout_start"]):
            told["workout"][2] += 1
        else:
            told["workout"][1] += 1
            points.append(Point(EXERCISE, row["workout_start"],
                                {"category": category(row.get("sport_name")), "sport": sport_name(row.get("sport_name"))},
                                _export_workout_fields(row)))

    # The journal is keyed by cycle: carry that cycle's recovery on the answer, so
    # a panel can compare recovery, sleep and strain on days a question was
    # answered yes vs no without joining two measurements (InfluxQL cannot).
    cycles_by_start = {row["cycle_start"]: row for row in tables.get("cycles", [])}
    journal: List[Point] = []
    days: List[date] = []
    custom = {row["id"]: row.get("question") or row.get("title") for row in tables.get("custom_questions", [])}
    answers = tables.get("journal", []) + [{**row, "question": custom.get(row["behavior_id"])}
                                           for row in tables.get("custom_answers", [])]
    for row in answers:
        question = " ".join(str(row.get("question") or "").split())
        if not question:
            continue
        day = journal_day(row["cycle_start"], row.get("tz") or tz)
        # Earlier versions stamped an answer at its cycle's start: the span
        # covers that day too, so an import replaces those points as well.
        days += [day, row["cycle_start"].astimezone(tz).date()]
        fields: Dict[str, Any] = {"count": 1}
        if isinstance(row.get("answered_yes"), bool):
            fields["answered_yes"] = int(row["answered_yes"])
        cycle = cycles_by_start.get(row["cycle_start"])
        if cycle is not None:
            _put(fields, "recovery_score", cycle.get("recovery_score"))
            _put(fields, "hrv_rmssd_ms", cycle.get("hrv_rmssd_ms"))
            _put(fields, "asleep_s", _seconds(cycle.get("asleep_ms")), int)
            _put(fields, "strain", cycle.get("strain"))
        journal.append(Point(JOURNAL, datetime.combine(day, JOURNAL_HOUR, tzinfo=tz),
                             {"question": question[:200]}, fields))
    journal = collapse(journal)
    span = Span(min(days), max(days)) if journal else None

    summary = [f"{what}: {matched} on the API's points, {alone} from before the API's first record"
               + (f", {left} left out (the API's to write: let it run, then import again)" if left else "")
               for what, (matched, alone, left) in (("sleeps", told["sleep"]), ("cycles", told["cycle"]),
                                                    ("workouts", told["workout"])) if matched or alone or left]
    if journal:
        summary.append(f"{len(journal)} journal answer(s)")
    return collapse(points) + journal, span, summary


# ────────────────────────────────────────────────
# The privacy export, merged onto the API's points
# ────────────────────────────────────────────────

# What the privacy export adds to a point the API wrote (an API field is never
# overwritten by an export value).
SLEEP_PRIVACY_ONLY = SLEEP_EXPORT_ONLY + ("latency_s", "debt_after_s", "optimal_start", "optimal_end")
CYCLE_PRIVACY_ONLY = ("strain_target", "strain_target_low", "strain_target_high")
WORKOUT_PRIVACY_ONLY = ("gps_enabled", "steps", "cardio_strain_pct")
# sleep_events.csv's events, as Sleep as Android's hypnogram words them.
# DISTURBANCES (brief arousals, inside LIGHT) count as awake: WHOOP's own
# light and awake totals are LIGHT less them and WAKE plus them. LATENCY
# (inside the first WAKE) and NO_DATA are left out.
STAGES = {"SWS": "deep", "LIGHT": "light", "REM": "rem", "WAKE": "awake", "DISTURBANCES": "awake"}
# Events further apart than this are two sleeps (a nap, the next night).
NIGHT_GAP = timedelta(hours=1)
# Cardio Scores' zones (shares of the max heart rate) -> the API's zone names.
PRIVACY_ZONES = (("zone0_to50_duration", "zone_zero_milli"), ("zone50_to60_duration", "zone_one_milli"),
                 ("zone60_to70_duration", "zone_two_milli"), ("zone70_to80_duration", "zone_three_milli"),
                 ("zone80_to90_duration", "zone_four_milli"), ("zone90_to100_duration", "zone_five_milli"))
# A daily value (VO2 max, Healthspan, a one-rep max) lands at noon local.
DAY_HOUR = time(12)


def _iso(moment: Optional[datetime]) -> Optional[str]:
    return None if moment is None else moment.isoformat().replace("+00:00", "Z")


def _offset_text(minutes: Optional[int]) -> Optional[str]:
    if minutes is None:
        return None
    sign, minutes = ("-" if minutes < 0 else "+"), abs(minutes)
    return f"{sign}{minutes // 60:02d}:{minutes % 60:02d}"


def _activity_offset(row: Dict) -> Optional[int]:
    """An activity's UTC offset at its start, in minutes: its own, or its
    zone's (the privacy export gives one or the other)."""
    if row.get("offset") is not None:
        return row["offset"]
    try:
        zone = ZoneInfo(str(row.get("zone") or ""))
    except (ValueError, ZoneInfoNotFoundError):
        return None
    return int(row["during"][0].astimezone(zone).utcoffset().total_seconds() // 60)


def _times(row: Dict, offset: Optional[int]) -> Dict[str, Any]:
    start, end = row["during"]
    return {"start": _iso(start), "end": _iso(end), "timezone_offset": _offset_text(offset)}


def privacy_sleep(activity: Dict, score: Optional[Dict]) -> Dict[str, Any]:
    """A sleep of the privacy export, in the API's shape (sleep_fields reads
    it): times, stages and need in milliseconds."""
    record = {**_times(activity, _activity_offset(activity)), "score_state": "UNSCORABLE"}
    if score and activity.get("state") == "complete":
        efficiency = score.get("efficiency")
        record.update(score_state="SCORED", score={
            "stage_summary": {"total_in_bed_time_milli": score.get("in_bed_ms"),
                              "total_awake_time_milli": score.get("awake_ms"),
                              "total_no_data_time_milli": score.get("no_data_ms"),
                              "total_light_sleep_time_milli": score.get("light_ms"),
                              "total_slow_wave_sleep_time_milli": score.get("deep_ms"),
                              "total_rem_sleep_time_milli": score.get("rem_ms"),
                              "sleep_cycle_count": score.get("cycles"),
                              "disturbance_count": score.get("disturbances")},
            "sleep_needed": {"baseline_milli": score.get("need_baseline_ms"),
                             "need_from_sleep_debt_milli": score.get("debt_pre_ms"),
                             "need_from_recent_strain_milli": score.get("need_strain_ms"),
                             # A credit there, a negative need in the API.
                             "need_from_recent_nap_milli": None if score.get("need_nap_ms") is None
                             else -score["need_nap_ms"]},
            "respiratory_rate": score.get("respiratory_rate"),
            "sleep_performance_percentage": score.get("score"),
            "sleep_consistency_percentage": score.get("consistency"),
            "sleep_efficiency_percentage": None if efficiency is None else round(efficiency * 100, 10),
        })
    return record


def privacy_sleep_extra(score: Optional[Dict]) -> Dict[str, Any]:
    """What only the privacy export knows of a sleep: the need and the debt
    carried into it (the app export's two columns), the debt left after it,
    the time it took to fall asleep, WHOOP's optimal sleep times for it."""
    fields: Dict[str, Any] = {}
    if not score:
        return fields
    for name, attr in (("sleep_need_s", "need_ms"), ("sleep_debt_s", "debt_pre_ms"),
                       ("debt_after_s", "debt_post_ms"), ("latency_s", "latency_ms")):
        _put(fields, name, _seconds(score.get(attr)), int)
    optimal = score.get("optimal")
    if optimal and optimal[1] is not None:
        fields["optimal_start"], fields["optimal_end"] = epoch(optimal[0]), epoch(optimal[1])
    return fields


def privacy_recovery(row: Optional[Dict]) -> Dict[str, Any]:
    """A recovery of the privacy export, in the API's shape (HRV from seconds
    to milliseconds); calibration is not in it."""
    if not row:
        return {}
    hrv = row.get("hrv_rmssd_s")
    return {"score_state": "SCORED", "score": {
        "recovery_score": row.get("recovery_score"), "resting_heart_rate": row.get("resting_hr"),
        "hrv_rmssd_milli": None if hrv is None else round(hrv * 1000, 10),
        "spo2_percentage": row.get("spo2"), "skin_temp_celsius": row.get("skin_temp_c")}}


def privacy_cycle(row: Dict, steps: Optional[int]) -> Dict[str, Any]:
    """A cycle of the privacy export, in the API's shape (cycle_fields reads
    it)."""
    record = {**_times(row, row.get("offset")), "step_count": steps, "score_state": "PENDING_SCORE"}
    if row.get("state") == "complete":
        record.update(score_state="SCORED", score={
            "strain": row.get("strain"), "kilojoule": row.get("kilojoules"),
            "average_heart_rate": row.get("avg_hr"), "max_heart_rate": row.get("max_hr")})
    return record


def privacy_workout(activity: Dict, cardio: Optional[Dict], gps: Optional[Dict]) -> Dict[str, Any]:
    """A workout of the privacy export, in the API's shape (workout_fields
    reads it)."""
    record = {**_times(activity, _activity_offset(activity)), "sport_name": activity["type"],
              "score_state": "UNSCORABLE"}
    if cardio and activity.get("state") == "complete":
        zones = cardio.get("zones") if isinstance(cardio.get("zones"), dict) else {}
        gps = gps or {}
        record.update(score_state="SCORED", score={
            "strain": cardio.get("strain"), "average_heart_rate": cardio.get("avg_hr"),
            "max_heart_rate": cardio.get("max_hr"), "kilojoule": cardio.get("kilojoules"),
            "percent_recorded": cardio.get("percent_recorded"), "distance_meter": gps.get("distance_m"),
            "altitude_gain_meter": gps.get("altitude_gain_m"), "altitude_change_meter": gps.get("altitude_change_m"),
            "zone_durations": {api: zones.get(name) for name, api in PRIVACY_ZONES}})
    return record


def privacy_workout_extra(activity: Dict, cardio: Optional[Dict], msk: Optional[Dict]) -> Dict[str, Any]:
    fields: Dict[str, Any] = {}
    if isinstance(activity.get("gps_enabled"), bool):
        fields["gps_enabled"] = int(activity["gps_enabled"])
    _put(fields, "steps", (cardio or {}).get("steps"), int)
    share = (msk or {}).get("cardio_share")
    _put(fields, "cardio_strain_pct", None if share is None else round(share * 100, 10))
    return fields


def hypnogram(events: List[Dict]) -> List[Tuple[str, int, int]]:
    """Exclusive (stage, start ms, end ms) segments of sleep_events.csv, a
    moment counted once (Sleep as Android's precedence: awake, rem, deep,
    light), sleep by sleep."""
    spans = sorted((row["during"][0], row["during"][1], STAGES[row["type"]]) for row in events
                   if row["type"] in STAGES and row["during"][1] is not None and row["during"][1] > row["during"][0])
    segments: List[Tuple[str, int, int]] = []
    night: Dict[str, List[Tuple[int, int]]] = {}
    bounds: List[int] = []

    def flush() -> None:
        if night:
            segments.extend(sleep_as_android.flatten_stages(night, bounds[0], bounds[1]))
        night.clear()

    for start, end, stage in spans:
        a, b = round(start.timestamp() * 1000), round(end.timestamp() * 1000)
        if not night or a > bounds[1] + NIGHT_GAP.total_seconds() * 1000:
            flush()
            bounds[:] = [a, b]
        bounds[1] = max(bounds[1], b)
        night.setdefault(stage, []).append((a, b))
    flush()
    return segments


def _at_ms(milli: int) -> datetime:
    return datetime.fromtimestamp(milli / 1000, timezone.utc)


def skin_temp_c(raw: Optional[float]) -> Optional[float]:
    """metrics.csv's raw skin temperature in °C. WHOOP changed its scale in
    May 2025, from tenths (352 = 35.2 °C) to hundredths (3561 = 35.61 °C), and
    its own `parsed_skin_temp` column reads both as tenths: the scale is told
    by the size. Outside 20-45 °C (the strap off) it is left out."""
    if raw is None or raw <= 0:
        return None
    celsius = raw / 10 if raw < 1000 else raw / 100
    return round(celsius, 2) if 20 <= celsius <= 45 else None


def _noon(day: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, DAY_HOUR, tzinfo=tz)


def privacy_points(tables: Dict[str, List], pins: Dict[str, Dict[str, list]], tz: ZoneInfo
                   ) -> Tuple[List[Point], Optional[Span], List[str], int]:
    """(points, the days the journal covers, the summary, the journal answers
    with no cycle) of a privacy export, merged onto the API's points by WHOOP's
    own ids (or, for an id the API never gave, by start, as the app's export)."""
    matcher = Matcher(pins)
    points: List[Point] = []
    told = {"sleep": [0, 0, 0], "cycle": [0, 0, 0], "workout": [0, 0, 0]}

    def pin_of(resource: str, key: str, start: datetime) -> Optional[list]:
        pin = (pins.get(resource) or {}).get(key)
        usable = isinstance(pin, list) and len(pin) >= 3 - (resource == "cycle")  # as Matcher's
        return pin if usable else matcher.match(resource, start)

    activities = tables.get("activities", [])
    by_id = {name: {row["id"]: row for row in tables.get(name, [])}
             for name in ("sleep_scores", "recovery_scores", "cardio_scores", "gps_scores", "msk_scores")}

    # Sleeps and naps, with the recovery scored from each.
    for activity in activities:
        if activity["type"] not in ("sleep", "nap"):
            continue
        key, (start, end) = activity["id"], activity["during"]
        score = by_id["sleep_scores"].get(key)
        nap = bool(score.get("nap")) if score and score.get("nap") is not None else activity["type"] == "nap"
        extra = privacy_sleep_extra(score)
        pin = pin_of("sleep", key, start)
        if pin is not None:
            told["sleep"][0] += 1
            if extra:
                points.append(Point(SLEEP_SESSION, _at(pin[0]), {"kind": "nap" if pin[2] else "night"}, extra))
        elif not matcher.before_the_api("sleep", start) or end is None:
            told["sleep"][2] += 1
        else:
            told["sleep"][1] += 1
            fields = {**sleep_fields(privacy_sleep(activity, score)),
                      **recovery_fields(privacy_recovery(by_id["recovery_scores"].get(key))), **extra}
            points.append(Point(SLEEP_SESSION, end, {"kind": "nap" if nap else "night"}, fields))

    # Cycles: their steps (stamped when the next cycle was scored, so the
    # cycle's is the last one ended by then), strain target and stress.
    cycles = sorted(tables.get("cycles", []), key=lambda row: row["during"][0])
    ended = sorted((row["during"][1], row["id"]) for row in cycles if row["during"][1] is not None)
    ends = [end for end, _key in ended]
    steps: Dict[str, int] = {}
    for row in tables.get("steps", []):
        index = bisect.bisect_right(ends, row["at"]) - 1
        if index >= 0:
            steps[ended[index][1]] = row["steps"]
    targets = {row["cycle_id"]: row for row in tables.get("strain_targets", [])}
    cycle_time: Dict[str, datetime] = {}
    for row in cycles:
        key, start = row["id"], row["during"][0]
        target: Dict[str, Any] = {}
        for name, attr in (("strain_target", "target"), ("strain_target_low", "low"),
                           ("strain_target_high", "high")):
            _put(target, name, (targets.get(key) or {}).get(attr))
        pin = pin_of("cycle", key, start)
        if pin is not None:
            told["cycle"][0] += 1
            cycle_time[key] = _at(pin[0])
            if target:
                points.append(Point(DAILY_ACTIVITY, _at(pin[0]), {}, target))
        elif not matcher.before_the_api("cycle", start):
            told["cycle"][2] += 1
        else:
            fields = {**cycle_fields(privacy_cycle(row, steps.get(key))), **target}
            cycle_time[key] = start
            if fields:
                told["cycle"][1] += 1
                points.append(Point(DAILY_ACTIVITY, start, {}, fields))
    for scope in ("day", "sleep", "non_activity"):
        for row in tables.get(f"stress_{scope}", []):
            at = cycle_time.get(row["cycle_id"])
            fields = {}
            for name, attr in (("high_s", "high_ms"), ("medium_s", "medium_ms"), ("low_s", "low_ms")):
                _put(fields, name, _seconds(row.get(attr)), int)
            if at is not None and fields:
                points.append(Point(STRESS, at, {"scope": scope}, fields))

    # Workouts.
    for activity in activities:
        if activity["type"] in ("sleep", "nap"):
            continue
        key, start = activity["id"], activity["during"][0]
        cardio = by_id["cardio_scores"].get(key)
        extra = privacy_workout_extra(activity, cardio, by_id["msk_scores"].get(key))
        pin = pin_of("workout", key, start)
        sport = sport_name(activity["type"])
        if pin is not None:
            told["workout"][0] += 1
            if extra:
                points.append(Point(EXERCISE, _at(pin[0]), workout_tags(pin, sport), extra))
        elif not matcher.before_the_api("workout", start):
            told["workout"][2] += 1
        else:
            told["workout"][1] += 1
            record = privacy_workout(activity, cardio, by_id["gps_scores"].get(key))
            points.append(Point(EXERCISE, start, {"category": category(activity["type"]), "sport": sport},
                                {**workout_fields(record), **extra}))

    # What the API never has: the heart rate, the hypnogram, VO2 max,
    # Healthspan, weigh-ins, Strength Trainer.
    # One a second at most already: kept out of collapse(), which would copy
    # half a million points.
    samples: Dict[int, Tuple[int, Optional[float]]] = {}
    for at, rate, raw in tables.get("metrics", []):
        if rate > 0:
            samples[at] = (rate, raw)
    heart_rate: List[Point] = []
    for at in sorted(samples):
        rate, raw = samples[at]
        fields = {"hr_bpm": float(rate)}
        _put(fields, "skin_temp_c", skin_temp_c(raw))
        heart_rate.append(Point(HEART_RATE, _at(at), {}, fields))
    del samples

    for stage, start, end in hypnogram(tables.get("sleep_events", [])):
        points.append(Point(SLEEP_STAGE, _at_ms(start), {}, {"level": sleep_as_android.LEVELS[stage], "stage": stage,
                                                              "duration_s": round((end - start) / 1000)}))

    for row in sorted(tables.get("vo2_max", []), key=lambda r: r.get("updated") or _at(0)):
        fields = {}
        for name, attr in (("vo2_max", "score"), ("vo2_max_passive", "passive"), ("vo2_max_active", "active"),
                           ("percentile", "percentile")):
            _put(fields, name, row.get(attr))
        points.append(Point(VO2_MAX, _noon(row["day"], tz), {}, fields))
    for row in tables.get("healthspan", []):
        fields = {}
        _put(fields, "whoop_age", row.get("whoop_age"))
        _put(fields, "pace_of_aging", row.get("pace_of_aging"))
        if isinstance(row.get("calibrating"), bool):
            fields["calibrating"] = int(row["calibrating"])
        if fields:
            points.append(Point(HEALTHSPAN, _noon(row["day"], tz), {}, fields))
    relayed = 0
    for row in tables.get("weight", []):
        weight = row["weight_kg"]
        if row.get("kind") != "USER":
            # Sent to WHOOP by another app (Withings, Health Connect): that
            # app's to write, under its own source, not a second copy here.
            relayed += 1
            continue
        if weight <= 0:
            continue
        fields = {"weight_kg": weight}
        _put(fields, "fat_free_weight_kg", row.get("lean_kg"))
        _put(fields, "lean_body_mass_kg", row.get("muscle_kg"))
        _put(fields, "bone_pct", row.get("bone_kg"))
        fat = row.get("fat_kg")
        _put(fields, "body_fat_pct", None if fat is None else round(fat / weight * 100, 3))
        points.append(Point(BODY_COMPOSITION, row["at"], {"scale": "manual"}, fields))
    for row in tables.get("lifting", []):
        done: Dict[str, int] = {}
        for group in row["groups"] if isinstance(row["groups"], list) else []:
            for exercise in (group or {}).get("workout_exercises") or []:
                name = " ".join(str((exercise or {}).get("exercise_name") or "").split())[:64]
                for one in (exercise or {}).get("sets") or []:
                    try:
                        at = whoop_privacy.parse_range(str(one.get("during") or ""))[0]
                    except ValueError:
                        continue
                    if not name:
                        continue
                    done[name] = done.get(name, 0) + 1
                    fields = {}
                    _put(fields, "reps", one.get("number_of_reps"), int)
                    _put(fields, "weight_kg", one.get("weight_kg"))
                    _put(fields, "duration_s", one.get("time_in_seconds"), int)
                    points.append(Point(STRENGTH_SET, at, {"exercise": name, "set": str(done[name])}, fields))
    for row in tables.get("one_rep_max", []):
        name = " ".join(row["exercise"].split())[:64]
        if name:
            points.append(Point(STRENGTH_ESTIMATE, _noon(row["day"], tz), {"exercise": name},
                                {"one_rm_kg": row["kg"]}))

    # The journal, keyed by cycle id: its day is the one the app's export
    # gives it (from the cycle's start, in the cycle's own offset), with that
    # cycle's recovery, main sleep and strain on it.
    cycles_by_id = {row["id"]: row for row in cycles}
    main_sleep: Dict[int, Tuple[Dict, Dict]] = {}
    for activity in activities:
        score = by_id["sleep_scores"].get(activity["id"])
        if activity["type"] == "sleep" and not (score or {}).get("nap"):
            main_sleep[epoch(activity["during"][0])] = (score or {}, by_id["recovery_scores"].get(activity["id"]) or {})
    journal: List[Point] = []
    days: List[date] = []
    no_cycle = 0
    custom = {row["id"]: row.get("question") or row.get("title") for row in tables.get("custom_questions", [])}
    answers = tables.get("journal", []) + [{**row, "question": custom.get(row["behavior_id"])}
                                           for row in tables.get("custom_answers", [])]
    for row in answers:
        question = " ".join(str(row.get("question") or "").split())
        cycle = cycles_by_id.get(row.get("cycle_id") or "")
        if not question:
            continue
        if cycle is None:
            no_cycle += 1
            continue
        start = cycle["during"][0]
        zone = timezone(timedelta(minutes=cycle["offset"])) if cycle.get("offset") is not None else tz
        day = journal_day(start, zone)
        days += [day, start.astimezone(tz).date()]
        fields: Dict[str, Any] = {"count": 1}
        if isinstance(row.get("answered_yes"), bool):
            fields["answered_yes"] = int(row["answered_yes"])
        _put(fields, "magnitude", row.get("magnitude"))
        if row.get("time") is not None:
            local = row["time"].astimezone(zone)
            fields["time_min"] = local.hour * 60 + local.minute
        score, recovery = main_sleep.get(epoch(start), ({}, {}))
        _put(fields, "recovery_score", recovery.get("recovery_score"))
        hrv = recovery.get("hrv_rmssd_s")
        _put(fields, "hrv_rmssd_ms", None if hrv is None else round(hrv * 1000, 10))
        _put(fields, "asleep_s", _seconds(score.get("asleep_ms")), int)
        _put(fields, "strain", cycle.get("strain"))
        journal.append(Point(JOURNAL, datetime.combine(day, JOURNAL_HOUR, tzinfo=tz),
                             {"question": question[:200]}, fields))
    journal = collapse(journal)
    span = Span(min(days), max(days)) if journal else None
    points = collapse(points)

    summary = [f"{what}: {matched} on the API's points, {alone} from before the API's first record"
               + (f", {left} left out (the API's to write)" if left else "")
               for what, (matched, alone, left) in (("sleeps", told["sleep"]), ("cycles", told["cycle"]),
                                                    ("workouts", told["workout"])) if matched or alone or left]
    per = Counter(point.measurement.name for point in points)
    counts = ((len(heart_rate), "heart-rate sample(s)"), (per[SLEEP_STAGE.name], "sleep stage(s)"),
              (per[STRESS.name], "stress reading(s)"), (per[VO2_MAX.name], "VO2 max estimate(s)"),
              (per[HEALTHSPAN.name], "Healthspan week(s)"), (per[BODY_COMPOSITION.name], "weigh-in(s)"),
              (per[STRENGTH_SET.name], "strength set(s)"), (per[STRENGTH_ESTIMATE.name], "one-rep max estimate(s)"),
              (len(journal), "journal answer(s)"))
    summary += [f"{count} {what}" for count, what in counts if count]
    if relayed:
        summary.append(f"{relayed} weigh-in(s) another app sent WHOOP left out (that app's to write)")
    return points + heart_rate + journal, span, summary, no_cycle


# ────────────────────────────────────────────────
# Connector
# ────────────────────────────────────────────────

class WhoopConnector(Connector):
    key = SOURCE
    label = "Whoop"
    description = ("Sleep, recovery, cycles and workouts from the WHOOP API (connect it on this page); the "
                   "journal from the app's data export; the heart rate, hypnogram, VO2 max and the rest of the "
                   "history from WHOOP's privacy export. Built on kryoseu's Whoops.")
    icon = "bi-heart-pulse"
    category = "Sleep"
    # After the night is scored.
    default_schedule = "35 10 * * *"
    settings_class = WhoopSettings
    measurements = (SLEEP_SESSION, JOURNAL, DAILY_ACTIVITY, EXERCISE, SLEEP_STAGE, HEART_RATE, STRESS, VO2_MAX,
                    HEALTHSPAN, BODY_COMPOSITION, STRENGTH_SET, STRENGTH_ESTIMATE)
    required_env = (f"{PREFIX}CLIENT_ID", f"{PREFIX}CLIENT_SECRET", f"{PREFIX}REDIRECT_URI", secretbox.KEY_ENV)
    file_types = (".zip", ".csv")
    # Only the journal is rebuilt from an export (FileImport.spans): the API's
    # series are never dropped.
    rebuild_own_source = True
    uses_oauth = True
    data_options = (
        DataOption("The WHOOP API", "Connect it on this page.", "Daily, on its own.",
                   "Sleeps and recoveries, cycles (strain, energy, steps) and workouts with their heart-rate "
                   "zones, from the day you connect back to your first one."),
        DataOption("The app's data export", "In the WHOOP app: More → App Settings → Data Export. WHOOP emails a "
                   "link to a zip.", "Within a day; the link expires after 7 days.",
                   "The journal (the API has none), the sleep need and debt, the workouts' zone shares and GPS "
                   "flag. Import it again whenever you want the latest journal."),
        DataOption("The privacy export", "Ask WHOOP for a copy of your personal data (a GDPR access request; "
                   "WHOOP's privacy policy says where). It sends a zip of a few hundred files.",
                   "Up to 30 days; it holds your data as of the request.",
                   "Everything above, plus what nothing else gives: the heart rate minute by minute with skin "
                   "temperature, the hypnogram, stress, VO₂ max, Healthspan (WHOOP Age), the strain target, the "
                   "time to fall asleep, Strength Trainer's sets and one-rep maxes, the journal's amounts and "
                   "times. The rest of the zip (account, payments, messages, locations) is never read."),
    )

    @property
    def watch_dir(self) -> Optional[Path]:
        # Upload only: a watched folder's rebuild would drop every series of
        # this source, the API's included.
        return None

    # -- OAuth (app/oauth.py) ------------------------------------------------

    def _secret(self) -> str:
        secret = self.settings.client_secret
        return secret.get_secret_value().strip() if secret else ""

    def oauth_problem(self) -> Optional[str]:
        values = ((f"{PREFIX}CLIENT_ID", (self.settings.client_id or "").strip()),
                  (f"{PREFIX}CLIENT_SECRET", self._secret()),
                  (f"{PREFIX}REDIRECT_URI", (self.settings.redirect_uri or "").strip()))
        missing = [name for name, value in values if not value]
        if missing:
            return f"Set {', '.join(missing)} (your WHOOP app's) to connect Whoop."
        redirect = urlparse(self.settings.redirect_uri.strip())
        if redirect.scheme not in ("https", "http") or not redirect.netloc:
            return f"{PREFIX}REDIRECT_URI must be a full URL, the one registered with your WHOOP app."
        return None

    def oauth_authorize_url(self, state: str) -> str:
        return whoop_api.authorization_url(self.settings.client_id.strip(), self.settings.redirect_uri.strip(),
                                           state)

    def _token_call(self, call, *args) -> Dict[str, Any]:
        try:
            return call(self.settings.client_id.strip(), self._secret(), *args,
                        user_agent=f"Tributary/{__version__}")
        except whoop_api.InvalidGrant:
            raise oauth.GrantRevoked() from None
        except whoop_api.InvalidClient:
            raise oauth.OAuthError(f"WHOOP refused the app's credentials (invalid_client): check {PREFIX}CLIENT_ID "
                                   f"and {PREFIX}CLIENT_SECRET.") from None
        except whoop_api.WhoopError as exc:
            raise oauth.OAuthError(str(exc)) from None

    def oauth_exchange(self, code: str) -> Dict[str, Any]:
        try:
            return self._token_call(whoop_api.exchange_code, self.settings.redirect_uri.strip(), code)
        except oauth.GrantRevoked:
            raise oauth.OAuthError("WHOOP refused the authorization code (invalid_grant): it expires within "
                                   "minutes, and works once. Connect again.") from None

    def oauth_refresh(self, refresh_token: str) -> Dict[str, Any]:
        return self._token_call(whoop_api.refresh_token, refresh_token)

    def oauth_revoke(self, access_token: str) -> None:
        try:
            whoop_api.revoke_access(access_token, user_agent=f"Tributary/{__version__}")
        except whoop_api.WhoopError as exc:
            raise ConnectorError(str(exc)) from None

    def api_configured(self) -> bool:
        return self.oauth_problem() is None and oauth.has_grant(self.key)

    def setup_hint(self) -> Optional[str]:
        problem = self.oauth_problem() or secretbox.problem()
        if problem:
            return problem
        if not oauth.has_grant(self.key):
            return "Not connected: connect Whoop on its page."
        return None

    # -- API -----------------------------------------------------------------

    def _token(self, force: bool) -> str:
        return oauth.access_token(self, force_refresh=force)

    def full_cursor(self, cursor: Any) -> Any:
        """A full resync reads everything again, but keeps the pins: a point
        keeps the time and tags it was first written with."""
        return {"pinned": _state(cursor)["pinned"]}

    def sync(self, cursor: Any) -> SyncResult:
        state = _state(cursor)
        lookback = timedelta(days=max(0, self.settings.lookback_days))
        client = whoop_api.Client(self._token, user_agent=f"Tributary/{__version__}")

        def lower(resource: str) -> Optional[datetime]:
            seen = state["since"].get(resource)
            return None if seen is None else _at(seen) - lookback

        # Recoveries have no start of their own: the sleeps' window, a day
        # wider (a recovery belongs to the cycle the sleep ends).
        sleeps_from = lower("sleep")
        try:
            # The first request refreshes the token when it is due: the new
            # pair is stored before any data is read.
            sleeps = client.records("sleep", sleeps_from)
            recoveries = client.records("recovery", sleeps_from - timedelta(days=1) if sleeps_from else None)
            cycles = client.records("cycle", lower("cycle"))
            workouts = client.records("workout", lower("workout"))
        except whoop_api.WhoopError as exc:
            raise ConnectorError(str(exc)) from None

        tz = ZoneInfo(app_settings.tz)
        points, new_cursor, counts = api_points(sleeps, recoveries, cycles, workouts, state, _now(), tz)
        froms = [moment for moment in (lower(r) for r in RESOURCES) if moment is not None]
        since = (f"since {min(froms).astimezone(tz).date().isoformat()}" if len(froms) == len(RESOURCES)
                 else "over the whole history")
        summary = [f"{counts['sleep']} night(s), {counts['nap']} nap(s), {counts['recovery']} recovery score(s), "
                   f"{counts['cycle']} cycle(s) and {counts['workout']} workout(s) {since}"]
        if counts["pending"]:
            summary.append(f"{counts['pending']} awaiting their score (read again by the next run)")
        return SyncResult(points=points, cursor=new_cursor, summary=summary)

    # -- Export --------------------------------------------------------------

    def _pins(self) -> Dict[str, Dict[str, list]]:
        """The API records the saved cursor pinned: what an export merges
        onto."""
        from app.database import SessionLocal
        from app.runner import load_cursor

        with SessionLocal() as db:
            return _state(load_cursor(db, self.key).get("sync"))["pinned"]

    def import_file(self, path: Path) -> FileImport:
        """The app's export (its zip or one of its CSV files) or the privacy
        export (its zip), told apart by the files they hold."""
        privacy = whoop_privacy.is_privacy_export(path)
        if not privacy and not zipfile.is_zipfile(path) and whoop_privacy.is_privacy_file(path.read_bytes()[:4096]):
            raise ConnectorError("This is one file of WHOOP's privacy export: upload the whole zip, as WHOOP sent "
                                 "it (its files are read together).")
        try:
            if privacy:
                tables = whoop_privacy.read_privacy_export(path)
            else:
                tables, no_cycle = whoop_export.read_export(path)
        except whoop_export.ExportFormatError as exc:
            raise ConnectorError(str(exc)) from None
        pins = self._pins()
        if not any(pins.values()) and oauth.has_grant(self.key):
            # Its rows would be written at their own times, and the API's
            # first run next to them at its own: let the API go first.
            raise ConnectorError("Whoop's API is connected but has not run yet: run it first (Run now), then "
                                 "import the export, so that it lands on the API's points.")
        if privacy:
            points, span, summary, no_cycle = privacy_points(tables, pins, ZoneInfo(app_settings.tz))
            summary.insert(0, "WHOOP's privacy export")
        else:
            points, span, summary = export_points(tables, pins, ZoneInfo(app_settings.tz))
        if no_cycle:
            summary.append(f"{no_cycle} journal answer(s) with no cycle, left out (no date to place them)")
        if not points:
            raise ConnectorError("This export holds nothing to import: nothing is written, nothing dropped.")
        return FileImport(points, {JOURNAL.name: span} if span else {}, summary)
