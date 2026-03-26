"""
Example category tree for empty databases (Phase 15).

Same rows as user-created categories — no system flags; users may edit or delete.
Seeded only when the ``categories`` table has zero rows (typically first install).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from models.finance import Category, CategoryType


def ensure_default_categories(session: Session) -> bool:
    """
    If there are no categories yet, insert the default expense/income tree.

    Returns ``True`` if rows were added (caller should ``commit``), else ``False``.
    """
    if session.query(Category).count() > 0:
        return False

    exp = CategoryType.expense
    inc = CategoryType.income

    car = Category(name="Car", type=exp, parent_id=None)
    household = Category(name="Household", type=exp, parent_id=None)
    miscellaneous = Category(name="Miscellaneous", type=exp, parent_id=None)
    session.add_all([car, household, miscellaneous])
    session.flush()

    session.add_all(
        [
            Category(name="Maintenance", type=exp, parent_id=car.id),
            Category(name="Charging", type=exp, parent_id=car.id),
            Category(name="Gasoline", type=exp, parent_id=car.id),
        ]
    )

    employment = Category(name="Employment", type=inc, parent_id=None)
    rental = Category(name="Rental", type=inc, parent_id=None)
    other = Category(name="Other", type=inc, parent_id=None)
    session.add_all([employment, rental, other])
    session.flush()

    session.add_all(
        [
            Category(name="Salary", type=inc, parent_id=employment.id),
            Category(name="Bonus", type=inc, parent_id=employment.id),
            Category(name="Travel compensation", type=inc, parent_id=employment.id),
        ]
    )
    return True
