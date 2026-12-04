"""GitHub-style heatmap of study days, sized to the window."""

from __future__ import annotations

from datetime import date

from rich.text import Text
from textual.app import ComposeResult
from textual.events import Resize
from textual.widgets import Label, Select, Static

from ...core.formatting import days_pl, format_duration
from ...core.stats import HEATMAP_LEGEND, heatmap_grid, streaks
from .base import View

MONTHS_PL = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]
WEEKDAY_LABELS = ["Pn ", "   ", "Śr ", "   ", "Pt ", "   ", "Nd "]
# Grey for empty days, then four greens; readable on dark and light themes.
LEVEL_COLORS = ["#3a3f47", "#0e4429", "#006d32", "#26a641", "#39d353"]
LABEL_WIDTH = 3


def render_heatmap(by_day: dict[date, int], today: date, weeks: int) -> Text:
    grid = heatmap_grid(by_day, today, weeks)
    month_row = [" "] * (weeks * 2)
    for week, month in grid.month_labels:
        name, col = MONTHS_PL[month - 1], week * 2
        if col + len(name) <= len(month_row) and all(c == " " for c in month_row[max(0, col - 1):col + len(name)]):
            month_row[col:col + len(name)] = name
    text = Text(" " * LABEL_WIDTH + "".join(month_row).rstrip() + "\n", style="dim")
    for weekday, row in enumerate(grid.cells):
        text.append(WEEKDAY_LABELS[weekday], style="dim")
        for level in row:
            text.append("  " if level is None else "■ ", style="" if level is None else LEVEL_COLORS[level])
        text.append("\n")
    text.append("\n" + " " * LABEL_WIDTH + "Mniej ", style="dim")
    for color in LEVEL_COLORS:
        text.append("■ ", style=color)
    text.append(f"Więcej   ({HEATMAP_LEGEND})", style="dim")
    return text


class HeatmapView(View):
    def compose(self) -> ComposeResult:
        yield Label("Heatmapa nauki", classes="view-title")
        yield Select([], prompt="Wszystkie przedmioty", id="heat-subject")
        yield Static("", id="heatmap-grid")
        yield Static("", id="heat-info")

    def weeks_that_fit(self) -> int:
        width = self.size.width - 4 - LABEL_WIDTH
        return max(4, min(53, width // 2))

    def on_resize(self, event: Resize) -> None:
        self.refresh_data()

    def on_select_changed(self, event: Select.Changed) -> None:
        event.stop()
        self.refresh_data(update_options=False)

    def refresh_data(self, update_options: bool = True) -> None:
        log = self.study
        select = self.query_one("#heat-subject", Select)
        if update_options:
            current = select.value
            select.set_options([(s, s) for s in log.subjects])
            if current in log.subjects:
                select.value = current
        subject = None if select.value == Select.NULL else str(select.value)

        today = date.today()
        weeks = self.weeks_that_fit()
        by_day = log.seconds_by_day(subject)
        self.query_one("#heatmap-grid", Static).update(render_heatmap(by_day, today, weeks))
        grid = heatmap_grid(by_day, today, weeks)
        current, longest = streaks(by_day, today)
        self.query_one("#heat-info", Static).update(Text.assemble(
            (format_duration(grid.total_seconds), "bold"),
            f" w {days_pl(grid.active_days)} (ostatnie {weeks} tyg.)   ",
            "Obecna seria: ", (days_pl(current), "bold"), "   Najdłuższa: ", (days_pl(longest), "bold"),
        ))
