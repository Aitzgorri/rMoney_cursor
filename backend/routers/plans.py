import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models.finance import PeriodType, Plan, PlanType
from schemas.plans import PlanCreate, PlanOut, PlanUpdate

log = structlog.get_logger()
router = APIRouter(prefix="/plans", tags=["plans"])


def _get_or_404(plan_id: int, db: Session) -> Plan:
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return plan


@router.get("/", response_model=list[PlanOut])
async def list_plans(
    plan_type: PlanType | None = None,
    period_type: PeriodType | None = None,
    category_id: int | None = None,
    envelope_id: int | None = None,
    db: Session = Depends(get_db),
) -> list[Plan]:
    q = db.query(Plan)
    if plan_type is not None:
        q = q.filter(Plan.plan_type == plan_type)
    if period_type is not None:
        q = q.filter(Plan.period_type == period_type)
    if category_id is not None:
        q = q.filter(Plan.category_id == category_id)
    if envelope_id is not None:
        q = q.filter(Plan.envelope_id == envelope_id)
    return q.order_by(Plan.start_date.desc(), Plan.name).all()


@router.post("/", response_model=PlanOut, status_code=201)
async def create_plan(data: PlanCreate, db: Session = Depends(get_db)) -> Plan:
    plan = Plan(**data.model_dump())
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


@router.get("/{plan_id}", response_model=PlanOut)
async def get_plan(plan_id: int, db: Session = Depends(get_db)) -> Plan:
    return _get_or_404(plan_id, db)


@router.patch("/{plan_id}", response_model=PlanOut)
async def update_plan(
    plan_id: int, data: PlanUpdate, db: Session = Depends(get_db)
) -> Plan:
    plan = _get_or_404(plan_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(plan, field, value)
    db.commit()
    db.refresh(plan)
    return plan


@router.delete("/{plan_id}", status_code=204)
async def delete_plan(plan_id: int, db: Session = Depends(get_db)) -> None:
    plan = _get_or_404(plan_id, db)
    db.delete(plan)
    db.commit()
