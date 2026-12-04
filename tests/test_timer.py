from __future__ import annotations

import pytest

from learnter.core.timer import FocusTimer, tree_stage


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_counts_down_and_finishes():
    clock = FakeClock()
    timer = FocusTimer(60, clock)
    assert not timer.started and timer.remaining == 60 and not timer.finished
    timer.start()
    clock.now += 20
    assert timer.elapsed == 20 and timer.remaining == 40
    assert timer.progress == pytest.approx(1 / 3)
    clock.now += 100
    assert timer.finished and timer.elapsed == 60 and timer.remaining == 0


def test_pause_does_not_count():
    clock = FakeClock()
    timer = FocusTimer(60, clock)
    timer.start()
    clock.now += 10
    timer.pause()
    clock.now += 500
    assert timer.paused and timer.elapsed == 10
    timer.toggle_pause()
    clock.now += 5
    assert not timer.paused and timer.elapsed == 15


def test_pause_before_start_is_ignored():
    timer = FocusTimer(60, FakeClock())
    timer.pause()
    assert not timer.paused


def test_rejects_zero_length():
    with pytest.raises(ValueError):
        FocusTimer(0)


def test_tree_grows():
    assert tree_stage(0) == "."
    assert tree_stage(1) == "🌲"
    assert tree_stage(0.99, plain=True) == "T"
