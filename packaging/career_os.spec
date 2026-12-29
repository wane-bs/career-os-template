# -*- mode: python ; coding: utf-8 -*-
"""
CareerOS Standalone Application Specification (PyInstaller --onedir v2.1).
Bundles Streamlit UI, FastMCP Server, and CLI tools into an independent distribution.
Enforces strict security exclusions for credentials, secrets, tests, and temporary artifacts.
"""

import os
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, copy_metadata, collect_submodules

# Locate project root dynamically
SPEC_DIR = Path(SPECPATH).resolve()
PROJECT_ROOT = SPEC_DIR.parent if SPEC_DIR.name == "packaging" else SPEC_DIR

block_cipher = None

# Hidden imports & submodules
hiddenimports = [
    "streamlit",
    "streamlit.web.cli",
    "streamlit.runtime.scriptrunner.magic_funcs",
    "keyring",
    "yaml",
    "certifi",
    "scripts.core.config",
    "scripts.core.version",
    "scripts.core.updater",
    "scripts.core.llm_client",
    "scripts.core.cv_ocr_parser",
    "scripts.core.latex_adapter",
    "scripts.core.guardrails",
    "scripts.core.sentinels",
    "scripts.core.stage_token",
    "scripts.core.secret_vault",
    "scripts.core.adk_orchestrator",
    "scripts.core.mcp_server",
    "scripts.core.backup_manager",
    "scripts.core.skill_manager",
    "scripts.core.pdk_cli",
    "scripts.core.ssot_normalizer",
    "scripts.core.database",
    "scripts.core.human_writer",
    "scripts.core.campaign_tracker",
    "scripts.ui.shared",
    "scripts.ui.tab_ssot",
    "scripts.ui.tab_cv_compiler",
    "scripts.ui.tab_interview",
]

def safe_collect_submodules(package_name: str):
    try:
        return collect_submodules(package_name)
    except Exception:
        return []

hiddenimports += safe_collect_submodules("keyring.backends")
hiddenimports += safe_collect_submodules("scripts")
hiddenimports += safe_collect_submodules("google.adk")
hiddenimports += safe_collect_submodules("google.genai")
hiddenimports += safe_collect_submodules("mcp")
hiddenimports = sorted(list(set(hiddenimports)))

datas = []

def safe_copy_metadata(pkg: str):
    try:
        return copy_metadata(pkg)
    except Exception:
        return []

def safe_collect_data(pkg: str):
    try:
        return collect_data_files(pkg)
    except Exception:
        return []

for pkg in ["streamlit", "google-adk", "google.adk", "google-genai", "google.genai", "mcp", "keyring", "pyyaml", "certifi"]:
    datas += safe_copy_metadata(pkg)

datas += safe_collect_data("streamlit")
datas += safe_collect_data("certifi")

# Embed application data: ui_app.py, scripts/, cv/, metadata/, template.config.json, .env.example, .agents/
# Strict security exclusion: .env, .git/, dist/, tests/, __pycache__/, *.pyc, PDF/aux files
EXCLUDE_EXTS = {".pyc", ".pdf", ".aux", ".log", ".fls", ".fdb_latexmk", ".synctex.gz", ".out", ".toc"}
EXCLUDE_DIRS = {".git", "dist", "build", "tests", "__pycache__", ".pytest_cache", ".venv", "venv", ".backups", ".state", "profiles"}
EXCLUDE_FILENAMES = {".env"}

def collect_app_tree(relative_folder: str):
    folder_path = PROJECT_ROOT / relative_folder
    if not folder_path.exists():
        return
    for root, dirs, files in os.walk(folder_path):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for f in files:
            if f == ".env" or (f.startswith(".env") and f != ".env.example"):
                continue
            src_file = Path(root) / f
            if src_file.suffix.lower() in EXCLUDE_EXTS:
                continue
            rel_file = src_file.relative_to(PROJECT_ROOT)
            dest_dir = str(rel_file.parent)
            datas.append((str(src_file), dest_dir))

# Add standalone root files
for filename in ["ui_app.py", "template.config.json", ".env.example"]:
    p = PROJECT_ROOT / filename
    if p.exists():
        datas.append((str(p), "."))

# Add tree directories
for tree_name in ["scripts", "cv", "metadata", ".agents"]:
    collect_app_tree(tree_name)

# Ensure no duplicate datas
datas = sorted(list(set(datas)), key=lambda x: (x[1], x[0]))

a = Analysis(
    [str(PROJECT_ROOT / "launcher.py")],
    pathex=[str(PROJECT_ROOT), str(PROJECT_ROOT / "scripts")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "scipy",
        "pytest",
        "_pytest",
        "pip",
        "pyinstaller",
        "PyInstaller",
        "IPython",
        "jupyter",
        "notebook",
        "sphinx",
        "docutils",
        "pydoc_data",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CareerOS",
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
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="CareerOS",
)
