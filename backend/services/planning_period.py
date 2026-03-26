"""
User-defined planning / reporting period (Phase 15 — story 11).

The period **starts** on ``planning_period_start_day`` each month (1–31, clamped to the
month’s length). It **ends** the day before the next period would start (so e.g. start
day 15 → 15th through 14th of the following month).

``start_day == 1`` is the default: first through last calendar day of the month.
"""

from __future__ import annotations

import calendar
import datetime as dt


def clamp_day_of_month(year: int, month: int, day: int) -> int:
    """``day`` capped at the last day of ``(year, month)``."""
    last = calendar.monthrange(year, month)[1]
    return min(day, last)


def planning_period_bounds(
    today: dt.date,
    start_day: int,
) -> tuple[dt.date, dt.date]:
    """
    Return ``(period_start, period_end)`` inclusive for the period containing ``today``.

    ``start_day`` must be in 1..31.
    """
    if start_day < 1 or start_day > 31:
        raise ValueError("planning_period_start_day must be between 1 and 31")

    y, m, d = today.year, today.month, today.day

    if start_day == 1:
        start = dt.date(y, m, 1)
        last_dom = calendar.monthrange(y, m)[1]
        end = dt.date(y, m, last_dom)
        return start, end

    if d >= start_day:
        dom = clamp_day_of_month(y, m, start_day)
        p0 = dt.date(y, m, dom)
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        ndom = clamp_day_of_month(ny, nm, start_day)
        nxt = dt.date(ny, nm, ndom)
        return p0, nxt - dt.timedelta(days=1)

    py, pm = (y - 1, 12) if m == 1 else (y, m - 1)
    dom = clamp_day_of_month(py, pm, start_day)
    p0 = dt.date(py, pm, dom)
    ndom = clamp_day_of_month(y, m, start_day)
    nxt = dt.date(y, m, ndom)
    return p0, nxt - dt.timedelta(days=1)


def planning_period_start_day_from_settings_row(row) -> int:
    """Read ``planning_period_start_day`` from a ``Setting`` ORM row, default 1."""
    if row is None:
        return 1
    v = getattr(row, "planning_period_start_day", None)
    if v is None:
        return 1
    return int(v)
