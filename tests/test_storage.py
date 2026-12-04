"""Tests for study_log.json storage: version 2 with tasks, and reading version 1."""

import json

import pytest

from learnter.core.models import Session, Task
from learnter.core.storage import DATA_VERSION, StudyLog

V1_SESSION = {
    "date": "2026-12-01",
    "start": "2026-12-01T18:00:00",
    "subject": "Fizyka",
    "duration_seconds": 1500,
    "planned_seconds": 1500,
    "completed": True,
}

TASK_DICT = {
    "id": 2,
    "title": "Rozdział 3",
    "subject": "Fizyka",
    "due": "2026-12-10",
    "done": False,
    "created": "2026-12-04T18:00:00",
    "done_at": None,
}


@pytest.fixture
def path(tmp_path):
    return tmp_path / "study_log.json"


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_data_version_is_2():
    assert DATA_VERSION == 2


def test_new_log_has_no_tasks(path):
    assert StudyLog(path).tasks == []


def test_v1_file_loads_with_no_tasks(path):
    write(path, {"version": 1, "subjects": ["Fizyka"], "sessions": [V1_SESSION]})
    log = StudyLog(path)
    assert log.tasks == []
    assert log.sessions[0].task_id is None

    log.save()
    data = read(path)
    assert data["version"] == 2
    assert data["tasks"] == []
    assert data["sessions"][0] == {**V1_SESSION, "task_id": None}


def test_tasks_and_task_ids_round_trip(path):
    log = StudyLog(path)
    log.tasks.append(Task(**TASK_DICT))
    log.sessions.append(Session(**V1_SESSION, task_id=2))
    log.save()

    again = StudyLog(path)
    assert again.tasks == [Task(**TASK_DICT)]
    assert again.sessions[0].task_id == 2
    assert read(path)["tasks"] == [TASK_DICT]


def test_task_with_missing_optional_fields_gets_defaults(path):
    write(path, {"version": 2, "subjects": [], "sessions": [],
                 "tasks": [{"id": 1, "title": "Powtórka"}]})
    task = StudyLog(path).tasks[0]
    assert task.subject is None and task.due is None and task.done is False and task.done_at is None


@pytest.mark.parametrize("broken", [{"id": 1}, {"title": "Bez id"}, {"id": "abc", "title": "X"}, "tekst"])
def test_broken_task_entry_is_skipped(path, tmp_path, broken):
    write(path, {"version": 2, "subjects": ["Fizyka"], "sessions": [V1_SESSION],
                 "tasks": [broken, TASK_DICT]})
    log = StudyLog(path)
    assert [t.id for t in log.tasks] == [2]
    assert len(log.sessions) == 1
    assert not list(tmp_path.glob("*.broken-*"))
    # The core does not print; the interface shows this warning.
    assert "Pominięto 1 uszkodzone zadanie" in log.warning


def test_tasks_that_is_not_a_list_is_ignored(path, tmp_path):
    write(path, {"version": 2, "subjects": [], "sessions": [V1_SESSION], "tasks": "zepsute"})
    log = StudyLog(path)
    assert log.tasks == []
    assert len(log.sessions) == 1
