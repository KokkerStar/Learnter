"""Data classes stored in ``study_log.json`` and the app-wide limits."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_SUBJECTS = [            # subjects offered on first start; users can add their own
    "Analiza Matematyczna",
    "Logika Matematyczna",
    "Informatyka i Programowanie w Języku Python",
    "Fizyka",
    "Język Angielski",
]
DEFAULT_MINUTES = 25            # a classic Pomodoro
MAX_MINUTES = 12 * 60           # sanity limit for one session
MIN_SAVED_SECONDS = 60          # interrupted sessions shorter than this are not offered for saving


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

    @classmethod
    def from_dict(cls, item: dict) -> Session:
        """Build a Session, tolerating older or hand-edited entries."""
        start = str(item.get("start") or f"{item['date']}T00:00:00")
        duration = int(item["duration_seconds"])
        return cls(
            date=str(item.get("date") or start[:10]),
            start=start,
            subject=str(item["subject"]),
            duration_seconds=duration,
            planned_seconds=int(item.get("planned_seconds", duration)),
            completed=bool(item.get("completed", True)),
            task_id=None if item.get("task_id") is None else int(item["task_id"]),
        )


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

    @classmethod
    def from_dict(cls, item: dict) -> Task:
        """Build a Task. Raises KeyError/ValueError/TypeError for a broken entry."""
        title = " ".join(str(item["title"]).split())
        if not title:
            raise ValueError("empty task title")
        subject, due, done_at = item.get("subject"), item.get("due"), item.get("done_at")
        return cls(
            id=int(item["id"]),
            title=title,
            subject=None if subject is None else str(subject),
            due=None if due is None else str(due),
            done=bool(item.get("done", False)),
            created=str(item.get("created") or ""),
            done_at=None if done_at is None else str(done_at),
        )
