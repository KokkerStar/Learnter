"""The focus timer: pick a subject (and task), set the length, grow a tree."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Horizontal, Vertical
from textual.widgets import Button, Digits, Input, Label, ProgressBar, Select, Static

from ...core.formatting import format_clock, format_due_text, format_duration, parse_minutes
from ...core.models import DEFAULT_MINUTES, MAX_MINUTES, MIN_SAVED_SECONDS, Session
from ...core.timer import FocusTimer, tree_stage
from .base import View
from .screens import ConfirmScreen

TREE_ART = {
    ".": "\n\n\n  .",
    ",": "\n\n\n  ,",
    "ɩ": "\n\n  ɩ\n  │",
    "ψ": "\n  ψ\n \\│/\n  │",
    "🌲": "  ▲\n ▲▲▲\n▲▲▲▲▲\n  █",
}


class TimerView(View):
    BINDINGS = [
        Binding("s", "start", "Start"),
        Binding("p", "pause", "Pauza"),
        Binding("x", "stop", "Przerwij"),
    ]

    def __init__(self, clock: Callable[[], float] | None = None, **kwargs):
        super().__init__(**kwargs)
        self._clock = clock
        self.timer: FocusTimer | None = None
        self._ticker = None
        self._started_at: datetime | None = None
        self._subject = ""
        self._task_id: int | None = None

    # -- layout ------------------------------------------------------------- #

    def compose(self) -> ComposeResult:
        yield Label("Sesja nauki", classes="view-title")
        with Horizontal(id="timer-form"):
            with Vertical(classes="field"):
                yield Label("Przedmiot")
                yield Select([], prompt="Wybierz przedmiot", id="subject")
            with Vertical(classes="field narrow"):
                yield Label("Minuty")
                yield Input(str(DEFAULT_MINUTES), placeholder="np. 45, 1h30", id="minutes")
            with Vertical(classes="field"):
                yield Label("Zadanie (opcjonalnie)")
                yield Select([], prompt="Bez zadania", id="task")
        with Center():
            yield Static(TREE_ART["."], id="tree")
        with Center():
            yield Digits(format_clock(DEFAULT_MINUTES * 60), id="clock")
        with Center():
            yield ProgressBar(total=100, show_eta=False, id="progress")
        with Center():
            yield Static("Wybierz przedmiot i naciśnij Start.", id="timer-info")
        with Horizontal(id="timer-buttons"):
            yield Button("▶ Start", variant="success", id="start")
            yield Button("⏸ Pauza", id="pause", disabled=True)
            yield Button("■ Przerwij", variant="error", id="stop", disabled=True)

    def refresh_data(self) -> None:
        log = self.study
        subject_select = self.query_one("#subject", Select)
        current = subject_select.value
        subject_select.set_options([(s, s) for s in log.subjects])
        if current in log.subjects:
            subject_select.value = current

        task_select = self.query_one("#task", Select)
        current_task = task_select.value
        open_tasks = log.open_tasks()
        today = date.today()
        task_select.set_options([
            (t.title + (f"  [{t.subject}]" if t.subject else "")
             + (f"  · {format_due_text(t.due, today)}" if t.due else ""), t.id)
            for t in open_tasks
        ])
        if any(t.id == current_task for t in open_tasks):
            task_select.value = current_task

    # -- state helpers ------------------------------------------------------ #

    @property
    def running(self) -> bool:
        return self.timer is not None

    def prefill(self, subject: str | None, task_id: int | None) -> None:
        """Called from the tasks view: study this task now."""
        if self.running:
            self.app.notify("Najpierw zakończ trwającą sesję.", severity="warning")
            return
        self.refresh_data()
        if task_id is not None:
            self.query_one("#task", Select).value = task_id
        if subject:
            self.query_one("#subject", Select).value = subject
        self.query_one("#start", Button).focus()

    def on_select_changed(self, event: Select.Changed) -> None:
        # Picking a task with a subject also picks that subject.
        if event.select.id == "task" and event.value != Select.NULL:
            task = self.study.find_task(event.value)
            if task and task.subject and task.subject in self.study.subjects:
                self.query_one("#subject", Select).value = task.subject

    def _set_running_ui(self, running: bool) -> None:
        for selector in ("#subject", "#minutes", "#task", "#start"):
            self.query_one(selector).disabled = running
        self.query_one("#pause", Button).disabled = not running
        self.query_one("#stop", Button).disabled = not running

    # -- actions ------------------------------------------------------------ #

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        {"start": self.action_start, "pause": self.action_pause, "stop": self.action_stop}[event.button.id]()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.action_start()

    def action_start(self) -> None:
        if self.running:
            return
        subject = self.query_one("#subject", Select).value
        if subject == Select.NULL:
            self.app.notify("Wybierz przedmiot.", severity="warning")
            self.query_one("#subject", Select).focus()
            return
        text = self.query_one("#minutes", Input).value
        minutes = parse_minutes(text) if text.strip() else DEFAULT_MINUTES
        if minutes is None:
            self.app.notify("Nie rozumiem czasu. Spróbuj 25, 45m, 1h albo 1:30.", severity="error")
            return
        if not 1 <= minutes <= MAX_MINUTES:
            self.app.notify(f"Wybierz od 1 do {MAX_MINUTES} minut.", severity="error")
            return

        task = self.query_one("#task", Select).value
        self._subject = str(subject)
        self._task_id = None if task == Select.NULL else int(task)
        self.timer = FocusTimer(int(minutes * 60), **({"clock": self._clock} if self._clock else {}))
        self.timer.start()
        self._started_at = datetime.now()
        self._set_running_ui(True)
        self.query_one("#pause", Button).focus()
        self._ticker = self.set_interval(0.25, self._tick)
        self._tick()

    def action_pause(self) -> None:
        if not self.running:
            return
        self.timer.toggle_pause()
        self.query_one("#pause", Button).label = "▶ Wznów" if self.timer.paused else "⏸ Pauza"
        self._tick()

    def action_stop(self) -> None:
        if not self.running:
            return
        self.timer.pause()
        studied = int(self.timer.elapsed)
        if studied < MIN_SAVED_SECONDS:
            self._reset()
            self.app.notify("Mniej niż minuta, więc nic nie zapisano.")
            return

        def answered(save: bool | None) -> None:
            if save is None:  # Esc: back to the (paused) session
                return
            if save:
                self._save(studied, completed=False)
            else:
                self.app.notify("Nie zapisano.")
            self._reset()

        self.app.push_screen(ConfirmScreen(f"Przerwano po {format_duration(studied)}. Zapisać ten czas?"), answered)

    def stop_for_quit(self, save: bool) -> None:
        """The app is closing during a session."""
        if not self.running:
            return
        studied = int(self.timer.elapsed)
        if save and studied >= MIN_SAVED_SECONDS:
            self._save(studied, completed=False)
        self._reset()

    # -- ticking and saving ------------------------------------------------- #

    def _tick(self) -> None:
        timer = self.timer
        if timer is None:
            return
        self.query_one("#clock", Digits).update(format_clock(timer.remaining + 0.999))
        self.query_one("#progress", ProgressBar).update(progress=timer.progress * 100)
        self.query_one("#tree", Static).update(TREE_ART[tree_stage(timer.progress)])
        state = "pauza" if timer.paused else "skupienie"
        self.query_one("#timer-info", Static).update(f"{self._subject} · {state}")
        self.app.update_status()
        if timer.finished:
            studied = timer.total_seconds
            self._save(studied, completed=True)
            self._reset(keep_tree=True)
            self.app.bell()
            self.query_one("#timer-info", Static).update(
                f"🌳 Gotowe! {format_duration(studied)} – {self._subject}. Twoje drzewo urosło.")
            self._offer_task_done()

    def _save(self, studied: int, completed: bool) -> None:
        started = self._started_at or datetime.now()
        session = Session(
            date=started.date().isoformat(),
            start=started.isoformat(timespec="seconds"),
            subject=self._subject,
            duration_seconds=studied,
            planned_seconds=self.timer.total_seconds,
            completed=completed,
            task_id=self._task_id,
        )
        if self.app.save(self.study.add_session, session):
            self.app.notify(f"Zapisano {format_duration(studied)} – {self._subject}.")

    def _offer_task_done(self) -> None:
        task = self.study.find_task(self._task_id) if self._task_id is not None else None
        if task is None or task.done:
            return

        def answered(done: bool | None) -> None:
            if done:
                self.app.save(self.study.complete_task, task.id)

        self.app.push_screen(ConfirmScreen(f"Oznaczyć zadanie „{task.title}” jako zrobione?"), answered)

    def _reset(self, keep_tree: bool = False) -> None:
        if self._ticker is not None:
            self._ticker.stop()
            self._ticker = None
        planned = self.timer.total_seconds if self.timer else DEFAULT_MINUTES * 60
        self.timer = None
        self._set_running_ui(False)
        self.query_one("#pause", Button).label = "⏸ Pauza"
        self.query_one("#clock", Digits).update(format_clock(planned))
        self.query_one("#progress", ProgressBar).update(progress=0)
        if not keep_tree:
            self.query_one("#tree", Static).update(TREE_ART["."])
            self.query_one("#timer-info", Static).update("Wybierz przedmiot i naciśnij Start.")
        self.app.data_changed()

    def status_text(self) -> str | None:
        if self.timer is None:
            return None
        icon = "⏸" if self.timer.paused else "⏱"
        return f"{icon} {format_clock(self.timer.remaining + 0.999)} {self._subject}"
