"""
Characterization tests: they pin down how the original single-file learnter.py
behaved, and still hold for the learnter.core package that replaced it.
"""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import pytest

from learnter.core import formatting, stats, storage
from learnter.core.models import DEFAULT_SUBJECTS, Session

# The names the tests used from the original single-file script.
L = SimpleNamespace(
    StudyLog=storage.StudyLog, Session=Session,
    parse_minutes=formatting.parse_minutes, format_duration=formatting.format_duration,
    heat_level=stats.heat_level, streaks=stats.streaks,
)


def sample_v1(path):
    path.write_text(json.dumps({
        "version": 1,
        "subjects": ["Math", "English"],
        "sessions": [
            {"date": "2026-12-01", "start": "2026-12-01T10:00:00", "subject": "Math",
             "duration_seconds": 1500, "planned_seconds": 1500, "completed": True},
            {"date": "2026-12-02", "start": "2026-12-02T10:00:00", "subject": "Math",
             "duration_seconds": 600, "planned_seconds": 1500, "completed": False},
            # an old, hand-edited entry: no start, planned or completed, unknown subject
            {"date": "2026-12-02", "subject": "Physics", "duration_seconds": 900},
            {"date": "garbage", "subject": "English", "duration_seconds": 60},
        ],
    }), encoding="utf-8")


def test_missing_file_starts_with_default_subjects(tmp_path):
    log = L.StudyLog(tmp_path / "study_log.json")
    assert log.subjects == DEFAULT_SUBJECTS
    assert log.sessions == []


def test_load_tolerates_old_entries_and_restores_subjects(tmp_path):
    path = tmp_path / "study_log.json"
    sample_v1(path)
    log = L.StudyLog(path)
    assert log.subjects == ["Math", "English", "Physics"]
    old = log.sessions[2]
    assert old.start == "2026-12-02T00:00:00"
    assert old.planned_seconds == 900
    assert old.completed is True


def test_broken_file_is_moved_aside(tmp_path):
    path = tmp_path / "study_log.json"
    path.write_text("{not json", encoding="utf-8")
    log = L.StudyLog(path)
    assert log.sessions == []
    assert not path.exists()
    assert len(list(tmp_path.glob("study_log.broken-*.json"))) == 1


def test_save_round_trip(tmp_path):
    path = tmp_path / "study_log.json"
    sample_v1(path)
    log = L.StudyLog(path)
    log.add_session(L.Session("2026-12-03", "2026-12-03T09:00:00", "English", 300, 300, True))
    again = L.StudyLog(path)
    assert again.sessions == log.sessions
    assert again.subjects == log.subjects
    assert not (tmp_path / "study_log.tmp").exists()


def test_subjects_case_insensitive(tmp_path):
    path = tmp_path / "s.json"
    sample_v1(path)
    log = L.StudyLog(path)
    assert log.find_subject("  math ") == "Math"
    assert log.add_subject("  New   Subject ") == "New Subject"
    assert log.add_subject("new subject") == "New Subject"
    log.remove_subject("Math")
    assert "Math" not in log.subjects


def test_totals(tmp_path):
    path = tmp_path / "study_log.json"
    sample_v1(path)
    log = L.StudyLog(path)
    assert log.seconds_by_subject() == {"Math": 2100, "Physics": 900, "English": 60}
    assert log.seconds_by_day() == {date(2026, 12, 1): 1500, date(2026, 12, 2): 1500}
    assert log.seconds_by_day("Math") == {date(2026, 12, 1): 1500, date(2026, 12, 2): 600}


@pytest.mark.parametrize("text, minutes", [
    ("25", 25), ("25m", 25), ("1h", 60), ("1h30", 90), ("1h 30m", 90),
    ("1:30", 90), ("90 min", 90), ("1,5", 1.5), ("", None), ("abc", None),
])
def test_parse_minutes(text, minutes):
    assert L.parse_minutes(text) == minutes


@pytest.mark.parametrize("seconds, text", [(40, "40s"), (1500, "25m"), (3900, "1h 05m")])
def test_format_duration(seconds, text):
    assert L.format_duration(seconds) == text


@pytest.mark.parametrize("minutes, level", [(0, 0), (0.1, 1), (29, 1), (30, 2), (60, 3), (119, 3), (120, 4)])
def test_heat_level(minutes, level):
    assert L.heat_level(int(minutes * 60)) == level


def test_streaks():
    today = date(2026, 12, 4)
    days = {date(2026, 11, 1): 60, date(2026, 11, 2): 60, date(2026, 11, 3): 60,
            date(2026, 12, 2): 60, date(2026, 12, 3): 60}
    assert L.streaks(days, today) == (2, 3)          # current streak may end yesterday
    days[today] = 10
    assert L.streaks(days, today) == (3, 3)
    assert L.streaks({}, today) == (0, 0)
