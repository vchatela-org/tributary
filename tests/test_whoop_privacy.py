"""WHOOP's privacy export: told from the app's export, read only where
Tributary's scope is, merged onto the API's points by WHOOP's ids, and what it
alone brings (heart rate, hypnogram, stress, VO2 max, Healthspan, Strength
Trainer). The expected lines are written by hand from tests/fakes.py's
WHOOP_PRIVACY: times to the second, ms -> s, kJ / 4.184, sorted fields."""
import zipfile
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import runner
from app.config import settings
from app.connectors import whoop, whoop_privacy
from app.connectors.base import ConnectorError
from app.main import app
from app.points import encode
from tests.fakes import (WHOOP_EMAIL, WHOOP_EXPORT, WHOOP_NOTE, WHOOP_PRIVACY, WHOOP_PRIVACY_MESSAGE,
                         write_whoop_export, write_whoop_privacy)

# On the API's points (tests/test_whoop.py's NIGHT, CYCLE, RUN): only what the
# API lacks.
NIGHT_EXTRA = ("sleep_session,kind=night,source=whoop,user=alice debt_after_s=600i,latency_s=420i,"
               "optimal_end=1790918100i,optimal_start=1790888400i,sleep_debt_s=352i,sleep_need_s=27944i 1790918744")
CYCLE_EXTRA = ("daily_activity,source=whoop,user=alice strain_target=12.0,strain_target_high=14.0,"
               "strain_target_low=10.0 1790889000")
RUN_EXTRA = ("exercise,category=run,source=whoop,sport=running,user=alice cardio_strain_pct=90.0,gps_enabled=1i,"
             "steps=5200i 1790956800")
# Older than the API's first record: written whole, through the API's own
# mapping -- the app export's OLD_NIGHT / OLD_CYCLE / OLD_RIDE, and what only
# this export has (the need's parts, the latency, the steps...). The night's
# offset is its zone's (Europe/Paris in March: +01:00).
OLD_NIGHT = ("sleep_session,kind=night,source=whoop,user=alice asleep_s=25200i,avg_spo2_pct=97.5,awake_s=2700i,"
             "awakenings=8i,bedtime_min=-60i,consistency_pct=81.0,cycles=4i,debt_after_s=900i,deep_s=6600i,"
             "efficiency_pct=90.0,hrv_rmssd_ms=48.0,in_bed_s=27900i,latency_s=600i,light_s=13200i,"
             "need_baseline_s=27600i,need_debt_s=1200i,need_nap_s=0i,need_strain_s=0i,no_data_s=0i,"
             "recovery_score=61.0,rem_s=5400i,respiration_rate=14.2,resting_hr=50.0,score=85.0,skin_temp_c=34.5,"
             "sleep_debt_s=1200i,sleep_need_s=28800i,start=1773093600i,tz_offset_min=60i,wake_min=405i 1773121500")
OLD_CYCLE = ("daily_activity,source=whoop,user=alice avg_hr=66.0,duration_s=85500i,energy_kcal=2100.0,max_hr=150.0,"
             "steps=7000i,strain=9.8 1773093600")
OLD_RIDE = ('exercise,category=bike,source=whoop,sport=cycling,user=alice activity="cycling",altitude_change_m=-2.0,'
            "altitude_gain_m=120.0,avg_hr=135.0,distance_m=15000.5,duration_s=2400i,energy_kcal=450.0,gps_enabled=0i,"
            "max_hr=160.0,percent_recorded=1.0,strain=10.1,zone0_s=0i,zone1_s=240i,zone2_s=960i,zone3_s=720i,"
            "zone4_s=360i,zone5_s=120i 1773162000")
STRESS = ["stress,scope=day,source=whoop,user=alice high_s=0i,low_s=120i,medium_s=60i 1773093600",
          "stress,scope=day,source=whoop,user=alice high_s=600i,low_s=3000i,medium_s=1200i 1790889000",
          "stress,scope=sleep,source=whoop,user=alice high_s=0i,low_s=27000i,medium_s=300i 1790889000"]
# Two samples (the strap-off one left out, the one repeated in two parts
# written once); the skin temperature in tenths, then in hundredths.
HEART_RATE = ["heart_rate,source=whoop,user=alice hr_bpm=55.0,skin_temp_c=35.2 1743465600",
              "heart_rate,source=whoop,user=alice hr_bpm=60.0,skin_temp_c=35.61 1748736000"]
# 21:15-22:00 light with a disturbance 21:40-21:41 (awake), deep to 23:00,
# awake to 23:05 (the latency inside it adds nothing), REM to 23:50.
STAGES = ['sleep_stage,source=whoop,user=alice duration_s=1500i,level=1i,stage="light" 1790889300',
          'sleep_stage,source=whoop,user=alice duration_s=60i,level=3i,stage="awake" 1790890800',
          'sleep_stage,source=whoop,user=alice duration_s=1140i,level=1i,stage="light" 1790890860',
          'sleep_stage,source=whoop,user=alice duration_s=3600i,level=0i,stage="deep" 1790892000',
          'sleep_stage,source=whoop,user=alice duration_s=300i,level=3i,stage="awake" 1790895600',
          'sleep_stage,source=whoop,user=alice duration_s=2700i,level=2i,stage="rem" 1790895900']
OTHERS = [
    "body_composition,scale=manual,source=whoop,user=alice weight_kg=70.5 1788242400",
    "strength_estimate,exercise=Seated\\ Row,source=whoop,user=alice one_rm_kg=62.5 1790935200",
    "strength_set,exercise=Seated\\ Row,set=1,source=whoop,user=alice duration_s=0i,reps=10i,weight_kg=40.0 1790957400",
    "strength_set,exercise=Seated\\ Row,set=2,source=whoop,user=alice duration_s=0i,reps=8i,weight_kg=45.0 1790957400",
    "healthspan,source=whoop,user=alice calibrating=0i,pace_of_aging=0.5,whoop_age=31.5 1791712800",
    # The day's later estimate.
    "vo2_max,source=whoop,user=alice percentile=88.7,vo2_max=53.0,vo2_max_active=55.1,vo2_max_passive=51.3 1791799200",
]
# The app export's answers (same days, same values but to the second rather
# than the minute), with the amount and the time given (21:30 local), and the
# custom question's answer from its own files.
JOURNAL = [
    "journal,question=Have\\ any\\ alcoholic\\ drinks?,source=whoop,user=alice answered_yes=0i,asleep_s=25200i,"
    "count=1i,hrv_rmssd_ms=48.0,recovery_score=61.0,strain=9.8 1773054000",
    "journal,question=Have\\ any\\ alcoholic\\ drinks?,source=whoop,user=alice answered_yes=1i,asleep_s=27416i,"
    "count=1i,hrv_rmssd_ms=31.813562,magnitude=2.0,recovery_score=44.0,strain=12.4,time_min=1290i 1790848800",
    "journal,question=Read\\ in\\ bed\\ before\\ sleeping?,source=whoop,user=alice answered_yes=0i,asleep_s=27416i,"
    "count=1i,hrv_rmssd_ms=31.813562,recovery_score=44.0,strain=12.4 1790848800",
]


def lines_of(points, user="alice"):
    return [line for lines in encode(points, "whoop", user).values() for line in lines]


@pytest.fixture()
def alice(monkeypatch):
    monkeypatch.setattr(settings, "influxdb_user", "alice")


def test_the_privacy_export_is_told_from_the_app_s(tmp_path):
    assert whoop_privacy.is_privacy_export(write_whoop_privacy(tmp_path / "privacy.zip"))
    assert not whoop_privacy.is_privacy_export(write_whoop_export(tmp_path / "app.zip"))
    lone = tmp_path / "cycles.csv"
    lone.write_text(WHOOP_PRIVACY["Health/cycles.csv"], encoding="utf-8")
    assert not whoop_privacy.is_privacy_export(lone) and whoop_privacy.is_privacy_file(lone.read_bytes())
    assert not whoop_privacy.is_privacy_file(WHOOP_EXPORT["sleeps.csv"].encode())
    assert whoop_privacy.basename("Health/metrics(12).csv") == "metrics.csv"


def test_a_lone_file_of_it_asks_for_the_whole_zip(whoop_connector, tmp_path):
    lone = tmp_path / "Sleep Scores.csv"
    lone.write_text(WHOOP_PRIVACY["Unassigned/Sleep Scores.csv"], encoding="utf-8")
    with pytest.raises(ConnectorError, match="one file of WHOOP's privacy export: upload the whole zip"):
        whoop_connector.import_file(lone)


def test_it_lands_on_the_api_s_points_by_id_and_fills_what_only_it_has(
        whoop_connected, whoop_connector, influx, db, alice, tmp_path):
    assert runner.run(db, whoop_connector).status == "ok"
    path = write_whoop_privacy(tmp_path / "whoop-privacy.zip")
    record = runner.run(db, whoop_connector, file=str(path), filename=path.name, trigger="upload", dry_run=True)
    assert record.status == "ok", record.message
    preview = [line for line in record.preview.splitlines() if not line.startswith("#")]
    assert sorted(preview) == sorted([NIGHT_EXTRA, CYCLE_EXTRA, RUN_EXTRA, OLD_NIGHT, OLD_CYCLE, OLD_RIDE, *STRESS,
                                      *HEART_RATE, *STAGES, *OTHERS, *JOURNAL])
    assert ("WHOOP's privacy export, sleeps: 1 on the API's points, 1 from before the API's first record, 1 left out "
            "(the API's to write), cycles: 1 on the API's points, 1 from before the API's first record, workouts: 1 "
            "on the API's points, 1 from before the API's first record, 2 heart-rate sample(s), 6 sleep stage(s), "
            "3 stress reading(s), 1 VO2 max estimate(s), 1 Healthspan week(s), 1 weigh-in(s), 2 strength set(s), "
            "1 one-rep max estimate(s), 3 journal answer(s), 1 weigh-in(s) another app sent WHOOP left out (that "
            "app's to write), 1 journal answer(s) with no cycle, left out") in record.message

    record = runner.promote(db, whoop_connector)
    assert record.status == "ok", record.message
    # The API's values stay the API's; only the journal was dropped first, over
    # the days the export covers.
    night = next(fields for _tags, fields, at in influx.stored("sleep_session") if at == 1790918744)
    assert (night["score"], night["asleep_s"], night["latency_s"]) == ("98.0", "27416i", "420i")
    deletes = [q for _db, q in influx.queries if q.startswith(("DELETE", "DROP"))]
    assert deletes == ["DELETE FROM \"journal\" WHERE \"source\" = 'whoop' AND \"user\" = 'alice' "
                       "AND time >= '2026-03-08T23:00:00Z' AND time < '2026-10-01T22:00:00Z'"]


def test_without_the_api_every_record_is_written_whole(whoop_connector, alice, tmp_path):
    result = whoop_connector.import_file(write_whoop_privacy(tmp_path / "privacy.zip"))
    lines = lines_of(result.points)
    assert OLD_NIGHT in lines and OLD_CYCLE in lines and OLD_RIDE in lines
    # The API's night, whole: the API fixture's NIGHT (tests/test_whoop.py), but
    # for `calibrating`, which the export does not have, and the export's own.
    night = next(line for line in lines if line.startswith("sleep_session") and line.endswith(" 1790918744"))
    assert night == ("sleep_session,kind=night,source=whoop,user=alice asleep_s=27416i,avg_spo2_pct=95.6875,"
                     "awake_s=1404i,awakenings=12i,bedtime_min=-50i,consistency_pct=90.0,cycles=3i,debt_after_s=600i,"
                     "deep_s=6630i,efficiency_pct=91.69533848,hrv_rmssd_ms=31.813562,in_bed_s=30273i,latency_s=420i,"
                     "light_s=14906i,need_baseline_s=27396i,need_debt_s=352i,need_nap_s=-12i,need_strain_s=209i,"
                     "no_data_s=0i,optimal_end=1790918100i,optimal_start=1790888400i,recovery_score=44.0,rem_s=5880i,"
                     "respiration_rate=16.11328125,resting_hr=64.0,score=98.0,skin_temp_c=33.7,sleep_debt_s=352i,"
                     "sleep_need_s=27944i,start=1790889000i,tz_offset_min=120i,wake_min=445i 1790918744")
    # The night the API no longer has is written too: there is no API.
    assert any("start=1790976600i" in line for line in lines)
    assert result.spans == {"journal": whoop.Span(date(2026, 3, 9), date(2026, 10, 1))}


def test_an_import_waits_for_the_api_s_first_run_once_connected(whoop_connected, whoop_connector, tmp_path):
    with pytest.raises(ConnectorError, match="connected but has not run yet"):
        whoop_connector.import_file(write_whoop_privacy(tmp_path / "privacy.zip"))


def test_files_outside_the_scope_are_never_opened_and_notes_never_written(whoop_connector, tmp_path, monkeypatch):
    opened = []
    read = zipfile.ZipFile.read
    monkeypatch.setattr(zipfile.ZipFile, "read", lambda self, name, *a: opened.append(getattr(name, "filename", name))
                        or read(self, name, *a))
    result = whoop_connector.import_file(write_whoop_privacy(tmp_path / "privacy.zip"))
    assert not {"Contact Info/Contact Information.csv", "Unassigned/Messages.csv", "report.html",
                "Unassigned/Behavior Responses.csv"} & set(opened)
    assert "Health/metrics(1).csv" in opened
    text = "\n".join(lines_of(result.points))
    for private in (WHOOP_EMAIL, WHOOP_PRIVACY_MESSAGE, WHOOP_NOTE, "sleep-night-1", "workout-run-1"):
        assert private not in text


def test_a_broken_file_names_its_line_and_column_never_its_value(whoop_connector, tmp_path):
    files = dict(WHOOP_PRIVACY)
    files["Unassigned/Activities.csv"] = files["Unassigned/Activities.csv"].replace(
        "['2026-03-10T17:00:00.000Z','2026-03-10T17:40:00.000Z')", "secret-value")
    with pytest.raises(ConnectorError) as raised:
        whoop_connector.import_file(write_whoop_privacy(tmp_path / "privacy.zip", files))
    assert str(raised.value) == "Unassigned/Activities.csv line 5: column 'during': not a range of times."


def test_skin_temperature_scales_and_the_strap_off():
    assert whoop.skin_temp_c(352) == 35.2 and whoop.skin_temp_c(3561) == 35.61
    assert whoop.skin_temp_c(0) is None and whoop.skin_temp_c(None) is None and whoop.skin_temp_c(150) is None


def test_the_page_explains_the_three_ways(whoop_connector):
    page = TestClient(app).get("/connectors/whoop").text
    assert "Which file? Whoop gives your data 3 ways" in page
    for label in ("The WHOOP API", "The app&#39;s data export", "The privacy export"):
        assert label in page
    assert "Which file?" not in TestClient(app).get("/connectors/myfitnesspal").text
