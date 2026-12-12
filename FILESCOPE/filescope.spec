# -*- mode: python ; coding: utf-8 -*-
# PyInstaller tanımı:  pyinstaller --noconfirm filescope.spec
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None

hidden = collect_submodules("matplotlib.backends") + ["send2trash", "psutil"]
# Kullanılmayan büyük Qt modüllerini dışarıda bırakarak boyutu küçült
excludes = ["PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore", "PySide6.QtQuick",
            "PySide6.QtQml", "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization",
            "tkinter", "matplotlib.tests", "pytest"]

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=[("assets", "assets")],
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FILESCOPE",
    debug=False,
    strip=False,
    upx=False,
    console=False,                       # konsol penceresi açma
    icon="assets/icons/filescope.ico",
    version="version_info.txt",
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="FILESCOPE")
