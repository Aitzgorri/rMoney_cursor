import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Category, CategoryType
from schemas.categories import (
    CategoryCreate,
    CategoryDeletionImpactOut,
    CategoryDeletionItem,
    CategoryOut,
    CategoryUpdate,
)
from services.category_hierarchy import (
    category_deletion_impact,
    category_display_path,
    category_parent_assignment_error,
    category_subtree_delete_order,
    descendant_category_ids,
)

log = structlog.get_logger()
router = APIRouter(prefix="/categories", tags=["categories"])


def _get_or_404(category_id: int, db: Session) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


def _to_out(db: Session, category: Category) -> CategoryOut:
    return CategoryOut(
        id=category.id,
        name=category.name,
        type=category.type,
        parent_id=category.parent_id,
        display_path=category_display_path(db, category),
        created_at=category.created_at,
        updated_at=category.updated_at,
    )


@router.get("/", response_model=list[CategoryOut])
async def list_categories(
    type: CategoryType | None = None,
    db: Session = Depends(get_db),
) -> list[CategoryOut]:
    q = db.query(Category)
    if type is not None:
        q = q.filter(Category.type == type)
    rows = q.all()
    outs = [_to_out(db, c) for c in rows]
    outs.sort(key=lambda o: o.display_path.lower())
    return outs


@router.post("/", response_model=CategoryOut, status_code=201)
async def create_category(
    data: CategoryCreate, db: Session = Depends(get_db)
) -> CategoryOut:
    name = data.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Category name is required")

    eff_type = data.type
    parent_id = data.parent_id
    if parent_id is not None:
        parent = db.get(Category, parent_id)
        if parent is None:
            raise HTTPException(status_code=400, detail="Parent category not found")
        eff_type = parent.type

    err = category_parent_assignment_error(
        db, category_id=None, parent_id=parent_id, category_type=eff_type
    )
    if err:
        raise HTTPException(status_code=400, detail=err)

    category = Category(name=name, type=eff_type, parent_id=parent_id)
    db.add(category)
    try:
        db.commit()
        db.refresh(category)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A category with that name already exists under the same parent",
        )
    return _to_out(db, category)


@router.get("/{category_id}/deletion-impact", response_model=CategoryDeletionImpactOut)
async def category_deletion_impact_endpoint(
    category_id: int, db: Session = Depends(get_db)
) -> CategoryDeletionImpactOut:
    _get_or_404(category_id, db)
    rows = category_deletion_impact(db, category_id)
    return CategoryDeletionImpactOut(
        categories=[CategoryDeletionItem(id=i, display_path=p) for i, p in rows],
    )


@router.get("/{category_id}", response_model=CategoryOut)
async def get_category(category_id: int, db: Session = Depends(get_db)) -> CategoryOut:
    return _to_out(db, _get_or_404(category_id, db))


@router.patch("/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: int, data: CategoryUpdate, db: Session = Depends(get_db)
) -> CategoryOut:
    category = _get_or_404(category_id, db)
    payload = data.model_dump(exclude_unset=True)

    if "name" in payload and payload["name"] is not None:
        new_name = payload["name"].strip()
        if not new_name:
            raise HTTPException(status_code=400, detail="Category name is required")
        category.name = new_name

    if "type" in payload and payload["type"] is not None:
        if category.parent_id is not None:
            raise HTTPException(
                status_code=400,
                detail="Subcategory type follows its parent; change or clear the parent first",
            )
        if descendant_category_ids(db, category_id):
            raise HTTPException(
                status_code=400,
                detail="Cannot change type while subcategories exist",
            )
        category.type = payload["type"]

    if "parent_id" in payload:
        new_parent = payload["parent_id"]
        err = category_parent_assignment_error(
            db,
            category_id=category_id,
            parent_id=new_parent,
            category_type=category.type,
        )
        if err:
            raise HTTPException(status_code=400, detail=err)
        category.parent_id = new_parent

    try:
        db.commit()
        db.refresh(category)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A category with that name already exists under the same parent",
        )
    return _to_out(db, category)


@router.delete("/{category_id}", status_code=204)
async def delete_category(
    category_id: int,
    cascade_subcategories: bool = Query(
        default=False,
        description="Required when the category has children; deletes the whole subtree.",
    ),
    db: Session = Depends(get_db),
) -> None:
    category = _get_or_404(category_id, db)
    has_children = bool(descendant_category_ids(db, category_id))
    if has_children and not cascade_subcategories:
        raise HTTPException(
            status_code=409,
            detail=(
                "This category has subcategories. Use GET /categories/{id}/deletion-impact "
                "to list them, confirm with the user, then DELETE with "
                "cascade_subcategories=true."
            ),
        )
    order = category_subtree_delete_order(db, category_id)
    for cid in order:
        row = db.get(Category, cid)
        if row is not None:
            db.delete(row)
    db.commit()
    log.info("categories_deleted_subtree", root_id=category_id, count=len(order))
