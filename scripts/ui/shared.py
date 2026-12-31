#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Career OS UI Shared Scaffolding (Architecture v2.0 - OOP)
Provides centralized project root resolution, safe subprocess execution,
anti-path-traversal file I/O, application discovery, and zero-leakage telemetry.
"""

import io
import os
import re
import sys
import shutil
import runpy
import platform
import contextlib
import subprocess
import traceback
from pathlib import Path
from typing import List, Dict, Tuple, Any, Optional, Union

# Dynamic root resolution (Strict Zero-Local-Path Policy)
_FALLBACK_ROOT: Path = Path(__file__).resolve().parent.parent.parent

try:
    from scripts.core.config import (
        resolve_workspace_root,
        resolve_active_profile_root as _core_resolve_active_profile_root,
        resolve_toolchain_binary,
        normalize_slug,
    )
except ImportError:
    try:
        from core.config import (
            resolve_workspace_root,
            resolve_active_profile_root as _core_resolve_active_profile_root,
            resolve_toolchain_binary,
            normalize_slug,
        )
    except ImportError:
        def resolve_workspace_root(fallback_root: Optional[Path] = None) -> Path:
            env_home = os.environ.get("CAREER_OS_HOME", "").strip()
            if env_home:
                return Path(env_home).resolve()
            if getattr(sys, "frozen", False):
                return (Path.home() / "CareerOS_Workspace").resolve()
            return (fallback_root or _FALLBACK_ROOT).resolve()

        _core_resolve_active_profile_root = None

        def resolve_toolchain_binary(binary_name: str) -> Optional[str]:
            return shutil.which(binary_name)

        def normalize_slug(raw: str, default: str = "application", max_length: int = 80) -> str:
            text = ("" if raw is None else str(raw)).strip().lower()
            cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text)
            cleaned = re.sub(r"_+", "_", cleaned).strip("_-")
            if max_length > 0:
                cleaned = cleaned[:max_length].rstrip("_-")
            return cleaned or default


PROJECT_ROOT: Path = resolve_workspace_root(_FALLBACK_ROOT)


def _current_project_root() -> Path:
    """Dynamically resolves the active workspace root at call time."""
    return resolve_workspace_root(_FALLBACK_ROOT).resolve()


def resolve_active_profile_root(
    project_root: Optional[Path] = None,
    workspace_root: Optional[Path] = None,
) -> Path:
    """
    Resolves the active SSOT profile root directory.
    Returns project_root when SQLite multi-profile is uninitialized or on the default profile;
    returns (project_root / rel_root) when a custom isolated profile is active.
    """
    base_root = (project_root or workspace_root or _current_project_root()).resolve()
    if _core_resolve_active_profile_root is not None:
        return _core_resolve_active_profile_root(base_root)
    try:
        try:
            from scripts.core.database import CareerOSDatabase
        except ImportError:
            from core.database import CareerOSDatabase
        db = CareerOSDatabase(base_root)
        if db.is_initialized():
            active = db.get_active_profile()
            rel_root = str(active.get("rel_root", ".") or ".").strip()
            if rel_root and rel_root != ".":
                candidate = (base_root / rel_root).resolve()
                candidate.relative_to(base_root)
                if candidate.exists():
                    return candidate
    except Exception:
        pass
    return base_root


class UIConfigManager:
    """Manages workspace paths and configuration discovery for UI modules."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or _current_project_root()).resolve()

    def get_applications_active_dir(self) -> Path:
        """Returns the active applications directory path for the currently active profile."""
        active_root = resolve_active_profile_root(self.project_root)
        return active_root / "metadata" / "applications" / "active"

    def list_active_applications(self) -> List[Path]:
        """Scans and returns all active application directories in metadata/applications/active/."""
        active_dir = self.get_applications_active_dir()
        if not active_dir.exists():
            return []
        apps = [d for d in active_dir.iterdir() if d.is_dir() and not d.name.startswith(".")]
        return sorted(apps, key=lambda p: p.name)


class SecurityGuardrailEvaluator:
    """Evaluates filesystem boundaries and anti-leakage constraints."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or _current_project_root()).resolve()

    def verify_within_root(self, path: Union[str, Path]) -> Path:
        """
        Verifies that target path strictly resides within project_root or PyInstaller bundle (_MEIPASS).
        Raises ValueError if path attempts directory traversal outside project root boundary.
        """
        target_path = Path(path)
        resolved_root = self.project_root.resolve()
        resolved_path = (self.project_root / target_path).resolve() if not target_path.is_absolute() else target_path.resolve()
        try:
            resolved_path.relative_to(resolved_root)
            return resolved_path
        except ValueError:
            meipass = getattr(sys, "_MEIPASS", None)
            if meipass:
                try:
                    resolved_path.relative_to(Path(meipass).resolve())
                    return resolved_path
                except ValueError:
                    pass
            raise ValueError(
                f"Security Guardrail: Path traversal forbidden. Target path '{path}' escapes project root boundary."
            )


class SafeProcessAdapter:
    """Adapts subprocess execution and input sanitation for safe UI orchestration."""

    def __init__(
        self,
        project_root: Optional[Path] = None,
        guardrail: Optional[SecurityGuardrailEvaluator] = None,
    ):
        self.project_root = (project_root or _current_project_root()).resolve()
        self.guardrail = guardrail or SecurityGuardrailEvaluator(self.project_root)

    def _run_in_process(
        self,
        target_script: Path,
        args: Optional[List[str]] = None,
        cwd: Optional[Path] = None,
        env_overrides: Optional[Dict[str, str]] = None,
    ) -> Tuple[bool, str, str]:
        """
        Safely executes an internal script in-process when running inside a frozen app
        (PyInstaller/cx_Freeze) to prevent recursive subprocess fork bombs.
        Captures stdout and stderr cleanly.
        """
        work_dir = (cwd or self.project_root).resolve()
        old_cwd = os.getcwd()
        old_argv = list(sys.argv)
        old_env = os.environ.copy()
        old_sys_path = list(sys.path)

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()

        sys.argv = [str(target_script)] + (args or [])
        if env_overrides:
            os.environ.update(env_overrides)
        if not (env_overrides and "CAREER_OS_HOME" in env_overrides):
            os.environ["CAREER_OS_HOME"] = str(work_dir)

        # Ensure project root and scripts dir are on sys.path
        if str(self.project_root) not in sys.path:
            sys.path.insert(0, str(self.project_root))
        scripts_dir = str(self.project_root / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)

        exit_code = 0
        try:
            os.chdir(str(work_dir))
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                try:
                    runpy.run_path(str(target_script), run_name="__main__")
                except SystemExit as se:
                    if isinstance(se.code, int):
                        exit_code = se.code
                    elif se.code is None:
                        exit_code = 0
                    else:
                        stderr_buf.write(str(se.code))
                        exit_code = 1
                except Exception:
                    stderr_buf.write(traceback.format_exc())
                    exit_code = 1
        finally:
            os.chdir(old_cwd)
            sys.argv = old_argv
            os.environ.clear()
            os.environ.update(old_env)
            sys.path = old_sys_path

        return exit_code == 0, stdout_buf.getvalue(), stderr_buf.getvalue()

    def run_script(
        self,
        script_path: Union[str, Path],
        args: Optional[List[str]] = None,
        timeout: int = 120,
        cwd: Optional[Path] = None,
        env_overrides: Optional[Dict[str, str]] = None,
        force_in_process: bool = False,
    ) -> Tuple[bool, str, str]:
        """
        Safely executes a Python script with output capture and error wrapping.
        When frozen (sys.frozen) or forced in-process, executes in-process to avoid fork-bombs.
        Supports both string paths and Path objects, including PyInstaller _MEIPASS resolution.
        Returns: (success: bool, stdout: str, stderr: str)
        """
        target_path = Path(script_path)
        if not target_path.is_absolute():
            meipass = getattr(sys, "_MEIPASS", None)
            if meipass and (Path(meipass) / target_path).exists():
                target_script = (Path(meipass) / target_path).resolve()
            else:
                target_script = (self.project_root / target_path).resolve()
        else:
            target_script = target_path.resolve()

        if not target_script.exists():
            return False, "", f"Script not found at: {target_script}"

        try:
            self.guardrail.verify_within_root(target_script)
        except ValueError as e:
            return False, "", str(e)

        # Frozen app mode check: prevent recursive execution of frozen binary
        is_frozen = getattr(sys, "frozen", False)
        if is_frozen or force_in_process:
            return self._run_in_process(
                target_script=target_script,
                args=args,
                cwd=cwd,
                env_overrides=env_overrides,
            )

        work_dir = cwd or self.project_root
        cmd = [sys.executable, str(target_script)] + (args or [])
        env = os.environ.copy()
        if env_overrides:
            env.update(env_overrides)

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(work_dir),
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding="utf-8",
                errors="replace",
                env=env,
            )
            return proc.returncode == 0, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as te:
            stdout = te.stdout or "" if isinstance(te.stdout, str) else ""
            return False, stdout, f"Execution timed out after {timeout} seconds."
        except Exception as e:
            return False, "", f"Execution error: {str(e)}"

    @staticmethod
    def sanitize_slug(name: str) -> str:
        """Sanitizes candidate role or company name for safe filesystem directory naming."""
        return normalize_slug(name, default="application")


class SafeStorageAdapter:
    """Adapts file I/O operations with strict anti-traversal security controls."""

    def __init__(
        self,
        project_root: Optional[Path] = None,
        guardrail: Optional[SecurityGuardrailEvaluator] = None,
    ):
        self.project_root = (project_root or _current_project_root()).resolve()
        self.guardrail = guardrail or SecurityGuardrailEvaluator(self.project_root)

    def read_text(self, path: Union[str, Path]) -> str:
        """Safely reads file text with path-traversal prevention."""
        target = self.guardrail.verify_within_root(path)
        if not target.is_file():
            raise FileNotFoundError(f"File not found: {target}")
        return target.read_text(encoding="utf-8")

    def write_text(self, path: Union[str, Path], content: str) -> bool:
        """Safely writes file text with path-traversal prevention and automatic directory creation."""
        target = self.guardrail.verify_within_root(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return True


class EnvironmentTelemetrySentinel:
    """Inspects runtime system telemetry with zero-leakage masking of secrets."""

    INSTALL_STRATEGIES: Dict[str, str] = {
        "Linux": (
            "### 🐧 Hướng dẫn cài đặt LaTeX & Poppler trên Linux (Strategy B):\n"
            "- **Debian / Ubuntu**:\n"
            "  ```bash\n"
            "  sudo apt-get update\n"
            "  sudo apt-get install -y texlive-latex-base texlive-latex-extra texlive-fonts-recommended poppler-utils\n"
            "  ```\n"
            "- **Fedora / RHEL**:\n"
            "  ```bash\n"
            "  sudo dnf install texlive-scheme-basic texlive-collection-latexextra poppler-utils\n"
            "  ```\n"
            "- **Arch Linux**:\n"
            "  ```bash\n"
            "  sudo pacman -S texlive-basic texlive-latexextra poppler\n"
            "  ```"
        ),
        "Windows": (
            "### 🪟 Hướng dẫn cài đặt LaTeX & Poppler trên Windows (Strategy B):\n"
            "- **Qua Windows Package Manager (Winget - Khuyến nghị)**:\n"
            "  ```powershell\n"
            "  winget install MiKTeX.MiKTeX\n"
            "  winget install osdn.poppler\n"
            "  ```\n"
            "- **Qua Chocolatey**:\n"
            "  ```powershell\n"
            "  choco install miktex poppler\n"
            "  ```\n"
            "- **Cài đặt thủ công**:\n"
            "  Tải và cài đặt MiKTeX từ [miktex.org](https://miktex.org/download) và giải nén Poppler binaries vào PATH hệ thống."
        ),
        "Darwin": (
            "### 🍏 Hướng dẫn cài đặt LaTeX & Poppler trên macOS (Strategy B):\n"
            "- **Qua Homebrew (Khuyến nghị)**:\n"
            "  ```bash\n"
            "  brew install basictex poppler\n"
            "  eval \"$(/usr/libexec/path_helper)\"\n"
            "  ```\n"
            "- **Hoặc bản đầy đủ MacTeX**:\n"
            "  ```bash\n"
            "  brew install --cask mactex-no-gui\n"
            "  ```"
        ),
    }

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or _current_project_root()).resolve()

    def get_install_guide(self, os_name: Optional[str] = None) -> str:
        """Returns standard OS-specific installation instructions for LaTeX and Poppler (Strategy B)."""
        detected = os_name or platform.system()
        return self.INSTALL_STRATEGIES.get(
            detected,
            (
                "### 🌐 Hướng dẫn cài đặt LaTeX & Poppler (Strategy B):\n"
                "- Vui lòng cài đặt bản phân phối TeX Live hoặc MiKTeX cùng công cụ `poppler-utils` (chứa `pdfinfo`) "
                "phù hợp với hệ điều hành của bạn."
            ),
        )

    def inspect_telemetry(self) -> Dict[str, Any]:
        """
        Collects runtime environment metrics without exposing secret values.
        Zero-Leakage Policy: API keys report only configuration status (True/False).
        Detects OS and generates OS-specific LaTeX/Poppler installation guide if binaries are missing.
        """
        api_keys = ["GEMINI_API_KEY", "OPENAI_API_KEY", "STITCH_API_KEY"]
        api_status: Dict[str, bool] = {key: bool(os.environ.get(key)) for key in api_keys}

        env_file = self.project_root / ".env"
        if env_file.exists():
            try:
                env_content = env_file.read_text(encoding="utf-8")
                for key in api_keys:
                    if not api_status[key]:
                        match = re.search(
                            rf"^{key}=(?!\s*your_|\s*placeholder|\s*$)(.+)$",
                            env_content,
                            re.MULTILINE,
                        )
                        if match and match.group(1).strip():
                            api_status[key] = True
            except Exception:
                pass

        # Also inspect OS Secret Vault / Keyring (read-only status boolean)
        if any(not api_status[k] for k in api_keys):
            try:
                try:
                    from scripts.core.secret_vault import CompliantSecretVault
                except ImportError:
                    from core.secret_vault import CompliantSecretVault
                vault = CompliantSecretVault()
                for key in api_keys:
                    if not api_status[key] and vault.get_secret(key):
                        api_status[key] = True
            except Exception:
                pass

        detected_os = platform.system()
        has_pdflatex = resolve_toolchain_binary("pdflatex") is not None
        has_xelatex = resolve_toolchain_binary("xelatex") is not None
        has_pdfinfo = resolve_toolchain_binary("pdfinfo") is not None

        missing_binaries: List[str] = []
        if not has_pdflatex:
            missing_binaries.append("pdflatex")
        if not has_pdfinfo:
            missing_binaries.append("pdfinfo")

        install_guide = self.get_install_guide(detected_os) if missing_binaries else ""

        return {
            "os_type": detected_os,
            "python_version": sys.version.split()[0],
            "has_pdflatex": has_pdflatex,
            "has_xelatex": has_xelatex,
            "has_pdfinfo": has_pdfinfo,
            "missing_binaries": missing_binaries,
            "latex_install_guide": install_guide,
            "api_keys_status": api_status,
        }


def _verify_within_root(
    path: Union[str, Path],
    project_root: Optional[Path] = None,
) -> Path:
    """Convenience functional interface for anti-path-traversal check."""
    return SecurityGuardrailEvaluator(project_root or _current_project_root()).verify_within_root(path)


def run_script_safe(
    script_path: Union[str, Path],
    args: Optional[List[str]] = None,
    timeout: int = 120,
    cwd: Optional[Path] = None,
    env_overrides: Optional[Dict[str, str]] = None,
    force_in_process: bool = False,
    project_root: Optional[Path] = None,
) -> Tuple[bool, str, str]:
    """Safely executes a Python script via subprocess or in-process (frozen) with output capture."""
    adapter = SafeProcessAdapter(project_root or _current_project_root())
    return adapter.run_script(
        script_path,
        args=args,
        timeout=timeout,
        cwd=cwd,
        env_overrides=env_overrides,
        force_in_process=force_in_process,
    )


def list_active_applications(project_root: Optional[Path] = None) -> List[Path]:
    """Scans and returns all active application directories in metadata/applications/active/."""
    return UIConfigManager(project_root or _current_project_root()).list_active_applications()


def safe_read_text(path: Union[str, Path], project_root: Optional[Path] = None) -> str:
    """Safely reads file text with path-traversal prevention."""
    return SafeStorageAdapter(project_root or _current_project_root()).read_text(path)


def safe_write_text(
    path: Union[str, Path],
    content: str,
    project_root: Optional[Path] = None,
) -> bool:
    """Safely writes file text with path-traversal prevention and automatic directory creation."""
    return SafeStorageAdapter(project_root or _current_project_root()).write_text(path, content)


def sanitize_slug(name: str) -> str:
    """Sanitizes candidate role or company name for safe filesystem directory naming."""
    return normalize_slug(name, default="application")


def get_environment_telemetry(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """Collects runtime environment metrics without exposing secret values."""
    return EnvironmentTelemetrySentinel(project_root or _current_project_root()).inspect_telemetry()


def render_stage_token_chain(
    st_module: Any,
    token_mgr: Optional[Any] = None,
    stage_tokens: Optional[Dict[str, str]] = None,
) -> None:
    """
    Renders visual Stage Token Chain status (S0 -> S1 -> S2 -> S3).
    Displays first 8 chars of jti and cryptographic signature validation status.
    """
    if st_module is None:
        return

    try:
        from scripts.core.stage_token import StageTokenManager
    except ImportError:
        try:
            from core.stage_token import StageTokenManager
        except ImportError:
            StageTokenManager = None

    if StageTokenManager is None:
        st_module.warning("StageTokenManager is not available.")
        return

    mgr = token_mgr or StageTokenManager()
    tokens = stage_tokens if stage_tokens is not None else st_module.session_state.get("stage_tokens", {})

    st_module.markdown("#### 🔗 Stage Token Chain (`S0 -> S1 -> S2 -> S3`)")
    cols = st_module.columns(4)
    stages = [
        ("S0", "Grounding"),
        ("S1", "Tailor"),
        ("S2", "Audit"),
        ("S3", "Compile"),
    ]

    for idx, (stage_name, stage_desc) in enumerate(stages):
        col = cols[idx]
        token = tokens.get(stage_name)
        if token:
            try:
                claims = mgr.verify_token(token, expected_stage=stage_name)
                jti_short = claims.get("jti", "")[:8]
                col.success(f"**{stage_name}** ({stage_desc})\n\n`{jti_short}` ✅")
            except Exception:
                col.error(f"**{stage_name}** ({stage_desc})\n\nChữ ký lỗi ❌")
        else:
            col.info(f"**{stage_name}** ({stage_desc})\n\n*Chờ kích hoạt* ⚪")
