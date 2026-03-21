import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Account
from schemas.accounts import AccountCreate, AccountOut, AccountUpdate

log = structlog.get_logger()
router = APIRouter(prefix="/accounts", tags=["accounts"])


def _get_or_404(account_id: int, db: Session) -> Account:
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.get("/", response_model=list[AccountOut])
async def list_accounts(
    active_only: bool = False,
    db: Session = Depends(get_db),
) -> list[Account]:
    q = db.query(Account)
    if active_only:
        q = q.filter(Account.is_active.is_(True))
    return q.order_by(Account.name).all()


@router.post("/", response_model=AccountOut, status_code=201)
async def create_account(
    data: AccountCreate, db: Session = Depends(get_db)
) -> Account:
    account = Account(**data.model_dump())
    db.add(account)
    try:
        db.commit()
        db.refresh(account)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with that name already exists")
    log.info("account_created", id=account.id, name=account.name)
    return account


@router.get("/{account_id}", response_model=AccountOut)
async def get_account(account_id: int, db: Session = Depends(get_db)) -> Account:
    return _get_or_404(account_id, db)


@router.patch("/{account_id}", response_model=AccountOut)
async def update_account(
    account_id: int, data: AccountUpdate, db: Session = Depends(get_db)
) -> Account:
    account = _get_or_404(account_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return account


@router.delete("/{account_id}", status_code=204)
async def delete_account(account_id: int, db: Session = Depends(get_db)) -> None:
    account = _get_or_404(account_id, db)
    if account.transactions:
        raise HTTPException(
            status_code=409,
            detail="Account has transactions and cannot be deleted. Deactivate it instead.",
        )
    db.delete(account)
    db.commit()
    log.info("account_deleted", id=account_id)
