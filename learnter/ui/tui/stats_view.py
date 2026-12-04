"""Statistics: headline numbers and time per subject."""

from __future__ import annotations

from datetime import date

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import DataTable, Label, Static

from ...core.formatting import days_pl, format_duration
from ...core.stats import sessions_by_subject, summary
from .base import View

BAR_WIDTH = 20


class StatCard(Static):
    """A small tile: a label above a big number."""

    def set(self, label: str, value: str) -> None:
        self.update(Text.assemble((label + "\n", "dim"), (value, "bold")))


class StatsView(View):
    def compose(self) -> ComposeResult:
        yield Label("Statystyki", classes="view-title")
        with Horizontal(id="cards"):
            for card_id in ("card-total", "card-today", "card-week", "card-streak"):
                yield StatCard(id=card_id, classes="card")
        yield DataTable(id="stats-table", show_cursor=False, zebra_stripes=True)
        yield Static("", id="stats-empty", classes="empty")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column("Przedmiot", key="subject")
        table.add_column("Czas", key="time")
        table.add_column("Udział", key="share")
        table.add_column("Sesje", key="sessions")
        # View.on_mount (called next by Textual, base classes too) fills the table.

    def refresh_data(self) -> None:
        log = self.study
        info = summary(log.sessions, date.today())
        self.query_one("#card-total", StatCard).set("Razem", format_duration(info.total_seconds))
        self.query_one("#card-today", StatCard).set("Dziś", format_duration(info.today_seconds))
        self.query_one("#card-week", StatCard).set("Ten tydzień", format_duration(info.week_seconds))
        self.query_one("#card-streak", StatCard).set(
            "Seria (najdłuższa)", f"{days_pl(info.current_streak)} ({info.longest_streak})")

        table = self.query_one(DataTable)
        table.clear()
        totals = log.seconds_by_subject()
        counts = sessions_by_subject(log.sessions)
        grand_total = sum(totals.values()) or 1
        longest = max(totals.values(), default=1) or 1
        for subject, seconds in sorted(totals.items(), key=lambda kv: kv[1], reverse=True):
            length = max(1, round(seconds / longest * BAR_WIDTH))
            share = Text.assemble(("█" * length, "green"), " " * (BAR_WIDTH - length),
                                  f" {seconds / grand_total * 100:3.0f}%")
            table.add_row(subject, Text(format_duration(seconds), justify="right"), share,
                          Text(str(counts.get(subject, 0)), justify="right"), key=subject)
        table.display = bool(totals)
        self.query_one("#stats-empty", Static).update(
            "" if totals else "Brak sesji. Zacznij pierwszą w widoku Timer (klawisz 1).")
