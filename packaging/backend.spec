# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for the rMoney backend.
# Produces a single self-contained .exe that starts the FastAPI server.
#
# Build command (run from the project root with the backend venv active):
#   pyinstaller packaging/backend.spec --distpath dist --workpath build/pyinstaller
#
# Output: dist/rMoney-backend.exe  (Windows)
#         dist/rMoney-backend      (macOS / Linux)

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

backend_dir = Path("backend").resolve()

# ---------------------------------------------------------------------------
# Gather data files and hidden imports from packages that PyInstaller
# cannot fully analyse at build time (dynamic imports, entry points, etc.)
# ---------------------------------------------------------------------------

extra_datas = []
extra_binaries = []
extra_hiddenimports = []

for pkg in ("apscheduler", "alembic", "cryptography", "jose"):
    d, b, h = collect_all(pkg)
    extra_datas += d
    extra_binaries += b
    extra_hiddenimports += h

# tzdata is needed by APScheduler for cron timezone handling
extra_datas += collect_data_files("tzdata")

# ---------------------------------------------------------------------------
# Application data files that must be bundled alongside the Python code
# ---------------------------------------------------------------------------

app_datas = [
    # Alembic configuration and migrations
    (str(backend_dir / "alembic.ini"), "."),
    (str(backend_dir / "alembic"), "alembic"),
]

# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

a = Analysis(
    [str(backend_dir / "main.py")],
    pathex=[str(backend_dir)],
    binaries=extra_binaries,
    datas=app_datas + extra_datas,
    hiddenimports=extra_hiddenimports + [
        # uvicorn internals not auto-detected
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
        # SQLAlchemy dialect
        "sqlalchemy.dialects.sqlite",
        # bcrypt (C extension; ensure it is included)
        "bcrypt",
        # ofxparse
        "ofxparse",
        # python-multipart (file upload support)
        "multipart",
        "python_multipart",
        # structlog
        "structlog",
        # platformdirs
        "platformdirs",
        # tomli_w
        "tomli_w",
        # App packages — ensure all submodules are found
        "middleware",
        "middleware.auth",
        "services",
        "services.auth",
        "services.backup",
        "services.import_export",
        "routers",
        "routers.accounts",
        "routers.auth",
        "routers.backup",
        "routers.categories",
        "routers.envelopes",
        "routers.export_",
        "routers.import_",
        "routers.import_profiles",
        "routers.payees",
        "routers.plans",
        "routers.recurrences",
        "routers.transactions",
        "schemas",
        "schemas.accounts",
        "schemas.auth",
        "schemas.categories",
        "schemas.envelopes",
        "schemas.import_export",
        "schemas.payees",
        "schemas.plans",
        "schemas.recurrences",
        "schemas.transactions",
        "models",
        "models._base",
        "models.finance",
        "models.import_profile",
        "models.investments",
    ],
    noarchive=False,
    # Tell PyInstaller where the app source lives so relative imports resolve.
    module_collection_mode={"main": "py"},
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="rMoney-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    # Keep the console window open — startup errors and structlog output are visible.
    console=True,
    onefile=True,
)
