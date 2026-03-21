"""
Database backup service.

Public API:
  create_backup(db_path, backup_dir) -> Path
  prune_backups(backup_dir, max_age_days) -> int
  run_scheduled_backup(db_path, backup_dir, max_age_days) -> None  (APScheduler entry point)
  list_backups(backup_dir) -> list[dict]
"""

from __future__ import annotations

import shutil
from datetime import datetime, timedelta
from pathlib import Path

import structlog

log = structlog.get_logger()

_BACKUP_GLOB = "rmoney_backup_*.db"


def create_backup(db_path: Path, backup_dir: Path) -> Path:
    """
    Copy *db_path* to *backup_dir* with a timestamp filename.
    Returns the path of the newly created backup file.
    Raises FileNotFoundError if the source database does not exist.
    """
    if not db_path.exists():
        raise FileNotFoundError(f"Database file not found: {db_path}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = backup_dir / f"rmoney_backup_{timestamp}.db"
    shutil.copy2(db_path, dest)
    log.info("backup_created", path=str(dest), size_bytes=dest.stat().st_size)
    return dest


def prune_backups(backup_dir: Path, max_age_days: int = 30) -> int:
    """
    Delete backup files in *backup_dir* that are older than *max_age_days*.
    Returns the number of files removed.
    """
    if not backup_dir.exists():
        return 0

    cutoff = datetime.now() - timedelta(days=max_age_days)
    removed = 0
    for f in backup_dir.glob(_BACKUP_GLOB):
        if datetime.fromtimestamp(f.stat().st_mtime) < cutoff:
            f.unlink()
            removed += 1
            log.info("backup_pruned", path=str(f))
    return removed


def list_backups(backup_dir: Path) -> list[dict]:
    """Return a list of backup file metadata dicts, newest first."""
    if not backup_dir.exists():
        return []
    return sorted(
        [
            {
                "name": f.name,
                "path": str(f),
                "size_bytes": f.stat().st_size,
                "modified_at": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
            }
            for f in backup_dir.glob(_BACKUP_GLOB)
        ],
        key=lambda d: d["name"],
        reverse=True,
    )


def run_scheduled_backup(
    db_path: Path, backup_dir: Path, max_age_days: int = 30
) -> None:
    """
    Create a backup and prune old ones.
    Called daily by the APScheduler job in main.py.
    Errors are caught and logged so they never crash the scheduler.
    """
    try:
        path = create_backup(db_path, backup_dir)
        pruned = prune_backups(backup_dir, max_age_days)
        log.info("scheduled_backup_completed", path=str(path), pruned=pruned)
    except Exception:
        log.exception("scheduled_backup_failed")
