# -*- mode: python ; coding: utf-8 -*-

import os
import sys
from PyInstaller.utils.hooks import collect_submodules

BASE_DIR = r"C:\nexus agente bor"
PROCESSING_DIR = os.path.join(BASE_DIR, "Procesamiento")

sys.path.insert(0, BASE_DIR)
sys.path.insert(0, PROCESSING_DIR)

hiddenimports = [
    "agente",
    "orquestador",
    "gemini",
    "cargar_datos",
    "validacion",
    "clasificacion",
    "exploracion",
    "analisis_estadistico",
    "normalizacion",
    "limpieza",
    "reportes",
    "insights",
    "powerbi",
    "conocimiento_local",
]

hiddenimports += collect_submodules("Procesamiento")
hiddenimports += collect_submodules("red_neuronal")
hiddenimports = sorted(set(hiddenimports))

a = Analysis(
    ["agente_consola.py"],
    pathex=[BASE_DIR, PROCESSING_DIR],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="NEXUS",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="NEXUS",
)