"""Tests for the Polish UI helpers (plural forms, month names, durations)."""

from datetime import date

import pytest

from learnter.ui import cli as learnter


@pytest.mark.parametrize(
    ("count", "expected"),
    [
        (0, "0 dni"),
        (1, "1 dzień"),
        (2, "2 dni"),
        (5, "5 dni"),
        (22, "22 dni"),
    ],
)
def test_plural_days(count, expected):
    assert learnter.plural(count, "dzień", "dni", "dni") == expected


@pytest.mark.parametrize(
    ("count", "expected"),
    [
        (0, "0 sesji"),
        (1, "1 sesja"),
        (2, "2 sesje"),
        (4, "4 sesje"),
        (5, "5 sesji"),
        (12, "12 sesji"),
        (14, "14 sesji"),
        (22, "22 sesje"),
        (25, "25 sesji"),
        (104, "104 sesje"),
        (112, "112 sesji"),
    ],
)
def test_plural_sessions(count, expected):
    assert learnter.plural(count, "sesja", "sesje", "sesji") == expected


def test_month_labels_are_polish_regardless_of_locale():
    assert learnter.MONTHS_PL[0] == "sty"
    assert learnter.MONTHS_PL[11] == "gru"
    lines = learnter.render_heatmap({}, date(2026, 12, 4), weeks=53)
    assert "sty" in lines[0]
    assert "Jan" not in lines[0]


def test_heatmap_weekday_labels_are_polish():
    lines = learnter.render_heatmap({}, date(2026, 12, 4), weeks=10)
    assert lines[1].startswith("Pn")
    assert lines[3].startswith("Śr")
    assert lines[5].startswith("Pt")
    assert lines[7].startswith("Nd")


def test_heatmap_legend_is_polish():
    lines = learnter.render_heatmap({}, date(2026, 12, 4), weeks=10)
    assert "Mniej" in lines[-1] and "Więcej" in lines[-1]


@pytest.mark.parametrize("answer", ["t", "tak", "y", "yes", "T"])
def test_confirm_accepts_polish_and_english_yes(monkeypatch, answer):
    monkeypatch.setattr("builtins.input", lambda _prompt: answer)
    assert learnter.confirm("?", default=False) is True


def test_default_subjects_are_polish():
    assert learnter.DEFAULT_SUBJECTS == [
        "Analiza Matematyczna",
        "Logika Matematyczna",
        "Informatyka i Programowanie w Języku Python",
        "Fizyka",
        "Język Angielski",
    ]


def test_first_start_uses_default_subjects(tmp_path):
    log = learnter.StudyLog(tmp_path / "study_log.json")
    assert log.subjects == learnter.DEFAULT_SUBJECTS
    log.subjects.append("x")  # the default list itself must not change
    assert "x" not in learnter.DEFAULT_SUBJECTS


def test_custom_subject_can_be_added_to_defaults(tmp_path):
    log = learnter.StudyLog(tmp_path / "study_log.json")
    log.add_subject("Chemia")
    assert log.subjects[-1] == "Chemia"
    assert learnter.StudyLog(tmp_path / "study_log.json").subjects[-1] == "Chemia"
