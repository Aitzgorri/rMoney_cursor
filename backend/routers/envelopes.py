import structlog
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Envelope
from schemas.envelopes import (
    EnvelopeCreate,
    EnvelopeDeletionImpactOut,
    EnvelopeDeletionItem,
    EnvelopeOut,
    EnvelopeUpdate,
)
from services.default_envelopes import is_system_envelope
from services.envelope_balance import envelope_available_balance, envelope_available_balances
from services.envelope_hierarchy import (
    descendant_envelope_ids,
    envelope_deletion_impact,
    envelope_display_path,
    envelope_subtree_delete_order,
    parent_assignment_error,
)

log = structlog.get_logger()
router = APIRouter(prefix="/envelopes", tags=["envelopes"])


def _get_or_404(envelope_id: int, db: Session) -> Envelope:
    envelope = db.get(Envelope, envelope_id)
    if envelope is None:
        raise HTTPException(status_code=404, detail="Envelope not found")
    return envelope


def _to_out(
    db: Session, envelope: Envelope, available_balance: Decimal | None = None
) -> EnvelopeOut:
    bal = (
        available_balance
        if available_balance is not None
        else envelope_available_balance(db, envelope.id)
    )
    return EnvelopeOut(
        id=envelope.id,
        name=envelope.name,
        parent_id=envelope.parent_id,
        display_path=envelope_display_path(db, envelope),
        system_role=envelope.system_role,
        available_balance=bal,
        created_at=envelope.created_at,
        updated_at=envelope.updated_at,
    )


@router.get("/", response_model=list[EnvelopeOut])
async def list_envelopes(db: Session = Depends(get_db)) -> list[EnvelopeOut]:
    rows = db.query(Envelope).all()
    bals = envelope_available_balances(db)
    outs = [_to_out(db, e, bals.get(e.id, Decimal(0))) for e in rows]
    outs.sort(key=lambda o: o.display_path.lower())
    return outs


@router.post("/", response_model=EnvelopeOut, status_code=201)
async def create_envelope(
    data: EnvelopeCreate, db: Session = Depends(get_db)
) -> EnvelopeOut:
    name = data.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Envelope name is required")
    err = parent_assignment_error(db, envelope_id=None, parent_id=data.parent_id)
    if err:
        raise HTTPException(status_code=400, detail=err)
    envelope = Envelope(name=name, parent_id=data.parent_id)
    db.add(envelope)
    try:
        db.commit()
        db.refresh(envelope)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An envelope with that name already exists under the same parent",
        )
    bals = envelope_available_balances(db)
    return _to_out(db, envelope, bals.get(envelope.id, Decimal(0)))


@router.get("/{envelope_id}/deletion-impact", response_model=EnvelopeDeletionImpactOut)
async def envelope_deletion_impact_endpoint(
    envelope_id: int, db: Session = Depends(get_db)
) -> EnvelopeDeletionImpactOut:
    _get_or_404(envelope_id, db)
    rows = envelope_deletion_impact(db, envelope_id)
    return EnvelopeDeletionImpactOut(
        envelopes=[EnvelopeDeletionItem(id=i, display_path=p) for i, p in rows],
    )


@router.get("/{envelope_id}", response_model=EnvelopeOut)
async def get_envelope(envelope_id: int, db: Session = Depends(get_db)) -> EnvelopeOut:
    env = _get_or_404(envelope_id, db)
    bals = envelope_available_balances(db)
    return _to_out(db, env, bals.get(env.id, Decimal(0)))


@router.patch("/{envelope_id}", response_model=EnvelopeOut)
async def update_envelope(
    envelope_id: int, data: EnvelopeUpdate, db: Session = Depends(get_db)
) -> EnvelopeOut:
    envelope = _get_or_404(envelope_id, db)
    payload = data.model_dump(exclude_unset=True)
    if "name" in payload and payload["name"] is not None:
        new_name = payload["name"].strip()
        if not new_name:
            raise HTTPException(status_code=400, detail="Envelope name is required")
        envelope.name = new_name
    if "parent_id" in payload:
        if is_system_envelope(envelope) and payload["parent_id"] is not None:
            raise HTTPException(
                status_code=400,
                detail="System envelopes must stay at the top level",
            )
        err = parent_assignment_error(
            db,
            envelope_id=envelope_id,
            parent_id=payload["parent_id"],
        )
        if err:
            raise HTTPException(status_code=400, detail=err)
        envelope.parent_id = payload["parent_id"]
    try:
        db.commit()
        db.refresh(envelope)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An envelope with that name already exists under the same parent",
        )
    bals = envelope_available_balances(db)
    return _to_out(db, envelope, bals.get(envelope.id, Decimal(0)))


@router.delete("/{envelope_id}", status_code=204)
async def delete_envelope(
    envelope_id: int,
    cascade_subenvelopes: bool = Query(
        default=False,
        description="Required when the envelope has children; deletes the whole subtree.",
    ),
    db: Session = Depends(get_db),
) -> None:
    envelope = _get_or_404(envelope_id, db)
    if is_system_envelope(envelope):
        raise HTTPException(
            status_code=409,
            detail="System envelopes cannot be deleted",
        )
    has_children = bool(descendant_envelope_ids(db, envelope_id))
    if has_children and not cascade_subenvelopes:
        raise HTTPException(
            status_code=409,
            detail=(
                "This envelope has sub-envelopes. Use GET /envelopes/{id}/deletion-impact "
                "to list them, confirm with the user, then DELETE with "
                "cascade_subenvelopes=true."
            ),
        )
    order = envelope_subtree_delete_order(db, envelope_id)
    for eid in order:
        row = db.get(Envelope, eid)
        if row is not None:
            db.delete(row)
    db.commit()
    log.info("envelopes_deleted_subtree", root_id=envelope_id, count=len(order))
