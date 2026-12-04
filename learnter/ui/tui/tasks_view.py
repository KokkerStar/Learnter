"""Tasks: a to-do list with subjects, due dates and time spent on each task."""

from __future__ import annotations

from datetime import date

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.widgets import DataTable, Input, Label, Select, Static

from ...core.formatting import format_due_text, format_duration, parse_due
from ...core.models import Task
from .base import View
from .screens import ConfirmScreen


class TasksView(View):
    BINDINGS = [
        Binding("space", "toggle_done", "Zrobione"),
        Binding("u", "study", "Ucz się"),
        Binding("delete,d", "remove", "Usuń"),
        Binding("n", "focus_new", "Nowe"),
    ]

    def compose(self) -> ComposeResult:
        yield Label("Zadania", classes="view-title")
        with Horizontal(id="task-form"):
            yield Input(placeholder="Nowe zadanie… (Enter dodaje)", id="task-title")
            yield Select([], prompt="Bez przedmiotu", id="task-subject")
            yield Input(placeholder="Termin, np. jutro", id="task-due")
        yield DataTable(id="tasks-table", cursor_type="row", zebra_stripes=True)
        yield Static("", id="tasks-empty", classes="empty")
        yield Static("[dim]Spacja: zrobione · u / Enter: ucz się · d: usuń · n: nowe zadanie[/]", classes="hint")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column(" ", key="done")
        table.add_column("Zadanie", key="title")
        table.add_column("Przedmiot", key="subject")
        table.add_column("Termin", key="due")
        table.add_column("Czas", key="time")

    def ordered_tasks(self) -> list[Task]:
        """Open tasks by due date (as in the CLI), then finished ones, newest first."""
        return self.study.open_tasks() + self.study.done_tasks()

    def refresh_data(self) -> None:
        log = self.study
        select = self.query_one("#task-subject", Select)
        current = select.value
        select.set_options([(s, s) for s in log.subjects])
        if current in log.subjects:
            select.value = current

        table = self.query_one(DataTable)
        row = table.cursor_row
        table.clear()
        tasks = self.ordered_tasks()
        spent = log.seconds_by_task()
        today = date.today()
        for task in tasks:
            due = format_due_text(task.due, today) if task.due else "–"
            due_style = "dim" if task.done or not task.due else ("red" if due.startswith("po terminie") else "")
            table.add_row(
                Text("✓", style="green") if task.done else Text("·", style="dim"),
                Text(task.title, style="dim strike" if task.done else ""),
                Text(task.subject or "–", style="dim"),
                Text(due, style=due_style),
                Text(format_duration(spent.get(task.id, 0)), justify="right"),
                key=str(task.id),
            )
        if tasks:
            table.move_cursor(row=min(row, len(tasks) - 1))
        table.display = bool(tasks)
        self.query_one("#tasks-empty", Static).update(
            "" if tasks else "Brak zadań. Wpisz pierwsze powyżej i naciśnij Enter.")

    def selected(self) -> Task | None:
        tasks = self.ordered_tasks()
        if not tasks:
            return None
        return tasks[min(self.query_one(DataTable).cursor_row, len(tasks) - 1)]

    # -- actions ------------------------------------------------------------ #

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Enter in the title or the due field adds the task."""
        event.stop()
        title_input = self.query_one("#task-title", Input)
        due_input = self.query_one("#task-due", Input)
        title = title_input.value.strip()
        if not title:
            title_input.focus()
            return
        due = None
        if due_input.value.strip():
            due = parse_due(due_input.value, date.today())
            if due is None:
                self.app.notify("Nie rozumiem terminu. Spróbuj 10.12, jutro albo +3.", severity="error")
                due_input.focus()
                return
        subject = self.query_one("#task-subject", Select).value
        subject = None if subject == Select.NULL else str(subject)
        if self.app.save(self.study.add_task, title, subject, due):
            title_input.value = ""
            due_input.value = ""
            title_input.focus()
            self.app.notify("Dodano zadanie.")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self.action_study()

    def action_focus_new(self) -> None:
        self.query_one("#task-title", Input).focus()

    def action_toggle_done(self) -> None:
        task = self.selected()
        if task is None:
            return
        if task.done:
            self.app.save(self.study.reopen_task, task.id)
        elif self.app.save(self.study.complete_task, task.id):
            self.app.notify(f"Zrobione: „{task.title}”. Brawo!")

    def action_study(self) -> None:
        task = self.selected()
        if task is None:
            return
        if task.done:
            self.app.notify("To zadanie jest już zrobione.", severity="warning")
            return
        self.app.start_task(task)

    def action_remove(self) -> None:
        task = self.selected()
        if task is None:
            return

        def answered(yes: bool | None) -> None:
            if yes and self.app.save(self.study.delete_task, task.id):
                self.app.notify("Usunięto zadanie. Sesje nauki zostały zachowane.")

        self.app.push_screen(ConfirmScreen(f"Usunąć zadanie „{task.title}”? Sesje nauki zostaną zachowane."),
                             answered)
