import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Category, CategoryType
from schemas.categories import CategoryCreate, CategoryOut, CategoryUpdate

log = structlog.get_logger()
router = APIRouter(prefix="/categories", tags=["categories"])


def _get_or_404(category_id: int, db: Session) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


@router.get("/", response_model=list[CategoryOut])
async def list_categories(
    type: CategoryType | None = None,
    db: Session = Depends(get_db),
) -> list[Category]:
    q = db.query(Category)
    if type is not None:
        q = q.filter(Category.type == type)
    return q.order_by(Category.name).all()


@router.post("/", response_model=CategoryOut, status_code=201)
async def create_category(
    data: CategoryCreate, db: Session = Depends(get_db)
) -> Category:
    category = Category(**data.model_dump())
    db.add(category)
    try:
        db.commit()
        db.refresh(category)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A category with that name already exists for this type",
        )
    return category


@router.get("/{category_id}", response_model=CategoryOut)
async def get_category(category_id: int, db: Session = Depends(get_db)) -> Category:
    return _get_or_404(category_id, db)


@router.patch("/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: int, data: CategoryUpdate, db: Session = Depends(get_db)
) -> Category:
    category = _get_or_404(category_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(category, field, value)
    try:
        db.commit()
        db.refresh(category)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A category with that name already exists for this type",
        )
    return category


@router.delete("/{category_id}", status_code=204)
async def delete_category(category_id: int, db: Session = Depends(get_db)) -> None:
    category = _get_or_404(category_id, db)
    db.delete(category)
    db.commit()
