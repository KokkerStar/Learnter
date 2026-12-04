"""Tests for linking study sessions to tasks when a session starts."""

import pytest

from learnter.ui import cli as learnter
from learnter.ui.cli import StudyLog, choose_task, start_session


@pytest.fixture
def log(tmp_path):
    log = StudyLog(tmp_path / "study_log.json")
    log.subjects = ["Fizyka", "Logika Matematyczna"]
    return log


def feed(monkeypatch, *answers):
    remaining = iter(answers)

    def fake_input(prompt):
        try:
            return next(remaining)
        except StopIteration:
            raise AssertionError(f"unexpected prompt: {prompt!r}") from None

    monkeypatch.setattr("builtins.input", fake_input)


@pytest.fixture
def finished(monkeypatch):
    """The countdown finishes at once and reports the full planned time."""
    monkeypatch.setattr(learnter, "run_countdown", lambda subject, seconds: (seconds, True))


@pytest.fixture
def interrupted(monkeypatch):
    """The countdown is stopped after 10 minutes."""
    monkeypatch.setattr(learnter, "run_countdown", lambda subject, seconds: (600, False))


def test_session_saved_with_chosen_task(log, monkeypatch, finished):
    log.add_task("Inne", subject="Logika Matematyczna")
    task = log.add_task("Rozdział 3", subject="Fizyka")
    feed(monkeypatch, "1", "1", "", "")  # Fizyka, task 1, 25 min, not finished yet
    start_session(log)
    assert log.sessions[-1].task_id == task.id
    assert log.sessions[-1].subject == "Fizyka"
    assert task.done is False


def test_enter_means_no_task(log, monkeypatch, finished):
    log.add_task("Rozdział 3", subject="Fizyka")
    feed(monkeypatch, "1", "", "")
    start_session(log)
    assert log.sessions[-1].task_id is None


def test_no_task_question_when_subject_has_none(log, monkeypatch, finished):
    log.add_task("Inne", subject="Logika Matematyczna")
    feed(monkeypatch, "1", "")  # Fizyka, 25 min: no task prompt, no close prompt
    start_session(log)
    assert log.sessions[-1].task_id is None


def test_completed_session_can_close_task(log, monkeypatch, finished):
    task = log.add_task("Rozdział 3", subject="Fizyka")
    feed(monkeypatch, "1", "1", "", "t")
    start_session(log)
    assert task.done is True


def test_interrupted_session_does_not_ask_to_close(log, monkeypatch, interrupted):
    task = log.add_task("Rozdział 3", subject="Fizyka")
    feed(monkeypatch, "1", "1", "", "t")  # last "t" = save the 10 minutes
    start_session(log)
    assert log.sessions[-1].task_id == task.id
    assert log.sessions[-1].duration_seconds == 600
    assert task.done is False


def test_choose_task_bad_number_asks_again(log, monkeypatch, capsys):
    task = log.add_task("Rozdział 3", subject="Fizyka")
    feed(monkeypatch, "5", "1")
    assert choose_task(log, "Fizyka") is task
    assert "Nie ma zadania o numerze 5" in capsys.readouterr().out


def test_choose_task_returns_none_without_open_tasks(log):
    assert choose_task(log, "Fizyka") is None
