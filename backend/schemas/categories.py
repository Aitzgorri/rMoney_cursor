from datetime import datetime

from pydantic import BaseModel, ConfigDict

from models.finance import CategoryType


class CategoryCreate(BaseModel):
    name: str
    type: CategoryType = CategoryType.expense


class CategoryUpdate(BaseModel):
    name: str | None = None
    type: CategoryType | None = None


class CategoryOut(CategoryCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
