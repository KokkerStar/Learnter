"""Tests for StudyLog task operations: add, find, complete, delete, list, time spent."""

from datetime import date, datetime

import pytest

from learnter.core.models import Session
from learnter.core.storage import StudyLog


@pytest.fixture
def log(tmp_path):
    return StudyLog(tmp_path / "study_log.json")


def session(subject="Fizyka", seconds=1500, task_id=None):
    return Session("2026-12-04", "2026-12-04T18:00:00", subject, seconds, seconds, True, task_id)


def test_add_task_assigns_increasing_ids(log):
    assert log.add_task("A").id == 1
    assert log.add_task("B").id == 2


def test_add_task_stores_fields_and_saves(log, tmp_path):
    task = log.add_task("  Rozdział   3 ", subject="Fizyka", due=date(2026, 12, 10))
    assert task.title == "Rozdział 3"
    assert task.subject == "Fizyka"
    assert task.due == "2026-12-10"
    assert task.done is False and task.done_at is None
    assert task.created  # ISO timestamp
    reloaded = StudyLog(tmp_path / "study_log.json")
    assert reloaded.tasks == [task]


def test_deleted_id_is_never_reused(log):
    log.add_task("A")
    log.add_task("B")
    log.delete_task(2)
    assert log.add_task("C").id == 3


def test_id_skips_task_ids_still_used_by_sessions(log):
    log.add_session(session(task_id=7))
    assert log.add_task("A").id == 8


@pytest.mark.parametrize("title", ["", "   "])
def test_empty_title_rejected(log, title):
    with pytest.raises(ValueError):
        log.add_task(title)
    assert log.tasks == []


def test_find_task(log):
    task = log.add_task("A")
    assert log.find_task(task.id) is task
    assert log.find_task(99) is None


def test_open_tasks_sorted_by_due_then_creation(log):
    no_due = log.add_task("bez terminu")
    later = log.add_task("później", due=date(2026, 12, 10))
    sooner = log.add_task("wcześniej", due=date(2026, 12, 5))
    second_no_due = log.add_task("bez terminu 2")
    assert log.open_tasks() == [sooner, later, no_due, second_no_due]


def test_open_tasks_filters_subject_and_hides_done(log):
    physics = log.add_task("A", subject="Fizyka")
    log.add_task("B", subject="Logika Matematyczna")
    done = log.add_task("C", subject="Fizyka")
    log.complete_task(done.id)
    assert log.open_tasks("Fizyka") == [physics]
    assert len(log.open_tasks()) == 2


def test_open_tasks_subject_match_ignores_case(log):
    task = log.add_task("A", subject="Fizyka")
    assert log.open_tasks("fizyka") == [task]


def test_complete_task_sets_done_at(log, tmp_path):
    task = log.add_task("A")
    log.complete_task(task.id, when=datetime(2026, 12, 6, 20, 15, 0))
    assert task.done is True
    assert task.done_at == "2026-12-06T20:15:00"
    assert StudyLog(tmp_path / "study_log.json").tasks[0].done is True


def test_complete_unknown_task_raises(log):
    with pytest.raises(KeyError):
        log.complete_task(5)


def test_seconds_by_task_sums_sessions(log):
    log.add_session(session(seconds=1500, task_id=1))
    log.add_session(session(seconds=600, task_id=1))
    log.add_session(session(seconds=900, task_id=2))
    log.add_session(session(seconds=300))
    assert log.seconds_by_task() == {1: 2100, 2: 900}


def test_delete_task_keeps_sessions(log):
    task = log.add_task("A")
    log.add_session(session(task_id=task.id))
    log.delete_task(task.id)
    assert log.tasks == []
    assert len(log.sessions) == 1
    assert log.seconds_by_subject() == {"Fizyka": 1500}


def test_deleted_id_is_not_reused_after_reload(log, tmp_path):
    log.add_task("A")
    log.add_task("B")
    log.delete_task(2)
    reloaded = StudyLog(tmp_path / "study_log.json")
    assert reloaded.add_task("C").id == 3
