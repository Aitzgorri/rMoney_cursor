"""Unit tests for services.planning_period."""

import datetime as dt

import pytest

from services.planning_period import clamp_day_of_month, planning_period_bounds


def test_clamp_february():
    assert clamp_day_of_month(2025, 2, 31) == 28
    assert clamp_day_of_month(2024, 2, 30) == 29


def test_default_calendar_month_march():
    s, e = planning_period_bounds(dt.date(2026, 3, 15), 1)
    assert s == dt.date(2026, 3, 1)
    assert e == dt.date(2026, 3, 31)


def test_start_15_mid_cycle():
    s, e = planning_period_bounds(dt.date(2026, 2, 10), 15)
    assert s == dt.date(2026, 1, 15)
    assert e == dt.date(2026, 2, 14)


def test_start_15_new_cycle():
    s, e = planning_period_bounds(dt.date(2026, 2, 20), 15)
    assert s == dt.date(2026, 2, 15)
    assert e == dt.date(2026, 3, 14)


def test_start_30_february_clamp():
    s, e = planning_period_bounds(dt.date(2026, 3, 5), 30)
    assert s == dt.date(2026, 2, 28)
    assert e == dt.date(2026, 3, 29)


def test_invalid_start_day():
    with pytest.raises(ValueError):
        planning_period_bounds(dt.date.today(), 0)
    with pytest.raises(ValueError):
        planning_period_bounds(dt.date.today(), 32)
