#!/usr/bin/env python3
"""
Learnter: konsolowy minutnik do nauki w stylu Forest.

Wybierz przedmiot, uruchom odliczanie i skup się. Każda zakończona sesja
trafia do ``study_log.json`` (data, przedmiot, czas trwania). Potem możesz
zobaczyć łączny czas na przedmiot i mapę dni nauki w stylu GitHuba.

Program korzysta tylko z biblioteki standardowej Pythona, nic nie trzeba instalować:

    python learnter.py
"""

from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import sys
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #

DATA_FILE = Path(__file__).with_name("study_log.json")
DATA_VERSION = 2                # 2 added tasks; version 1 files still load
DEFAULT_SUBJECTS = [            # subjects offered on first start; users can add their own
    "Analiza Matematyczna",
    "Logika Matematyczna",
    "Informatyka i Programowanie w Języku Python",
    "Fizyka",
    "Język Angielski",
]
DEFAULT_MINUTES = 25            # a classic Pomodoro
MAX_MINUTES = 12 * 60           # sanity limit for one session
MIN_SAVED_SECONDS = 60          # interrupted sessions shorter than this are dropped

# Heatmap levels: minutes studied on a day -> intensity level 0..4.
# A day with 0 minutes is level 0; the thresholds are the lower bounds.
HEATMAP_THRESHOLDS = [0, 30, 60, 120]   # level 1: under 30 min, 2: 30-59, 3: 60-119, 4: 120+
HEATMAP_COLORS = [236, 22, 28, 34, 46]  # 256-colour codes, dark grey to bright green
HEATMAP_PLAIN = ["·", "░", "▒", "▓", "█"]  # used when colours are off

# Polish labels, fixed here so the output does not depend on the system locale.
MONTHS_PL = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]
WEEKDAYS_PL = ["Pn", "", "Śr", "", "Pt", "", "Nd"]


# --------------------------------------------------------------------------- #
# Small terminal helpers
# --------------------------------------------------------------------------- #

# Box and block characters need UTF-8 even when output is piped on Windows.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def enable_ansi() -> bool:
    """Turn on ANSI colour codes where possible and say whether to use them."""
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return False
    if os.name == "nt":
        # Calling `os.system("")` once switches the Windows console into
        # VT mode, so escape codes are rendered instead of printed.
        os.system("")
    return True


USE_COLOR = enable_ansi()


def color(text: str, code: str) -> str:
    """Wrap text in an ANSI SGR code (only when colours are enabled)."""
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def bold(text: str) -> str:
    return color(text, "1")


def dim(text: str) -> str:
    return color(text, "2")


def green(text: str) -> str:
    return color(text, "32")


def red(text: str) -> str:
    return color(text, "31")


def plural(count: int, one: str, few: str, many: str) -> str:
    """
    Polish plural: plural(n, "sesja", "sesje", "sesji").

    1 -> one ("1 sesja"); 2-4, 22-24, 32-34... -> few ("3 sesje");
    everything else, including 0 and 12-14 -> many ("5 sesji", "12 sesji").
    """
    if count == 1:
        word = one
    elif count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        word = few
    else:
        word = many
    return f"{count} {word}"


def format_duration(seconds: float) -> str:
    """1h 05m / 25m / 40s: a short human readable duration."""
    seconds = int(round(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m"
    return f"{secs}s"


def ask(prompt: str) -> str:
    """input() that treats Ctrl+D / closed stdin like an empty answer."""
    try:
        return input(prompt).strip()
    except EOFError:
        print()
        return ""


def confirm(prompt: str, default: bool = True) -> bool:
    """Ask a yes/no question; Enter picks the default."""
    hint = "[T/n]" if default else "[t/N]"
    while True:
        answer = ask(f"{prompt} {hint} ").lower()
        if not answer:
            return default
        if answer in ("y", "yes", "t", "tak"):
            return True
        if answer in ("n", "no", "nie"):
            return False
        print(red("  Odpowiedz t (tak) lub n (nie)."))


def parse_minutes(text: str) -> float | None:
    """
    Turn a duration typed by the user into minutes.

    Accepted forms: "25", "25m", "1h", "1h30", "1h 30m", "1:30", "90 min".
    Returns None when the text cannot be understood.
    """
    text = text.strip().lower().replace(",", ".")
    if not text:
        return None
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return float(text)
    match = re.fullmatch(r"(\d+):(\d{1,2})", text)
    if match:
        return int(match[1]) * 60 + int(match[2])
    match = re.fullmatch(r"(?:(\d+(?:\.\d+)?)\s*h)?\s*(?:(\d+(?:\.\d+)?)\s*(?:m|min)?)?", text)
    if match and (match[1] or match[2]):
        return float(match[1] or 0) * 60 + float(match[2] or 0)
    return None


RELATIVE_DAYS = {"dziś": 0, "dzis": 0, "dzisiaj": 0, "jutro": 1, "pojutrze": 2}


def parse_due(text: str, today: date) -> date | None:
    """
    Turn a due date typed by the user into a date.

    Accepted forms: "2026-12-10", "10.12", "10.12.2026", "dziś"/"dzisiaj",
    "jutro", "pojutrze" and "+3" (in 3 days). A day and month without a year
    means the next such day from today. Returns None for anything else,
    including impossible dates such as 31.02.
    """
    text = text.strip().lower()
    try:
        if text in RELATIVE_DAYS:
            return today + timedelta(days=RELATIVE_DAYS[text])
        if match := re.fullmatch(r"\+(\d{1,4})", text):
            return today + timedelta(days=int(match[1]))
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return date.fromisoformat(text)
        if match := re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text):
            return date(int(match[3]), int(match[2]), int(match[1]))
        if match := re.fullmatch(r"(\d{1,2})\.(\d{1,2})", text):
            day, month = int(match[1]), int(match[2])
            due = date(today.year, month, day)
            return due if due >= today else date(today.year + 1, month, day)
    except ValueError:
        return None  # impossible date, e.g. 31.02
    return None


def format_due(due: date, today: date) -> str:
    """'dziś', 'jutro', 'za 5 dni' or 'po terminie 2 dni'."""
    days = (due - today).days
    if days == 0:
        return "dziś"
    if days == 1:
        return "jutro"
    if days > 1:
        return f"za {plural(days, 'dzień', 'dni', 'dni')}"
    return f"po terminie {plural(-days, 'dzień', 'dni', 'dni')}"


# --------------------------------------------------------------------------- #
# Data model and storage
# --------------------------------------------------------------------------- #

@dataclass
class Session:
    """One study session as stored in the JSON file."""
    date: str                # local day the session started, "YYYY-MM-DD"
    start: str               # local start time, ISO format "YYYY-MM-DDTHH:MM:SS"
    subject: str
    duration_seconds: int    # time actually studied
    planned_seconds: int     # length of the countdown that was set
    completed: bool          # True when the countdown reached zero
    task_id: int | None = None  # study task this session was for, if any


@dataclass
class Task:
    """One study task (for example "Rozdział 3"), optionally tied to a subject."""
    id: int                  # never reused, so old sessions keep pointing at the right task
    title: str
    subject: str | None = None
    due: str | None = None   # due date "YYYY-MM-DD"
    done: bool = False
    created: str = ""        # local time it was added, ISO "YYYY-MM-DDTHH:MM:SS"
    done_at: str | None = None


class StudyLog:
    """Loads, holds and saves subjects and sessions (``study_log.json``)."""

    def __init__(self, path: Path = DATA_FILE):
        self.path = path
        self.subjects: list[str] = []
        self.sessions: list[Session] = []
        self.tasks: list[Task] = []
        self.next_task_id = 1   # ids are never reused, even after a task is deleted
        self.load()

    # -- persistence -------------------------------------------------------- #

    def load(self) -> None:
        """Read the file. A missing file starts fresh; a broken one is backed up."""
        if not self.path.exists():
            self.subjects = list(DEFAULT_SUBJECTS)
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self.subjects = [str(s) for s in raw.get("subjects", [])]
            self.sessions = [self._session_from_dict(item) for item in raw.get("sessions", [])]
            self.tasks = self._tasks_from_raw(raw.get("tasks", []))
            stored_next = raw.get("next_task_id", 1)
            self.next_task_id = stored_next if isinstance(stored_next, int) else 1
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as error:
            backup = self.path.with_suffix(f".broken-{datetime.now():%Y%m%d-%H%M%S}.json")
            try:
                self.path.replace(backup)
                where = f"Plik przeniesiono do {backup.name}"
            except OSError:
                where = "Nie udało się go przenieść"
            print(red(f"! Nie udało się odczytać {self.path.name} ({error}). {where}; zaczynam od nowa."))
            self.subjects = list(DEFAULT_SUBJECTS)
            self.sessions = []
            self.tasks = []
            self.next_task_id = 1
        # Subjects used in sessions but missing from the list are added back.
        for session in self.sessions:
            if self.find_subject(session.subject) is None:
                self.subjects.append(session.subject)

    @staticmethod
    def _session_from_dict(item: dict) -> Session:
        """Build a Session, tolerating older or hand-edited entries."""
        start = str(item.get("start") or f"{item['date']}T00:00:00")
        duration = int(item["duration_seconds"])
        return Session(
            date=str(item.get("date") or start[:10]),
            start=start,
            subject=str(item["subject"]),
            duration_seconds=duration,
            planned_seconds=int(item.get("planned_seconds", duration)),
            completed=bool(item.get("completed", True)),
            task_id=None if item.get("task_id") is None else int(item["task_id"]),
        )

    @staticmethod
    def _task_from_dict(item: dict) -> Task:
        """Build a Task. Raises KeyError/ValueError/TypeError for a broken entry."""
        title = " ".join(str(item["title"]).split())
        if not title:
            raise ValueError("empty task title")
        subject, due, done_at = item.get("subject"), item.get("due"), item.get("done_at")
        return Task(
            id=int(item["id"]),
            title=title,
            subject=None if subject is None else str(subject),
            due=None if due is None else str(due),
            done=bool(item.get("done", False)),
            created=str(item.get("created") or ""),
            done_at=None if done_at is None else str(done_at),
        )

    def _tasks_from_raw(self, raw_tasks: object) -> list[Task]:
        """
        Read the task list, skipping broken entries one by one, so a single
        hand-edited task never sends the whole log to a .broken backup.
        """
        if not isinstance(raw_tasks, list):
            raw_tasks = []
        tasks, skipped = [], 0
        for item in raw_tasks:
            try:
                tasks.append(self._task_from_dict(item))
            except (KeyError, ValueError, TypeError, AttributeError):
                skipped += 1
        if skipped:
            print(red(f"! Pominięto {plural(skipped, 'uszkodzone zadanie', 'uszkodzone zadania', 'uszkodzonych zadań')}"
                      f" w {self.path.name}."))
        return tasks

    def save(self) -> None:
        """Write atomically: a crash mid-write never leaves a half-written file."""
        data = {
            "version": DATA_VERSION,
            "subjects": self.subjects,
            "sessions": [asdict(s) for s in self.sessions],
            "tasks": [asdict(t) for t in self.tasks],
            "next_task_id": self.next_task_id,
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    # -- subjects ----------------------------------------------------------- #

    def find_subject(self, name: str) -> str | None:
        """Return the stored subject matching ``name`` regardless of case."""
        wanted = name.strip().casefold()
        return next((s for s in self.subjects if s.casefold() == wanted), None)

    def add_subject(self, name: str) -> str:
        name = " ".join(name.split())  # collapse stray spaces
        existing = self.find_subject(name)
        if existing:
            return existing
        self.subjects.append(name)
        self.save()
        return name

    def remove_subject(self, name: str) -> None:
        """Remove from the pick list. Past sessions keep their subject name."""
        self.subjects = [s for s in self.subjects if s != name]
        self.save()

    # -- tasks -------------------------------------------------------------- #

    def _next_task_id(self) -> int:
        """
        A fresh id: past the stored counter and past any id still in use by a
        task or by a session (the file may have been edited by hand).
        """
        used = [t.id for t in self.tasks]
        used += [s.task_id for s in self.sessions if s.task_id is not None]
        return max(self.next_task_id, max(used, default=0) + 1)

    def add_task(self, title: str, subject: str | None = None, due: date | None = None) -> Task:
        """Add an open task and save. Raises ValueError for an empty title."""
        title = " ".join(title.split())
        if not title:
            raise ValueError("task title must not be empty")
        task = Task(
            id=self._next_task_id(),
            title=title,
            subject=subject,
            due=due.isoformat() if due else None,
            created=datetime.now().isoformat(timespec="seconds"),
        )
        self.tasks.append(task)
        self.next_task_id = task.id + 1
        self.save()
        return task

    def find_task(self, task_id: int) -> Task | None:
        return next((t for t in self.tasks if t.id == task_id), None)

    def complete_task(self, task_id: int, when: datetime | None = None) -> Task:
        """Mark a task done and save. Raises KeyError for an unknown id."""
        task = self.find_task(task_id)
        if task is None:
            raise KeyError(task_id)
        task.done = True
        task.done_at = (when or datetime.now()).isoformat(timespec="seconds")
        self.save()
        return task

    def delete_task(self, task_id: int) -> None:
        """Remove a task and save. Its sessions stay and still count for the subject."""
        self.tasks = [t for t in self.tasks if t.id != task_id]
        self.save()

    def open_tasks(self, subject: str | None = None) -> list[Task]:
        """Open tasks, soonest due date first, then tasks without a date in the order added."""
        wanted = subject.casefold() if subject else None
        tasks = [t for t in self.tasks
                 if not t.done and (wanted is None or (t.subject or "").casefold() == wanted)]
        return sorted(tasks, key=lambda t: (t.due is None, t.due or "", t.id))

    def seconds_by_task(self) -> dict[int, int]:
        totals: dict[int, int] = {}
        for s in self.sessions:
            if s.task_id is not None:
                totals[s.task_id] = totals.get(s.task_id, 0) + s.duration_seconds
        return totals

    # -- sessions ----------------------------------------------------------- #

    def add_session(self, session: Session) -> None:
        self.sessions.append(session)
        self.save()

    def seconds_by_subject(self) -> dict[str, int]:
        totals: dict[str, int] = {}
        for s in self.sessions:
            totals[s.subject] = totals.get(s.subject, 0) + s.duration_seconds
        return totals

    def seconds_by_day(self, subject: str | None = None) -> dict[date, int]:
        totals: dict[date, int] = {}
        for s in self.sessions:
            if subject and s.subject != subject:
                continue
            try:
                day = date.fromisoformat(s.date)
            except ValueError:
                continue  # skip a hand-edited entry with a broken date
            totals[day] = totals.get(day, 0) + s.duration_seconds
        return totals


# --------------------------------------------------------------------------- #
# Choosing a subject
# --------------------------------------------------------------------------- #

def choose_subject(log: StudyLog, allow_all: bool = False) -> str | None:
    """
    Let the user pick a subject by number or by name, or type a new one.

    Typos are caught with a "did you mean" suggestion. Returns None when the
    user cancels (empty input). With ``allow_all`` a "0" means all subjects
    and returns the empty string.
    """
    while True:
        print()
        if allow_all:
            print(f"  {bold('0')}  Wszystkie przedmioty")
        for number, subject in enumerate(log.subjects, start=1):
            print(f"  {bold(str(number))}  {subject}")
        hint = "numer lub nazwa" + ("" if allow_all else " albo nowy przedmiot")
        answer = ask(f"\nPrzedmiot ({hint}; Enter, aby anulować): ")
        if not answer:
            return None

        if answer.isdigit():
            index = int(answer)
            if allow_all and index == 0:
                return ""
            if 1 <= index <= len(log.subjects):
                return log.subjects[index - 1]
            print(red(f"  Nie ma przedmiotu o numerze {index}."))
            continue

        existing = log.find_subject(answer)
        if existing:
            return existing

        suggestion = difflib.get_close_matches(
            answer.casefold(), [s.casefold() for s in log.subjects], n=1, cutoff=0.6
        )
        if suggestion:
            match = log.find_subject(suggestion[0])
            if confirm(f"  Czy chodziło o {bold(match)}?"):
                return match
        if allow_all:
            print(red(f"  Nie ma przedmiotu '{answer}'."))
            continue
        if confirm(f"  Dodać '{answer}' jako nowy przedmiot?"):
            return log.add_subject(answer)


# --------------------------------------------------------------------------- #
# The timer
# --------------------------------------------------------------------------- #

def ask_minutes() -> float | None:
    """Ask for the session length; Enter takes the default."""
    while True:
        answer = ask(f"Ile minut nauki (Enter = {DEFAULT_MINUTES}, np. 45, 1h30): ")
        if not answer:
            return DEFAULT_MINUTES
        if answer.lower() in ("q", "quit", "cancel", "w", "wyjdź", "anuluj"):
            return None
        minutes = parse_minutes(answer)
        if minutes is None:
            print(red("  Nie rozumiem. Spróbuj 25, 45m, 1h albo 1:30."))
        elif not 1 <= minutes <= MAX_MINUTES:
            print(red(f"  Podaj od 1 do {MAX_MINUTES} minut."))
        else:
            return minutes


def tree_stage(progress: float) -> str:
    """A tiny growing plant, Forest style."""
    stages = [".", ",", "ɩ", "ψ", "🌲"] if USE_COLOR else [".", ",", "i", "Y", "T"]
    return stages[min(int(progress * len(stages)), len(stages) - 1)]


def run_countdown(subject: str, total_seconds: int) -> tuple[int, bool]:
    """
    Show a live countdown. Ctrl+C stops early.

    Returns (seconds studied, whether the countdown finished).
    """
    print(f"\nNauka: {bold(subject)}, {format_duration(total_seconds)}. "
          f"{dim('Ctrl+C przerywa sesję.')}\n")
    start = time.monotonic()
    bar_width = 30
    try:
        while True:
            elapsed = time.monotonic() - start
            remaining = max(0.0, total_seconds - elapsed)
            progress = min(1.0, elapsed / total_seconds)
            filled = int(progress * bar_width)
            bar = green("█" * filled) + dim("░" * (bar_width - filled))
            mins, secs = divmod(int(remaining + 0.999), 60)
            hours, mins = divmod(mins, 60)
            clock = f"{hours}:{mins:02d}:{secs:02d}" if hours else f"{mins:02d}:{secs:02d}"
            line = f"  {tree_stage(progress)}  {bold(clock)}  {bar} {int(progress * 100):3d}%"
            sys.stdout.write("\r" + line + "   ")
            sys.stdout.flush()
            if remaining <= 0:
                break
            # Sleep until the next whole second so the clock ticks evenly.
            time.sleep(min(remaining, 1 - (elapsed % 1) or 1))
    except KeyboardInterrupt:
        elapsed = time.monotonic() - start
        print()
        return int(elapsed), False
    print("\a")  # terminal bell
    return total_seconds, True


def start_session(log: StudyLog) -> None:
    """Pick subject and length, run the timer and save the result."""
    subject = choose_subject(log)
    if subject is None:
        return
    task = choose_task(log, subject)
    minutes = ask_minutes()
    if minutes is None:
        return
    planned = int(minutes * 60)
    started = datetime.now()
    studied, completed = run_countdown(subject, planned)

    if completed:
        print(green(f"🌳 Gotowe! {format_duration(studied)}: {subject}. Twoje drzewko urosło.")
              if USE_COLOR else f"Gotowe! {format_duration(studied)}: {subject}.")
    else:
        print(red(f"Przerwano po {format_duration(studied)}."))
        if studied < MIN_SAVED_SECONDS:
            print(dim("  Mniej niż minuta, więc nic nie zapisano."))
            return
        if not confirm(f"  Zapisać {format_duration(studied)} nauki?"):
            print(dim("  Nie zapisano."))
            return

    log.add_session(Session(
        date=started.date().isoformat(),
        start=started.isoformat(timespec="seconds"),
        subject=subject,
        duration_seconds=studied,
        planned_seconds=planned,
        completed=completed,
        task_id=task.id if task else None,
    ))
    today = log.seconds_by_day().get(date.today(), 0)
    print(f"  Zapisano. Dzisiaj łącznie: {bold(format_duration(today))}.")
    if task and completed and confirm(f"  Czy zadanie '{task.title}' jest skończone?", default=False):
        log.complete_task(task.id)
        print(green(f"  Zrobione: '{task.title}'. Brawo!"))


# --------------------------------------------------------------------------- #
# Statistics
# --------------------------------------------------------------------------- #

def show_stats(log: StudyLog) -> None:
    """Total time per subject, with a bar and share of all study time."""
    totals = log.seconds_by_subject()
    if not totals:
        print(dim("\nNie ma jeszcze żadnych sesji. Rozpocznij pierwszą z menu."))
        return

    counts: dict[str, int] = {}
    for s in log.sessions:
        counts[s.subject] = counts.get(s.subject, 0) + 1

    grand_total = sum(totals.values())
    longest = max(totals.values())
    name_width = max(len(name) for name in totals)
    bar_width = 25

    print(bold("\nCzas na przedmiot"))
    for subject, seconds in sorted(totals.items(), key=lambda kv: kv[1], reverse=True):
        length = max(1, round(seconds / longest * bar_width))
        bar = green("█" * length) + " " * (bar_width - length)  # pad outside the colour codes
        share = seconds / grand_total * 100
        sessions = plural(counts[subject], "sesja", "sesje", "sesji")
        print(f"  {subject:<{name_width}}  {format_duration(seconds):>8}  "
              f"{bar} {share:4.0f}%  {dim(sessions)}")

    by_day = log.seconds_by_day()
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    this_week = sum(v for d, v in by_day.items() if week_start <= d <= today)
    print(f"\n  Razem: {bold(format_duration(grand_total))}, {plural(len(log.sessions), 'sesja', 'sesje', 'sesji')}"
          f"   Dzisiaj: {format_duration(by_day.get(today, 0))}"
          f"   Ten tydzień: {format_duration(this_week)}")


# --------------------------------------------------------------------------- #
# Heatmap
# --------------------------------------------------------------------------- #

def heat_level(seconds: int) -> int:
    """Map a day's study time to an intensity level 0..4."""
    if seconds <= 0:
        return 0
    minutes = seconds / 60
    # Any study at all counts as level 1, even a few seconds.
    return max(1, sum(1 for threshold in HEATMAP_THRESHOLDS if minutes >= threshold))


def heat_cell(level: int) -> str:
    if USE_COLOR:
        return f"\033[38;5;{HEATMAP_COLORS[level]}m■\033[0m"
    return HEATMAP_PLAIN[level]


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


def render_heatmap(by_day: dict[date, int], today: date, weeks: int) -> list[str]:
    """
    Build the heatmap lines: one column per week, one row per weekday
    (Monday on top), oldest week on the left, like GitHub's contribution graph.
    """
    this_monday = today - timedelta(days=today.weekday())
    first_monday = this_monday - timedelta(weeks=weeks - 1)
    label_width = 4

    # Month labels: put the month name above the first week that starts in it.
    month_row = [" "] * (weeks * 2)
    last_month = None
    for week in range(weeks):
        monday = first_monday + timedelta(weeks=week)
        if monday.month != last_month:
            name = MONTHS_PL[monday.month - 1]
            col = week * 2
            if col + len(name) <= len(month_row) and all(c == " " for c in month_row[max(0, col - 1):col + len(name)]):
                month_row[col:col + len(name)] = name
            last_month = monday.month
    lines = [" " * label_width + "".join(month_row).rstrip()]

    for weekday in range(7):
        cells = []
        for week in range(weeks):
            day = first_monday + timedelta(weeks=week, days=weekday)
            cells.append(" " if day > today else heat_cell(heat_level(by_day.get(day, 0))))
        lines.append(f"{WEEKDAYS_PL[weekday]:<{label_width}}" + " ".join(cells))

    legend = " ".join(heat_cell(level) for level in range(5))
    lines.append("")
    lines.append(" " * label_width + f"Mniej {legend} Więcej   "
                 + dim("(0, <30m, <1h, <2h, 2h+ dziennie)"))
    return lines


def show_heatmap(log: StudyLog) -> None:
    """Ask for an optional subject filter and print the yearly heatmap."""
    subject = ""
    if len(log.subjects) > 1 and confirm("Pokazać tylko jeden przedmiot?", default=False):
        subject = choose_subject(log, allow_all=True) or ""

    by_day = log.seconds_by_day(subject or None)
    today = date.today()
    # One week = 2 characters; fit the terminal, but never more than a year.
    columns = shutil.get_terminal_size((100, 24)).columns
    weeks = max(4, min(53, (columns - 6) // 2))

    title = f"Czas nauki ({plural(weeks, 'tydzień', 'tygodnie', 'tygodni')} wstecz)" + (f": {subject}" if subject else "")
    print("\n" + bold(title) + "\n")
    print("\n".join(render_heatmap(by_day, today, weeks)))

    first_day = today - timedelta(days=today.weekday(), weeks=weeks - 1)
    in_range = sum(v for d, v in by_day.items() if first_day <= d <= today)
    active = sum(1 for d, v in by_day.items() if first_day <= d <= today and v > 0)
    current, longest = streaks(by_day, today)
    days = ("dzień", "dni", "dni")
    print(f"\n  {bold(format_duration(in_range))} przez {plural(active, *days)}"
          f"   Obecna seria: {plural(current, *days)}"
          f"   Najdłuższa seria: {plural(longest, *days)}")


# --------------------------------------------------------------------------- #
# Managing subjects
# --------------------------------------------------------------------------- #

def manage_subjects(log: StudyLog) -> None:
    while True:
        print(bold("\nPrzedmioty: ") + (", ".join(log.subjects) or dim("brak")))
        print("  1  Dodaj przedmiot\n  2  Usuń przedmiot\n  0  Wróć")
        choice = ask("> ")
        if choice in ("", "0"):
            return
        if choice == "1":
            name = ask("Nazwa nowego przedmiotu: ")
            if name:
                existing = log.find_subject(name)
                added = log.add_subject(name)
                print(dim(f"  '{added}' już istnieje.") if existing else green(f"  Dodano '{added}'."))
        elif choice == "2":
            name = choose_subject(log, allow_all=False) if log.subjects else None
            if name and confirm(f"  Usunąć '{name}' z listy? Dawne sesje zostaną zachowane.", default=False):
                log.remove_subject(name)
                print(green(f"  Usunięto '{name}'."))
        else:
            print(red("  Wybierz 1, 2 lub 0."))


# --------------------------------------------------------------------------- #
# Managing tasks
# --------------------------------------------------------------------------- #

DONE_TASKS_SHOWN = 20


def render_task_line(number: int, task: Task, spent: int, today: date) -> str:
    """One row of the task list: number, title, subject, due date, time studied."""
    parts = [f"  {bold(str(number))}  {task.title}"]
    if task.subject:
        parts.append(dim(f"[{task.subject}]"))
    if task.due:
        try:
            due_text = format_due(date.fromisoformat(task.due), today)
        except ValueError:
            due_text = task.due  # hand-edited date: show it as it is
        parts.append(red(due_text) if due_text.startswith("po terminie") else due_text)
    if spent > 0:
        parts.append(green(format_duration(spent)))
    return "  ".join(parts)


def show_open_tasks(log: StudyLog) -> list[Task]:
    """Print the numbered list of open tasks and return it in the same order."""
    tasks = log.open_tasks()
    if not tasks:
        print(dim("  Brak otwartych zadań."))
        return tasks
    spent = log.seconds_by_task()
    today = date.today()
    for number, task in enumerate(tasks, start=1):
        print(render_task_line(number, task, spent.get(task.id, 0), today))
    return tasks


def pick_task(tasks: list[Task], prompt: str) -> Task | None:
    """Ask for a number from the list just shown; Enter cancels."""
    if not tasks:
        return None
    answer = ask(prompt)
    if not answer:
        return None
    if answer.isdigit() and 1 <= int(answer) <= len(tasks):
        return tasks[int(answer) - 1]
    print(red(f"  Nie ma zadania o numerze {answer}."))
    return None


def choose_task(log: StudyLog, subject: str) -> Task | None:
    """
    Offer the subject's open tasks before a session. Returns the chosen task,
    or None for Enter or when the subject has no open tasks (no question then).
    """
    tasks = log.open_tasks(subject)
    if not tasks:
        return None
    print(bold(f"\nOtwarte zadania: {subject}"))
    spent = log.seconds_by_task()
    today = date.today()
    for number, task in enumerate(tasks, start=1):
        print(render_task_line(number, task, spent.get(task.id, 0), today))
    while True:
        answer = ask("Zadanie (numer; Enter = bez zadania): ")
        if not answer:
            return None
        if answer.isdigit() and 1 <= int(answer) <= len(tasks):
            return tasks[int(answer) - 1]
        print(red(f"  Nie ma zadania o numerze {answer}."))


def ask_due() -> date | None:
    """Ask for an optional due date until it is understood; Enter means none."""
    while True:
        answer = ask("Termin (np. 10.12, jutro, +3; Enter = bez terminu): ")
        if not answer:
            return None
        due = parse_due(answer, date.today())
        if due is not None:
            return due
        print(red("  Nie rozumiem terminu. Spróbuj 10.12, jutro albo +3."))


def add_task_dialog(log: StudyLog) -> None:
    title = ask("Nazwa zadania (Enter, aby anulować): ")
    if not " ".join(title.split()):
        return
    print(dim("  Przedmiot zadania (Enter = bez przedmiotu):"))
    subject = choose_subject(log)
    due = ask_due()
    task = log.add_task(title, subject=subject, due=due)
    print(green(f"  Dodano zadanie '{task.title}'."))


def show_done_tasks(log: StudyLog) -> None:
    done = sorted((t for t in log.tasks if t.done), key=lambda t: t.done_at or "", reverse=True)
    if not done:
        print(dim("  Nie ma jeszcze zrobionych zadań."))
        return
    spent = log.seconds_by_task()
    more = f" (ostatnie {DONE_TASKS_SHOWN} z {len(done)})" if len(done) > DONE_TASKS_SHOWN else ""
    print(bold(f"\nZrobione zadania{more}:"))
    for task in done[:DONE_TASKS_SHOWN]:
        when = (task.done_at or "")[:10]
        extra = [dim(f"[{task.subject}]")] if task.subject else []
        if spent.get(task.id):
            extra.append(green(format_duration(spent[task.id])))
        print("  ".join([f"  ✓  {task.title}", *extra, dim(when)]))


def manage_tasks(log: StudyLog) -> None:
    """The "Zadania" menu: list open tasks, add, complete, delete, show done."""
    while True:
        print(bold("\nOtwarte zadania:"))
        tasks = show_open_tasks(log)
        print("\n  1  Dodaj zadanie\n  2  Oznacz jako zrobione\n  3  Usuń zadanie"
              "\n  4  Pokaż zrobione\n  0  Wróć")
        choice = ask("> ")
        if choice in ("", "0"):
            return
        if choice == "1":
            add_task_dialog(log)
        elif choice == "2":
            task = pick_task(tasks, "Które zadanie jest zrobione? (numer; Enter, aby anulować): ")
            if task:
                log.complete_task(task.id)
                print(green(f"  Zrobione: '{task.title}'. Brawo!"))
        elif choice == "3":
            task = pick_task(tasks, "Które zadanie usunąć? (numer; Enter, aby anulować): ")
            if task and confirm(f"  Usunąć zadanie '{task.title}'? Sesje nauki zostaną zachowane.",
                                default=False):
                log.delete_task(task.id)
                print(green(f"  Usunięto '{task.title}'."))
        elif choice == "4":
            show_done_tasks(log)
        else:
            print(red("  Wybierz 1, 2, 3, 4 lub 0."))


# --------------------------------------------------------------------------- #
# Main menu
# --------------------------------------------------------------------------- #

MENU = [
    ("1", "Rozpocznij sesję nauki", start_session),
    ("2", "Statystyki przedmiotów", show_stats),
    ("3", "Mapa dni nauki", show_heatmap),
    ("4", "Zarządzaj przedmiotami", manage_subjects),
    ("5", "Zadania", manage_tasks),
]


def menu_label(key: str, label: str, log: StudyLog) -> str:
    """Menu text; the tasks entry also shows how many tasks are open."""
    if key == "5" and (count := len(log.open_tasks())):
        return f"{label} ({plural(count, 'otwarte', 'otwarte', 'otwartych')})"
    return label


def main(log: StudyLog | None = None) -> None:
    log = log or StudyLog()
    print(bold(green("\n  Learnter")) + dim("  · rozwijaj skupienie, sesja po sesji"))
    while True:
        print()
        for key, label, _ in MENU:
            print(f"  {bold(key)}  {menu_label(key, label, log)}")
        print(f"  {bold('0')}  Wyjdź")
        choice = ask("> ").lower()
        if choice in ("0", "q", "quit", "exit", "w", "wyjdź"):
            print(dim("Do zobaczenia na następnej sesji."))
            return
        action = next((fn for key, _, fn in MENU if key == choice), None)
        if action is None:
            print(red("  Wybierz jeden z numerów powyżej."))
            continue
        try:
            action(log)
        except KeyboardInterrupt:
            print(dim("\n  Anulowano."))
        except OSError as error:
            print(red(f"  Nie udało się zapisać do {log.path.name}: {error}"))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(dim("\nNa razie!"))
