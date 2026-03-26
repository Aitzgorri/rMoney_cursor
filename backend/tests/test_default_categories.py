"""Default category seeding (Phase 15 — empty DB only)."""

from sqlalchemy.orm import Session

from models.finance import Category, CategoryType
from services.category_hierarchy import category_display_path
from services.default_categories import ensure_default_categories


def test_ensure_default_categories_inserts_tree(db: Session) -> None:
    assert db.query(Category).count() == 0
    assert ensure_default_categories(db) is True
    db.flush()

    assert db.query(Category).count() == 12
    paths = {category_display_path(db, c) for c in db.query(Category).all()}
    assert "Car › Maintenance" in paths
    assert "Car › Charging" in paths
    assert "Car › Gasoline" in paths
    assert "Household" in paths
    assert "Miscellaneous" in paths
    assert "Employment › Salary" in paths
    assert "Employment › Bonus" in paths
    assert "Employment › Travel compensation" in paths
    assert "Rental" in paths
    assert "Other" in paths


def test_ensure_default_categories_idempotent(db: Session) -> None:
    assert ensure_default_categories(db) is True
    db.flush()
    n = db.query(Category).count()
    assert ensure_default_categories(db) is False
    assert db.query(Category).count() == n


def test_default_categories_types_and_parents(db: Session) -> None:
    ensure_default_categories(db)
    db.flush()
    car = db.query(Category).filter_by(name="Car", type=CategoryType.expense).one()
    assert car.parent_id is None
    maint = db.query(Category).filter_by(name="Maintenance").one()
    assert maint.parent_id == car.id
    assert maint.type == CategoryType.expense

    emp = db.query(Category).filter_by(name="Employment", type=CategoryType.income).one()
    assert emp.parent_id is None
    sal = db.query(Category).filter_by(name="Salary").one()
    assert sal.parent_id == emp.id
    assert sal.type == CategoryType.income
