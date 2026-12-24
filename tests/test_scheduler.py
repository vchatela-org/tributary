import time
from datetime import datetime, timedelta

import pytest

from app import connectors, schedule, scheduler
from app.config import settings
from app.connectors.base import Connector
from app.models import SyncRun, utcnow


class Ticker(Connector):
    """A connector that is configured, runs daily at 03:10."""
    key = "ticker"
    label = "Ticker"
    category = "Productivity"
    default_schedule = "10 3 * * *"
    required_env = ()

    def __init__(self, configured=True):
        super().__init__()
        self.configured = configured

    def api_configured(self):
        return self.configured


@pytest.fixture()
def ticker():
    connector = connectors.register(Ticker())
    yield connector
    connectors.unregister("ticker")


def test_off_without_configuration():
    assert scheduler.configured() == []
    assert scheduler.request("audiobookshelf") is False
    assert scheduler.request("unknown") is False


def test_the_first_run_waits_never_at_startup(ticker, monkeypatch):
    monkeypatch.setattr(settings, "first_run_delay", 60.0)
    due = {}
    key, timeout = scheduler._next(due, time.monotonic() + settings.first_run_delay)
    assert key == "ticker" and 59 < timeout <= 60


def test_unconfigured_connectors_are_not_scheduled(ticker):
    ticker.configured = False
    assert scheduler._next({}, time.monotonic()) == (None, None)


def test_a_fresh_connector_runs_once_after_the_start_delay(ticker, db):
    """A fresh install sees data shortly after it starts, never at the very
    start (a slow first sync must not hold up the liveness probe)."""
    db.query(SyncRun).delete()
    db.commit()
    assert scheduler.plan(db, ticker, 100.0, 60.0) == 160.0


def test_a_scheduled_run_lands_on_the_next_occurrence_not_a_countdown(ticker, db):
    """The schedule is a time of day: a run does not push tomorrow's run away by
    a day the way an interval did."""
    db.add(SyncRun(connector="ticker", trigger="schedule", status="ok", started_at=utcnow()))
    db.commit()
    following = schedule.to_utc(schedule.next_run_after("10 3 * * *", "Europe/Paris"))
    deadline = scheduler.plan(db, ticker, 0.0, 60.0)
    assert deadline is not None and abs(deadline - (following - utcnow()).total_seconds()) < 1


def test_a_missed_run_happens_once_after_the_delay_never_several_times(ticker, db):
    """The app was down when it should have run: one catch-up, then the cron."""
    db.add(SyncRun(connector="ticker", trigger="schedule", status="ok",
                   started_at=utcnow() - timedelta(days=5)))
    db.commit()
    assert scheduler.plan(db, ticker, 100.0, 60.0) == 160.0


def test_a_run_that_started_just_before_its_tick_is_not_run_again(ticker, db):
    """The wait is on the monotonic clock, the tick on the wall clock: a run can
    start a millisecond early. That tick has run; the next one is tomorrow's."""
    tick = datetime(2026, 1, 15, 2, 10)                # 03:10 in Paris, naive UTC
    db.add(SyncRun(connector="ticker", trigger="schedule", status="ok",
                   started_at=tick - timedelta(milliseconds=1)))
    db.commit()
    now = tick + timedelta(minutes=20)                 # the run took 20 minutes
    assert scheduler.plan(db, ticker, 100.0, 60.0, now=now) == pytest.approx(
        100.0 + (24 * 60 - 20) * 60)


def test_a_late_run_while_the_clocks_go_back_is_not_run_again(ticker, db, monkeypatch):
    """A run missed at 02:30 and caught up at 02:06, after the clocks went back:
    02:30 is behind it, not a run it missed again every minute."""
    monkeypatch.setattr(ticker, "default_schedule", "30 2 * * *")
    late = datetime(2026, 10, 25, 1, 6)                # the second 02:06 in Paris, naive UTC
    db.add(SyncRun(connector="ticker", trigger="schedule", status="ok", started_at=late))
    db.commit()
    now = late + timedelta(minutes=1)
    assert scheduler.plan(db, ticker, 100.0, 60.0, now=now) == pytest.approx(
        100.0 + (datetime(2026, 10, 26, 1, 30) - now).total_seconds())


def test_a_run_well_before_a_tick_does_not_stand_for_it(ticker, db):
    """A catch-up two minutes before the tick is another run: the tick still
    runs on time."""
    tick = datetime(2026, 1, 15, 2, 10)
    db.add(SyncRun(connector="ticker", trigger="schedule", status="ok",
                   started_at=tick - timedelta(minutes=2)))
    db.commit()
    now = tick - timedelta(seconds=90)
    assert scheduler.plan(db, ticker, 100.0, 60.0, now=now) == pytest.approx(190.0)


def test_slow_queries_do_not_make_the_deadline_early(ticker, db, monkeypatch):
    """The deadline is counted from the moment the monotonic clock was read, not
    from the end of the queries."""
    following = schedule.to_utc(schedule.next_run_after("10 3 * * *", settings.tz))
    db.add(SyncRun(connector="ticker", trigger="schedule", status="ok",
                   started_at=following - timedelta(hours=12)))
    db.commit()
    scheduled = scheduler.scheduled

    def slow(session, connector):
        time.sleep(0.2)
        return scheduled(session, connector)

    monkeypatch.setattr(scheduler, "scheduled", slow)
    mono, wall = time.monotonic(), utcnow()
    deadline = scheduler.plan(db, ticker, mono, 60.0)
    assert deadline >= mono + (following - wall).total_seconds() - 0.05


def test_a_manual_run_does_not_move_the_deadline(ticker, db):
    """Only a run that stands for the scheduled one re-plans; a check, an import
    or "Run now" leaves the time of day alone."""
    due = {"ticker": 0.0}
    scheduler._after_run(db, "ticker", (("dry_run", True), ("trigger", "manual")), due)
    scheduler._after_run(db, "ticker", (("file", "/tmp/x.csv"), ("trigger", "upload")), due)
    scheduler._after_run(db, "ticker", (("trigger", "manual"),), due)
    assert due == {"ticker": 0.0}


def test_a_schedule_a_connector_set_to_manual_only_is_not_scheduled(ticker, db):
    from app.models import ConnectorSchedule

    db.add(ConnectorSchedule(connector="ticker", cron=""))
    db.commit()
    assert scheduler.plan(db, ticker, 100.0, 60.0) is None
    assert scheduler.scheduled(db, ticker) is None


def test_saving_a_schedule_starts_the_thread(monkeypatch):
    """A schedule set from the UI must run even when nothing was scheduled at
    startup, so `reschedule` starts the thread `start()` then left unstarted."""
    scheduler.stop()
    assert scheduler._thread is None
    try:
        scheduler.reschedule("audiobookshelf")
        assert scheduler._thread is not None and scheduler._thread.is_alive()
    finally:
        scheduler.stop()


def test_requests_are_queued_once(ticker, no_thread):
    assert scheduler.request("ticker", trigger="manual")
    assert scheduler.request("ticker", trigger="manual")
    assert scheduler.request("ticker", trigger="manual", dry_run=True)
    assert scheduler._requests.qsize() == 2
    assert scheduler.has_pending()


def test_a_run_that_raises_does_not_stay_running(ticker, monkeypatch, db):
    def boom(session, connector, **options):
        session.add(SyncRun(connector="ticker", status="running"))
        session.commit()
        raise RuntimeError("database is locked")

    monkeypatch.setattr("app.runner.run", boom)
    scheduler._run("ticker", ())
    run = db.query(SyncRun).filter(SyncRun.connector == "ticker").one()
    assert run.status == "error" and "database is locked" in run.message


def test_runs_interrupted_by_a_restart_are_closed(db):
    db.add(SyncRun(connector="audiobookshelf", status="running"))
    db.commit()
    scheduler.close_interrupted_runs()
    db.expire_all()
    run = db.query(SyncRun).one()
    assert run.status == "error" and "restart" in run.message and run.finished_at


def test_the_thread_runs_requests_and_schedules(ticker, monkeypatch, db):
    """End to end, with a real thread: a request runs right away, the
    scheduled run only after the first-run delay (a dry run doesn't stand
    for it)."""
    ran = []
    monkeypatch.setattr("app.runner.run", lambda session, connector, **options: ran.append(
        (time.monotonic(), options)) or SyncRun(connector=connector.key, status="ok", message=""))
    monkeypatch.setattr(settings, "first_run_delay", 0.6)
    started = time.monotonic()
    try:
        assert scheduler.request("ticker", trigger="manual", dry_run=True)
        deadline = time.monotonic() + 5
        while len(ran) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
    finally:
        scheduler.stop()
    (first_at, first), (second_at, second) = ran
    assert first == {"trigger": "manual", "dry_run": True} and first_at - started < 0.5
    assert second == {} and second_at - started >= 0.6


# -- The database does not answer ----------------------------------------------------------

def test_the_thread_outlives_a_database_error(ticker, monkeypatch):
    """Planning the next run fails after a scheduled run: the thread must go on.
    Nothing would start it again, and every schedule would stop until a restart."""
    ran, broken, refused = [], [False], []
    last_scheduled = scheduler._last_scheduled

    def flaky(session, key):
        if broken[0]:
            refused.append(key)
            raise RuntimeError("database is locked")
        return last_scheduled(session, key)

    def run(session, connector, **options):
        # Recorded as the real one does: planned again, the next run is tomorrow's.
        session.add(SyncRun(connector=connector.key, trigger=options.get("trigger", "schedule"), status="ok",
                            started_at=utcnow()))
        session.commit()
        ran.append(options)
        broken[0] = True
        return SyncRun(connector=connector.key, status="ok", message="")

    monkeypatch.setattr("app.runner.run", run)
    monkeypatch.setattr(scheduler, "_last_scheduled", flaky)
    monkeypatch.setattr(settings, "first_run_delay", 0.0)
    try:
        scheduler.reschedule("ticker")
        thread = scheduler._thread
        deadline = time.monotonic() + 5
        while not refused and time.monotonic() < deadline:
            time.sleep(0.02)
        assert ran == [{}] and refused
        broken[0] = False
        assert scheduler.request("ticker", trigger="manual")
        while len(ran) < 2 and time.monotonic() < deadline:
            time.sleep(0.02)
        assert ran == [{}, {"trigger": "manual"}]
        assert thread.is_alive() and scheduler._thread is thread
    finally:
        scheduler.stop()


def test_a_run_that_could_not_be_planned_again_is_not_repeated_at_once(ticker, monkeypatch):
    """The run failed to record itself, so it still looks missed: planning it
    again must wait, or the source would be read in a loop."""
    ran, failures = [], [1]
    last_scheduled = scheduler._last_scheduled

    def flaky(session, key):
        if ran and failures[0]:
            failures[0] -= 1
            raise RuntimeError("database is locked")
        return last_scheduled(session, key)

    monkeypatch.setattr("app.runner.run", lambda session, connector, **options: ran.append(options)
                        or SyncRun(connector=connector.key, status="ok", message=""))
    monkeypatch.setattr(scheduler, "_last_scheduled", flaky)
    monkeypatch.setattr(settings, "first_run_delay", 0.0)
    try:
        scheduler.reschedule("ticker")
        time.sleep(0.6)
        assert failures == [0] and len(ran) == 1
        assert scheduler._thread.is_alive()
    finally:
        scheduler.stop()


def test_planning_is_tried_again_when_the_database_did_not_answer(ticker, monkeypatch):
    """No deadline for lack of an answer is not "nothing scheduled": the thread
    would wait for a request for ever."""
    last_scheduled = scheduler._last_scheduled

    def broken(session, key):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(scheduler, "_last_scheduled", broken)
    due = {}
    first = time.monotonic()
    assert scheduler._next(due, first) == (None, scheduler.RETRY_SECONDS)
    monkeypatch.setattr(scheduler, "_last_scheduled", last_scheduled)
    assert scheduler._next(due, first) == ("ticker", 0.0)


def test_a_source_that_cannot_tell_whether_it_is_configured_does_not_end_the_thread(ticker, monkeypatch):
    """An OAuth source reads the database to tell."""
    def broken():
        raise RuntimeError("database is locked")

    monkeypatch.setattr(ticker, "api_configured", broken)
    scheduler._run("ticker", ())
