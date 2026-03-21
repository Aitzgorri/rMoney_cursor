"""Import profile ORM model — saved CSV/OFX column mapping configurations."""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database import Base
from models._base import TimestampMixin


class ImportProfile(TimestampMixin, Base):
    """
    A saved mapping profile for a specific bank or broker's CSV/OFX export format.
    field_mappings stores the column→field mapping as a JSON string.
    """

    __tablename__ = "import_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    field_mappings: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
