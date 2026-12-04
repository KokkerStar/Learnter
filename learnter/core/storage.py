"""
Loading and saving ``study_log.json``.

Version history of the file:

* v1: ``subjects`` and ``sessions``.
* v2: adds ``tasks``, ``next_task_id`` and ``task_id`` on sessions. A v1 file
  is read as is; before it is first overwritten as v2, a copy is kept next to
  it (``study_log.v1-backup.json``).

Unknown top-level keys are written back untouched, and a file from a newer
version is opened read-only. Nothing here prints: problems are reported
through ``StudyLog.warning`` or exceptions, and each interface decides how to
show them.
"""

from __future__ import annotations

import difflib
import json
import os
import shutil
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from . import stats
from .formatting import plural
from .models import DEFAULT_SUBJECTS, Session, Task

DATA_VERSION = 2                # 2 added tasks; version 1 files still load
BACKUP_SUFFIX = ".v1-backup.json"
KNOWN_KEYS = {"version", "subjects", "sessions", "tasks", "next_task_id"}


class ReadOnlyLogError(RuntimeError):
    """The file was written by a newer Learnter and must not be overwritten."""


def clean_name(name: str) -> str:
    """Collapse stray spaces: '  New   Subject ' -> 'New Subject'."""
    return " ".join(name.split())


class StudyLog:
    """Loads, holds and saves subjects, sessions and tasks."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.subjects: list[str] = []
        self.sessions: list[Session] = []
        self.tasks: list[Task] = []
        self.next_task_id = 1             # ids are never reused, even after a task is deleted
        self.loaded_version = DATA_VERSION
        self.read_only = False
        self.warning: str | None = None   # a message the interface should show once
        self._extra: dict = {}            # unknown top-level keys, written back untouched
        self.load()

    # -- persistence -------------------------------------------------------- #

    def load(self) -> None:
        """Read the file. A missing file starts fresh; a broken one is moved aside."""
        self.subjects, self.sessions, self.tasks, self._extra = [], [], [], {}
        self.next_task_id, self.loaded_version = 1, DATA_VERSION
        self.read_only, self.warning = False, None
        if not self.path.exists():
            self.subjects = list(DEFAULT_SUBJECTS)
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            version = int(raw.get("version", 1))
            subjects = [str(s) for s in raw.get("subjects", [])]
            sessions = [Session.from_dict(item) for item in raw.get("sessions", [])]
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as error:
            self._move_broken_file(error)
            self.subjects = list(DEFAULT_SUBJECTS)
            return

        self.loaded_version = version
        self.subjects, self.sessions = subjects, sessions
        self.tasks = self._tasks_from_raw(raw.get("tasks", []))
        stored_next = raw.get("next_task_id", 1)
        self.next_task_id = stored_next if isinstance(stored_next, int) else 1
        self._extra = {k: v for k, v in raw.items() if k not in KNOWN_KEYS}
        if version > DATA_VERSION:
            self.read_only = True
            self._warn(f"{self.path.name} pochodzi z nowszej wersji Learntera (v{version}). "
                       "Dane są tylko do odczytu, nic nie zostanie zapisane.")
        # Subjects used in sessions or tasks but missing from the list are added back.
        used = [s.subject for s in self.sessions] + [t.subject for t in self.tasks if t.subject]
        for subject in used:
            if self.find_subject(subject) is None:
                self.subjects.append(subject)

    def _warn(self, message: str) -> None:
        self.warning = f"{self.warning} {message}" if self.warning else message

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
                tasks.append(Task.from_dict(item))
            except (KeyError, ValueError, TypeError, AttributeError):
                skipped += 1
        if skipped:
            self._warn(f"Pominięto {plural(skipped, 'uszkodzone zadanie', 'uszkodzone zadania', 'uszkodzonych zadań')}"
                       f" w {self.path.name}.")
        return tasks

    def _move_broken_file(self, error: Exception) -> None:
        backup = self.path.with_name(f"{self.path.stem}.broken-{datetime.now():%Y%m%d-%H%M%S}.json")
        try:
            self.path.replace(backup)
            where = f"Plik przeniesiono do {backup.name}"
        except OSError:
            where = "Nie udało się go przenieść"
        self._warn(f"Nie udało się odczytać {self.path.name} ({error}). {where}; zaczynam od nowa.")

    def save(self) -> None:
        """Write atomically: a crash mid-write never leaves a half-written file."""
        if self.read_only:
            raise ReadOnlyLogError(self.warning or "Dane są tylko do odczytu.")
        if self.loaded_version < DATA_VERSION and self.path.exists():
            backup = self.path.with_name(self.path.stem + BACKUP_SUFFIX)
            if not backup.exists():
                shutil.copy2(self.path, backup)
        data = {
            **self._extra,
            "version": DATA_VERSION,
            "subjects": self.subjects,
            "sessions": [asdict(s) for s in self.sessions],
            "tasks": [asdict(t) for t in self.tasks],
            "next_task_id": self.next_task_id,
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)
        self.loaded_version = DATA_VERSION

    # -- subjects ----------------------------------------------------------- #

    def find_subject(self, name: str) -> str | None:
        """Return the stored subject matching ``name`` regardless of case."""
        wanted = clean_name(name).casefold()
        return next((s for s in self.subjects if s.casefold() == wanted), None)

    def suggest_subject(self, name: str) -> str | None:
        """A close existing subject for a probable typo, or None."""
        folded = [s.casefold() for s in self.subjects]
        match = difflib.get_close_matches(clean_name(name).casefold(), folded, n=1, cutoff=0.6)
        return self.find_subject(match[0]) if match else None

    def add_subject(self, name: str) -> str:
        name = clean_name(name)
        if not name:
            raise ValueError("Nazwa przedmiotu nie może być pusta.")
        existing = self.find_subject(name)
        if existing:
            return existing
        self.subjects.append(name)
        self.save()
        return name

    def remove_subject(self, name: str) -> None:
        """Remove from the pick list. Past sessions and tasks keep their subject name."""
        self.subjects = [s for s in self.subjects if s != name]
        self.save()

    def rename_subject(self, old: str, new: str) -> str:
        """Rename a subject everywhere: the list, past sessions and tasks."""
        new = clean_name(new)
        if not new:
            raise ValueError("Nazwa przedmiotu nie może być pusta.")
        clash = self.find_subject(new)
        if clash is not None and clash != old:
            raise ValueError(f"Przedmiot „{clash}” już istnieje.")
        self.subjects = [new if s == old else s for s in self.subjects]
        for session in self.sessions:
            if session.subject == old:
                session.subject = new
        for task in self.tasks:
            if task.subject == old:
                task.subject = new
        self.save()
        return new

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
        title = clean_name(title)
        if not title:
            raise ValueError("Nazwa zadania nie może być pusta.")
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

    def reopen_task(self, task_id: int) -> Task:
        """Undo ``complete_task``. Raises KeyError for an unknown id."""
        task = self.find_task(task_id)
        if task is None:
            raise KeyError(task_id)
        task.done = False
        task.done_at = None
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

    def done_tasks(self) -> list[Task]:
        """Finished tasks, most recently finished first."""
        return sorted((t for t in self.tasks if t.done), key=lambda t: t.done_at or "", reverse=True)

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
        return stats.seconds_by_subject(self.sessions)

    def seconds_by_day(self, subject: str | None = None) -> dict[date, int]:
        return stats.seconds_by_day(self.sessions, subject)
