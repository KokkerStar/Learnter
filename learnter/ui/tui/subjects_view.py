"""Subjects: add, rename and remove, with time and open tasks per subject."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.widgets import Button, DataTable, Label

from ...core.formatting import format_duration
from ...core.stats import sessions_by_subject
from .base import View
from .screens import ConfirmScreen, PromptScreen


class SubjectsView(View):
    BINDINGS = [
        Binding("a", "add", "Dodaj"),
        Binding("r", "rename", "Zmień nazwę"),
        Binding("delete,d", "remove", "Usuń"),
    ]

    def compose(self) -> ComposeResult:
        yield Label("Przedmioty", classes="view-title")
        yield DataTable(id="subjects-table", cursor_type="row", zebra_stripes=True)
        with Horizontal(classes="toolbar"):
            yield Button("+ Dodaj", variant="primary", id="add")
            yield Button("Zmień nazwę", id="rename")
            yield Button("Usuń", variant="error", id="remove")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column("Przedmiot", key="subject")
        table.add_column("Czas", key="time")
        table.add_column("Sesje", key="sessions")
        table.add_column("Otwarte zadania", key="tasks")

    def refresh_data(self) -> None:
        log = self.study
        table = self.query_one(DataTable)
        row = table.cursor_row
        table.clear()
        totals = log.seconds_by_subject()
        counts = sessions_by_subject(log.sessions)
        for subject in log.subjects:
            open_tasks = sum(1 for t in log.tasks if t.subject == subject and not t.done)
            table.add_row(subject, Text(format_duration(totals.get(subject, 0)), justify="right"),
                          Text(str(counts.get(subject, 0)), justify="right"),
                          Text(str(open_tasks), justify="right"), key=subject)
        if log.subjects:
            table.move_cursor(row=min(row, len(log.subjects) - 1))

    def selected(self) -> str | None:
        table = self.query_one(DataTable)
        if not self.study.subjects or table.row_count == 0:
            return None
        return self.study.subjects[min(table.cursor_row, len(self.study.subjects) - 1)]

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        {"add": self.action_add, "rename": self.action_rename, "remove": self.action_remove}[event.button.id]()

    def action_add(self) -> None:
        def got_name(name: str | None) -> None:
            if not name:
                return
            existing = self.study.find_subject(name)
            if existing:
                self.app.notify(f"„{existing}” już jest na liście.")
                return
            suggestion = self.study.suggest_subject(name)
            if suggestion is None:
                self._add(name)
                return

            def answered(is_typo: bool | None) -> None:
                if is_typo:
                    self.app.notify(f"„{suggestion}” już jest na liście.")
                elif is_typo is False:
                    self._add(name)

            self.app.push_screen(ConfirmScreen(
                f"Czy chodziło o „{suggestion}”?", yes=f"Tak, {suggestion}", no=f"Nie, dodaj „{name}”"), answered)

        self.app.push_screen(PromptScreen("Nazwa nowego przedmiotu:", placeholder="np. Fizyka"), got_name)

    def _add(self, name: str) -> None:
        if self.app.save(self.study.add_subject, name):
            self.app.notify(f"Dodano „{' '.join(name.split())}”.")

    def action_rename(self) -> None:
        old = self.selected()
        if old is None:
            return

        def got_name(new: str | None) -> None:
            if new and new != old and self.app.save(self.study.rename_subject, old, new):
                self.app.notify(f"Zmieniono nazwę na „{' '.join(new.split())}”. Dawne sesje też.")

        self.app.push_screen(PromptScreen(f"Nowa nazwa dla „{old}”:", value=old), got_name)

    def action_remove(self) -> None:
        name = self.selected()
        if name is None:
            return

        def answered(yes: bool | None) -> None:
            if yes and self.app.save(self.study.remove_subject, name):
                self.app.notify(f"Usunięto „{name}” z listy.")

        self.app.push_screen(ConfirmScreen(
            f"Usunąć „{name}” z listy? Dawne sesje i zadania zachowają tę nazwę."), answered)
