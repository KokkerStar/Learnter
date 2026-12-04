"""A focus countdown with pause, driven by any clock (so tests need no sleeping)."""

from __future__ import annotations

import time
from collections.abc import Callable


class FocusTimer:
    """
    Counts down ``total_seconds``. The interface calls ``remaining`` or
    ``finished`` as often as it likes; nothing here sleeps or prints.
    """

    def __init__(self, total_seconds: int, clock: Callable[[], float] = time.monotonic):
        if total_seconds <= 0:
            raise ValueError("total_seconds must be positive")
        self.total_seconds = total_seconds
        self._clock = clock
        self._started_at: float | None = None
        self._paused_at: float | None = None
        self._paused_total = 0.0

    @property
    def started(self) -> bool:
        return self._started_at is not None

    @property
    def paused(self) -> bool:
        return self._paused_at is not None

    def start(self) -> None:
        if self._started_at is None:
            self._started_at = self._clock()

    def pause(self) -> None:
        if self.started and not self.paused and not self.finished:
            self._paused_at = self._clock()

    def resume(self) -> None:
        if self._paused_at is not None:
            self._paused_total += self._clock() - self._paused_at
            self._paused_at = None

    def toggle_pause(self) -> None:
        self.resume() if self.paused else self.pause()

    @property
    def elapsed(self) -> float:
        """Focused seconds so far (pauses do not count), capped at the total."""
        if self._started_at is None:
            return 0.0
        now = self._paused_at if self._paused_at is not None else self._clock()
        return min(float(self.total_seconds), now - self._started_at - self._paused_total)

    @property
    def remaining(self) -> float:
        return max(0.0, self.total_seconds - self.elapsed)

    @property
    def progress(self) -> float:
        return self.elapsed / self.total_seconds

    @property
    def finished(self) -> bool:
        return self.started and self.remaining <= 0


TREE_STAGES = [".", ",", "ɩ", "ψ", "🌲"]
TREE_STAGES_PLAIN = [".", ",", "i", "Y", "T"]


def tree_stage(progress: float, plain: bool = False) -> str:
    """A tiny growing plant, Forest style."""
    stages = TREE_STAGES_PLAIN if plain else TREE_STAGES
    return stages[min(int(progress * len(stages)), len(stages) - 1)]
