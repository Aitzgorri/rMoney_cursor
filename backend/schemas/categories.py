from datetime import datetime

from pydantic import BaseModel, ConfigDict

from models.finance import CategoryType


class CategoryCreate(BaseModel):
    name: str
    type: CategoryType = CategoryType.expense
    parent_id: int | None = None


class CategoryUpdate(BaseModel):
    name: str | None = None
    type: CategoryType | None = None
    parent_id: int | None = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: CategoryType
    parent_id: int | None
    display_path: str
    created_at: datetime
    updated_at: datetime


class CategoryDeletionItem(BaseModel):
    id: int
    display_path: str


class CategoryDeletionImpactOut(BaseModel):
    """Categories removed when deleting the target (itself + all descendants)."""

    categories: list[CategoryDeletionItem]
