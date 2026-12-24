"""WHOOP models: the reversed formulas on known values, and the connector on a
synthetic InfluxDB (invented nights and heart rates, nobody's)."""
import math
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app import connectors, influxdb, runner
from app.config import settings
from app.connectors import whoop_model as wm
from app.connectors.base import ConnectorError
from app.points import encode

PARIS = ZoneInfo("Europe/Paris")
C = wm.constants()
DAY = 86400


def night(day: int, asleep_h=7.0, in_bed_h=7.5, hrv=None, start_hour=23, month_start=date(2026, 1, 1)):
    """Night whose onset is at start_hour on the (day - 1)th day counted from month_start (day 2: its first)."""
    first = month_start + timedelta(days=day - 2)
    onset = datetime(first.year, first.month, first.day, start_hour, 0, tzinfo=PARIS)
    end = onset + timedelta(hours=in_bed_h)
    return wm.Night(end.date(), int(onset.timestamp()), int(end.timestamp()), asleep_h * 3600, in_bed_h * 3600,
                    0.0, hrv, None)


# -- the formulas -----------------------------------------------------------------------

def test_need_is_baseline_plus_strain_plus_debt():
    rows = wm.apply([night(2), night(3)], {date(2026, 1, 1): 10.0, date(2026, 1, 2): 14.0}, C, 27000)
    for r in rows:
        assert r.need == pytest.approx(r.need_base + r.need_strain + r.need_debt)
    a, b, k = C["need_strain"]
    assert rows[0].need_strain == pytest.approx(a * (10 + b) ** k)
    assert rows[1].need_strain == pytest.approx(a * (14 + b) ** k)
    # More strain, more need: about 12 min at 10, 30 at 14.
    assert 600 < rows[0].need_strain < 900 < 1500 < rows[1].need_strain < 2100


def test_debt_is_half_the_shortfall_or_nine_fourteenths_after_a_good_night():
    rows = wm.apply([night(2, asleep_h=5.0, in_bed_h=8.0), night(3)], {}, C, 27000)
    first = rows[0]
    assert first.score <= C["debt_score_cut"]
    assert rows[1].need_debt == pytest.approx(0.5 * (first.need - first.night.asleep))
    assert wm.debt_s(C, 30000, 27000, 90.0) == pytest.approx(9 / 14 * 3000)
    assert wm.debt_s(C, 30000, 31000, 50.0) == 0.0  # slept more than needed: no debt


def test_a_missing_night_carries_no_debt():
    rows = wm.apply([night(2, asleep_h=4.0), night(4)], {}, C, 27000)
    assert rows[1].need_debt == 0.0


def test_consistency_is_the_overlap_with_the_four_nights_before():
    same = [night(d) for d in range(2, 8)]
    assert wm.consistency_raw(same, 3) is None
    assert wm.consistency_raw(same, 4) == pytest.approx(100.0)
    shifted = same[:4] + [night(6, start_hour=22)]   # an hour earlier, same length: 6.5/8.5 of each window
    assert wm.consistency_raw(shifted, 4) == pytest.approx(100 * 6.5 / 8.5)


def test_recovery_is_hrv_against_its_own_baseline():
    nights = [night(d, hrv=50.0) for d in range(2, 12)]
    rows = wm.apply(nights, {}, C, 27000)
    assert [r.recovery is None for r in rows][:7] == [True] * 7
    h, p, k = C["recovery"]
    r = rows[8]
    assert r.recovery == pytest.approx(100 / (1 + math.exp(-(p * r.score + k))))
    higher = wm.apply(nights[:9] + [night(11, hrv=60.0)], {}, C, 27000)[-1]
    assert higher.recovery > rows[-1].recovery


def test_strain_from_a_heart_rate():
    t0 = 1_800_000_000
    resting = [(t0 + 60 * i, 55.0) for i in range(600)]
    assert wm.banister_load(resting, 55, 190) == (0.0, 600 * 60.0)
    hard = [(t0 + 60 * i, 190.0) for i in range(60)]
    load, covered = wm.banister_load(hard, 55, 190)
    assert load == pytest.approx(60 * 0.64 * math.exp(1.92)) and covered == 3600
    # A sample stands for the time to the next one, at most 5 minutes: a gap is not worn.
    _, gappy = wm.banister_load([(t0, 100.0), (t0 + 3600, 100.0)], 55, 190, until=t0 + 3660)
    assert gappy == 300 + 60
    assert wm.hr_strain(C, 0) == 0 and wm.hr_strain(C, 1e9) == 21.0


def test_strain_weighs_the_minutes_near_max_hr_more_than_banister():
    t0 = 1_800_000_000
    hard = [(t0 + 60 * i, 190.0) for i in range(60)]
    k = wm.strain_curve(C)[2]
    assert k == 4.0
    load, _ = wm.banister_load(hard, 55, 190, intensity=k)
    assert load == pytest.approx(60 * 0.64 * math.exp(4.0))
    # An hour at max HR against two hours at half the heart-rate reserve: Banister's 1.92 puts
    # the hour at under 3 times the two hours, WHOOP's strain (k about 4) at over 7 times.
    easy = [(t0 + 60 * i, 122.5) for i in range(120)]
    ratio = lambda k: wm.banister_load(hard, 55, 190, intensity=k)[0] / wm.banister_load(easy, 55, 190, intensity=k)[0]
    assert ratio(1.92) < 3 < 7 < ratio(k)


def test_the_resting_hr_baseline_is_the_last_few_nights():
    # The cycle's TRIMP counts from the mean of the device's last hr_rest_days
    # nights, not a month: a month of higher resting HR read every strain low.
    rhrs = [52.0] * 27 + [58.0, 60.0, 62.0]
    assert wm.resting_baseline(C, rhrs) == pytest.approx(60.0)
    assert wm.resting_baseline(wm.constants({"hr_rest_days": 30}), rhrs) == pytest.approx(52.8)
    assert wm.resting_baseline(C, [57.0]) == 57.0
    assert wm.resting_baseline(C, []) == 60.0


def test_a_two_value_strain_override_keeps_banisters_weight():
    old = wm.constants({"hr_strain": [36.93, 696.4]})
    assert wm.strain_curve(old) == (36.93, 696.4, wm.BANISTER_K)
    assert wm.hr_strain(old, 69.64) == pytest.approx(36.93 * math.log(1.1))


def test_tonight_needs_the_last_nights_debt_and_the_usual_efficiency():
    rows = wm.apply([night(d, asleep_h=6.0, in_bed_h=8.0) for d in range(2, 6)], {}, C, 27000)
    plan = wm.tonight(rows, C, 7.5)
    assert plan.efficiency == pytest.approx(75.0)
    assert plan.debt == pytest.approx(wm.debt_s(C, rows[-1].need, 6 * 3600, rows[-1].score))


def test_the_time_to_fall_asleep_is_whoops_own_when_the_nights_have_it():
    """WHOOP's privacy export gives each night's latency; the API's nights (after
    the export's date) have none, and count for nothing rather than for 0."""
    nights = [night(d) for d in range(2, 8)]
    for n, latency in zip(nights, (300.0, None, 600.0, 120.0, None, None)):
        n.latency = latency
    rows = wm.apply(nights, {}, C, 27000)
    assert wm.tonight(rows, C, None).latency == pytest.approx(300.0)
    for n in nights:
        n.latency = None
    assert wm.tonight(wm.apply(nights, {}, C, 27000), C, None).latency == 0.0


def test_the_planner_bedtime_is_set_against_whoops_optimal_sleep_times():
    """For a night WHOOP gave optimal sleep times, the model plans a bedtime for the
    same wake-up from the nights before it: need ÷ their median efficiency, less
    their median time to fall asleep."""
    nights = [night(d, asleep_h=6.0, in_bed_h=8.0) for d in range(2, 7)]
    for n in nights:
        n.latency = 420.0
    last = nights[-1]
    last.optimal = (last.start - 1800, last.end)
    rows = wm.apply(nights, {}, C, 27000)
    assert all(r.bed_by is None for r in rows[:-1])
    expected = last.end - rows[-1].need * 100 / 75.0 - 420.0
    assert rows[-1].bed_by == pytest.approx(expected)
    # Before any night, the planner's defaults: 90 % efficient, asleep at once.
    first = night(2)
    first.optimal = (first.start, first.end)
    alone = wm.apply([first], {}, C, 27000)[0]
    assert alone.bed_by == pytest.approx(first.end - alone.need * 100 / 90.0)


def test_a_night_with_too_little_sleep_or_an_early_end_looks_cut_short():
    usual = [night(d, asleep_h=7.5, in_bed_h=8.0) for d in range(2, 9)]   # 23:00 to 07:00
    assert not wm.cut_short(night(9, asleep_h=7.0, in_bed_h=8.0), usual, PARIS)
    # Google Health's Fitbit night ending at 01:42: little sleep, a wake-up hours early.
    assert wm.cut_short(night(9, asleep_h=2.5, in_bed_h=2.7), usual, PARIS)
    # Enough sleep but ending more than 3 h before the usual wake-up (an early night is fine).
    assert wm.cut_short(night(9, asleep_h=4.6, in_bed_h=4.8, start_hour=22), usual, PARIS)
    assert not wm.cut_short(night(9, asleep_h=7.0, in_bed_h=7.5, start_hour=21), usual, PARIS)
    # A long lie-in, past noon: late, not early.
    assert not wm.cut_short(night(9, asleep_h=11.0, in_bed_h=13.5), usual, PARIS)
    # Fewer than 3 nights before: nothing to compare with.
    assert not wm.cut_short(night(9, asleep_h=1.0), usual[:2], PARIS)
    assert wm.usual_asleep(usual) == 7.5 * 3600 and wm.usual_asleep(usual[:2]) is None


def test_the_wake_up_day_is_the_one_after_the_last_night_or_after_today():
    def at(y, m, d, h, mi=0):
        return int(datetime(y, m, d, h, mi, tzinfo=PARIS).timestamp())
    midnight_21 = at(2026, 11, 21, 0)
    # Last night synced (it ended this morning): tonight's wake-up is tomorrow.
    assert wm.wake_day_s(date(2026, 11, 20), at(2026, 11, 20, 7, 50), PARIS) == midnight_21
    # Not synced yet (the last night is the one before): still tomorrow.
    assert wm.wake_day_s(date(2026, 11, 19), at(2026, 11, 20, 11, 50), PARIS) == midnight_21
    # Past midnight, before sleeping: the wake-up is this morning's.
    assert wm.wake_day_s(date(2026, 11, 20), at(2026, 11, 21, 0, 30), PARIS) == midnight_21


@pytest.mark.parametrize("day", [date(2026, 3, 29), date(2026, 10, 25), date(2026, 11, 21)])
def test_the_wake_up_is_at_its_clock_time_when_the_clocks_change_that_night(day):
    """The dashboard adds the wake-up's clock time to `wake_day_s`."""
    before = day - timedelta(days=1)
    now = int(datetime(before.year, before.month, before.day, 20, tzinfo=PARIS).timestamp())
    wake = datetime.fromtimestamp(wm.wake_day_s(before, now, PARIS) + 7 * 3600, PARIS)
    assert (wake.date(), wake.hour, wake.minute) == (day, 7, 0)


def test_constants_override_only_known_keys():
    assert wm.constants({"debt_r": 0.4})["debt_r"] == 0.4
    with pytest.raises(ConnectorError):
        wm.constants({"nope": 1})


# -- the connector on a synthetic InfluxDB ----------------------------------------------

class FakeStore:
    """Answers the connector's SELECTs from invented series, honouring the time window."""

    def __init__(self, days=12, hr=True):
        self.statements = []
        self.whoop, self.strain, self.fitbit, self.daily, self.hr = [], [], [], [], []
        # The last `days` nights, all ended whatever the hour: the connector
        # writes only nights that have ended, so a fixture whose last night
        # ends "this morning" at 07:00 fails when the suite runs before then.
        # Onset is 23:00, and the last night is the live cycle: it needs a
        # follow-up night within 40 h, or the connector drops it for want of
        # one (after 15:00 or so, two evenings back is over 40 h).
        now = datetime.now(PARIS)
        last_night_evenings_ago = 2 if now.hour < 7 else 1
        first = now.date() - timedelta(days=last_night_evenings_ago + days - 1)
        for d in range(2, 2 + days):
            n = night(d, asleep_h=6.5 + (d % 3) * 0.5, in_bed_h=8.0, hrv=45.0 + d, month_start=first)
            self.whoop.append({"time": n.end, "start": n.start, "asleep_s": int(n.asleep), "in_bed_s": int(n.in_bed),
                               "hrv_rmssd_ms": n.hrv, "resting_hr": 52.0})
            # WHOOP's own: a cycle has a length once it is over.
            self.strain.append({"time": n.start, "strain": 6.0 + d % 5,
                                **({"duration_s": DAY} if d < 1 + days else {})})
            self.fitbit.append({"time": n.start, "minutesAsleep": int(n.asleep / 60) + 20,
                                "minutesInBed": int(n.in_bed / 60), "minutesToFallAsleep": 5})
            midnight = int(datetime.combine(n.key, datetime.min.time(), PARIS).timestamp())
            self.daily.append({"time": midnight, "value": 58.0, "dailyRmssd": 40.0 + d})
            if hr:
                self.hr += [{"time": n.start + 60 * i, "mean": 60.0 + (30 if 600 < i < 660 else 0)}
                            for i in range(0, 24 * 60) if n.start + 60 * i < datetime.now().timestamp()]

    def __call__(self, database, statement):
        self.statements.append((database, statement))
        lo, hi = (re.findall(r"time >= '([^']+)'", statement) or [None])[0], \
            (re.findall(r"time < '([^']+)'", statement) or [None])[0]
        lo = lo and datetime.fromisoformat(lo.replace("Z", "+00:00")).timestamp()
        hi = hi and datetime.fromisoformat(hi.replace("Z", "+00:00")).timestamp()

        def window(rows):
            return [r for r in rows if (lo is None or r["time"] >= lo) and (hi is None or r["time"] < hi)]
        if "last(\"need_baseline_s\")" in statement:
            return [{"time": 0, "last": 27000}]
        if "percentile(\"max_hr\"" in statement:
            return [{"time": 0, "percentile": 190.0}]
        if statement.startswith("SELECT first("):
            source = {"SleepStats": self.whoop, "FitbitHealthStats": self.fitbit}.get(database, [])
            return [{"time": source[0]["time"], "first": 1}] if source else []
        if "FROM \"sleep_session\"" in statement:
            return window(self.whoop)
        if "FROM \"daily_activity\"" in statement:
            return window(self.strain)
        if "FROM \"Sleep Summary\"" in statement:
            return window(self.fitbit)
        if "FROM \"RestingHR\"" in statement or "FROM \"HRV\"" in statement:
            return window(self.daily)
        if "FROM \"HeartRate_Intraday\"" in statement:
            return window(self.hr)
        return []


@pytest.fixture()
def model(monkeypatch):
    connector = connectors.get("whoop_model")
    monkeypatch.setattr(connector.settings, "enabled", True)
    monkeypatch.setattr(connector.settings, "inputs", "whoop,fitbit")
    monkeypatch.setattr(settings, "influxdb_url", "http://127.0.0.1:9")
    store = FakeStore()
    monkeypatch.setattr(connector, "_select", store)
    return connector, store


def test_it_is_off_until_enabled():
    assert not connectors.get("whoop_model").api_configured()


def test_a_run_writes_a_night_per_input_and_one_plan(model):
    connector, _store = model
    result = connector.sync(None)
    nights = [p for p in result.points if p.measurement is wm.MODEL]
    plans = [p for p in result.points if p.measurement is wm.TONIGHT]
    assert {p.tags["input"] for p in nights} == {"whoop", "fitbit"}
    assert len([p for p in nights if p.tags["input"] == "whoop"]) == 12
    assert sorted(p.tags["input"] for p in plans) == ["fitbit", "whoop"]
    for p in nights:
        f = p.fields
        assert f["need_s"] == pytest.approx(f["need_base_s"] + f["need_strain_s"] + f["need_debt_s"])
        assert f["need_base_s"] == 27000
    # Fitbit's cycles get a strain from the heart rate; the last one is the strain so far.
    fitbit = sorted((p for p in nights if p.tags["input"] == "fitbit"), key=lambda p: p.time)
    assert all("day_strain" in p.fields for p in fitbit)
    whoop = sorted((p for p in nights if p.tags["input"] == "whoop"), key=lambda p: p.time)
    for device in (fitbit, whoop):
        assert [p.fields["day_complete"] for p in device] == [1] * 11 + [0]
    # The planner's point says how fresh it is.
    for plan in plans:
        f = plan.fields
        assert f["night_end_s"] == int(plan.time.timestamp()) and f["night_start_s"] < f["night_end_s"]
        assert f["run_s"] >= f["night_end_s"] and f["cut_short"] == 0
        assert f["wake_day_s"] > f["night_end_s"] and f["usual_asleep_s"] > 0
        assert ("synced_s" in f) == (plan.tags["input"] == "fitbit")
    # The schema accepts every point.
    lines = encode(result.points, "whoop_model", "someone")["SleepStats"]
    assert any(line.startswith("whoop_model,input=fitbit,source=whoop_model,user=someone ") for line in lines)
    assert result.cursor == {"whoop": max(r["time"] for r in _store.whoop),
                             "fitbit": max(r["time"] for r in _store.fitbit) + 8 * 3600}


def test_a_device_bias_is_taken_off_its_nights(model, monkeypatch):
    connector, _store = model
    raw = {p.time: p.fields["asleep_s"] for p in connector.sync(None).points
           if p.measurement is wm.MODEL and p.tags["input"] == "fitbit"}
    monkeypatch.setattr(connector.settings, "fitbit_asleep_bias_min", 20.0)
    fixed = {p.time: p.fields["asleep_s"] for p in connector.sync(None).points
             if p.measurement is wm.MODEL and p.tags["input"] == "fitbit"}
    assert raw and all(fixed[t] == raw[t] - 1200 for t in raw)


def test_a_later_run_starts_from_the_cursor_minus_the_lookback(model):
    connector, store = model
    cursor = connector.sync(None).cursor
    store.statements.clear()
    result = connector.sync(cursor)
    written = [p for p in result.points if p.measurement is wm.MODEL and p.tags["input"] == "whoop"]
    assert len(written) == 8  # the last 7 days and the night on the cursor
    assert not any(s.startswith("SELECT first(") for _db, s in store.statements)


def test_whoops_latency_and_optimal_sleep_times_are_read_when_its_export_gave_them(model):
    connector, store = model
    # The export reaches the first nights only, as a privacy export taken weeks ago.
    for r in store.whoop[:6]:
        r.update({"latency_s": 240, "optimal_start": r["start"] - 900, "optimal_end": r["time"]})
    result = connector.sync(None)
    assert any('"latency_s", "optimal_start", "optimal_end"' in s for db, s in store.statements if db == "SleepStats")
    whoop = sorted((p for p in result.points if p.measurement is wm.MODEL and p.tags["input"] == "whoop"),
                   key=lambda p: p.time)
    exported, after = whoop[:6], whoop[6:]
    assert all(p.fields["latency_s"] == 240 for p in exported)
    assert all("latency_s" not in p.fields and "bed_by_s" not in p.fields for p in after)
    for p in exported:
        f, optimal_start = p.fields, p.fields["bed_by_s"] - p.fields["bed_by_vs_app_s"]
        assert f["bed_by_s"] < int(p.time.timestamp()) and optimal_start == pytest.approx(
            next(r["start"] - 900 for r in store.whoop if r["time"] == int(p.time.timestamp())), abs=1)
    plan = next(p for p in result.points if p.measurement is wm.TONIGHT and p.tags["input"] == "whoop")
    assert plan.fields["latency_s"] == 240  # the nights that say, among the last 14
    # Fitbit keeps its own minutes to fall asleep, and gets no comparison.
    fitbit = [p for p in result.points if p.measurement is wm.MODEL and p.tags["input"] == "fitbit"]
    assert all(p.fields["latency_s"] == 300 and "bed_by_s" not in p.fields for p in fitbit)
    assert encode(result.points, "whoop_model", "someone")["SleepStats"]


def test_an_unknown_input_is_an_error(model, monkeypatch):
    connector, _store = model
    monkeypatch.setattr(connector.settings, "inputs", "whoop,oura")
    with pytest.raises(ConnectorError, match="oura"):
        connector.sync(None)


def test_an_input_with_no_night_is_skipped(model, monkeypatch):
    connector, store = model
    store.fitbit.clear()
    result = connector.sync(None)
    assert {p.tags["input"] for p in result.points} == {"whoop"}


def test_a_night_its_source_finished_later_replaces_the_one_cut_short(model, influx, db, monkeypatch):
    """The source gives last night ending hours early, then whole: its start stays,
    its end moves, so the point written at the first end must go. Only that one:
    not another device's, another person's or another night's."""
    connector, store = model
    monkeypatch.setattr(settings, "influxdb_user", "someone")
    monkeypatch.setattr(settings, "influxdb_url", influx.url)

    def select(database, statement):
        if '"source" = \'whoop_model\'' not in statement:
            return store(database, statement)
        measurement = re.search(r'FROM "(\w+)"', statement).group(1)
        where = dict(re.findall(r'"(\w+)" = \'([^\']*)\'', statement))
        lo, hi = (datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()
                  for t in re.search(r"time >= '(.+)' AND time < '(.+)'$", statement).groups())
        return [{"time": ts} for (_db, m, tags, ts) in influx.points
                if m == measurement and lo <= ts < hi and where.items() <= dict(tags).items()]

    monkeypatch.setattr(connector, "_select", select)

    def ends(name, measurement="whoop_model", user="someone"):
        return sorted(ts for (_db, m, tags, ts) in influx.points if m == measurement
                      and dict(tags)["input"] == name and dict(tags)["user"] == user)

    last = store.fitbit[-1]
    whole = dict(last)
    last.update(minutesAsleep=150, minutesInBed=160)
    assert runner.run(db, connector).status == "ok"
    cut = last["time"] + 160 * 60
    assert ends("fitbit")[-1] == cut and ends("fitbit", "whoop_model_tonight") == [cut]
    whoop, before = ends("whoop"), ends("fitbit")[:-1]
    # The same second, somebody else's.
    influxdb.write("SleepStats", [f"whoop_model,input=fitbit,source=whoop_model,user=other need_s=1 {cut}"])

    last.update(whole)
    assert runner.run(db, connector, dry_run=True).status == "ok"
    assert cut in ends("fitbit")  # a dry run deletes nothing
    assert runner.run(db, connector).status == "ok"
    end = last["time"] + whole["minutesInBed"] * 60
    assert ends("fitbit") == before + [end] and ends("fitbit", "whoop_model_tonight") == [end]
    assert ends("whoop") == whoop and ends("fitbit", user="other") == [cut]


def test_a_night_cut_before_midnight_is_replaced_by_the_one_that_ends_the_next_day(model, monkeypatch):
    """First read as 23:00 to 23:50, then whole, to 06:30: the first end is on the
    day before, a date with no other night. It is inside the night, so it goes; the
    points around the night stay."""
    connector, _store = model
    last = night(9)
    cut, morning_before, after = last.start + 50 * 60, last.start - 16 * 3600, last.end + 20 * 3600
    monkeypatch.setattr(connector, "_select", lambda database, statement: [
        {"time": moment} for moment in (morning_before, cut, last.end, after)])
    assert {(r.measurement.name, int(r.time.timestamp())) for r in connector._replaced("fitbit", [last], last)} == {
        ("whoop_model", cut), ("whoop_model_tonight", cut)}
