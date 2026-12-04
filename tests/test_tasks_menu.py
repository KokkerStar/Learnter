"""Tests for the "Zadania" menu and the task list lines."""

from datetime import date, datetime

import pytest

from learnter.ui import cli as learnter
from learnter.ui.cli import StudyLog, Task, manage_tasks, render_task_line


@pytest.fixture
def log(tmp_path):
    return StudyLog(tmp_path / "study_log.json")


def feed(monkeypatch, *answers):
    """Answer input() prompts in order; fail loudly if the menu asks for more."""
    remaining = iter(answers)

    def fake_input(prompt):
        try:
            return next(remaining)
        except StopIteration:
            raise AssertionError(f"unexpected prompt: {prompt!r}") from None

    monkeypatch.setattr("builtins.input", fake_input)


def test_task_line_shows_subject_due_and_time():
    task = Task(1, "Rozdział 3", "Fizyka", "2026-12-05", False, "2026-12-01T10:00:00", None)
    line = render_task_line(1, task, 1500, date(2026, 12, 4))
    assert "Rozdział 3" in line and "Fizyka" in line and "jutro" in line and "25m" in line


def test_task_line_without_subject_due_or_time():
    task = Task(1, "Powtórka", None, None, False, "2026-12-01T10:00:00", None)
    line = render_task_line(3, task, 0, date(2026, 12, 4))
    assert "3" in line and "Powtórka" in line
    assert "0s" not in line and "None" not in line


def test_task_line_marks_overdue():
    task = Task(1, "Esej", None, "2026-12-01", False, "2026-11-20T10:00:00", None)
    assert "po terminie 3 dni" in render_task_line(1, task, 0, date(2026, 12, 4))


def test_manage_tasks_add_then_complete(log, monkeypatch):
    feed(monkeypatch, "1", "Rozdział 3", "", "jutro", "2", "1", "0")
    manage_tasks(log)
    task = log.tasks[0]
    assert task.title == "Rozdział 3"
    assert task.subject is None
    assert task.due == date.fromordinal(date.today().toordinal() + 1).isoformat()
    assert task.done is True


def test_add_task_with_subject_by_number(log, monkeypatch):
    feed(monkeypatch, "1", "Całki", "1", "", "0")
    manage_tasks(log)
    assert log.tasks[0].subject == log.subjects[0]
    assert log.tasks[0].due is None


def test_add_task_retries_bad_due_date(log, monkeypatch, capsys):
    feed(monkeypatch, "1", "Esej", "", "31.02", "+2", "0")
    manage_tasks(log)
    assert "Nie rozumiem terminu" in capsys.readouterr().out
    assert log.tasks[0].due is not None


def test_add_task_empty_title_cancels(log, monkeypatch):
    feed(monkeypatch, "1", "", "0")
    manage_tasks(log)
    assert log.tasks == []


def test_delete_task_needs_confirmation(log, monkeypatch):
    log.add_task("A")
    feed(monkeypatch, "3", "1", "", "3", "1", "t", "0")  # first: Enter = no, then: yes
    manage_tasks(log)
    assert log.tasks == []


def test_complete_with_bad_number_changes_nothing(log, monkeypatch, capsys):
    log.add_task("A")
    feed(monkeypatch, "2", "7", "0")
    manage_tasks(log)
    assert log.tasks[0].done is False
    assert "Nie ma zadania o numerze 7" in capsys.readouterr().out


def test_show_done_tasks(log, monkeypatch, capsys):
    task = log.add_task("Zrobione zadanie")
    log.complete_task(task.id, when=datetime(2026, 12, 3, 20, 0, 0))
    feed(monkeypatch, "4", "0")
    manage_tasks(log)
    out = capsys.readouterr().out
    assert "Zrobione zadanie" in out and "2026-12-03" in out


def test_main_menu_shows_open_task_count(log, monkeypatch, capsys):
    log.add_task("A")
    log.add_task("B")
    feed(monkeypatch, "0")
    learnter.main(log)
    assert "Zadania (2 otwarte)" in capsys.readouterr().out


def test_main_menu_without_open_tasks(log, monkeypatch, capsys):
    feed(monkeypatch, "0")
    learnter.main(log)
    out = capsys.readouterr().out
    assert "5  Zadania" in out and "otwart" not in out
