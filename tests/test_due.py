"""Tests for typing and showing task due dates in Polish."""

from datetime import date

import pytest

from learnter.core.formatting import format_due, parse_due

TODAY = date(2026, 12, 4)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-12-10", date(2026, 12, 10)),
        ("10.12", date(2026, 12, 10)),
        ("10.12.2026", date(2026, 12, 10)),
        (" 4.12 ", TODAY),                    # today still counts as this year
        ("3.01", date(2027, 1, 3)),           # already past this year -> next year
        ("3.01.2026", date(2026, 1, 3)),      # an explicit year is kept, even in the past
        ("dziś", TODAY),
        ("dzis", TODAY),
        ("dzisiaj", TODAY),
        ("Jutro", date(2026, 12, 5)),
        ("pojutrze", date(2026, 12, 6)),
        ("+3", date(2026, 12, 7)),
        ("+0", TODAY),
    ],
)
def test_parse_due_accepts(text, expected):
    assert parse_due(text, TODAY) == expected


@pytest.mark.parametrize(
    "text",
    ["", "31.02", "2026-13-01", "29.02.2027", "kiedyś", "+", "-2", "+abc", "10.12.26", "+99999999"],
)
def test_parse_due_rejects(text):
    assert parse_due(text, TODAY) is None


@pytest.mark.parametrize(
    ("due", "expected"),
    [
        (date(2026, 12, 4), "dziś"),
        (date(2026, 12, 5), "jutro"),
        (date(2026, 12, 9), "za 5 dni"),
        (date(2026, 12, 6), "za 2 dni"),
        (date(2026, 12, 3), "po terminie 1 dzień"),
        (date(2026, 11, 30), "po terminie 4 dni"),
    ],
)
def test_format_due(due, expected):
    assert format_due(due, TODAY) == expected
