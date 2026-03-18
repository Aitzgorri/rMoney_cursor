# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for the rMoney backend.
# Produces a single .exe that starts the FastAPI server on launch.
#
# Build command (run from project root with venv active):
#   pyinstaller packaging/backend.spec

import sys
from pathlib import Path

backend_dir = Path("backend").resolve()

a = Analysis(
    [str(backend_dir / "main.py")],
    pathex=[str(backend_dir)],
    binaries=[],
    datas=[],
    hiddenimports=[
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
        "sqlalchemy.dialects.sqlite",
    ],
    noarchive=False,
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
    console=True,   # Keep console visible so startup errors are readable
    onefile=True,
)
