"""
Tests for the backup service and backup endpoints.

Service tests use pytest's tmp_path fixture — no real DB files required.
Endpoint tests monkeypatch the service layer so tests stay side-effect free.
"""

import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from services.backup import create_backup, list_backups, prune_backups


# ---------------------------------------------------------------------------
# Service unit tests (pure filesystem, no FastAPI)
# ---------------------------------------------------------------------------


class TestCreateBackup:
    def test_creates_file_in_backup_dir(self, tmp_path):
        db = tmp_path / "test.db"
        db.write_bytes(b"SQLite format 3\x00fake")
        backup_dir = tmp_path / "backups"

        result = create_backup(db, backup_dir)

        assert result.exists()
        assert backup_dir.exists()
        assert result.name.startswith("rmoney_backup_")
        assert result.suffix == ".db"

    def test_backup_content_matches_source(self, tmp_path):
        db = tmp_path / "test.db"
        content = b"important data 12345"
        db.write_bytes(content)
        backup_dir = tmp_path / "backups"

        result = create_backup(db, backup_dir)

        assert result.read_bytes() == content

    def test_creates_backup_dir_if_missing(self, tmp_path):
        db = tmp_path / "test.db"
        db.write_bytes(b"data")
        backup_dir = tmp_path / "nested" / "backups"

        create_backup(db, backup_dir)

        assert backup_dir.exists()

    def test_raises_if_db_missing(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="Database file not found"):
            create_backup(tmp_path / "nonexistent.db", tmp_path / "backups")

    def test_sequential_backups_have_unique_names(self, tmp_path):
        db = tmp_path / "test.db"
        db.write_bytes(b"data")
        backup_dir = tmp_path / "backups"

        # Sleep 1 second to ensure different timestamps
        b1 = create_backup(db, backup_dir)
        time.sleep(1)
        b2 = create_backup(db, backup_dir)

        assert b1.name != b2.name


class TestPruneBackups:
    def _old_backup(self, backup_dir: Path, days_ago: int) -> Path:
        """Create a fake backup file with a past mtime."""
        backup_dir.mkdir(parents=True, exist_ok=True)
        ts = (datetime.now() - timedelta(days=days_ago)).strftime("%Y%m%d_%H%M%S")
        f = backup_dir / f"rmoney_backup_{ts}.db"
        f.write_bytes(b"old backup")
        past = (datetime.now() - timedelta(days=days_ago)).timestamp()
        import os
        os.utime(f, (past, past))
        return f

    def test_removes_old_backups(self, tmp_path):
        backup_dir = tmp_path / "backups"
        old = self._old_backup(backup_dir, days_ago=31)
        assert old.exists()

        removed = prune_backups(backup_dir, max_age_days=30)

        assert removed == 1
        assert not old.exists()

    def test_keeps_recent_backups(self, tmp_path):
        backup_dir = tmp_path / "backups"
        recent = self._old_backup(backup_dir, days_ago=5)

        removed = prune_backups(backup_dir, max_age_days=30)

        assert removed == 0
        assert recent.exists()

    def test_returns_zero_when_dir_missing(self, tmp_path):
        removed = prune_backups(tmp_path / "no_such_dir")
        assert removed == 0

    def test_prunes_only_matching_glob(self, tmp_path):
        backup_dir = tmp_path / "backups"
        backup_dir.mkdir()
        other = backup_dir / "some_other_file.txt"
        other.write_text("keep me")
        import os
        past = (datetime.now() - timedelta(days=60)).timestamp()
        os.utime(other, (past, past))

        removed = prune_backups(backup_dir, max_age_days=30)

        assert removed == 0
        assert other.exists()


class TestListBackups:
    def test_empty_when_dir_missing(self, tmp_path):
        result = list_backups(tmp_path / "no_backups")
        assert result == []

    def test_returns_all_backups(self, tmp_path):
        backup_dir = tmp_path / "backups"
        backup_dir.mkdir()
        for i in range(3):
            (backup_dir / f"rmoney_backup_2024010{i+1}_000000.db").write_bytes(b"x")

        result = list_backups(backup_dir)

        assert len(result) == 3

    def test_sorted_newest_first(self, tmp_path):
        backup_dir = tmp_path / "backups"
        backup_dir.mkdir()
        names = [
            "rmoney_backup_20240101_000000.db",
            "rmoney_backup_20240303_000000.db",
            "rmoney_backup_20240202_000000.db",
        ]
        for n in names:
            (backup_dir / n).write_bytes(b"x")

        result = list_backups(backup_dir)

        assert result[0]["name"] == "rmoney_backup_20240303_000000.db"
        assert result[-1]["name"] == "rmoney_backup_20240101_000000.db"

    def test_entry_has_expected_keys(self, tmp_path):
        backup_dir = tmp_path / "backups"
        backup_dir.mkdir()
        (backup_dir / "rmoney_backup_20240101_120000.db").write_bytes(b"content")

        result = list_backups(backup_dir)

        assert len(result) == 1
        entry = result[0]
        assert {"name", "path", "size_bytes", "modified_at"} <= entry.keys()
        assert entry["size_bytes"] == 7


# ---------------------------------------------------------------------------
# Endpoint tests (monkeypatched service layer)
# ---------------------------------------------------------------------------


class TestBackupEndpoints:
    """
    Endpoint tests monkeypatch the entire `settings` object (using dataclasses.replace
    to work around the frozen dataclass) and/or the service functions.
    """

    def test_list_backups_returns_empty_list(self, client, monkeypatch):
        monkeypatch.setattr("routers.backup.list_backups", lambda _: [])
        r = client.get("/backup/")
        assert r.status_code == 200
        assert r.json() == []

    def test_list_backups_returns_entries(self, client, monkeypatch):
        fake = [{"name": "rmoney_backup_20240101_000000.db", "path": "/x", "size_bytes": 100, "modified_at": "2024-01-01T00:00:00"}]
        monkeypatch.setattr("routers.backup.list_backups", lambda _: fake)
        r = client.get("/backup/")
        assert r.status_code == 200
        assert r.json() == fake

    def test_trigger_backup_success(self, client, monkeypatch, tmp_path):
        import dataclasses
        from config import settings as real_settings

        db = tmp_path / "rmoney.db"
        db.write_bytes(b"fake db")
        backup_dir = tmp_path / "backups"
        fake_backup = backup_dir / "rmoney_backup_20240601_120000.db"

        fake_settings = dataclasses.replace(
            real_settings, db_path=db, backup_dir=backup_dir, backup_max_days=30
        )
        monkeypatch.setattr("routers.backup.settings", fake_settings)

        def _create(db_path, bdir):
            bdir.mkdir(parents=True, exist_ok=True)
            fake_backup.write_bytes(b"backup content")
            return fake_backup

        monkeypatch.setattr("routers.backup.create_backup", _create)
        monkeypatch.setattr("routers.backup.prune_backups", lambda *a, **kw: 0)

        r = client.post("/backup/")
        assert r.status_code == 201
        body = r.json()
        assert body["backup"] == "rmoney_backup_20240601_120000.db"
        assert body["pruned_old_backups"] == 0

    def test_trigger_backup_missing_db_returns_409(self, client, monkeypatch, tmp_path):
        import dataclasses
        from config import settings as real_settings

        fake_settings = dataclasses.replace(real_settings, db_path=tmp_path / "nonexistent.db")
        monkeypatch.setattr("routers.backup.settings", fake_settings)

        r = client.post("/backup/")
        assert r.status_code == 409
