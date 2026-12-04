"""
The plain text interface: numbered menus, standard library only.

It is the fallback when Textual is not installed (or with ``--cli``). All data
work goes through ``learnter.core``; this module only asks and prints.
"""

from __future__ import annotations

import os
import shutil
import sys
import time
from datetime import date, datetime

from ..core.formatting import (
    days_pl, format_clock, format_due, format_due_text, format_duration, parse_due, parse_minutes,
    plural, sessions_pl,
)
from ..core.models import DEFAULT_MINUTES, DEFAULT_SUBJECTS, MAX_MINUTES, MIN_SAVED_SECONDS, Session, Task
from ..core.stats import HEATMAP_LEGEND, heatmap_grid, sessions_by_subject, streaks, summary
from ..core.storage import DATA_VERSION, ReadOnlyLogError, StudyLog
from ..core.timer import FocusTimer, tree_stage

# Re-exported so callers and tests can reach everything the CLI uses from one place.
__all__ = [
    "DATA_VERSION", "DEFAULT_SUBJECTS", "Session", "StudyLog", "Task",
    "format_due", "parse_due", "plural", "main",
]

HEATMAP_COLORS = [236, 22, 28, 34, 46]     # 256-colour codes, dark grey to bright green
HEATMAP_PLAIN = ["·", "░", "▒", "▓", "█"]  # used when colours are off
# Polish labels, fixed here so the output does not depend on the system locale.
MONTHS_PL = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]
WEEKDAYS_PL = ["Pn", "", "Śr", "", "Pt", "", "Nd"]
DONE_TASKS_SHOWN = 20


# --------------------------------------------------------------------------- #
# Terminal helpers
# --------------------------------------------------------------------------- #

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
        suggestion = log.suggest_subject(answer)
        if suggestion and confirm(f"  Czy chodziło o {bold(suggestion)}?"):
            return suggestion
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


def run_countdown(subject: str, total_seconds: int) -> tuple[int, bool]:
    """Show a live countdown. Ctrl+C stops early. Returns (seconds studied, finished)."""
    print(f"\nNauka: {bold(subject)}, {format_duration(total_seconds)}. "
          f"{dim('Ctrl+C przerywa sesję.')}\n")
    timer = FocusTimer(total_seconds)
    timer.start()
    bar_width = 30
    try:
        while True:
            filled = int(timer.progress * bar_width)
            bar = green("█" * filled) + dim("░" * (bar_width - filled))
            clock = format_clock(timer.remaining + 0.999)
            line = (f"  {tree_stage(timer.progress, plain=not USE_COLOR)}  {bold(clock)}  "
                    f"{bar} {int(timer.progress * 100):3d}%")
            sys.stdout.write("\r" + line + "   ")
            sys.stdout.flush()
            if timer.finished:
                break
            # Sleep until the next whole second so the clock ticks evenly.
            time.sleep(min(timer.remaining, 1 - (timer.elapsed % 1) or 1))
    except KeyboardInterrupt:
        print()
        return int(timer.elapsed), False
    print("\a")  # terminal bell
    return total_seconds, True


def start_session(log: StudyLog) -> None:
    """Pick subject, task and length, run the timer and save the result."""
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
# Statistics and heatmap
# --------------------------------------------------------------------------- #

def show_stats(log: StudyLog) -> None:
    """Total time per subject, with a bar and share of all study time."""
    totals = log.seconds_by_subject()
    if not totals:
        print(dim("\nNie ma jeszcze żadnych sesji. Rozpocznij pierwszą z menu."))
        return
    counts = sessions_by_subject(log.sessions)
    grand_total = sum(totals.values())
    longest = max(totals.values())
    name_width = max(len(name) for name in totals)
    bar_width = 25

    print(bold("\nCzas na przedmiot"))
    for subject, seconds in sorted(totals.items(), key=lambda kv: kv[1], reverse=True):
        length = max(1, round(seconds / longest * bar_width))
        bar = green("█" * length) + " " * (bar_width - length)  # pad outside the colour codes
        share = seconds / grand_total * 100
        print(f"  {subject:<{name_width}}  {format_duration(seconds):>8}  "
              f"{bar} {share:4.0f}%  {dim(sessions_pl(counts[subject]))}")

    info = summary(log.sessions, date.today())
    print(f"\n  Razem: {bold(format_duration(info.total_seconds))}, {sessions_pl(info.session_count)}"
          f"   Dzisiaj: {format_duration(info.today_seconds)}"
          f"   Ten tydzień: {format_duration(info.week_seconds)}")


def heat_cell(level: int) -> str:
    if USE_COLOR:
        return f"\033[38;5;{HEATMAP_COLORS[level]}m■\033[0m"
    return HEATMAP_PLAIN[level]


def render_heatmap(by_day: dict[date, int], today: date, weeks: int) -> list[str]:
    """
    Build the heatmap lines: one column per week, one row per weekday
    (Monday on top), oldest week on the left, like GitHub's contribution graph.
    """
    grid = heatmap_grid(by_day, today, weeks)
    label_width = 4
    # Month labels: put the month name above the first week that starts in it.
    month_row = [" "] * (weeks * 2)
    for week, month in grid.month_labels:
        name, col = MONTHS_PL[month - 1], week * 2
        if col + len(name) <= len(month_row) and all(c == " " for c in month_row[max(0, col - 1):col + len(name)]):
            month_row[col:col + len(name)] = name
    lines = [" " * label_width + "".join(month_row).rstrip()]
    for weekday, row in enumerate(grid.cells):
        cells = [" " if level is None else heat_cell(level) for level in row]
        lines.append(f"{WEEKDAYS_PL[weekday]:<{label_width}}" + " ".join(cells))
    legend = " ".join(heat_cell(level) for level in range(5))
    lines += ["", " " * label_width + f"Mniej {legend} Więcej   " + dim(f"({HEATMAP_LEGEND})")]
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

    title = (f"Czas nauki ({plural(weeks, 'tydzień', 'tygodnie', 'tygodni')} wstecz)"
             + (f": {subject}" if subject else ""))
    print("\n" + bold(title) + "\n")
    print("\n".join(render_heatmap(by_day, today, weeks)))
    grid = heatmap_grid(by_day, today, weeks)
    current, longest = streaks(by_day, today)
    print(f"\n  {bold(format_duration(grid.total_seconds))} przez {days_pl(grid.active_days)}"
          f"   Obecna seria: {days_pl(current)}   Najdłuższa seria: {days_pl(longest)}")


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

def render_task_line(number: int, task: Task, spent: int, today: date) -> str:
    """One row of the task list: number, title, subject, due date, time studied."""
    parts = [f"  {bold(str(number))}  {task.title}"]
    if task.subject:
        parts.append(dim(f"[{task.subject}]"))
    if task.due:
        due_text = format_due_text(task.due, today)
        parts.append(red(due_text) if due_text.startswith("po terminie") else due_text)
    if spent > 0:
        parts.append(green(format_duration(spent)))
    return "  ".join(parts)


def print_tasks(log: StudyLog, tasks: list[Task]) -> None:
    spent = log.seconds_by_task()
    today = date.today()
    for number, task in enumerate(tasks, start=1):
        print(render_task_line(number, task, spent.get(task.id, 0), today))


def show_open_tasks(log: StudyLog) -> list[Task]:
    """Print the numbered list of open tasks and return it in the same order."""
    tasks = log.open_tasks()
    if not tasks:
        print(dim("  Brak otwartych zadań."))
    print_tasks(log, tasks)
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
    print_tasks(log, tasks)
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
    done = log.done_tasks()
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


def main(log: StudyLog) -> None:
    print(bold(green("\n  Learnter")) + dim("  · rozwijaj skupienie, sesja po sesji"))
    if log.warning:
        print(red(f"! {log.warning}"))
    while True:
        print()
        for key, label, _ in MENU:
            print(f"  {bold(key)}  {menu_label(key, label, log)}")
        print(f"  {bold('0')}  Wyjdź")
        try:
            choice = input("> ").strip().lower()
        except EOFError:  # closed stdin: leave instead of asking forever
            choice = "0"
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
        except ReadOnlyLogError as error:
            print(red(f"  {error}"))
        except OSError as error:
            print(red(f"  Nie udało się zapisać do {log.path.name}: {error}"))
