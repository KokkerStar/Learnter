"""Pure calculations over sessions: totals, days, streaks and heatmap levels."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from .models import Session

# Heatmap levels: minutes studied on a day -> intensity level 0..4.
# A day with 0 minutes is level 0; the thresholds are the lower bounds.
HEATMAP_THRESHOLDS = [0, 30, 60, 120]   # level 1: under 30 min, 2: 30-59, 3: 60-119, 4: 120+
HEATMAP_LEGEND = "0, <30m, <1h, <2h, 2h+ dziennie"


def seconds_by_subject(sessions: Iterable[Session]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for s in sessions:
        totals[s.subject] = totals.get(s.subject, 0) + s.duration_seconds
    return totals


def sessions_by_subject(sessions: Iterable[Session]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for s in sessions:
        counts[s.subject] = counts.get(s.subject, 0) + 1
    return counts


def seconds_by_day(sessions: Iterable[Session], subject: str | None = None) -> dict[date, int]:
    totals: dict[date, int] = {}
    for s in sessions:
        if subject and s.subject != subject:
            continue
        try:
            day = date.fromisoformat(s.date)
        except ValueError:
            continue  # skip a hand-edited entry with a broken date
        totals[day] = totals.get(day, 0) + s.duration_seconds
    return totals


def heat_level(seconds: int) -> int:
    """Map a day's study time to an intensity level 0..4."""
    if seconds <= 0:
        return 0
    minutes = seconds / 60
    # Any study at all counts as level 1, even a few seconds.
    return max(1, sum(1 for threshold in HEATMAP_THRESHOLDS if minutes >= threshold))


def streaks(by_day: dict[date, int], today: date) -> tuple[int, int]:
    """(current streak, longest streak) in days with any study time."""
    days = sorted(d for d, v in by_day.items() if v > 0)
    longest = run = 0
    previous = None
    for d in days:
        run = run + 1 if previous and d - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = d
    # The current streak may end yesterday: today is not over yet.
    current = 0
    cursor = today if by_day.get(today, 0) > 0 else today - timedelta(days=1)
    while by_day.get(cursor, 0) > 0:
        current += 1
        cursor -= timedelta(days=1)
    return current, longest


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


@dataclass
class Summary:
    """Headline numbers shown in the status bar and statistics view."""
    total_seconds: int
    session_count: int
    today_seconds: int
    week_seconds: int
    current_streak: int
    longest_streak: int


def summary(sessions: list[Session], today: date) -> Summary:
    by_day = seconds_by_day(sessions)
    monday = week_start(today)
    current, longest = streaks(by_day, today)
    return Summary(
        total_seconds=sum(s.duration_seconds for s in sessions),
        session_count=len(sessions),
        today_seconds=by_day.get(today, 0),
        week_seconds=sum(v for d, v in by_day.items() if monday <= d <= today),
        current_streak=current,
        longest_streak=longest,
    )


@dataclass
class HeatmapGrid:
    """
    A GitHub-style grid: ``cells[weekday][week]`` is the day's level, or None
    for days after today. Monday is row 0, the oldest week is column 0.
    """
    first_monday: date
    weeks: int
    cells: list[list[int | None]]
    month_labels: list[tuple[int, int]]   # (week column, month number) where a month starts
    total_seconds: int
    active_days: int

    def day_at(self, weekday: int, week: int) -> date:
        return self.first_monday + timedelta(weeks=week, days=weekday)


def heatmap_grid(by_day: dict[date, int], today: date, weeks: int) -> HeatmapGrid:
    first_monday = week_start(today) - timedelta(weeks=weeks - 1)
    cells: list[list[int | None]] = []
    for weekday in range(7):
        row: list[int | None] = []
        for week in range(weeks):
            day = first_monday + timedelta(weeks=week, days=weekday)
            row.append(None if day > today else heat_level(by_day.get(day, 0)))
        cells.append(row)

    labels: list[tuple[int, int]] = []
    last_month = None
    for week in range(weeks):
        monday = first_monday + timedelta(weeks=week)
        if monday.month != last_month:
            labels.append((week, monday.month))
            last_month = monday.month

    in_range = {d: v for d, v in by_day.items() if first_monday <= d <= today}
    return HeatmapGrid(
        first_monday=first_monday,
        weeks=weeks,
        cells=cells,
        month_labels=labels,
        total_seconds=sum(in_range.values()),
        active_days=sum(1 for v in in_range.values() if v > 0),
    )
