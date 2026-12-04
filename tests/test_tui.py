"""Interaction tests for the Textual app, driven by Textual's Pilot."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

pytest.importorskip("textual")

from textual.widgets import ContentSwitcher, DataTable, Input, Select  # noqa: E402

from learnter.core.storage import StudyLog  # noqa: E402
from learnter.ui.tui.app import LearnterApp  # noqa: E402
from learnter.ui.tui.screens import ConfirmScreen  # noqa: E402
from learnter.ui.tui.timer_view import TimerView  # noqa: E402

SIZE = (120, 40)


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def study(tmp_path):
    path = tmp_path / "study_log.json"
    path.write_text(json.dumps({"version": 2, "subjects": ["Math", "English"], "sessions": [], "tasks": []}),
                    encoding="utf-8")
    return StudyLog(path)


def saved(study):
    return json.loads(study.path.read_text(encoding="utf-8"))


async def test_starts_on_timer_and_switches_views_with_keys(study):
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        switcher = app.query_one(ContentSwitcher)
        assert switcher.current == "timer"
        app.set_focus(None)
        for key, view in [("2", "stats"), ("3", "heatmap"), ("4", "subjects"), ("5", "tasks"), ("1", "timer")]:
            await pilot.press(key)
            assert switcher.current == view


async def test_digits_typed_into_an_input_do_not_switch_views(study):
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        minutes = app.query_one("#minutes", Input)
        minutes.value = ""
        minutes.focus()
        await pilot.press("4", "5")
        assert minutes.value == "45"
        assert app.query_one(ContentSwitcher).current == "timer"


async def test_full_session_is_saved(study):
    clock = FakeClock()
    app = LearnterApp(study, clock=clock)
    async with app.run_test(size=SIZE) as pilot:
        app.query_one("#subject", Select).value = "Math"
        app.query_one("#minutes", Input).value = "1"
        app.query_one(TimerView).action_start()
        await pilot.pause()
        assert app.query_one(TimerView).running
        assert "Math" in str(app.query_one("#status").render())
        clock.now += 61
        await pilot.pause(0.4)
        assert not app.query_one(TimerView).running
    session = saved(study)["sessions"][0]
    assert session["subject"] == "Math"
    assert session["duration_seconds"] == 60
    assert session["completed"] is True


async def test_missing_subject_is_refused(study):
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        app.query_one(TimerView).action_start()
        await pilot.pause()
        assert not app.query_one(TimerView).running


async def test_bad_minutes_are_refused(study):
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        app.query_one("#subject", Select).value = "Math"
        app.query_one("#minutes", Input).value = "abc"
        app.query_one(TimerView).action_start()
        await pilot.pause()
        assert not app.query_one(TimerView).running


async def test_stopped_session_asks_and_saves(study):
    clock = FakeClock()
    app = LearnterApp(study, clock=clock)
    async with app.run_test(size=SIZE) as pilot:
        app.query_one("#subject", Select).value = "English"
        app.query_one(TimerView).action_start()
        clock.now += 300
        await pilot.pause()
        app.query_one(TimerView).action_stop()
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.click("#yes")
        await pilot.pause()
        assert not app.query_one(TimerView).running
    session = saved(study)["sessions"][0]
    assert session["duration_seconds"] == 300 and session["completed"] is False


async def test_short_stopped_session_is_dropped(study):
    clock = FakeClock()
    app = LearnterApp(study, clock=clock)
    async with app.run_test(size=SIZE) as pilot:
        app.query_one("#subject", Select).value = "English"
        app.query_one(TimerView).action_start()
        clock.now += 10
        app.query_one(TimerView).action_stop()
        await pilot.pause()
        assert not isinstance(app.screen, ConfirmScreen)
    assert study.sessions == []


async def test_add_task_and_study_it(study):
    clock = FakeClock()
    app = LearnterApp(study, clock=clock)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.press("5")
        await pilot.pause()
        app.query_one("#task-subject", Select).value = "English"
        title = app.query_one("#task-title", Input)
        title.focus()
        await pilot.press(*"Essay", "enter")
        await pilot.pause()
        assert [t.title for t in study.tasks] == ["Essay"]
        assert study.tasks[0].subject == "English"
        assert title.value == ""

        app.query_one("#tasks-table", DataTable).focus()
        await pilot.press("u")
        await pilot.pause()
        assert app.query_one(ContentSwitcher).current == "timer"
        assert app.query_one("#task", Select).value == study.tasks[0].id
        assert app.query_one("#subject", Select).value == "English"

        app.query_one("#minutes", Input).value = "1"
        app.query_one(TimerView).action_start()
        clock.now += 60
        await pilot.pause(0.4)
        assert isinstance(app.screen, ConfirmScreen)  # mark the task done?
        await pilot.click("#yes")
        await pilot.pause()
    assert study.tasks[0].done
    assert study.seconds_by_task() == {study.tasks[0].id: 60}


async def test_add_task_with_due_date(study):
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.press("5")
        app.query_one("#task-title", Input).value = "Kolokwium"
        due = app.query_one("#task-due", Input)
        due.focus()
        await pilot.press(*"31.02", "enter")    # impossible date: refused, nothing added
        await pilot.pause()
        assert study.tasks == []
        due.value = ""
        await pilot.press(*"+3", "enter")
        await pilot.pause()
    task = study.tasks[0]
    assert task.title == "Kolokwium"
    assert task.due == (date.today() + timedelta(days=3)).isoformat()
    assert isinstance(task.id, int)


async def test_toggle_and_remove_task(study):
    study.add_task("Read")
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.press("5")
        app.query_one("#tasks-table", DataTable).focus()
        await pilot.press("space")
        assert study.tasks[0].done
        await pilot.press("space")            # space again reopens it
        assert not study.tasks[0].done
        await pilot.press("d")
        await pilot.pause()
        await pilot.press("t")
        await pilot.pause()
    assert study.tasks == []


async def test_add_subject_with_typo_check(study):
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.press("4")
        app.query_one("#subjects-table", DataTable).focus()
        await pilot.press("a")
        await pilot.pause()
        await pilot.press(*"Engish", "enter")
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.press("t")  # yes, I meant English
        await pilot.pause()
        assert study.subjects == ["Math", "English"]

        await pilot.press("a")
        await pilot.pause()
        await pilot.press(*"Fizyka", "enter")
        await pilot.pause()
        assert study.subjects == ["Math", "English", "Fizyka"]


async def test_rename_subject(study):
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.press("4")
        app.query_one("#subjects-table", DataTable).focus()
        await pilot.press("r")
        await pilot.pause()
        app.screen.query_one(Input).value = "Analiza"
        await pilot.press("enter")
        await pilot.pause()
    assert study.subjects == ["Analiza", "English"]


async def test_stats_and_heatmap_render_with_data(study):
    from learnter.core.models import Session
    study.add_session(Session("2026-12-01", "2026-12-01T10:00:00", "Math", 3600, 3600, True))
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.press("2")
        await pilot.pause()
        assert app.query_one("#stats-table", DataTable).row_count == 1
        await pilot.press("3")
        await pilot.pause()
        assert "■" in str(app.query_one("#heatmap-grid").render())


async def test_quit_during_session_can_save(study):
    clock = FakeClock()
    app = LearnterApp(study, clock=clock)
    async with app.run_test(size=SIZE) as pilot:
        app.query_one("#subject", Select).value = "Math"
        app.query_one(TimerView).action_start()
        clock.now += 120
        await app.action_quit()
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.click("#yes")
        await pilot.pause()
    assert study.sessions[0].duration_seconds == 120


async def test_read_only_log_shows_error_instead_of_crashing(tmp_path):
    path = tmp_path / "study_log.json"
    path.write_text(json.dumps({"version": 99, "subjects": ["Math"], "sessions": []}), encoding="utf-8")
    study = StudyLog(path)
    app = LearnterApp(study)
    async with app.run_test(size=SIZE) as pilot:
        assert app.save(study.add_subject, "X") is False
        await pilot.pause()
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 99
