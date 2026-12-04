"""Shared base for the views shown in the main content area."""

from __future__ import annotations

from typing import TYPE_CHECKING

from textual.containers import Vertical

from ...core.storage import StudyLog

if TYPE_CHECKING:
    from .app import LearnterApp


class View(Vertical):
    """A page of the app. ``refresh_data`` redraws it from the study log."""

    app: LearnterApp

    @property
    def study(self) -> StudyLog:
        return self.app.study

    def on_mount(self) -> None:
        self.refresh_data()

    def refresh_data(self) -> None:  # pragma: no cover - overridden
        pass
