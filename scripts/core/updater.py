#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zero-Trust Cross-Platform Auto-Updater Engine for CareerOS.
Provides automated version discovery, cryptographic SHA-256 verification,
and platform-specific non-destructive atomic updates across Windows, Linux, and macOS.
Strictly isolates USER workspace data (WORKSPACE_DIR is untouched).
"""

import os
import sys
import re
import json
import shlex
import shutil
import hashlib
import tempfile
import platform
import tarfile
import zipfile
import subprocess
import threading
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Any, Optional, Tuple, Callable, List

try:
    from .version import APP_VERSION, GITHUB_REPO
except ImportError:
    try:
        from scripts.core.version import APP_VERSION, GITHUB_REPO
    except ImportError:
        APP_VERSION = "2.2.3"
        GITHUB_REPO = "wane-bs/career-os-template"


class UpdateVerificationError(Exception):
    """Raised when release integrity, signature, or SHA-256 validation fails."""
    pass


def _assert_https_url(url: str, label: str) -> None:
    """Enforce strict HTTPS transport with non-empty netloc and no control chars/whitespace."""
    if not isinstance(url, str) or not url.strip():
        raise UpdateVerificationError(f"Cảnh báo bảo mật: {label} thiếu URL hợp lệ.")
    cleaned = url.strip()
    if any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in cleaned):
        raise UpdateVerificationError(f"Cảnh báo bảo mật: {label} chứa ký tự điều khiển hoặc khoảng trắng không hợp lệ.")
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise UpdateVerificationError(
            f"Cảnh báo bảo mật: {label} bắt buộc phải sử dụng giao thức HTTPS (nhận được '{parsed.scheme or 'none'}')."
        )


@dataclass
class UpdateInfo:
    """Encapsulates release discovery metadata and download assets."""
    current_version: str
    latest_version: str
    has_update: bool
    release_name: str
    release_notes: str
    asset_name: Optional[str] = None
    asset_download_url: Optional[str] = None
    asset_size: int = 0
    checksum_url: Optional[str] = None
    raw_release_data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class AutoUpdaterService:
    """
    Zero-Trust Multi-Platform Auto-Updater Service.
    Uses standard library only. Validates cryptographic SHA256SUMS.txt
    before executing platform-specific application replacement.
    """

    USER_AGENT = "CareerOS-Updater"

    def __init__(
        self,
        repo: Optional[str] = None,
        current_version: Optional[str] = None,
    ):
        self.repo = repo or GITHUB_REPO
        self.current_version = current_version or APP_VERSION

    @staticmethod
    def parse_semver(v: str) -> tuple:
        """
        Parses a SemVer string into a comparable tuple.
        Accurately enforces pre-release precedence: e.g. 2.1.0-rc1 < 2.1.0 < 2.2.0.
        Invalid or empty version strings are assigned minimum precedence (-1, -1, -1, -1, ()).
        """
        if not isinstance(v, str):
            return (-1, -1, -1, -1, ())

        v_clean = v.strip().lstrip("vV")
        if not v_clean:
            return (-1, -1, -1, -1, ())

        if "+" in v_clean:
            v_clean = v_clean.split("+", 1)[0]

        prerelease_str = ""
        if "-" in v_clean:
            v_clean, prerelease_str = v_clean.split("-", 1)

        parts = v_clean.split(".")
        if not parts or not parts[0].isdigit():
            return (-1, -1, -1, -1, ())

        try:
            major = int(parts[0])
            minor = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
            patch = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
        except (ValueError, IndexError):
            return (-1, -1, -1, -1, ())

        if not prerelease_str:
            # Normal release: flag 1 ensures normal release > pre-release of the same (major, minor, patch)
            return (major, minor, patch, 1, ())

        # Parse pre-release identifiers
        pr_items: List[Tuple[Tuple[int, Any], ...]] = []
        for item in prerelease_str.split("."):
            sub_tokens = re.findall(r"(\d+|\D+)", item)
            token_tuples = []
            for token in sub_tokens:
                if token.isdigit():
                    token_tuples.append((0, int(token)))
                else:
                    token_tuples.append((1, token))
            pr_items.append(tuple(token_tuples))

        # Flag 0 guarantees (major, minor, patch, 0, ...) < (major, minor, patch, 1, ())
        return (major, minor, patch, 0, tuple(pr_items))

    def select_asset_for_os(
        self,
        assets: List[Dict[str, Any]],
        target_os: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        Selects target application installer and SHA256SUMS.txt based on OS.
        Windows: prefers CareerOS-Setup.exe (fallback CareerOS-Windows-Portable.zip).
        Linux: CareerOS-Linux-x64.tar.gz.
        macOS: CareerOS-macOS.zip.
        Prioritizes exact filenames before matching generic patterns.
        """
        os_name = (target_os or platform.system()).strip().lower()
        matched_asset: Optional[Dict[str, Any]] = None
        checksum_asset: Optional[Dict[str, Any]] = None

        # 1. Locate SHA256SUMS.txt (exact first, then standard variants)
        for a in assets:
            name = a.get("name", "")
            if name.lower() == "sha256sums.txt":
                checksum_asset = a
                break
        if checksum_asset is None:
            for a in assets:
                name = a.get("name", "")
                if name.lower() in ("sha256sums", "sha256sum.txt", "checksums.txt"):
                    checksum_asset = a
                    break

        # 2. Select OS installer with strict priority passes
        if os_name == "windows" or os_name.startswith("win"):
            # Pass 1: exact CareerOS-Setup.exe
            for a in assets:
                name = a.get("name", "")
                if name.lower() == "careeros-setup.exe":
                    matched_asset = a
                    break
            # Pass 2: any setup .exe
            if matched_asset is None:
                for a in assets:
                    name = a.get("name", "")
                    if name.lower().endswith(".exe") and "setup" in name.lower():
                        matched_asset = a
                        break
            # Pass 3: exact fallback CareerOS-Windows-Portable.zip
            if matched_asset is None:
                for a in assets:
                    name = a.get("name", "")
                    if name.lower() == "careeros-windows-portable.zip":
                        matched_asset = a
                        break
            # Pass 4: any windows .zip
            if matched_asset is None:
                for a in assets:
                    name = a.get("name", "")
                    if "windows" in name.lower() and name.lower().endswith(".zip"):
                        matched_asset = a
                        break

        elif "linux" in os_name:
            # Pass 1: exact CareerOS-Linux-x64.tar.gz
            for a in assets:
                name = a.get("name", "")
                if name.lower() == "careeros-linux-x64.tar.gz":
                    matched_asset = a
                    break
            # Pass 2: any linux tar.gz/tgz
            if matched_asset is None:
                for a in assets:
                    name = a.get("name", "")
                    if "linux" in name.lower() and name.lower().endswith((".tar.gz", ".tgz")):
                        matched_asset = a
                        break

        elif "darwin" in os_name or "mac" in os_name:
            # Pass 1: exact CareerOS-macOS.zip
            for a in assets:
                name = a.get("name", "")
                if name.lower() == "careeros-macos.zip":
                    matched_asset = a
                    break
            # Pass 2: any macos/darwin .zip
            if matched_asset is None:
                for a in assets:
                    name = a.get("name", "")
                    if ("macos" in name.lower() or "darwin" in name.lower()) and name.lower().endswith(".zip"):
                        matched_asset = a
                        break

        return matched_asset, checksum_asset

    def check_for_updates(
        self,
        timeout: int = 8,
        target_os: Optional[str] = None,
    ) -> UpdateInfo:
        """
        Queries GitHub API for latest release and inspects platform assets.
        Safely catches network/rate-limit exceptions without crashing caller.
        """
        api_url = f"https://api.github.com/repos/{self.repo}/releases/latest"
        req = urllib.request.Request(
            api_url,
            headers={
                "User-Agent": self.USER_AGENT,
                "Accept": "application/vnd.github.v3+json",
            },
        )

        ssl_ctx = None
        try:
            try:
                from scripts.core.llm_client import SafeSSLContextBuilder
            except ImportError:
                from core.llm_client import SafeSSLContextBuilder
            ssl_ctx = SafeSSLContextBuilder.build()
        except Exception:
            ssl_ctx = None

        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl_ctx) as response:
                status_code = getattr(response, "status", 200)
                if status_code != 200:
                    return UpdateInfo(
                        current_version=self.current_version,
                        latest_version=self.current_version,
                        has_update=False,
                        release_name="",
                        release_notes="",
                        error=f"GitHub API trả về mã trạng thái {status_code}.",
                    )
                raw_bytes = response.read()
                data = json.loads(raw_bytes.decode("utf-8"))

        except urllib.error.HTTPError as e:
            if e.code == 403:
                msg = "Đạt giới hạn tần suất GitHub API (Rate Limit). Vui lòng thử lại sau."
            elif e.code == 404:
                msg = f"Không tìm thấy kho lưu trữ hoặc bản phát hành tại '{self.repo}'."
            else:
                msg = f"Lỗi HTTP GitHub: {e.code} - {e.reason}"
            return UpdateInfo(
                current_version=self.current_version,
                latest_version=self.current_version,
                has_update=False,
                release_name="",
                release_notes="",
                error=msg,
            )
        except Exception as e:
            return UpdateInfo(
                current_version=self.current_version,
                latest_version=self.current_version,
                has_update=False,
                release_name="",
                release_notes="",
                error=f"Không thể kết nối đến máy chủ cập nhật: {e}",
            )

        tag_name = data.get("tag_name", "")
        latest_ver = tag_name.lstrip("vV").strip()
        parsed_latest = self.parse_semver(latest_ver)
        parsed_current = self.parse_semver(self.current_version)
        has_update = (
            bool(latest_ver)
            and parsed_latest[0] >= 0
            and parsed_latest > parsed_current
        )

        assets = data.get("assets", [])
        matched_asset, checksum_asset = self.select_asset_for_os(assets, target_os=target_os)

        error_msg = None
        if not matched_asset:
            target_str = target_os or platform.system()
            error_msg = f"Không tìm thấy gói cập nhật phù hợp với hệ điều hành '{target_str}'."
        elif not checksum_asset:
            error_msg = "Không tìm thấy tệp chữ ký SHA256SUMS.txt trong bản phát hành."

        return UpdateInfo(
            current_version=self.current_version,
            latest_version=latest_ver,
            has_update=has_update,
            release_name=data.get("name") or f"v{latest_ver}",
            release_notes=data.get("body", ""),
            asset_name=matched_asset.get("name") if matched_asset else None,
            asset_download_url=matched_asset.get("browser_download_url") if matched_asset else None,
            asset_size=matched_asset.get("size", 0) if matched_asset else 0,
            checksum_url=checksum_asset.get("browser_download_url") if checksum_asset else None,
            raw_release_data=data,
            error=error_msg,
        )

    def download_and_verify(
        self,
        update_info: UpdateInfo,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        download_dir: Optional[Path] = None,
    ) -> Path:
        """
        Downloads package asset and SHA256SUMS.txt into a temporary directory.
        Strips UTF-8 BOM, normalizes cross-platform paths, verifies SHA-256 hash.
        If mismatch, cleans up temporary files/directories and raises UpdateVerificationError.
        """
        if not update_info.asset_download_url or not update_info.asset_name:
            raise UpdateVerificationError("Thông tin bản cập nhật thiếu URL tải gói cài đặt.")
        if not update_info.checksum_url:
            raise UpdateVerificationError("Thông tin bản cập nhật thiếu URL SHA256SUMS.txt.")

        _assert_https_url(update_info.asset_download_url, "asset_download_url")
        _assert_https_url(update_info.checksum_url, "checksum_url")

        created_temp_dir = False
        if download_dir:
            target_dir = Path(download_dir)
            target_dir.mkdir(parents=True, exist_ok=True)
        else:
            target_dir = Path(tempfile.mkdtemp(prefix="careeros_download_"))
            created_temp_dir = True

        asset_path = target_dir / update_info.asset_name
        checksum_path = target_dir / "SHA256SUMS.txt"

        def _cleanup():
            if asset_path.exists():
                asset_path.unlink(missing_ok=True)
            if checksum_path.exists():
                checksum_path.unlink(missing_ok=True)
            if created_temp_dir and target_dir.exists():
                try:
                    shutil.rmtree(target_dir, ignore_errors=True)
                except Exception:
                    pass

        # 1. Download asset with streaming chunks and progress reporting
        ssl_ctx = None
        try:
            try:
                from scripts.core.llm_client import SafeSSLContextBuilder
            except ImportError:
                from core.llm_client import SafeSSLContextBuilder
            ssl_ctx = SafeSSLContextBuilder.build()
        except Exception:
            ssl_ctx = None

        try:
            req_asset = urllib.request.Request(
                update_info.asset_download_url,
                headers={"User-Agent": self.USER_AGENT, "Accept": "application/octet-stream"},
            )
            with urllib.request.urlopen(req_asset, timeout=60, context=ssl_ctx) as resp, open(asset_path, "wb") as out_f:
                content_len = resp.headers.get("Content-Length")
                total_size = int(content_len) if content_len and content_len.isdigit() else update_info.asset_size
                downloaded = 0
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out_f.write(chunk)
                    downloaded += len(chunk)
                    if progress_cb:
                        try:
                            progress_cb(downloaded, total_size)
                        except Exception:
                            pass
        except Exception as e:
            _cleanup()
            raise UpdateVerificationError(f"Lỗi khi tải gói cài đặt: {e}")

        # 2. Download SHA256SUMS.txt
        try:
            req_cs = urllib.request.Request(
                update_info.checksum_url,
                headers={"User-Agent": self.USER_AGENT},
            )
            with urllib.request.urlopen(req_cs, timeout=30, context=ssl_ctx) as resp:
                cs_raw = resp.read()
                checksum_path.write_bytes(cs_raw)
        except Exception as e:
            _cleanup()
            raise UpdateVerificationError(f"Lỗi khi tải tệp SHA256SUMS.txt: {e}")

        # 3. Parse SHA256SUMS.txt (stripping UTF-8 BOM '\ufeff', whitespace, normalizing backslashes)
        cs_text = cs_raw.decode("utf-8-sig")
        expected_checksums: Dict[str, str] = {}
        for line in cs_text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) >= 2:
                sha = parts[0].strip().lower()
                # Validate 64-char hexadecimal hash
                if not re.match(r"^[a-f0-9]{64}$", sha):
                    continue
                raw_fname = parts[1].strip().lstrip("*").strip()
                norm_fname = raw_fname.replace("\\", "/").lstrip("./").strip()
                basename = norm_fname.split("/")[-1].strip()
                expected_checksums[norm_fname] = sha
                expected_checksums[basename] = sha

        expected_sha = expected_checksums.get(update_info.asset_name)
        if not expected_sha:
            # Case-insensitive / normalized fallback
            for fn, sha in expected_checksums.items():
                if fn.lower() == update_info.asset_name.lower():
                    expected_sha = sha
                    break

        if not expected_sha:
            _cleanup()
            raise UpdateVerificationError(
                f"Không tìm thấy mã băm SHA-256 cho '{update_info.asset_name}' trong SHA256SUMS.txt."
            )

        # 4. Calculate actual SHA-256
        hasher = hashlib.sha256()
        with open(asset_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        actual_sha = hasher.hexdigest().lower()

        # 5. Zero-Trust Checksum Verification
        if actual_sha != expected_sha.lower():
            _cleanup()
            raise UpdateVerificationError(
                f"Cảnh báo bảo mật: SHA-256 mismatch cho '{update_info.asset_name}'. "
                f"Kỳ vọng: {expected_sha}, Thực tế: {actual_sha}."
            )

        return asset_path

    def apply_update_and_restart(
        self,
        installer_path: Path,
        app_dir: Optional[Path] = None,
        schedule_exit: bool = True,
    ) -> Tuple[bool, str]:
        """
        Applies update and restarts application.
        Dev Mode: If not running as a frozen binary, rejects overwrite and advises 'git pull'.
        Windows (.exe): launches installer in silent mode with application restart flags.
        Linux/macOS: safely extracts to staging with zip/tar-slip protection, preserves executable permissions,
        uses an external detached shell script to atomically swap directories with rollback protection, and relaunches binary.
        Guarantees: WORKSPACE_DIR is completely untouched.
        """
        is_frozen = getattr(sys, "frozen", False)
        if not is_frozen:
            return (
                False,
                "Ứng dụng đang chạy ở chế độ Development (source tree). "
                "Để cập nhật, vui lòng chạy 'git pull' trên terminal và khởi động lại.",
            )

        installer_path = Path(installer_path).resolve()
        if not installer_path.exists():
            return (False, f"Không tìm thấy tệp cài đặt tại: {installer_path}")

        current_os = platform.system()
        target_app_dir = (app_dir or Path(sys.executable).parent).resolve()
        current_pid = os.getpid()

        # --- Windows Platform ---
        if current_os == "Windows":
            if installer_path.suffix.lower() == ".exe":
                try:
                    subprocess.Popen(
                        [
                            str(installer_path),
                            "/SILENT",
                            "/CLOSEAPPLICATIONS",
                            "/RESTARTAPPLICATIONS",
                        ],
                        close_fds=True,
                    )
                    if schedule_exit:
                        threading.Timer(1.0, lambda: os._exit(0)).start()
                    return (True, "Đã khởi chạy trình cài đặt Windows. Ứng dụng sẽ tự động khởi động lại sau khi nâng cấp.")
                except Exception as e:
                    return (False, f"Không thể thực thi trình cài đặt Windows: {e}")
            elif installer_path.suffix.lower() == ".zip":
                staging_dir = Path(tempfile.mkdtemp(prefix="careeros_stage_"))
                try:
                    resolved_staging = staging_dir.resolve()
                    with zipfile.ZipFile(installer_path, "r") as zf:
                        for member in zf.infolist():
                            target_member_path = (resolved_staging / member.filename).resolve()
                            if not target_member_path.is_relative_to(resolved_staging):
                                raise UpdateVerificationError(
                                    f"Cảnh báo bảo mật: Zip slip detected trong '{member.filename}'."
                                )
                            zf.extract(member, staging_dir)
                except Exception as e:
                    shutil.rmtree(staging_dir, ignore_errors=True)
                    return (False, f"Lỗi khi giải nén gói cập nhật Windows Portable vào staging: {e}")

                extracted_entries = [p for p in staging_dir.iterdir() if p.name not in ("__MACOSX", ".DS_Store")]
                new_app_source = (
                    extracted_entries[0]
                    if len(extracted_entries) == 1 and extracted_entries[0].is_dir()
                    else staging_dir
                )
                bak_dir = target_app_dir.parent / f"{target_app_dir.name}.bak"
                binary_name = Path(sys.executable).name
                target_binary = target_app_dir / binary_name

                for p_label, p_val in (
                    ("bak_dir", str(bak_dir)),
                    ("target_app_dir", str(target_app_dir)),
                    ("new_app_source", str(new_app_source)),
                    ("staging_dir", str(staging_dir)),
                    ("target_binary", str(target_binary)),
                ):
                    if any(ch in p_val for ch in ('"', "\r", "\n")):
                        shutil.rmtree(staging_dir, ignore_errors=True)
                        return (False, f"Cảnh báo bảo mật: Đường dẫn {p_label} chứa ký tự không hợp lệ cho Windows .cmd.")

                script_fd, script_path_str = tempfile.mkstemp(prefix="careeros_updater_", suffix=".cmd")
                os.close(script_fd)
                script_path = Path(script_path_str)

                script_content = (
                    "@echo off\r\n"
                    "setlocal\r\n"
                    "set /a COUNT=0\r\n"
                    ":waitloop\r\n"
                    f'tasklist /FI "PID eq {current_pid}" 2>nul | find "{current_pid}" >nul\r\n'
                    "if errorlevel 1 goto swap\r\n"
                    "if %COUNT% GEQ 30 (\r\n"
                    f"  taskkill /F /PID {current_pid} >nul 2>&1\r\n"
                    "  goto swap\r\n"
                    ")\r\n"
                    "set /a COUNT+=1\r\n"
                    "ping -n 2 127.0.0.1 >nul\r\n"
                    "goto waitloop\r\n"
                    ":swap\r\n"
                    f'if exist "{bak_dir}" rmdir /s /q "{bak_dir}"\r\n'
                    f'move "{target_app_dir}" "{bak_dir}" >nul\r\n'
                    f'move "{new_app_source}" "{target_app_dir}" >nul 2>&1\r\n'
                    "if errorlevel 1 (\r\n"
                    f'  robocopy "{new_app_source}" "{target_app_dir}" /E /MOVE /NFL /NDL /NJH /NJS /NC /NS /NP >nul\r\n'
                    "  if errorlevel 8 (\r\n"
                    f'    if exist "{target_app_dir}" rmdir /s /q "{target_app_dir}"\r\n'
                    f'    move "{bak_dir}" "{target_app_dir}" >nul\r\n'
                    f'    if exist "{staging_dir}" rmdir /s /q "{staging_dir}"\r\n'
                    '    del "%~f0"\r\n'
                    "    exit /b 1\r\n"
                    "  )\r\n"
                    ")\r\n"
                    f'if exist "{bak_dir}" rmdir /s /q "{bak_dir}"\r\n'
                    f'if exist "{staging_dir}" rmdir /s /q "{staging_dir}"\r\n'
                    f'start "" "{target_binary}"\r\n'
                    'del "%~f0"\r\n'
                )
                try:
                    script_path.write_text(script_content, encoding="utf-8", newline="")
                    subprocess.Popen(
                        ["cmd.exe", "/c", str(script_path)],
                        close_fds=True,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    if schedule_exit:
                        threading.Timer(1.0, lambda: os._exit(0)).start()
                    return (True, "Đã khởi chạy kịch bản cập nhật Windows Portable. Ứng dụng sẽ tự động khởi động lại.")
                except Exception as e:
                    script_path.unlink(missing_ok=True)
                    shutil.rmtree(staging_dir, ignore_errors=True)
                    return (False, f"Không thể khởi chạy kịch bản cập nhật Windows Portable: {e}")
            else:
                return (False, f"Định dạng gói cài đặt '{installer_path.name}' không được hỗ trợ tự động trên Windows.")

        # --- Linux & macOS (Darwin) Platform ---
        elif current_os in ("Linux", "Darwin"):
            staging_dir = Path(tempfile.mkdtemp(prefix="careeros_stage_"))
            try:
                resolved_staging = staging_dir.resolve()
                if installer_path.name.endswith((".tar.gz", ".tgz")):
                    with tarfile.open(installer_path, "r:*") as tar:
                        for member in tar.getmembers():
                            if member.isdev() or member.ischr() or member.isblk() or member.isfifo():
                                raise UpdateVerificationError(
                                    f"Cảnh báo bảo mật: Tar slip / unsafe device entry detected trong '{member.name}'."
                                )
                            target_member_path = (resolved_staging / member.name).resolve()
                            if not target_member_path.is_relative_to(resolved_staging):
                                raise UpdateVerificationError(
                                    f"Cảnh báo bảo mật: Tar slip detected trong '{member.name}'."
                                )
                            if member.issym() or member.islnk():
                                linkname = (member.linkname or "").strip()
                                if not linkname or linkname.startswith("/") or (len(linkname) >= 2 and linkname[1] == ":"):
                                    raise UpdateVerificationError(
                                        f"Cảnh báo bảo mật: Tar slip / symlink escape detected trong '{member.name}'."
                                    )
                                if member.issym():
                                    resolved_link = (target_member_path.parent / linkname).resolve()
                                else:
                                    resolved_link = (resolved_staging / linkname).resolve()
                                if not resolved_link.is_relative_to(resolved_staging):
                                    raise UpdateVerificationError(
                                        f"Cảnh báo bảo mật: Tar slip / symlink escape detected trong '{member.name}'."
                                    )
                            if hasattr(tarfile, "data_filter"):
                                try:
                                    tar.extract(member, staging_dir, filter="data")
                                except tarfile.FilterError as fe:
                                    raise UpdateVerificationError(
                                        f"Cảnh báo bảo mật: Tar slip detected trong '{member.name}': {fe}"
                                    )
                            else:
                                tar.extract(member, staging_dir)
                elif installer_path.name.endswith(".zip"):
                    with zipfile.ZipFile(installer_path, "r") as zf:
                        for member in zf.infolist():
                            target_member_path = (resolved_staging / member.filename).resolve()
                            if not target_member_path.is_relative_to(resolved_staging):
                                raise UpdateVerificationError(f"Cảnh báo bảo mật: Zip slip detected trong '{member.filename}'.")
                            zf.extract(member, staging_dir)
                            # Restore POSIX executable permissions
                            mode = (member.external_attr >> 16) & 0o777
                            if mode:
                                try:
                                    target_member_path.chmod(mode)
                                except Exception:
                                    pass
                else:
                    shutil.rmtree(staging_dir, ignore_errors=True)
                    return (False, f"Định dạng lưu trữ '{installer_path.name}' không được hỗ trợ giải nén tự động.")
            except Exception as e:
                shutil.rmtree(staging_dir, ignore_errors=True)
                return (False, f"Lỗi khi giải nén gói cập nhật vào thư mục staging: {e}")

            # Check if extracted archive contains a single root folder
            extracted_entries = [p for p in staging_dir.iterdir() if p.name not in ("__MACOSX", ".DS_Store")]
            if len(extracted_entries) == 1 and extracted_entries[0].is_dir():
                new_app_source = extracted_entries[0]
            else:
                new_app_source = staging_dir

            bak_dir = target_app_dir.parent / f"{target_app_dir.name}.bak"
            binary_name = Path(sys.executable).name
            target_binary = target_app_dir / binary_name

            # Place update script in external temp location to prevent self-move conflicts
            script_fd, script_path_str = tempfile.mkstemp(prefix="careeros_updater_", suffix=".sh")
            os.close(script_fd)
            script_path = Path(script_path_str)

            bak_q = shlex.quote(str(bak_dir))
            target_q = shlex.quote(str(target_app_dir))
            new_q = shlex.quote(str(new_app_source))
            staging_q = shlex.quote(str(staging_dir))
            bin_q = shlex.quote(str(target_binary))

            # Generate atomic swap shell script with timeout, rollback protection, and cleanup
            script_content = f"""#!/bin/sh
set -e

# Wait for current CareerOS process to terminate with timeout (max 15s)
COUNT=0
while kill -0 {current_pid} 2>/dev/null; do
    sleep 0.5
    COUNT=$((COUNT + 1))
    if [ $COUNT -ge 30 ]; then
        kill -9 {current_pid} 2>/dev/null || true
        break
    fi
done

# Atomically swap active binary folder with defensive rollback
rm -rf {bak_q}
mv {target_q} {bak_q}
if mv {new_q} {target_q}; then
    rm -rf {bak_q}
    rm -rf {staging_q}
else
    mv {bak_q} {target_q}
    rm -rf {staging_q}
    rm -f "$0"
    exit 1
fi

# Ensure binary is executable and relaunch
chmod +x {bin_q} 2>/dev/null || true
nohup {bin_q} >/dev/null 2>&1 &
rm -f "$0"
"""
            try:
                script_path.write_text(script_content, encoding="utf-8")
                script_path.chmod(0o755)
                subprocess.Popen(
                    ["/bin/sh", str(script_path)],
                    start_new_session=True,
                    close_fds=True,
                )
                if schedule_exit:
                    threading.Timer(1.0, lambda: os._exit(0)).start()
                return (True, "Đã khởi chạy kịch bản cập nhật. Ứng dụng sẽ tự động đóng và khởi động lại với phiên bản mới.")
            except Exception as e:
                script_path.unlink(missing_ok=True)
                shutil.rmtree(staging_dir, ignore_errors=True)
                return (False, f"Không thể khởi chạy kịch bản cập nhật: {e}")

        else:
            return (False, f"Hệ điều hành '{current_os}' chưa được hỗ trợ cập nhật tự động 1-Click.")


# Module-level aliases for convenient importing
parse_semver = AutoUpdaterService.parse_semver
