"""
Application configuration.

Reads config.toml from the platform-specific config directory.
Creates the file with sane defaults on first run.

Platform config dirs:
  Windows : %APPDATA%\\rMoney\\config.toml
  macOS   : ~/Library/Application Support/rMoney/config.toml
  Linux   : ~/.config/rMoney/config.toml

Sensitive fields (password_hash, jwt_secret) are excluded from __repr__
to prevent them from appearing in log output.
"""

import secrets
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import platformdirs
import tomli_w

APP_NAME = "rMoney"
# Shipped app + GitHub Releases tag should stay in sync (semver). Update check compares /health to releases/latest.
APP_VERSION = "1.0.1"


@dataclass
class Settings:
    db_path: Path
    host: str
    port: int
    log_level: str
    backup_dir: Path
    backup_max_days: int
    log_dir: Path
    network_mode: bool = False
    password_hash: str | None = field(default=None, repr=False)
    jwt_secret: str = field(default="", repr=False)
    jwt_expiry_hours: int = 24

    def save(self) -> None:
        """Persist current settings to config.toml."""
        config_path = _config_dir() / "config.toml"
        data: dict = {
            "database": {"path": str(self.db_path)},
            "server": {"host": self.host, "port": self.port},
            "backup": {"dir": str(self.backup_dir), "max_days": self.backup_max_days},
            "logging": {"level": self.log_level},
            "network": {
                "mode": self.network_mode,
                "password_hash": self.password_hash or "",
                "jwt_secret": self.jwt_secret,
                "jwt_expiry_hours": self.jwt_expiry_hours,
            },
        }
        config_path.write_bytes(tomli_w.dumps(data).encode())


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
        "network": {
            "mode": False,
            "password_hash": "",
            "jwt_secret": secrets.token_hex(32),
            "jwt_expiry_hours": 24,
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

    network = raw.get("network", {})
    jwt_secret = network.get("jwt_secret", "").strip()
    if not jwt_secret:
        # Migrate: config exists but predates the network section — generate and persist.
        jwt_secret = secrets.token_hex(32)
        network["jwt_secret"] = jwt_secret
        raw["network"] = network
        config_path.write_bytes(
            tomli_w.dumps(raw).encode()
        )

    _data_dir_path = _data_dir()
    return Settings(
        db_path=Path(raw["database"]["path"]),
        host=raw.get("server", {}).get("host", "127.0.0.1"),
        port=int(raw.get("server", {}).get("port", 8000)),
        backup_dir=Path(raw.get("backup", {}).get("dir", str(_data_dir_path / "backups"))),
        backup_max_days=int(raw.get("backup", {}).get("max_days", 30)),
        log_level=raw.get("logging", {}).get("level", "INFO"),
        log_dir=Path(platformdirs.user_log_dir(APP_NAME)),
        network_mode=bool(network.get("mode", False)),
        password_hash=network.get("password_hash") or None,
        jwt_secret=jwt_secret,
        jwt_expiry_hours=int(network.get("jwt_expiry_hours", 24)),
    )


# Module-level singleton — loaded once when the module is first imported.
settings = load_settings()
