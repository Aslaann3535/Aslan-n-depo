# -*- mode: python ; coding: utf-8 -*-
# Kullanim: pyinstaller pulse.spec
import os

block_cipher = None
ico = os.path.join("assets", "icons", "pulse.ico")

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=[("assets", "assets")],
    hiddenimports=["pynvml", "winreg"],
    excludes=["tkinter", "matplotlib", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
              "PySide6.Qt3DCore", "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtMultimedia",
              "PySide6.QtCharts", "PySide6.QtDataVisualization"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="PULSE",
    icon=ico if os.path.exists(ico) else None,
    console=False,          # konsol penceresi yok
    uac_admin=False,        # normal kullanici olarak acilir; yonetici gerektiren ozellikler UI'da belirtilir
    upx=False,
)
