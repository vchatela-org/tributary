"""The shipped Grafana dashboards are generic: they work on anyone's series and
carry nobody's. A dashboard exported from a personal Grafana breaks these rules
in predictable ways (a fixed datasource, a saved user, a panel coloured by one
person's project names), so each rule is a test.
"""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from app import connectors, schema
from app.config import Settings

ROOT = Path(__file__).resolve().parents[1]
DASHBOARDS = sorted((ROOT / "grafana" / "dashboards").glob("*.json"))
README = (ROOT / "README.md").read_text(encoding="utf-8")
DOC = (ROOT / "docs" / "dashboards.md").read_text(encoding="utf-8")
DESIGN = (ROOT / "docs" / "dashboards-design.md").read_text(encoding="utf-8")


def _written_elsewhere():
    """{measurement: database} of the series the dashboards read that no Tributary
    connector writes yet (garmin-grafana's, the sleep contract's): the table of
    dashboards-design.md's "Series written by other tools"."""
    section = DESIGN.split("\n## Series written by other tools\n", 1)[1].split("\n## ", 1)[0]
    return {m: db for db, m in re.findall(r"^\| `([^`]+)` \| `([^`]+)` \|", section, re.MULTILINE)}


# Where each measurement lives, as the connectors declare it, or as the design doc
# documents it for another tool.
DECLARED = {m.name: m.database for c in connectors.all_connectors() for m in c.measurements}
DATABASE = {**_written_elsewhere(), **DECLARED}
# The `source` of Tributary's connectors, and of the tools writing next to them
# that a dashboard colours (docs/schema.md: Takeback's Kindle and Audible sessions;
# dashboards-design.md: `garmin` names garmin-grafana's series, `whoop` a strap,
# `fitbit` fitbit-fetch's).
SOURCES = {c.key for c in connectors.all_connectors()} | {"kindle", "audible", "garmin", "whoop", "fitbit"}
# Tag values every user has: the schema's own vocabularies, nobody's data.
VOCABULARY = {"p1", "p2", "p3", "p4", "taken", "missed", "skipped", "unlogged",
              "breakfast", "lunch", "dinner", "snacks", "audiobook", "ebook", "podcast",
              # footpath_step's feet
              "left", "right"}
# Built-in Grafana datasources a panel may use besides the dashboard's own.
BUILT_IN = {"-- Grafana --", "-- Mixed --", "__expr__"}


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _panels(panels):
    for p in panels:
        yield p
        yield from _panels(p.get("panels", []))


def _variables(d):
    return d.get("templating", {}).get("list", [])


def _datasource_variables(d):
    """{"${name}": database} for each datasource variable (its regex names the database)."""
    out = {}
    for v in _variables(d):
        if v["type"] == "datasource":
            found = re.fullmatch(r"/(\w+)/i?", v.get("regex", ""))
            assert found, f"{d['uid']}: datasource variable ${v['name']} does not pick a database by name"
            out[f"${{{v['name']}}}"] = found.group(1)
    return out


def _queries(d):
    for p in _panels(d["panels"]):
        for t in p.get("targets", []):
            if t.get("query"):
                yield p, t
    for v in _variables(d):
        if v.get("definition"):
            yield None, {"query": v["definition"], "datasource": v.get("datasource")}


@pytest.fixture(params=DASHBOARDS, ids=lambda p: p.stem)
def dashboard(request):
    return _load(request.param)


def test_there_are_dashboards_and_their_uids_are_tributary_s():
    uids = [_load(p)["uid"] for p in DASHBOARDS]
    assert len(uids) >= 5 and len(set(uids)) == len(uids), uids
    assert all(u.startswith("tributary-") for u in uids), uids


def test_every_panel_reads_through_a_datasource_variable(dashboard):
    """No datasource uid of the Grafana it was exported from."""
    allowed = set(_datasource_variables(dashboard)) | BUILT_IN
    for p in _panels(dashboard["panels"]):
        for holder in [p] + p.get("targets", []):
            ds = holder.get("datasource")
            if isinstance(ds, dict):
                assert ds.get("uid") in allowed, (dashboard["uid"], p.get("title"), ds)
            else:
                assert ds is None, (dashboard["uid"], p.get("title"), ds)


def test_a_panel_reading_two_datasources_is_mixed(dashboard):
    """Grafana honours a target's own datasource only when the panel's is
    `-- Mixed --`; otherwise every target is sent to the panel's datasource
    (a Fitbit query sent to BodyStats reads nothing and the panel says "No
    data")."""
    for p in _panels(dashboard["panels"]):
        panel_ds = (p.get("datasource") or {}).get("uid")
        if panel_ds in (None, "-- Mixed --"):
            continue
        for t in p.get("targets", []):
            target_ds = (t.get("datasource") or {}).get("uid")
            # __expr__ is Grafana's own expression engine, not a datasource query.
            assert target_ds in (None, panel_ds, "__expr__"), (
                dashboard["uid"], p.get("title"), panel_ds, target_ds)


def test_a_series_written_elsewhere_is_documented_once():
    """The design doc's table of other tools' series may not contradict a
    connector: once a connector writes one, the database must agree."""
    elsewhere = _written_elsewhere()
    assert {"SleepSummary", "sleep_session", "daily_activity"} <= set(elsewhere), elsewhere
    for name, database in elsewhere.items():
        assert DECLARED.get(name, database) == database, (name, database, DECLARED[name])


def test_queries_read_declared_measurements_from_their_database(dashboard):
    databases = _datasource_variables(dashboard)
    for panel, target in _queries(dashboard):
        uid = (target.get("datasource") or {}).get("uid")
        for name in re.findall(r'FROM\s+"([^"]+)"', target["query"]):
            assert name in DATABASE, (dashboard["uid"], name)
            assert DATABASE[name] == databases.get(uid), (dashboard["uid"], name, uid)


def test_nothing_is_saved_in_the_variables(dashboard):
    """A variable must not ship with a value from someone's data (their user tag,
    a medication...): the lists fill from the reader's own series. The time zone
    is the one value allowed, at TRIBUTARY_TZ's default."""
    for v in _variables(dashboard):
        assert v["type"] in ("datasource", "query", "textbox", "custom", "adhoc"), (dashboard["uid"], v["name"], v["type"])
        if v["type"] == "adhoc":
            # ad hoc filters: none saved, a deployment adds its own
            assert not v.get("filters") and not v.get("baseFilters"), (dashboard["uid"], v["name"])
            continue
        current = v.get("current") or {}
        if v["type"] == "custom" and v["name"] in ("wake", "bed"):
            # the sleep planner's wake-up and bedtime: clock times, nobody's own
            # (docs/dashboards-design.md, rule 6); a bedtime after midnight counts
            # from the midnight before (00:30 : 88200)
            items = [item.strip() for item in v["query"].split(",")]
            assert all(re.fullmatch(r"(\d\d):(\d\d) : (\d+)", i) for i in items), (dashboard["uid"], items)
            for i in items:
                h, m, seconds = int(i[:2]), int(i[3:5]), int(i.split(" : ")[1])
                tomorrow = 86400 if v["name"] == "bed" and h < 12 else 0
                assert h * 3600 + m * 60 + tomorrow == seconds, (dashboard["uid"], i)
            preset = {"wake": "07:00", "bed": "23:00"}[v["name"]]
            assert current.get("text") == preset and not v.get("options"), (dashboard["uid"], current)
            continue
        if v["type"] == "custom" and v["name"] == "goal":
            # WHOOP's planner goals, the same for everyone
            assert v["query"] == "Peak (100 %) : 1, Perform (85 %) : 0.85, Get by (70 %) : 0.7", v["query"]
            assert current.get("value") == "1" and not v.get("options"), (dashboard["uid"], current)
            continue
        if v["type"] == "custom":
            # a source picker: the dashboard's own lists of sources, plus a source
            # that has no tag to list it by (garmin-grafana's)
            lists = {w["name"] for w in _variables(dashboard) if w["type"] == "query"}
            for item in v["query"].split(","):
                found = re.fullmatch(r"\$\{(\w+):csv\}", item)
                assert (found and found.group(1) in lists) or item in SOURCES, (dashboard["uid"], v["name"], item)
            assert current.get("value") in (None, "", "$__all", ["$__all"]), (dashboard["uid"], v["name"], current)
            assert not v.get("options"), (dashboard["uid"], v["name"])
        elif v["type"] == "query":
            assert current.get("value") in (None, "", "$__all", ["$__all"]), (dashboard["uid"], v["name"], current)
            assert all(o.get("value") in ("$__all",) for o in v.get("options", [])), (dashboard["uid"], v["name"])
        elif v["type"] == "textbox" and v["name"] == "birth":
            # Healthspan's birth date: nobody's, until a deployment pins its own
            assert v["query"] == "" and current.get("value") in (None, ""), (dashboard["uid"], v["query"], current)
        elif v["type"] == "textbox" and v["name"] == "tributary":
            # Tributary's own address, for a link to its refresh page: nobody's,
            # until a deployment pins its own; hidden (a setting, not a picker)
            assert v["query"] == "" and current.get("value") in (None, "") and v["hide"] == 2, (
                dashboard["uid"], v["query"], current)
        elif v["type"] == "textbox":
            assert v["name"] == "tz", (dashboard["uid"], v["name"])
            assert v["query"] == Settings.model_fields["tz"].default, (dashboard["uid"], v["query"])
        else:
            assert current.get("value") in (None, ""), (dashboard["uid"], v["name"], current)


# docs/dashboards-design.md, rule 3: a number read from one source reads it through
# the picker of its value, under the same name on every dashboard, so a deployment
# pins one default per value. {picker: the fields it may select}, Tributary's names,
# garmin-grafana's and fitbit-fetch's.
BODY = set(schema.BODY_COMPOSITION.fields)
PICKERS = {
    "sleep_from": {"asleep_s", "deep_s", "light_s", "rem_s", "awake_s", "awakenings", "bedtime_min", "wake_min",
                   "consistency_pct",
                   "sleepTimeSeconds", "deepSleepSeconds", "lightSleepSeconds", "remSleepSeconds",
                   "awakeSleepSeconds", "awakeCount",
                   "minutesAsleep", "minutesDeep", "minutesLight", "minutesREM", "minutesAwake"},
    "score_from": {"score", "sleepScore"},
    "hrv_from": {"hrv_rmssd_ms", "avgOvernightHrv", "dailyRmssd"},
    "recovery_from": {"recovery_score"},
    "rhr_from": {"resting_hr", "restingHeartRate", "value"},
    "activity_from": {"steps", "totalSteps", "energy_kcal", "activeKilocalories", "bmrKilocalories",
                      "activeSeconds", "highlyActiveSeconds", "sedentarySeconds", "sleepingSeconds", "value"},
    "workouts_from": {"duration_s", "elapsedDuration", "strain", "energy_kcal", "avg_hr", "max_hr",
                      "duration", "calories", "AverageHeartRate"}
                     | {f"zone{n}_s" for n in range(6)} | {f"zone{n}_pct" for n in range(6)}
                     | {f"hrTimeInZone_{n}" for n in range(6)},
    "weight_from": BODY | {"weight", "bodyFat"},
    "vo2_from": {"vo2_max", "VO2_max_value"},
    "age_from": {"whoop_age", "pace_of_aging"},
    "stress_from": {"high_s", "medium_s", "low_s"},
}
# The sleep planner's own pickers: a goal and clock times, not sources (rule 6).
PLANNER = {"goal", "wake", "bed"}
# The tags a single-source query may filter on besides its picker's.
FILTERS = {"source", "user", "kind", "category", "sport", "activityType", "isMainSleep", "ActivityName", "scope"}


def test_a_single_source_reads_the_picker_of_its_value(dashboard):
    single = {v["name"] for v in _variables(dashboard) if v["type"] == "custom" and not v.get("multi")
              and v["name"] not in PLANNER}
    assert single <= set(PICKERS), (dashboard["uid"], single - set(PICKERS))
    for panel, target in _queries(dashboard):
        q = target["query"].replace(GARMIN_NIGHT, "")
        for name in re.findall(r"= '\$\{(\w+_from)\}'", q):
            assert name in single, (dashboard["uid"], panel and panel.get("title"), name)
            named = set(re.findall(r'"(\w+)"', q)) - set(re.findall(r'FROM\s+"(\w+)"', q)) \
                - set(re.findall(r'AS\s+"([^"]+)"', q)) - FILTERS
            assert named <= PICKERS[name], (dashboard["uid"], panel and panel.get("title"), name, named - PICKERS[name])


# docs/dashboards-design.md, "Series written by other tools": a garmin-grafana
# night counts when it has time asleep and REM.
GARMIN_NIGHT = '"sleepTimeSeconds" > 0 AND "remSleepSeconds" > 0'


# Grafana's own macros: resolved by the datasource or the panel, never variables.
MACROS = {"timeFilter", "from", "to", "fromms", "toms", "__from", "__to", "__from_ms", "__to_ms",
          "__interval", "__interval_ms", "interval", "interval_ms", "__timeFilter", "__timeFrom",
          "__timeTo", "__range", "__range_s", "__rate_interval", "__rate_interval_ms",
          "__dashboard", "__name", "__org", "__user"}


def test_every_placeholder_is_a_variable(dashboard):
    """An unresolved `${source:regex}` (a variable the dashboard does not have, a
    Fitbit target copied from another dashboard) goes to InfluxDB literally and
    the panel reads nothing, with no error anywhere: it is a test."""
    names = {v["name"] for v in _variables(dashboard)}
    for panel, target in _queries(dashboard):
        q = target["query"]
        for found in re.findall(r"\$\{([^}:]+)", q):
            assert found in names or found in MACROS, (
                dashboard["uid"], panel and panel.get("title"), found, sorted(names))
        for found in re.findall(r"\$(\w+)", q):
            assert found in names or found in MACROS or found == "col" or found.startswith("tag_"), (
                dashboard["uid"], panel and panel.get("title"), found, sorted(names))


def test_a_garmin_night_has_time_asleep_and_rem(dashboard):
    for panel, target in _queries(dashboard):
        if re.search(r'FROM\s+"SleepSummary"', target["query"]):
            assert GARMIN_NIGHT in target["query"], (dashboard["uid"], panel and panel.get("title"))


def test_a_garmin_day_is_read_once(dashboard):
    """DailyStats holds one summary per day, and a day can be written twice:
    a per-day value reads it with max(), never a sum."""
    for panel, target in _queries(dashboard):
        q = target["query"]
        for inner in re.findall(r'SELECT ((?:(?!SELECT).)*?)FROM\s+"DailyStats"(?:(?!SELECT).)*?GROUP BY time\(1d\)', q):
            assert "sum(" not in inner, (dashboard["uid"], panel and panel.get("title"), inner)


def test_days_are_cut_in_the_tz_variable(dashboard):
    names = {v["name"] for v in _variables(dashboard)}
    for panel, target in _queries(dashboard):
        for clause in re.findall(r'GROUP BY time\((?:1d|1w)[^)]*\)(?:,\s*"[^"]+")*(?:\s+fill\([^)]*\))?(?:\s+tz\([^)]*\))?',
                                 target["query"]):
            assert "tz(" in clause, (dashboard["uid"], panel and panel.get("title"), clause)
        for zone in re.findall(r"tz\('([^']*)'\)", target["query"]):
            assert zone in ("$tz", "${tz}"), (dashboard["uid"], zone)
            assert "tz" in names, dashboard["uid"]


def test_a_bar_of_a_day_or_more_is_cut_in_the_tz_variable(dashboard):
    """time($__interval) is a day at least where the panel's own interval says so."""
    for panel, target in _queries(dashboard):
        if panel and re.fullmatch(r"\d+[dw]", panel.get("interval") or "") and "time($__interval)" in target["query"]:
            assert target["query"].endswith("tz('$tz')") or target["query"].endswith("tz('${tz}')"), (
                dashboard["uid"], panel["title"], target["query"])


def test_series_joined_by_time_are_cut_at_the_same_hour(dashboard):
    """The join pairs equal times only: a series cut at noon and one cut at midnight
    share no row, and a sum over the row adds up half of them."""
    for panel in _panels(dashboard["panels"]):
        if any(t["id"] == "joinByField" and t["options"].get("byField") == "Time"
               for t in panel.get("transformations", [])):
            cuts = {found[-1] for t in panel["targets"]
                    if (found := re.findall(r"GROUP BY time\(([^)]*)\)", t.get("query") or ""))}
            assert len(cuts) <= 1, (dashboard["uid"], panel["title"], cuts)


def test_a_strap_s_burn_meets_the_food_of_the_day_it_covers():
    """WHOOP's day starts when its owner falls asleep, the evening before: from midnight
    to midnight, food would meet the burn of the day after."""
    joined = [p for p in _panels(_load(ROOT / "grafana" / "dashboards" / "nutrition-exercise.json")["panels"])
              if any('"daily_activity"' in (t.get("query") or "") for t in p.get("targets", []))]
    assert len(joined) == 2
    for panel in joined:
        for target in panel["targets"]:
            assert "GROUP BY time(1d, -6h)" in target["query"], (panel["title"], target["query"])


def test_a_nap_is_taken_off_the_sleep_need():
    """`need_nap_s` is negative after a nap, as WHOOP's API gives it: it is added."""
    seen = [t["query"] for p in _panels(_load(SLEEP_PLANNER)["panels"]) for t in p.get("targets", [])
            if '"need_nap_s"' in t.get("query", "")]
    assert seen and all('+ mean("need_nap_s")' in q for q in seen)


def test_an_offset_bucket_is_shifted_backwards(dashboard):
    """InfluxDB 1.x drops buckets when a positive GROUP BY time() offset meets
    tz(): time(1d, 12h) tz('Europe/Paris') lost 14 of 569 nights, time(1w, 4d)
    2.5% of the hours asleep. The same boundaries with a negative offset
    (time(1d, -12h), time(1w, -3d)) lose none."""
    for panel, target in _queries(dashboard):
        for offset in re.findall(r"time\(\w+,\s*([^)]*)\)", target["query"]):
            assert offset.strip().startswith("-"), (dashboard["uid"], panel and panel.get("title"), offset)


def test_empty_buckets_are_only_filled_within_a_time_range(dashboard):
    """The range of a subquery does not bound the query around it: without a time
    condition of its own, `GROUP BY time(1w) fill(0)` returns every week since 1677."""
    for panel, target in _queries(dashboard):
        outer = target["query"]
        while (inner := re.sub(r"\([^()]*\)", "", outer)) != outer:
            outer = inner
        fills = re.findall(r"fill\((\w+)\)", target["query"])
        if re.search(r"GROUP BY time\b", outer) and fills and fills[-1] != "none":
            assert re.search(r"\$timeFilter|\btime >", outer), (dashboard["uid"], panel and panel.get("title"))


def _unit(panel, name):
    """The unit a series or column of that name is shown in: the last override wins."""
    unit = panel["fieldConfig"]["defaults"].get("unit")
    for o in panel["fieldConfig"]["overrides"]:
        wanted = o["matcher"]["options"]
        hit = (o["matcher"]["id"] == "byName" and wanted == name
               or o["matcher"]["id"] == "byRegexp" and re.search(wanted.strip("/"), name))
        for prop in o["properties"]:
            if hit and prop["id"] == "unit":
                unit = prop["value"]
    return unit


def test_bone_is_a_mass_everywhere():
    """`bone_pct` keeps the Renpho API's name but holds kilograms (docs/connectors/renpho.md)."""
    seen = 0
    for panel in _panels(_load(ROOT / "grafana" / "dashboards" / "body-composition.json")["panels"]):
        for target in panel.get("targets", []):
            for alias in re.findall(r'"bone_pct"\)? AS "([^"]+)".* FROM "body_composition"', target.get("query", "")):
                seen += 1
                shown = target.get("alias", alias).replace("$col", alias).replace("$tag_source", "renpho")
                assert _unit(panel, shown) in ("masskg", "suffix: kg"), (panel["title"], shown)
    assert seen >= 5


def _produced_names(panel):
    """What a panel's own data can be called: query aliases and AS names, the
    fields and tags it selects, the names its transformations give."""
    names = {"Time", "Value"} | SOURCES | VOCABULARY
    for t in panel.get("targets", []):
        if t.get("alias"):
            names.add(t["alias"])
        q = t.get("query") or ""
        names.update(re.findall(r'AS "([^"]+)"', q))
        names.update(re.findall(r'"([A-Za-z_][A-Za-z0-9_ %]*)"', q))
    for tr in panel.get("transformations", []):
        options = tr.get("options", {})
        names.update((options.get("renameByName") or {}).values())
        if options.get("alias"):
            names.add(options["alias"])
    return names


def test_every_override_names_something_the_panel_produces(dashboard):
    """An override keyed on any other name came from the data of whoever built the
    dashboard (their project or medication names): it is that data, published."""
    for p in _panels(dashboard["panels"]):
        names = _produced_names(p)
        for o in p.get("fieldConfig", {}).get("overrides", []):
            m = o.get("matcher", {})
            option = m.get("options")
            if m.get("id") == "byName":
                assert option in names, (dashboard["uid"], p.get("title"), option)
            elif m.get("id") == "byRegexp":
                pattern = str(option).strip("/")
                assert any(re.search(pattern, n) for n in names) or any(
                    re.search(pattern, f"{n} · {s}") for n in names for s in SOURCES), (dashboard["uid"], p.get("title"), option)
            else:
                assert m.get("id") in ("byType", "byFrameRefID", "byValue"), (dashboard["uid"], p.get("title"), m)


def _source_colours(panel):
    """[(source, fixed colour)] of the overrides that colour one source's series:
    by its name, or by a name ending in it ("weight · renpho")."""
    out = []
    for o in panel.get("fieldConfig", {}).get("overrides", []):
        m = o.get("matcher", {})
        name = m.get("options") if m.get("id") == "byName" else None
        if m.get("id") == "byRegexp":
            found = re.fullmatch(r"/\.\*(\w+)\$/", str(m.get("options")))
            name = found and found.group(1)
        if name in SOURCES:
            out += [(name, p["value"]["fixedColor"]) for p in o.get("properties", [])
                    if p.get("id") == "color" and p["value"].get("mode") == "fixed"]
    return out


def test_a_source_keeps_one_colour_everywhere_and_shares_it_with_no_other_in_a_panel():
    """docs/dashboards-design.md, rule 2: a scale, a watch, a strap are told apart
    by colour on every dashboard."""
    colours = {}
    for path in DASHBOARDS:
        d = _load(path)
        for p in _panels(d["panels"]):
            in_panel = dict(_source_colours(p))
            for source, colour in in_panel.items():
                colours.setdefault(source, set()).add(colour.lower())
            assert len({c.lower() for c in in_panel.values()}) == len(in_panel), (d["uid"], p.get("title"), in_panel)
    assert colours and all(len(c) == 1 for c in colours.values()), colours


def test_a_series_per_source_is_coloured_by_its_name(dashboard):
    """A source no override names gets its colour from its name, so a source
    appearing does not repaint the others (rule 2)."""
    for p in _panels(dashboard["panels"]):
        if p.get("type") != "timeseries":
            continue
        if any("$tag_source" in (t.get("alias") or "") for t in p.get("targets", [])):
            mode = p["fieldConfig"]["defaults"].get("color", {}).get("mode")
            assert mode == "palette-classic-by-name", (dashboard["uid"], p.get("title"), mode)


HEALTHSPAN = ROOT / "grafana" / "dashboards" / "healthspan.json"


def _healthspan_builder():
    spec = importlib.util.spec_from_file_location("healthspan", ROOT / "scripts" / "build-healthspan-dashboard.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_healthspan_is_what_its_builder_writes():
    """scripts/build-healthspan-dashboard.py holds the model; the JSON is its output."""
    builder = _healthspan_builder()
    assert builder.build(_load(HEALTHSPAN)) == _load(HEALTHSPAN), "run python3 scripts/build-healthspan-dashboard.py"


RUNNING = ROOT / "grafana" / "dashboards" / "running.json"


def test_running_is_what_its_builder_writes():
    """scripts/build-running-dashboard.py writes every query; the JSON is its output."""
    spec = importlib.util.spec_from_file_location("running", ROOT / "scripts" / "build-running-dashboard.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.build() == _load(RUNNING), "run python3 scripts/build-running-dashboard.py"


FOOTPATH = ROOT / "grafana" / "dashboards" / "running-footpath.json"


def test_running_footpath_is_what_its_builder_writes():
    """scripts/build-running-footpath-dashboard.py writes every query; the JSON is its output."""
    spec = importlib.util.spec_from_file_location("footpath", ROOT / "scripts" / "build-running-footpath-dashboard.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.build() == _load(FOOTPATH), "run python3 scripts/build-running-footpath-dashboard.py"


def test_the_foot_of_the_3d_view_is_one_the_run_has():
    """A run recorded with one sensor has one side: offering both opens the panel on the one it lacks."""
    foot = next(v for v in _variables(_load(FOOTPATH)) if v["name"] == "foot")
    assert "\"run\" = '$run'" in foot["query"]


def test_a_healthspan_colour_says_years_never_a_source():
    """docs/dashboards-design.md, rule 5: Healthspan colours an indicator by the
    years it adds or takes off, on one diverging scale, and writes no value in a
    colour; the other tiles are in the text colour."""
    builder = _healthspan_builder()
    scale = {builder.O2, builder.O1, builder.N, builder.G1, builder.G2, "text", "transparent"}
    for p in _panels(_load(HEALTHSPAN)["panels"]):
        defaults = p.get("fieldConfig", {}).get("defaults", {})
        colours = {s["color"] for s in defaults.get("thresholds", {}).get("steps", [])}
        if p.get("type") == "bargauge":
            assert colours <= scale and p["options"]["valueMode"] == "text", p["title"]
        elif p.get("type") == "stat" and defaults["color"]["mode"] == "thresholds":
            assert colours <= scale, p["title"]
            assert p["options"]["colorMode"] == "background" or colours == {"text"}, p["title"]
        elif p.get("type") == "stat":
            assert defaults["color"] == {"mode": "fixed", "fixedColor": "text"}, p["title"]


def test_every_healthspan_bar_has_its_scale_underneath():
    """As in the app: under each bar, the two ends of its scale and the guideline."""
    builder = _healthspan_builder()
    panels = _load(HEALTHSPAN)["panels"]
    bars = [p for p in panels if p["type"] == "bargauge"]
    assert len(bars) == len(builder.INDICATORS)
    for bar, ind in zip(bars, builder.INDICATORS):
        pos = bar["gridPos"]
        under = [p for p in panels if p["type"] == "text" and p["gridPos"]["x"] == pos["x"]
                 and p["gridPos"]["y"] == pos["y"] + pos["h"] and p["gridPos"]["w"] == pos["w"]]
        assert len(under) == 1, bar["title"]
        line = under[0]["options"]["content"]
        lo, hi = ind["scale"]
        assert line.index(f">{builder.label(ind, lo)}<") < line.index(f">{builder.label(ind, hi)}<"), bar["title"]
        assert builder.label(ind, ind["target"]).replace(" ", "&nbsp;") in line, bar["title"]


PHONE = ROOT / "grafana" / "dashboards" / "phone.json"


def test_phone_is_what_its_builder_writes():
    """scripts/build-phone-dashboard.py writes every query; the JSON is its output."""
    spec = importlib.util.spec_from_file_location("phone", ROOT / "scripts" / "build-phone-dashboard.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.build() == _load(PHONE), "run python3 scripts/build-phone-dashboard.py"


SLEEP_PLANNER = ROOT / "grafana" / "dashboards" / "sleep-planner.json"


def test_sleep_planner_is_what_its_builder_writes():
    """scripts/build-sleep-planner-dashboard.py writes every query; the JSON is its output."""
    spec = importlib.util.spec_from_file_location("planner", ROOT / "scripts" / "build-sleep-planner-dashboard.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.build() == _load(SLEEP_PLANNER), "run python3 scripts/build-sleep-planner-dashboard.py"


def test_the_planner_colours_the_share_of_the_need_on_healthspan_s_scale():
    """docs/dashboards-design.md, rule 7: the share of the need a bedtime gives
    is the one other bar in colour, on Healthspan's scale, never a source's, and
    its value is printed in the text colour."""
    healthspan = _healthspan_builder()
    scale = {healthspan.O2, healthspan.O1, healthspan.G1, healthspan.G2}
    bars = [p for p in _panels(_load(SLEEP_PLANNER)["panels"]) if p["type"] == "bargauge"]
    assert bars
    for bar in bars:
        steps = bar["fieldConfig"]["defaults"]["thresholds"]["steps"]
        assert {s["color"] for s in steps} == scale and [s["value"] for s in steps] == [None, 70, 85, 100]
        assert bar["options"]["valueMode"] == "text", bar["title"]
    for p in _panels(_load(SLEEP_PLANNER)["panels"]):
        if p["type"] == "stat":
            assert p["fieldConfig"]["defaults"]["color"] == {"mode": "fixed", "fixedColor": "text"}, p["title"]


def test_ad_hoc_filters_find_their_tags_beside_every_time_filter(dashboard):
    """Grafana writes an ad hoc filter ("app" != 'X') beside a query's $timeFilter. A
    $timeFilter outside a subquery reads the subquery's series: each must keep its
    tags (GROUP BY *), or the filter never matches (`!=` keeps everything, `=`
    nothing)."""
    if not any(v["type"] == "adhoc" for v in _variables(dashboard)):
        return
    for panel, target in _queries(dashboard):
        q = target["query"]
        if panel is None or "FROM (" not in q:  # a variable: Grafana never adds ad hoc filters to it
            continue
        for inner in re.findall(r"\(SELECT (?:(?!\(SELECT).)*?\)(?=,|\s+WHERE|\s*$)", q):
            assert "GROUP BY *" in inner, (dashboard["uid"], panel and panel.get("title"), inner)


def test_links_stay_among_tributary_s_dashboards(dashboard):
    """...or lead to the refresh page of a connector that has one, at the
    address the dashboard's `tributary` variable holds (app/refresh.py)."""
    from app import connectors, refresh

    uids = {_load(p)["uid"] for p in DASHBOARDS}
    names = {v["name"] for v in _variables(dashboard)}
    for link in dashboard.get("links", []):
        url = link.get("url", "")
        page = re.fullmatch(r"\$\{tributary\}/connectors/(\w+)/refresh", url)
        if page:
            assert "tributary" in names and refresh.refreshable(connectors.get(page.group(1))), (dashboard["uid"], link)
            continue
        found = re.fullmatch(r"/d/([\w-]+)", url)
        assert found and found.group(1) in uids, (dashboard["uid"], link)


def test_the_readme_and_the_doc_list_every_dashboard():
    section = README.split("## Graphs: in Grafana", 1)[1].split("\n## ", 1)[0]
    for path in DASHBOARDS:
        d = _load(path)
        assert f"](grafana/dashboards/{path.name})" in section, path.name
        assert f"\n## {d['title']}\n" in DOC, d["title"]
    for image in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", DOC):
        assert (ROOT / "docs" / image).is_file(), image


def test_whoops_privacy_export_series_are_drawn():
    """The series only WHOOP's privacy export gives (docs/schema.md) each have a
    panel: its own WHOOP Age next to the estimate, VO₂ max as a source, the day's
    heart rate and stress, the time to fall asleep and the night's heart rate,
    and the planner's bedtime against WHOOP's own."""
    def reads(name):
        return " ".join(t["query"] for _p, t in _queries(_load(ROOT / "grafana" / "dashboards" / name)))
    healthspan = reads("healthspan.json")
    assert 'FROM "healthspan"' in healthspan and '"whoop_age"' in healthspan and '"pace_of_aging"' in healthspan
    assert 'FROM "vo2_max" WHERE "source" = \'${vo2_from}\'' in healthspan
    sleep = reads("sleep.json")
    assert '"latency_s"' in sleep and 'FROM "heart_rate"' in sleep and 'FROM "sleep_stage"' in sleep
    activity = reads("activity.json")
    assert all(f'FROM "{m}"' in activity for m in ("heart_rate", "stress", "vo2_max"))
    assert '"bed_by_vs_app_s"' in reads("sleep-planner.json")
