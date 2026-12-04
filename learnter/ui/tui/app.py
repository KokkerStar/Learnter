"""
The Textual application: a sidebar with five views and a live status bar.

All data goes through ``learnter.core``; this module only draws and routes input.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.widgets import ContentSwitcher, Footer, OptionList, Static
from textual.widgets.option_list import Option

from ...core.formatting import days_pl, format_duration
from ...core.models import Task
from ...core.stats import summary
from ...core.storage import ReadOnlyLogError, StudyLog
from .heatmap_view import HeatmapView
from .screens import ConfirmScreen
from .stats_view import StatsView
from .subjects_view import SubjectsView
from .tasks_view import TasksView
from .timer_view import TimerView

VIEWS = [
    ("timer", "⏱  Timer"),
    ("stats", "📊 Statystyki"),
    ("heatmap", "▦  Heatmapa"),
    ("subjects", "📚 Przedmioty"),
    ("tasks", "✓  Zadania"),
]


class LearnterApp(App):
    TITLE = "Learnter"
    CSS_PATH = "learnter.tcss"
    BINDINGS = [
        Binding("1", "show('timer')", "Timer", show=False),
        Binding("2", "show('stats')", "Statystyki", show=False),
        Binding("3", "show('heatmap')", "Heatmapa", show=False),
        Binding("4", "show('subjects')", "Przedmioty", show=False),
        Binding("5", "show('tasks')", "Zadania", show=False),
        Binding("q", "quit", "Wyjście"),
        Binding("ctrl+q", "quit", "Wyjście", show=False, priority=True),
        Binding("question_mark", "toggle_help", "Pomoc"),
    ]

    def __init__(self, study: StudyLog, clock: Callable[[], float] | None = None):
        super().__init__()
        # Not called `log`: App.log is Textual's own logger.
        self.study = study
        self._clock = clock

    def compose(self) -> ComposeResult:
        yield Static("", id="status")
        with Horizontal(id="body"):
            yield OptionList(*(Option(label, id=key) for key, label in VIEWS), id="nav")
            with ContentSwitcher(initial="timer", id="views"):
                yield TimerView(clock=self._clock, id="timer")
                yield StatsView(id="stats")
                yield HeatmapView(id="heatmap")
                yield SubjectsView(id="subjects")
                yield TasksView(id="tasks")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#nav", OptionList).highlighted = 0
        self.update_status()
        if self.study.warning:
            self.notify(self.study.warning, severity="warning", timeout=12)

    # -- navigation --------------------------------------------------------- #

    @property
    def current_view(self) -> str:
        return self.query_one("#views", ContentSwitcher).current or "timer"

    def action_show(self, view: str) -> None:
        self.query_one("#views", ContentSwitcher).current = view
        nav = self.query_one("#nav", OptionList)
        nav.highlighted = [key for key, _ in VIEWS].index(view)

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if event.option_list.id == "nav" and event.option.id:
            self.query_one("#views", ContentSwitcher).current = event.option.id

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        # Enter on the menu moves focus into the view.
        if event.option_list.id == "nav" and event.option.id:
            self.query_one(f"#{event.option.id}").focus_next()  # first focusable widget of the view

    def start_task(self, task: Task) -> None:
        self.action_show("timer")
        self.query_one(TimerView).prefill(task.subject, task.id)

    def action_toggle_help(self) -> None:
        if self.screen.query("HelpPanel"):
            self.action_hide_help_panel()
        else:
            self.action_show_help_panel()

    # -- data --------------------------------------------------------------- #

    def save(self, fn: Callable, *args) -> bool:
        """Run a change on the study log and redraw; report a failed save instead of crashing."""
        try:
            fn(*args)
        except ReadOnlyLogError as error:
            self.notify(str(error), severity="error", timeout=10)
            return False
        except ValueError as error:
            self.notify(str(error), severity="error")
            return False
        except OSError as error:
            self.notify(f"Nie udało się zapisać {self.study.path.name}: {error}", severity="error", timeout=10)
            return False
        finally:
            self.data_changed()
        return True

    def data_changed(self) -> None:
        for view in (StatsView, HeatmapView, SubjectsView, TasksView, TimerView):
            for widget in self.query(view):
                widget.refresh_data()
        self.update_status()

    def update_status(self) -> None:
        info = summary(self.study.sessions, date.today())
        parts = [
            "[b]🌲 Learnter[/b]",
            f"Dziś [b]{format_duration(info.today_seconds)}[/b]",
            f"Tydzień [b]{format_duration(info.week_seconds)}[/b]",
            f"Seria [b]{days_pl(info.current_streak)}[/b]",
        ]
        running = self.query_one(TimerView).status_text() if self.is_mounted else None
        if running:
            parts.append(f"[reverse] {running} [/reverse]")
        if self.study.read_only:
            parts.append("[red]tylko odczyt[/red]")
        self.query_one("#status", Static).update("  ·  ".join(parts))

    # -- leaving ------------------------------------------------------------ #

    async def action_quit(self) -> None:
        timer = self.query_one(TimerView)
        if not timer.running:
            self.exit()
            return

        def answered(save: bool | None) -> None:
            if save is None:
                return
            timer.stop_for_quit(save)
            self.exit()

        self.push_screen(ConfirmScreen("Sesja trwa. Zapisać dotychczasowy czas przed wyjściem?",
                                       yes="Zapisz i wyjdź", no="Wyjdź bez zapisu"), answered)
