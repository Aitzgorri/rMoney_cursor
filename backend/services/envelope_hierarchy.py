"""Envelope tree helpers: display paths, descendants, validation."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models.finance import Envelope

DISPLAY_SEP = " › "


def envelope_display_path(session: Session, envelope: Envelope) -> str:
    """Full path from root to this envelope, e.g. ``Home › Utilities › Electric``."""
    parts: list[str] = []
    current: Envelope | None = envelope
    seen: set[int] = set()
    while current is not None and current.id not in seen:
        seen.add(current.id)
        parts.append(current.name)
        if current.parent_id is None:
            break
        current = session.get(Envelope, current.parent_id)
    return DISPLAY_SEP.join(reversed(parts))


def descendant_envelope_ids(session: Session, envelope_id: int) -> set[int]:
    """Envelope IDs strictly below ``envelope_id`` (children, grandchildren, …)."""
    out: set[int] = set()
    frontier: set[int] = {envelope_id}
    while frontier:
        rows = session.query(Envelope.id).filter(Envelope.parent_id.in_(frontier)).all()
        next_ids = {r[0] for r in rows} - out
        if not next_ids:
            break
        out |= next_ids
        frontier = next_ids
    return out


def subtree_envelope_ids(session: Session, root_id: int) -> set[int]:
    """``root_id`` and all descendants."""
    return {root_id} | descendant_envelope_ids(session, root_id)


def envelope_subtree_delete_order(session: Session, root_id: int) -> list[int]:
    """Post-order IDs (leaves first, root last) so FK ``parent_id`` constraints allow deletion."""
    all_ids = subtree_envelope_ids(session, root_id)
    if not all_ids:
        return []
    envs = {e.id: e for e in session.query(Envelope).filter(Envelope.id.in_(all_ids)).all()}
    children: dict[int, list[int]] = {}
    for eid, env in envs.items():
        p = env.parent_id
        if p is not None and p in all_ids:
            children.setdefault(p, []).append(eid)
    for p in children:
        children[p].sort(
            key=lambda cid: envelope_display_path(session, envs[cid]).lower(),
        )

    out: list[int] = []

    def walk(nid: int) -> None:
        for cid in children.get(nid, []):
            walk(cid)
        out.append(nid)

    walk(root_id)
    return out


def envelope_deletion_impact(
    session: Session, root_id: int
) -> list[tuple[int, str]]:
    """(id, display_path) for root and every descendant, sorted by ``display_path`` (case-insensitive)."""
    root = session.get(Envelope, root_id)
    if root is None:
        return []
    ids = subtree_envelope_ids(session, root_id)
    envs = session.query(Envelope).filter(Envelope.id.in_(ids)).all()
    items = [(e.id, envelope_display_path(session, e)) for e in envs]
    items.sort(key=lambda x: x[1].lower())
    return items


def parent_assignment_error(
    session: Session,
    *,
    envelope_id: int | None,
    parent_id: int | None,
) -> str | None:
    """Return an error message if ``parent_id`` is invalid, else ``None``."""
    if parent_id is None:
        return None
    parent = session.get(Envelope, parent_id)
    if parent is None:
        return "Parent envelope not found"
    if envelope_id is not None:
        if parent_id == envelope_id:
            return "An envelope cannot be its own parent"
        if parent_id in descendant_envelope_ids(session, envelope_id):
            return "Cannot set parent to a descendant envelope"
    return None
