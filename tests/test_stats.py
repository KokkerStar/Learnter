from __future__ import annotations

from datetime import date

from learnter.core.formatting import format_clock, plural, sessions_pl
from learnter.core.models import Session
from learnter.core.stats import heatmap_grid, summary


def s(day, seconds, subject="Math"):
    return Session(day, f"{day}T10:00:00", subject, seconds, seconds, True)


def test_summary():
    today = date(2026, 12, 4)  # a Friday
    sessions = [s("2026-11-30", 600), s("2026-12-03", 300), s("2026-12-04", 120), s("2026-11-20", 60)]
    result = summary(sessions, today)
    assert result.total_seconds == 1080
    assert result.session_count == 4
    assert result.today_seconds == 120
    assert result.week_seconds == 1020
    assert result.current_streak == 2


def test_heatmap_grid_shape_and_future_days():
    today = date(2026, 12, 4)  # Friday
    grid = heatmap_grid({date(2026, 12, 1): 3600, date(2026, 11, 2): 60}, today, weeks=6)
    assert len(grid.cells) == 7 and all(len(row) == 6 for row in grid.cells)
    assert grid.cells[1][5] == 3            # Tue this week: 60 min
    assert grid.cells[5][5] is None         # Saturday is still in the future
    assert grid.day_at(1, 5) == date(2026, 12, 1)
    assert grid.total_seconds == 3660 and grid.active_days == 2
    assert grid.month_labels[0] == (0, 10)  # first column starts in October
    assert (1, 11) in grid.month_labels


def test_polish_plurals():
    assert [sessions_pl(n) for n in (1, 2, 5, 12, 22, 25)] == [
        "1 sesja", "2 sesje", "5 sesji", "12 sesji", "22 sesje", "25 sesji"]
    assert plural(0, "dzień", "dni", "dni") == "0 dni"


def test_format_clock():
    assert format_clock(1499.2) == "24:59"
    assert format_clock(3900) == "1:05:00"
