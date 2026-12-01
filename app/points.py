"""Points, and how they become InfluxDB 1.x line protocol.

A connector declares the measurements it writes (Measurement: database,
tags, field types) and yields Points; this module checks every point
against its declaration, aggregates them and formats the lines that
app/influxdb.py writes.

Field types are part of the contract: InfluxDB 1.x rejects a write whose
field type differs from what the shard already holds, and other tools write
into the same databases (docs/schema.md). So every field is declared once
(int / float / str / bool) and always written the same way; an undeclared
field or tag is an error, not a guess. `bool` is `true`/`false` in the line
protocol; a field InfluxDB already holds as a boolean must be written as one.

Privacy: InfluxDB 1.x usually runs without authentication. Only numbers and
low-cardinality tags leave; a text field exists only where a measurement
declares it (`str`), and tests/test_privacy.py fails on any text field that
isn't on its short allow-list.

Points are keyed by measurement + tags + second: InfluxDB overwrites a
point with the same key, so points of one run that share a key are merged
first, numbers summed and texts joined (two sessions started in the same
second on the same device must add up, not replace each other) -- a bool
field takes the later point's value instead, since two booleans have no sum
-- or, for a measurement declared `last_wins`, the later point's fields
winning, as consecutive writes would.

Times are UTC (naive datetimes are read as UTC). Measurements declared with
`local_time` also get local_hour / local_weekday (in TRIBUTARY_TZ: InfluxQL
can't shift a time zone, and an evening-reading panel needs the local
hour) and a `time_precision` tag: `second`, or `day` for a date without a
time of day, which gets no local hour.
"""
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Mapping, NamedTuple, Optional, Tuple
from zoneinfo import ZoneInfo

# Tags every point may carry: the tracker (a connector's `source`) and the
# person (TRIBUTARY_INFLUXDB_USER, or the connector's own per account).
COMMON_TAGS = ("source", "user")
LOCAL_FIELDS: Dict[str, type] = {"local_hour": int, "local_weekday": int}
TEXT_MAX = 250


@dataclass(frozen=True)
class Measurement:
    database: str
    name: str
    # The measurement's own tag keys, besides `source` and `user`.
    tags: Tuple[str, ...]
    # Every field it may write, with its type (int / float / str / bool);
    # `str` opts a text field in.
    fields: Mapping[str, type]
    # local_hour / local_weekday fields and a time_precision tag.
    local_time: bool = False
    # The `source` tag: on every tracker's reading; not on what rates a
    # person rather than a reading (body_thresholds).
    tagged_source: bool = True
    # The `user` tag: unless a job ported as is wrote none (TodoistStats).
    tagged_user: bool = True
    # Points sharing a key within a run: the later one's fields win, instead
    # of numbers summed and texts joined.
    last_wins: bool = False
    # Text fields are cut to this length; None keeps them whole (a port of
    # a job that wrote them whole, from a source that bounds them).
    text_max: Optional[int] = TEXT_MAX

    @property
    def field_types(self) -> Dict[str, type]:
        return {**self.fields, **(LOCAL_FIELDS if self.local_time else {})}

    @property
    def tag_keys(self) -> Tuple[str, ...]:
        common = tuple(t for t in COMMON_TAGS if (t != "source" or self.tagged_source)
                       and (t != "user" or self.tagged_user))
        return common + self.tags + (("time_precision",) if self.local_time else ())


@dataclass
class Point:
    measurement: Measurement
    # UTC: an aware datetime, or a naive one read as UTC.
    time: datetime
    tags: Dict[str, Optional[str]] = field(default_factory=dict)
    fields: Dict[str, Any] = field(default_factory=dict)
    # A date without a time of day (time_precision=day, no local hour).
    day_precision: bool = False


class PointKey(NamedTuple):
    """What InfluxDB keys a written point by, besides its database: the
    measurement, its tags (sorted), and the second. `encode` can collect these
    as it writes its lines, so a caller may ask InfluxDB which of them it
    already holds without reading the line protocol back."""
    measurement: str
    tags: Tuple[Tuple[str, str], ...]
    epoch: int


class WrittenPoint(NamedTuple):
    """A line `encode` wrote: the key InfluxDB gives it, and the field values
    it carries, as InfluxDB stores them. A caller can then tell a point that
    is new from one that restates stored values and from one that changes
    them."""
    key: PointKey
    fields: Dict[str, Any]


def epoch_seconds(value: datetime) -> int:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return math.floor(value.timestamp())


# ────────────────────────────────────────────────
# Line protocol
# ────────────────────────────────────────────────

def _escape_key(value: str) -> str:
    """Measurement names, tag keys/values and field keys. A line break would
    end the line: it becomes a space first, escaped like any other."""
    text = str(value).replace("\r", " ").replace("\n", " ")
    return text.replace("\\", "\\\\").replace(",", r"\,").replace("=", r"\=").replace(" ", r"\ ")


def _format_field(name: str, value: Any, kind: type, text_max: Optional[int] = TEXT_MAX) -> str:
    if kind is int:
        return f"{_escape_key(name)}={int(value)}i"
    if kind is float:
        return f"{_escape_key(name)}={float(value)!r}"
    if kind is bool:
        return f"{_escape_key(name)}={'true' if value else 'false'}"
    if kind is str:
        text = str(value)[:text_max].replace("\r", " ").replace("\n", " ").replace("\\", "\\\\").replace('"', '\\"')
        return f'{_escape_key(name)}="{text}"'
    raise ValueError(f"unsupported field type {kind!r} for {name}")


def _stored_value(value: Any, kind: type, text_max: Optional[int] = TEXT_MAX) -> Any:
    """The value InfluxDB holds after `_format_field` writes it: a text cut to
    `text_max` with its line breaks flattened, numbers and booleans as their
    declared type. What a check compares a stored point with."""
    if kind is str:
        return str(value)[:text_max].replace("\r", " ").replace("\n", " ")
    if kind is bool:
        return bool(value)
    if kind is int:
        return int(value)
    return float(value)


def format_line(measurement: str, tags: Mapping[str, Optional[str]], fields: Mapping[str, Any],
                types: Mapping[str, type], epoch: int, text_max: Optional[int] = TEXT_MAX) -> str:
    """One point. Tags sorted (what InfluxDB recommends), empty ones left
    out (InfluxDB refuses an empty tag value); every field must be declared."""
    tag_part = "".join(f",{_escape_key(k)}={_escape_key(v)}" for k, v in sorted(tags.items()) if v not in (None, ""))
    parts = []
    for name, value in sorted(fields.items()):
        if name not in types:
            raise ValueError(f"field {name!r} of {measurement} is not declared")
        parts.append(_format_field(name, value, types[name], text_max))
    if not parts:
        raise ValueError(f"a point of {measurement} has no field")
    return f"{_escape_key(measurement)}{tag_part} {','.join(parts)} {epoch}"


# ────────────────────────────────────────────────
# Points -> lines
# ────────────────────────────────────────────────

@lru_cache(maxsize=4)
def _zone(name: str) -> ZoneInfo:
    return ZoneInfo(name)


def local_fields(epoch: int, tz: str) -> Dict[str, int]:
    local = datetime.fromtimestamp(epoch, timezone.utc).astimezone(_zone(tz))
    return {"local_hour": local.hour, "local_weekday": local.isoweekday()}


def _usable(value: Any) -> bool:
    if value is None or value == "":
        return False
    return not (isinstance(value, float) and not math.isfinite(value))


def encode(points: Iterable[Point], source: str, user: Optional[str] = None,
           tz: str = "Europe/Paris",
           written: Optional[List[WrittenPoint]] = None) -> Dict[str, List[str]]:
    """{database: lines}: the points checked against their declarations,
    merged per key (measurement + tags + second), oldest first. `written`,
    when given, receives each line's WrittenPoint, in the order the lines are
    written."""
    # Per key: [measurement, tags, epoch, numbers, texts or None, local or
    # None]. A list, its dicts made only when needed, and each popped once its
    # line is written: a whole-history import holds half a million of them.
    groups: Dict[Tuple, list] = {}
    for point in points:
        m = point.measurement
        types = m.field_types
        unknown = set(point.tags) - set(m.tag_keys)
        if unknown:
            raise ValueError(f"tag(s) {sorted(unknown)} of {m.name} not declared")
        epoch = epoch_seconds(point.time)
        tags = {"source": source if m.tagged_source else None, "user": user if m.tagged_user else None,
                **point.tags}
        if m.local_time:
            tags["time_precision"] = "day" if point.day_precision else "second"
        tags = {k: str(v) for k, v in tags.items() if v not in (None, "")}
        key = (m.database, m.name, epoch, tuple(sorted(tags.items())))
        acc = groups.get(key)
        if acc is None:
            acc = groups[key] = [m, tags, epoch, {}, None,
                                 local_fields(epoch, tz) if m.local_time and not point.day_precision else None]
        numbers = acc[3]
        for name, value in point.fields.items():
            kind = types.get(name)
            if kind is None or name in LOCAL_FIELDS:
                raise ValueError(f"field {name!r} of {m.name} is not declared")
            if not _usable(value):
                continue
            if kind is str:
                if acc[4] is None:
                    acc[4] = {}
                texts = acc[4].setdefault(name, set())
                if m.last_wins:
                    texts.clear()
                texts.add(str(value))
            elif kind is bool or m.last_wins:
                numbers[name] = value  # a bool is not summed: the later point's value stands
            else:
                numbers[name] = numbers.get(name, 0) + value

    out: Dict[str, List[str]] = {}
    for key in sorted(groups, key=lambda k: (k[2], k[0], k[1], k[3])):
        m, tags, epoch, numbers, texts, local = groups.pop(key)
        fields: Dict[str, Any] = numbers
        for name, values in (texts or {}).items():
            fields[name] = " / ".join(sorted(values))
        if not fields:
            continue  # nothing but empty values: no point to write
        fields.update(local or {})
        out.setdefault(m.database, []).append(format_line(m.name, tags, fields, m.field_types, epoch, m.text_max))
        if written is not None:
            written.append(WrittenPoint(
                PointKey(m.name, key[3], epoch),
                {name: _stored_value(value, m.field_types[name], m.text_max) for name, value in fields.items()}))
    return out

