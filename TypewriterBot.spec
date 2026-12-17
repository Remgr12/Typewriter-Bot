# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for portable single-file TypewriterBot binaries."""

from pathlib import Path
import sys

import selenium
from selenium.webdriver.common.selenium_manager import SeleniumManager
from PyInstaller.utils.hooks import collect_data_files

selenium_pkg_dir = Path(selenium.__file__).resolve().parent
sm_binary = SeleniumManager._get_binary().resolve()
sm_rel_dir = str(Path("selenium") / sm_binary.parent.relative_to(selenium_pkg_dir))

datas = collect_data_files("selenium") + collect_data_files("qtawesome")
binaries = [(str(sm_binary), sm_rel_dir)]

excludes = [
    "tkinter",
    "unittest",
    "pytest",
    "PySide6.QtNetwork",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtXml",
    "PySide6.QtOpenGL",
    "PySide6.QtPdf",
]

a = Analysis(
    ["run_bot.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=[
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        "qtawesome",
        "qtpy",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="TypewriterBot",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name="TypewriterBot.app",
        icon=None,
        bundle_identifier="at.typewriter.edubot",
    )
