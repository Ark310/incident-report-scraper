# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], []
# vaderSentiment ships a data file (vader_lexicon.txt) loaded at import — collect_all
# guarantees it's bundled (not just the module).
for pkg in ("playwright", "PySide6", "vaderSentiment"):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

datas += [("incident_scraper/assets", "assets")]   # theme.asset_path reads sys._MEIPASS/assets when frozen
hiddenimports += [
    "keyring", "keyring.backends", "keyring.backends.Windows",
    "keyring.backends.fail", "keyring.credentials",
    "openpyxl",
]

a = Analysis(
    ["run_app.py"],   # top-level entry: absolute import keeps package context (frozen __main__)
    pathex=["."],
    binaries=binaries, datas=datas, hiddenimports=hiddenimports,
    hookspath=[], runtime_hooks=[],
    excludes=[
        "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
        "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput",
        "PySide6.Qt3DLogic", "PySide6.Qt3DExtras", "PySide6.Qt3DAnimation",
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=None)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="ContosoIncidentReportScraper",
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False,
    icon="incident_scraper/assets/incident_icon.ico",
)
coll = COLLECT(
    exe, a.binaries, a.zipfiles, a.datas,
    strip=False, upx=False, name="ContosoIncidentReportScraper-v1.0.0",
)
