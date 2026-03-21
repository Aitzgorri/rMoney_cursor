"""Backup endpoints — manual trigger and listing."""

import structlog
from fastapi import APIRouter, HTTPException

from config import settings
from services.backup import create_backup, list_backups, prune_backups

log = structlog.get_logger()
router = APIRouter(prefix="/backup", tags=["backup"])


@router.post("/", status_code=201)
async def trigger_backup() -> dict:
    """
    Create a database backup immediately.
    Also prunes any backup files older than the configured retention period.
    """
    if not settings.db_path.exists():
        raise HTTPException(
            status_code=409,
            detail="Database file not found — start the app and create some data first.",
        )
    path = create_backup(settings.db_path, settings.backup_dir)
    pruned = prune_backups(settings.backup_dir, settings.backup_max_days)
    return {
        "backup": path.name,
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "pruned_old_backups": pruned,
    }


@router.get("/")
async def get_backups() -> list[dict]:
    """List all available backup files, newest first."""
    return list_backups(settings.backup_dir)
