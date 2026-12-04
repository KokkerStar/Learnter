"""
Storage behaviour added with the package split: v1 backup, unknown keys,
read-only newer files, warnings instead of printing, subject rename and
suggestions, reopening tasks. (Task basics are in test_tasks.py.)
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from learnter.core.models import Session
from learnter.core.storage import BACKUP_SUFFIX, DATA_VERSION, ReadOnlyLogError, StudyLog

V1 = {
    "version": 1,
    "subjects": ["Math"],
    "sessions": [{"date": "2026-12-01", "start": "2026-12-01T10:00:00", "subject": "Math",
                  "duration_seconds": 1500, "planned_seconds": 1500, "completed": True}],
}


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def fresh(tmp_path):
    """A v2 log with two subjects."""
    path = tmp_path / "s.json"
    write(path, {"version": 2, "subjects": ["Math", "English"], "sessions": [], "tasks": []})
    return StudyLog(path)


def test_first_save_of_v1_keeps_a_backup(tmp_path):
    path = tmp_path / "study_log.json"
    write(path, V1)
    log = StudyLog(path)
    assert log.loaded_version == 1
    log.add_subject("Physics")
    backup = path.with_name(path.stem + BACKUP_SUFFIX)
    assert json.loads(backup.read_text(encoding="utf-8")) == V1
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == DATA_VERSION


def test_backup_is_not_overwritten(tmp_path):
    path = tmp_path / "study_log.json"
    write(path, V1)
    backup = path.with_name(path.stem + BACKUP_SUFFIX)
    backup.write_text("older backup", encoding="utf-8")
    StudyLog(path).add_subject("X")
    assert backup.read_text(encoding="utf-8") == "older backup"


def test_v2_file_makes_no_backup(tmp_path):
    log = fresh(tmp_path)
    log.add_subject("X")
    assert not list(tmp_path.glob("*backup*"))


def test_unknown_top_level_keys_survive(tmp_path):
    path = tmp_path / "study_log.json"
    write(path, {**V1, "version": 2, "tasks": [], "settings": {"theme": "dark"}})
    StudyLog(path).add_subject("X")
    assert json.loads(path.read_text(encoding="utf-8"))["settings"] == {"theme": "dark"}


def test_newer_version_is_read_only(tmp_path):
    path = tmp_path / "study_log.json"
    write(path, {**V1, "version": 99})
    log = StudyLog(path)
    assert log.read_only and log.warning
    with pytest.raises(ReadOnlyLogError):
        log.add_subject("X")
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 99


def test_broken_file_sets_warning_without_printing(tmp_path, capsys):
    path = tmp_path / "study_log.json"
    path.write_text("{oops", encoding="utf-8")
    log = StudyLog(path)
    assert "study_log.broken-" in log.warning
    assert capsys.readouterr().out == ""


def test_subjects_of_tasks_are_restored_to_the_list(tmp_path):
    path = tmp_path / "s.json"
    write(path, {"version": 2, "subjects": [], "sessions": [],
                 "tasks": [{"id": 1, "title": "Read", "subject": "Chemia"}]})
    assert StudyLog(path).subjects == ["Chemia"]


def test_reopen_task(tmp_path):
    log = fresh(tmp_path)
    task = log.add_task("Essay")
    log.complete_task(task.id)
    log.reopen_task(task.id)
    again = StudyLog(log.path).find_task(task.id)
    assert again.done is False and again.done_at is None
    with pytest.raises(KeyError):
        log.reopen_task(99)


def test_done_tasks_newest_first(tmp_path):
    log = fresh(tmp_path)
    a, b = log.add_task("A"), log.add_task("B")
    log.complete_task(b.id, when=datetime(2026, 12, 1))
    log.complete_task(a.id, when=datetime(2026, 12, 3))
    assert [t.title for t in log.done_tasks()] == ["A", "B"]


def test_rename_subject_updates_sessions_and_tasks(tmp_path):
    log = fresh(tmp_path)
    log.add_session(Session("2026-12-03", "2026-12-03T09:00:00", "Math", 300, 300, True))
    log.add_task("Limits", "Math")
    assert log.rename_subject("Math", "  Analiza ") == "Analiza"
    assert "Math" not in log.subjects and "Analiza" in log.subjects
    assert log.sessions[0].subject == "Analiza"
    assert log.tasks[0].subject == "Analiza"


def test_rename_to_existing_subject_is_refused(tmp_path):
    log = fresh(tmp_path)
    with pytest.raises(ValueError):
        log.rename_subject("Math", "english")


def test_rename_only_changing_case_is_allowed(tmp_path):
    log = fresh(tmp_path)
    assert log.rename_subject("Math", "MATH") == "MATH"


def test_empty_subject_is_rejected(tmp_path):
    log = fresh(tmp_path)
    with pytest.raises(ValueError):
        log.add_subject("   ")


def test_suggest_subject(tmp_path):
    log = fresh(tmp_path)
    assert log.suggest_subject("Engish") == "English"
    assert log.suggest_subject("xyz") is None
