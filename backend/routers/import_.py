"""Import endpoints — CSV, OFX/QFX, JSON preview and confirm."""

import json

import structlog
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from database import get_db
from schemas.import_export import (
    CsvColumnMapping,
    ImportConfirmIn,
    ImportPreviewOut,
    ImportResultOut,
)
from services.import_export import (
    build_preview,
    confirm_import,
    parse_csv,
    parse_json,
    parse_ofx,
)

log = structlog.get_logger()
router = APIRouter(prefix="/import", tags=["import"])


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------


@router.post("/transactions/csv/preview", response_model=ImportPreviewOut)
async def preview_csv(
    file: UploadFile,
    mapping: str = Form(..., description="JSON-encoded CsvColumnMapping"),
    db: Session = Depends(get_db),
) -> ImportPreviewOut:
    """
    Parse a CSV file and return a dry-run preview.
    No data is written to the database.
    """
    try:
        col_mapping = CsvColumnMapping.model_validate_json(mapping)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid column mapping: {exc}")

    content = await file.read()
    candidates = parse_csv(content, col_mapping)
    return build_preview(candidates, db)


@router.post("/transactions/ofx/preview", response_model=ImportPreviewOut)
async def preview_ofx(
    file: UploadFile,
    account_id: int = Form(...),
    currency: str = Form(default="EUR"),
    db: Session = Depends(get_db),
) -> ImportPreviewOut:
    """
    Parse an OFX/QFX bank statement and return a dry-run preview.
    No data is written to the database.
    """
    content = await file.read()
    candidates = parse_ofx(content, account_id, currency.upper())
    return build_preview(candidates, db)


@router.post("/transactions/json/preview", response_model=ImportPreviewOut)
async def preview_json(
    file: UploadFile,
    account_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
) -> ImportPreviewOut:
    """
    Parse a JSON array of transactions and return a dry-run preview.
    No data is written to the database.
    """
    content = await file.read()
    candidates = parse_json(content, account_id_override=account_id)
    return build_preview(candidates, db)


# ---------------------------------------------------------------------------
# Confirm (shared across all formats)
# ---------------------------------------------------------------------------


@router.post("/transactions/confirm", response_model=ImportResultOut, status_code=201)
async def confirm(
    data: ImportConfirmIn,
    db: Session = Depends(get_db),
) -> ImportResultOut:
    """
    Commit a previously previewed import.
    The client sends back the list of valid transactions from the preview step.
    Exact duplicates are silently skipped.
    """
    try:
        return confirm_import(data.transactions, db)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
