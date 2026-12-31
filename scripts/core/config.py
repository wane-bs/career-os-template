#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Centralized Configuration & Dynamic Token Registry (OOP Data Model).
Loads template.config.json and provides structured access to placeholders,
guardrail rules, leakage patterns, and token substitution utilities.
"""

import os
import re
import sys
import shutil
import json
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional

WORKSPACE_ALLOWED_FILES = {
    "template.config.json",
    ".env.example",
    "RULE.template.md",
    "RULE.md",
    "README.md",
    "PUBLISH_GUIDE.md",
    "ui_app.py",
    "launcher.py",
}

WORKSPACE_ALLOWED_DIRS = {
    "cv",
    "metadata",
    ".agents",
    "scripts",
    "docs",
}


def normalize_slug(raw: str, default: str = "application", max_length: int = 80) -> str:
    """Canonical slug normalizer shared across UI, CLI, DB, and CampaignTracker."""
    text = ("" if raw is None else str(raw)).strip().lower()
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_-")
    if max_length > 0:
        cleaned = cleaned[:max_length].rstrip("_-")
    return cleaned or default


def resolve_workspace_root(fallback_root: Optional[Path] = None) -> Path:
    """Resolves writable workspace root dynamically for dev and frozen runtimes."""
    env_home = os.environ.get("CAREER_OS_HOME", "").strip()
    if env_home:
        return Path(env_home).resolve()
    if getattr(sys, "frozen", False):
        return (Path.home() / "CareerOS_Workspace").resolve()
    return (fallback_root or BUNDLE_DIR).resolve()


def resolve_active_profile_root(workspace_root: Optional[Path] = None) -> Path:
    """Resolves active profile directory (root or profiles/<slug>) dynamically."""
    base_root = (workspace_root or resolve_workspace_root()).resolve()
    try:
        from .database import CareerOSDatabase

        db = CareerOSDatabase(workspace_dir=base_root)
        if db.is_initialized():
            profile = db.get_active_profile()
            rel_root = str(profile.get("rel_root") or "").strip()
            if rel_root and rel_root != ".":
                candidate = (base_root / rel_root).resolve()
                candidate.relative_to(base_root)
                if candidate.exists():
                    return candidate
    except ValueError:
        raise
    except Exception:
        pass
    return base_root


_FRONTMATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n(.*))?$", re.DOTALL)


def _fallback_parse_frontmatter_lines(fm_text: str) -> Dict[str, Any]:
    """Regex/JSON fallback parser used only if PyYAML is unavailable."""
    meta: Dict[str, Any] = {}
    for line in fm_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        k, v = stripped.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            try:
                loaded = json.loads(v)
                if isinstance(loaded, list):
                    meta[k] = loaded
                    continue
            except Exception:
                pass
            items = re.findall(r'["\']([^"\']+)["\']', v)
            meta[k] = items if items else [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k] = v.strip("\"'")
    return meta


def parse_yaml_frontmatter(content: str) -> Tuple[Dict[str, Any], str]:
    """Parse YAML frontmatter block safely, returning (metadata_dict, body)."""
    if not content:
        return {}, ""
    match = _FRONTMATTER_RE.match(content)
    if not match:
        return {}, content
    fm_text, body = match.groups()
    body_text = body or ""
    try:
        import yaml  # Lazy import to preserve lean module startup
    except ImportError:
        return _fallback_parse_frontmatter_lines(fm_text), body_text

    try:
        parsed = yaml.safe_load(fm_text)
    except yaml.YAMLError:
        return {}, content

    if parsed is None or not isinstance(parsed, dict):
        return {}, body_text
    return parsed, body_text


def resolve_toolchain_binary(binary_name: str) -> Optional[str]:
    """Finds LaTeX/Poppler binaries on PATH or standard OS-specific install locations."""
    found = shutil.which(binary_name)
    if found:
        return found

    extra_dirs: List[str] = []
    if sys.platform == "darwin":
        extra_dirs = [
            "/Library/TeX/texbin",
            "/opt/homebrew/bin",
            "/usr/local/bin",
            "/usr/texbin",
        ]
    elif sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA", "")
        prog_files = os.environ.get("ProgramFiles", "")
        prog_files_x86 = os.environ.get("ProgramFiles(x86)", "")
        for base in (local_app, prog_files, prog_files_x86):
            if not base:
                continue
            extra_dirs.extend([
                os.path.join(base, "Programs", "MiKTeX", "miktex", "bin", "x64"),
                os.path.join(base, "MiKTeX", "miktex", "bin", "x64"),
                os.path.join(base, "poppler", "Library", "bin"),
                os.path.join(base, "poppler", "bin"),
            ])

    existing_dirs = [d for d in extra_dirs if os.path.isdir(d)]
    if existing_dirs:
        return shutil.which(binary_name, path=os.pathsep.join(existing_dirs))
    return None

IS_FROZEN: bool = getattr(sys, "frozen", False)

if IS_FROZEN:
    BUNDLE_DIR: Path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent)).resolve()
    WORKSPACE_DIR: Path = Path(os.environ.get("CAREER_OS_HOME", Path.home() / "CareerOS_Workspace")).resolve()
else:
    BUNDLE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    if "CAREER_OS_HOME" in os.environ:
        WORKSPACE_DIR: Path = Path(os.environ["CAREER_OS_HOME"]).resolve()
    else:
        WORKSPACE_DIR: Path = BUNDLE_DIR


def ensure_workspace(
    bundle_dir: Optional[Path] = None,
    workspace_dir: Optional[Path] = None,
    force_copy: bool = False,
) -> Path:
    """
    Ensures that WORKSPACE_DIR exists. If running under a frozen bundle or if
    explicitly separate, automatically populates the active workspace from BUNDLE_DIR
    on first run.
    """
    b_dir = (bundle_dir or BUNDLE_DIR).resolve()
    w_dir = (workspace_dir or WORKSPACE_DIR).resolve()

    if not w_dir.exists():
        w_dir.mkdir(parents=True, exist_ok=True)

    target_config = w_dir / "template.config.json"
    is_separate = b_dir != w_dir

    if (is_separate and not target_config.exists()) or force_copy:
        if b_dir.exists():
            for item in b_dir.iterdir():
                is_allowed_file = item.is_file() and item.name in WORKSPACE_ALLOWED_FILES
                is_allowed_dir = item.is_dir() and item.name in WORKSPACE_ALLOWED_DIRS
                if not (is_allowed_file or is_allowed_dir):
                    continue
                dest_item = w_dir / item.name
                if not dest_item.exists() or force_copy:
                    if item.is_dir():
                        shutil.copytree(
                            item,
                            dest_item,
                            ignore=shutil.ignore_patterns(
                                ".git", "__pycache__", "*.pyc", ".venv", "venv", "dist", ".pytest_cache", ".backups", ".state", "profiles"
                            ),
                            dirs_exist_ok=True,
                        )
                    else:
                        shutil.copy2(item, dest_item)

    # Always ensure .agents/skills is populated if present in bundle but missing in workspace
    b_skills = b_dir / ".agents" / "skills"
    w_skills = w_dir / ".agents" / "skills"
    if b_skills.exists() and not w_skills.exists():
        w_skills.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(b_skills, w_skills, ignore=shutil.ignore_patterns("__pycache__"))

    return w_dir


# Auto-populate workspace on first run if frozen or explicitly isolated via CAREER_OS_HOME
if IS_FROZEN or (BUNDLE_DIR != WORKSPACE_DIR and not (WORKSPACE_DIR / "template.config.json").exists()):
    try:
        ensure_workspace(BUNDLE_DIR, WORKSPACE_DIR)
    except Exception:
        pass


class TemplateConfig:
    """Manages template-level dynamic parameters, tokens, and safety guardrails."""

    _DEFAULT_CONFIG_PATH = WORKSPACE_DIR / "template.config.json"

    def __init__(self, config_path: Optional[Path] = None):
        if config_path:
            self.config_path = config_path
        else:
            ws_dir = resolve_workspace_root(BUNDLE_DIR)
            ws_cfg = ws_dir / "template.config.json"
            bundle_cfg = BUNDLE_DIR / "template.config.json"
            if ws_cfg.exists():
                self.config_path = ws_cfg
            elif bundle_cfg.exists():
                self.config_path = bundle_cfg
            else:
                self.config_path = ws_cfg
        self.raw_data: Dict[str, Any] = self._load_config()

        self.version: str = self.raw_data.get("version", "2.0.0")
        self.placeholders: Dict[str, str] = dict(self.raw_data.get("placeholders", {}))
        self.guardrails: Dict[str, Any] = dict(self.raw_data.get("guardrails", {}))

    def _load_config(self) -> Dict[str, Any]:
        """Load and parse template.config.json safely."""
        if not self.config_path.exists():
            return {
                "version": "2.0.0",
                "placeholders": {
                    "[CANDIDATE_NAME]": "Candidate Name",
                    "[CONTACT_EMAIL]": "candidate@example.com",
                    "[PHONE_NUMBER]": "+1 (555) 019-2834",
                    "[LOCATION]": "New York, NY",
                    "[TARGET_ROLE]": "Quantitative Analyst",
                    "[UNIVERSITY_NAME]": "Columbia University",
                    "[DEGREE_MAJOR]": "Bachelor of Science in Financial Engineering",
                    "[EXPECTED_GRADUATION_DATE]": "May 2026",
                    "[GRADUATION_STATUS]": "Final-Year Student",
                    "[GPA]": "3.85 / 4.0",
                    "[LINKEDIN_URL]": "linkedin.com/in/candidate",
                    "[GITHUB_USERNAME]": "candidate-dev",
                    "[PORTFOLIO_URL]": "candidate.io",
                },
                "guardrails": {
                    "forbidden_academic_terms": [
                        ["Senior Student", "Misleading role title; use [GRADUATION_STATUS] or 'Final-Year Student'"],
                        ["Passed CFA Level 1", "Self-study curriculum; cannot declare passed without official verification"],
                        ["CFA Level 1 Certified", "CFA Level 1 cannot be declared certified"],
                    ],
                    "disallowed_email_domains": ["example.local"],
                    "leakage_patterns": [
                        r"/media/[a-zA-Z0-9_-]+",
                        r"/home/[a-zA-Z0-9_-]+",
                        r"[A-Z]:\\Users\\[a-zA-Z0-9_.-]+",
                    ],
                    "max_char_per_bullet": 160,
                    "max_bullets_per_entry": 4,
                },
            }

        try:
            return json.loads(self.config_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def get_token_map(self, overrides: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        """Return the complete token map merged with explicit overrides."""
        merged = dict(self.placeholders)
        if overrides:
            for k, v in overrides.items():
                if v is not None:
                    merged[k] = v
        return merged

    def substitute_tokens(self, text: str, overrides: Optional[Dict[str, str]] = None) -> str:
        """Replace all known placeholder tokens in text with configured values."""
        tokens = self.get_token_map(overrides)
        result = text
        for token, val in tokens.items():
            result = result.replace(token, val)
        return result

    @property
    def forbidden_academic_terms(self) -> List[Tuple[str, str]]:
        """Return list of forbidden academic tuples (term, reason)."""
        raw_list = self.guardrails.get("forbidden_academic_terms", [])
        return [(item[0], item[1]) for item in raw_list if len(item) >= 2]

    @property
    def leakage_patterns(self) -> List[str]:
        """Return list of regex patterns identifying local path leakages."""
        return self.guardrails.get("leakage_patterns", [])

    @property
    def secret_patterns(self) -> List[str]:
        """Return list of regex patterns identifying leaked API keys and tokens."""
        return self.guardrails.get("secret_patterns", [])

    @property
    def max_char_per_bullet(self) -> int:
        return self.guardrails.get("max_char_per_bullet", 160)

    @property
    def database_config(self) -> Dict[str, Any]:
        return dict(self.raw_data.get("database", {}))

    @property
    def max_bullets_per_entry(self) -> int:
        return self.guardrails.get("max_bullets_per_entry", 4)
