"""
Application configuration.

Reads config.toml from the platform-specific config directory.
Creates the file with sane defaults on first run.

Platform config dirs:
  Windows : %APPDATA%\\rMoney\\config.toml
  macOS   : ~/Library/Application Support/rMoney/config.toml
  Linux   : ~/.config/rMoney/config.toml
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path

import platformdirs
import tomli_w

APP_NAME = "rMoney"


@dataclass(frozen=True)
class Settings:
    db_path: Path
    host: str
    port: int
    log_level: str
    backup_dir: Path
    backup_max_days: int
    log_dir: Path


def _config_dir() -> Path:
    return Path(platformdirs.user_config_dir(APP_NAME))


def _data_dir() -> Path:
    return Path(platformdirs.user_data_dir(APP_NAME))


def _write_defaults(config_path: Path, data_dir: Path) -> None:
    """Write a config.toml with default values."""
    defaults: dict = {
        "database": {
            "path": str(data_dir / "rmoney.db"),
        },
        "server": {
            "host": "127.0.0.1",
            "port": 8000,
        },
        "backup": {
            "dir": str(data_dir / "backups"),
            "max_days": 30,
        },
        "logging": {
            "level": "INFO",
        },
    }
    config_path.write_bytes(tomli_w.dumps(defaults).encode())


def load_settings() -> Settings:
    """Load settings from config.toml, creating it with defaults if absent."""
    config_dir = _config_dir()
    config_path = config_dir / "config.toml"
    _data_dir_path = _data_dir()

    if not config_path.exists():
        config_dir.mkdir(parents=True, exist_ok=True)
        _data_dir_path.mkdir(parents=True, exist_ok=True)
        _write_defaults(config_path, _data_dir_path)

    with open(config_path, "rb") as fh:
        raw = tomllib.load(fh)

    data_dir = _data_dir()
    return Settings(
        db_path=Path(raw["database"]["path"]),
        host=raw.get("server", {}).get("host", "127.0.0.1"),
        port=int(raw.get("server", {}).get("port", 8000)),
        backup_dir=Path(raw.get("backup", {}).get("dir", str(data_dir / "backups"))),
        backup_max_days=int(raw.get("backup", {}).get("max_days", 30)),
        log_level=raw.get("logging", {}).get("level", "INFO"),
        log_dir=Path(platformdirs.user_log_dir(APP_NAME)),
    )


# Module-level singleton — loaded once when the module is first imported.
settings = load_settings()
