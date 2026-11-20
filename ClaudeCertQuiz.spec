# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Claude Certification MCQ Quiz (standalone one-file EXE).

Entry point: launcher.py — runs the Streamlit app in-process, auto-opens the
browser, and closes down when the window is closed.

App modules are shipped as real .py files under sys._MEIPASS so that
`claude_mcq_quiz.py` can be executed by `streamlit run` and its imports resolve
from the extracted files (path_utils adds the bundle dir to sys.path).
streamlit's static assets + vendor files are collected via collect_all and the
runtime hook redirects file_util.get_static_dir to _MEIPASS/streamlit/static.
"""

from PyInstaller.utils.hooks import collect_all
from pathlib import Path

APP_DIR = Path(SPECPATH)

datas = []
binaries = []
hiddenimports = []

for pkg in ("streamlit", "anthropic"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

# Local app modules shipped as real files (importable + runnable by streamlit).
app_py = [
    "ai_service.py",
    "analytics.py",
    "claude_mcq_quiz.py",
    "config.py",
    "constants.py",
    "database.py",
    "path_utils.py",
    "question_source.py",
    "quiz_engine.py",
    "rapidfire_engine.py",
    "ui_components.py",
]
for name in app_py:
    datas.append((str(APP_DIR / name), "."))

# Data assets the app reads at runtime.
datas += [
    (str(APP_DIR / "Claude_Question_Bank.db"), "."),
    (str(APP_DIR / "claude-certification.yaml"), "."),
    (str(APP_DIR / ".streamlit" / "config.toml"), ".streamlit"),
]

a = Analysis(
    [str(APP_DIR / "launcher.py")],
    pathex=[str(APP_DIR), str(APP_DIR / "venv" / "Lib" / "site-packages")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(APP_DIR / "runtime_hooks" / "streamlit_paths_hook.py")],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ClaudeCertQuiz",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(APP_DIR / "Perficient.ico"),
)