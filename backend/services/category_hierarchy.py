"""Category tree helpers: display paths, descendants, validation (income/expense forests)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models.finance import Category, CategoryType

DISPLAY_SEP = " › "


def category_display_path(session: Session, category: Category) -> str:
    """Full path from root to this category, e.g. ``Car › Maintenance``."""
    parts: list[str] = []
    current: Category | None = category
    seen: set[int] = set()
    while current is not None and current.id not in seen:
        seen.add(current.id)
        parts.append(current.name)
        if current.parent_id is None:
            break
        current = session.get(Category, current.parent_id)
    return DISPLAY_SEP.join(reversed(parts))


def descendant_category_ids(session: Session, category_id: int) -> set[int]:
    """Category IDs strictly below ``category_id`` (children, grandchildren, …)."""
    out: set[int] = set()
    frontier: set[int] = {category_id}
    while frontier:
        rows = session.query(Category.id).filter(Category.parent_id.in_(frontier)).all()
        next_ids = {r[0] for r in rows} - out
        if not next_ids:
            break
        out |= next_ids
        frontier = next_ids
    return out


def subtree_category_ids(session: Session, root_id: int) -> set[int]:
    """``root_id`` and all descendants."""
    return {root_id} | descendant_category_ids(session, root_id)


def category_subtree_delete_order(session: Session, root_id: int) -> list[int]:
    """Post-order IDs (leaves first, root last) so FK ``parent_id`` allows deletion."""
    all_ids = subtree_category_ids(session, root_id)
    if not all_ids:
        return []
    cats = {c.id: c for c in session.query(Category).filter(Category.id.in_(all_ids)).all()}
    children: dict[int, list[int]] = {}
    for cid, cat in cats.items():
        p = cat.parent_id
        if p is not None and p in all_ids:
            children.setdefault(p, []).append(cid)
    for p in children:
        children[p].sort(
            key=lambda x: category_display_path(session, cats[x]).lower(),
        )

    out: list[int] = []

    def walk(nid: int) -> None:
        for cid in children.get(nid, []):
            walk(cid)
        out.append(nid)

    walk(root_id)
    return out


def category_deletion_impact(
    session: Session, root_id: int
) -> list[tuple[int, str]]:
    """(id, display_path) for root and every descendant, sorted by ``display_path``."""
    root = session.get(Category, root_id)
    if root is None:
        return []
    ids = subtree_category_ids(session, root_id)
    cats = session.query(Category).filter(Category.id.in_(ids)).all()
    items = [(c.id, category_display_path(session, c)) for c in cats]
    items.sort(key=lambda x: x[1].lower())
    return items


def category_parent_assignment_error(
    session: Session,
    *,
    category_id: int | None,
    parent_id: int | None,
    category_type: CategoryType,
) -> str | None:
    """Return an error message if ``parent_id`` is invalid for this type, else ``None``."""
    if parent_id is None:
        return None
    parent = session.get(Category, parent_id)
    if parent is None:
        return "Parent category not found"
    if parent.type != category_type:
        return "Parent category must be the same type (income or expense)"
    if category_id is not None:
        if parent_id == category_id:
            return "A category cannot be its own parent"
        if parent_id in descendant_category_ids(session, category_id):
            return "Cannot set parent to a descendant category"
    return None
