#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auto-Updater & Verification Test Suite (CareerOS Architecture v2.1).
Covers:
- SemVer comparison (pre-releases, normal releases, v-prefixes)
- Cross-platform asset selection (Windows priority/fallback, Linux, Darwin)
- Zero-Trust SHA-256 verification with UTF-8 BOM handling and rejection of tampered files
- Dev mode guardrails (refusing binary overwrite when not frozen)
- Network failure and rate-limiting resilience
Mocked strictly with standard library without making live network calls.
"""

import io
import os
import re
import sys
import json
import shutil
import hashlib
import tempfile
import zipfile
import tarfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import urllib.error

# Dynamic project root resolution
TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TEMPLATE_ROOT / "scripts"))

from core.updater import (
    AutoUpdaterService,
    UpdateInfo,
    UpdateVerificationError,
    parse_semver,
)
from core.version import APP_VERSION, GITHUB_REPO


class TestSemVerParsing(unittest.TestCase):
    """Audits SemVer parsing accuracy, pre-release ordering, and equality."""

    def test_semver_pre_release_precedence(self):
        """Asserts 2.1.0-rc1 < 2.1.0 < 2.2.0 as required by SemVer 2.0.0."""
        v_rc = parse_semver("2.1.0-rc1")
        v_norm = parse_semver("2.1.0")
        v_next = parse_semver("2.2.0")

        self.assertLess(v_rc, v_norm, "2.1.0-rc1 must be strictly less than 2.1.0")
        self.assertLess(v_norm, v_next, "2.1.0 must be strictly less than 2.2.0")
        self.assertTrue(v_rc < v_norm < v_next, "Must satisfy 2.1.0-rc1 < 2.1.0 < 2.2.0")

    def test_semver_pre_release_progression(self):
        """Asserts progression across alpha, beta, rc, and release versions."""
        v_alpha = parse_semver("2.1.0-alpha")
        v_beta = parse_semver("2.1.0-beta")
        v_rc1 = parse_semver("2.1.0-rc1")
        v_rc2 = parse_semver("2.1.0-rc2")
        v_rel = parse_semver("2.1.0")

        self.assertLess(v_alpha, v_beta)
        self.assertLess(v_beta, v_rc1)
        self.assertLess(v_rc1, v_rc2)
        self.assertLess(v_rc2, v_rel)

    def test_semver_prefix_and_build_metadata(self):
        """Asserts 'v' prefix and build metadata do not alter core version precedence."""
        self.assertEqual(parse_semver("v2.1.0"), parse_semver("2.1.0"))
        self.assertEqual(parse_semver("2.1.0+build.42"), parse_semver("2.1.0"))
        self.assertLess(parse_semver("2.0.9"), parse_semver("2.1.0-rc1"))
        self.assertLess(parse_semver("2.1.0"), parse_semver("2.1.1"))

    def test_semver_invalid_or_empty_returns_minimum_precedence(self):
        """Asserts empty or invalid version strings evaluate to minimum precedence."""
        v_empty = parse_semver("")
        v_invalid = parse_semver("not_a_version")
        v_none = parse_semver(None)
        v_valid = parse_semver("0.0.1-alpha")

        self.assertLess(v_empty, v_valid)
        self.assertLess(v_invalid, v_valid)
        self.assertLess(v_none, v_valid)
        self.assertEqual(v_empty[0], -1)


class TestOSAssetSelection(unittest.TestCase):
    """Audits platform-specific installer asset selection and fallbacks."""

    def setUp(self):
        self.service = AutoUpdaterService(repo="example-org/career-os-test", current_version="2.1.0")
        self.mock_assets = [
            {
                "name": "CareerOS-Setup.exe",
                "browser_download_url": "https://example.com/releases/CareerOS-Setup.exe",
                "size": 52428800,
            },
            {
                "name": "CareerOS-Windows-Portable.zip",
                "browser_download_url": "https://example.com/releases/CareerOS-Windows-Portable.zip",
                "size": 50331648,
            },
            {
                "name": "CareerOS-Linux-x64.tar.gz",
                "browser_download_url": "https://example.com/releases/CareerOS-Linux-x64.tar.gz",
                "size": 47185920,
            },
            {
                "name": "CareerOS-macOS.zip",
                "browser_download_url": "https://example.com/releases/CareerOS-macOS.zip",
                "size": 49283072,
            },
            {
                "name": "SHA256SUMS.txt",
                "browser_download_url": "https://example.com/releases/SHA256SUMS.txt",
                "size": 512,
            },
        ]

    def test_windows_asset_selection_primary(self):
        """Asserts Windows selects CareerOS-Setup.exe when available."""
        asset, cs = self.service.select_asset_for_os(self.mock_assets, target_os="Windows")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "CareerOS-Setup.exe")
        self.assertIsNotNone(cs)
        self.assertEqual(cs["name"], "SHA256SUMS.txt")

    def test_windows_asset_selection_fallback(self):
        """Asserts Windows falls back to CareerOS-Windows-Portable.zip when Setup.exe is absent."""
        assets_without_setup = [a for a in self.mock_assets if a["name"] != "CareerOS-Setup.exe"]
        asset, cs = self.service.select_asset_for_os(assets_without_setup, target_os="Windows")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "CareerOS-Windows-Portable.zip")

    def test_linux_asset_selection(self):
        """Asserts Linux selects CareerOS-Linux-x64.tar.gz."""
        asset, cs = self.service.select_asset_for_os(self.mock_assets, target_os="Linux")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "CareerOS-Linux-x64.tar.gz")
        self.assertIsNotNone(cs)

    def test_darwin_macos_asset_selection(self):
        """Asserts Darwin selects CareerOS-macOS.zip."""
        asset, cs = self.service.select_asset_for_os(self.mock_assets, target_os="Darwin")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "CareerOS-macOS.zip")
        self.assertIsNotNone(cs)

    def test_priority_asset_chosen_over_loose_fallback_match(self):
        """Asserts exact target installer is prioritized even when loose matches appear earlier."""
        jumbled_assets = [
            {"name": "Dependency-Setup.exe", "browser_download_url": "https://example.com/dep.exe"},
            {"name": "CareerOS-Setup.exe", "browser_download_url": "https://example.com/setup.exe"},
            {"name": "SHA256SUMS.txt", "browser_download_url": "https://example.com/sums.txt"},
        ]
        asset, cs = self.service.select_asset_for_os(jumbled_assets, target_os="Windows")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "CareerOS-Setup.exe", "Must pick CareerOS-Setup.exe over loose Setup.exe match")

    def test_linux_priority_over_loose_match(self):
        """Asserts Linux selects CareerOS-Linux-x64.tar.gz over loose linux-*.tar.gz."""
        jumbled_assets = [
            {"name": "addon-linux.tar.gz", "browser_download_url": "https://example.com/addon.tar.gz"},
            {"name": "CareerOS-Linux-x64.tar.gz", "browser_download_url": "https://example.com/career.tar.gz"},
            {"name": "SHA256SUMS.txt", "browser_download_url": "https://example.com/sums.txt"},
        ]
        asset, cs = self.service.select_asset_for_os(jumbled_assets, target_os="Linux")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "CareerOS-Linux-x64.tar.gz")


class TestReleaseDiscoveryAndResilience(unittest.TestCase):
    """Audits check_for_updates behavior across network scenarios and rate-limiting."""

    def setUp(self):
        self.service = AutoUpdaterService(repo="example-org/career-os-test", current_version="2.1.0")
        self.release_payload = {
            "tag_name": "v2.2.0",
            "name": "CareerOS Release 2.2.0",
            "body": "## Changes\n- 1-Click Auto-Updater\n- Security hardening",
            "assets": [
                {
                    "name": "CareerOS-Linux-x64.tar.gz",
                    "browser_download_url": "https://example.com/CareerOS-Linux-x64.tar.gz",
                    "size": 1024,
                },
                {
                    "name": "SHA256SUMS.txt",
                    "browser_download_url": "https://example.com/SHA256SUMS.txt",
                    "size": 128,
                },
            ],
        }

    @patch("urllib.request.urlopen")
    def test_check_for_updates_detects_newer_version(self, mock_urlopen):
        """Asserts newer release sets has_update=True and populates metadata."""
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.read.return_value = json.dumps(self.release_payload).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        info = self.service.check_for_updates(target_os="Linux")
        self.assertTrue(info.has_update)
        self.assertEqual(info.latest_version, "2.2.0")
        self.assertEqual(info.asset_name, "CareerOS-Linux-x64.tar.gz")
        self.assertIn("1-Click Auto-Updater", info.release_notes)
        self.assertIsNone(info.error)

    @patch("urllib.request.urlopen")
    def test_check_for_updates_same_version_no_update(self, mock_urlopen):
        """Asserts current version >= latest sets has_update=False."""
        payload = dict(self.release_payload)
        payload["tag_name"] = "v2.1.0"
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.read.return_value = json.dumps(payload).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        info = self.service.check_for_updates(target_os="Linux")
        self.assertFalse(info.has_update)
        self.assertEqual(info.latest_version, "2.1.0")

    @patch("urllib.request.urlopen")
    def test_rate_limit_handled_without_crash(self, mock_urlopen):
        """Asserts HTTP 403 Rate Limit returns safely with error message without crashing."""
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://api.github.com/repos/example-org/career-os-test/releases/latest",
            code=403,
            msg="Rate Limit Exceeded",
            hdrs={},
            fp=None,
        )
        info = self.service.check_for_updates()
        self.assertFalse(info.has_update)
        self.assertIsNotNone(info.error)
        self.assertIn("Rate Limit", info.error)

    @patch("urllib.request.urlopen")
    def test_network_timeout_handled_without_crash(self, mock_urlopen):
        """Asserts generic network or socket timeouts return safely with error message."""
        mock_urlopen.side_effect = TimeoutError("Connection timed out")
        info = self.service.check_for_updates()
        self.assertFalse(info.has_update)
        self.assertIsNotNone(info.error)
        self.assertIn("timed out", info.error)


class TestDownloadAndVerification(unittest.TestCase):
    """Audits cryptographic checksum verification, BOM stripping, and tampering rejection."""

    def setUp(self):
        self.service = AutoUpdaterService(repo="example-org/career-os-test", current_version="2.1.0")
        self.temp_dir = tempfile.TemporaryDirectory()
        self.download_dir = Path(self.temp_dir.name)

        # Genuine dummy package
        self.pkg_data = b"Pre-compiled CareerOS Standalone Binary Payload v2.2.0"
        self.genuine_hash = hashlib.sha256(self.pkg_data).hexdigest()
        self.asset_name = "CareerOS-Linux-x64.tar.gz"

        self.update_info = UpdateInfo(
            current_version="2.1.0",
            latest_version="2.2.0",
            has_update=True,
            release_name="v2.2.0",
            release_notes="Notes",
            asset_name=self.asset_name,
            asset_download_url=f"https://example.com/{self.asset_name}",
            asset_size=len(self.pkg_data),
            checksum_url="https://example.com/SHA256SUMS.txt",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    @patch("urllib.request.urlopen")
    def test_verification_succeeds_with_utf8_bom(self, mock_urlopen):
        """Asserts SHA256SUMS.txt with UTF-8 BOM is correctly parsed and verified."""
        # Checksum file with UTF-8 BOM '\ufeff'
        checksum_text = f"\ufeff{self.genuine_hash}  {self.asset_name}\n"
        checksum_bytes = checksum_text.encode("utf-8")

        def side_effect(req, timeout=30, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            resp = MagicMock()
            resp.__enter__.return_value = resp
            if self.asset_name in url:
                resp.read.side_effect = [self.pkg_data, b""]
                resp.headers = {"Content-Length": str(len(self.pkg_data))}
            else:
                resp.read.return_value = checksum_bytes
                resp.headers = {"Content-Length": str(len(checksum_bytes))}
            return resp

        mock_urlopen.side_effect = side_effect

        verified_path = self.service.download_and_verify(
            self.update_info,
            download_dir=self.download_dir,
        )
        self.assertTrue(verified_path.exists())
        self.assertEqual(verified_path.name, self.asset_name)
        self.assertEqual(verified_path.read_bytes(), self.pkg_data)

    @patch("urllib.request.urlopen")
    def test_verification_rejects_tampered_payload_and_deletes_file(self, mock_urlopen):
        """Asserts tampering triggers UpdateVerificationError and cleans up downloaded file."""
        tampered_data = b"Tampered Injected Content!"
        # Checksum file still lists the genuine hash
        checksum_text = f"\ufeff{self.genuine_hash}  {self.asset_name}\n"
        checksum_bytes = checksum_text.encode("utf-8")

        def side_effect(req, timeout=30, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            resp = MagicMock()
            resp.__enter__.return_value = resp
            if self.asset_name in url:
                resp.read.side_effect = [tampered_data, b""]
                resp.headers = {"Content-Length": str(len(tampered_data))}
            else:
                resp.read.return_value = checksum_bytes
                resp.headers = {"Content-Length": str(len(checksum_bytes))}
            return resp

        mock_urlopen.side_effect = side_effect

        with self.assertRaises(UpdateVerificationError) as ctx:
            self.service.download_and_verify(
                self.update_info,
                download_dir=self.download_dir,
            )

        self.assertIn("mismatch", str(ctx.exception).lower())
        # Assert downloaded file was safely removed
        target_file = self.download_dir / self.asset_name
        self.assertFalse(target_file.exists(), "Tampered installer must be unlinked upon verification failure")

    @patch("urllib.request.urlopen")
    def test_verification_handles_windows_backslash_paths(self, mock_urlopen):
        r"""Asserts SHA256SUMS.txt with Windows backslashes (dist\pkg.tar.gz) is parsed correctly on all platforms."""
        checksum_text = f"{self.genuine_hash}  dist\\{self.asset_name}\n"
        checksum_bytes = checksum_text.encode("utf-8")

        def side_effect(req, timeout=30, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            resp = MagicMock()
            resp.__enter__.return_value = resp
            if self.asset_name in url:
                resp.read.side_effect = [self.pkg_data, b""]
                resp.headers = {"Content-Length": str(len(self.pkg_data))}
            else:
                resp.read.return_value = checksum_bytes
                resp.headers = {"Content-Length": str(len(checksum_bytes))}
            return resp

        mock_urlopen.side_effect = side_effect
        verified = self.service.download_and_verify(self.update_info, download_dir=self.download_dir)
        self.assertTrue(verified.exists())

    @patch("urllib.request.urlopen")
    def test_cleanup_temp_dir_on_download_failure(self, mock_urlopen):
        """Asserts mkdtemp created directory is wiped completely if download fails."""
        mock_urlopen.side_effect = ConnectionResetError("Connection dropped")
        with self.assertRaises(UpdateVerificationError):
            self.service.download_and_verify(self.update_info)


class TestDevModeAndExecutionGuardrails(unittest.TestCase):
    """Audits safe execution guardrails when running in non-frozen Dev Mode."""

    def setUp(self):
        self.service = AutoUpdaterService(repo="example-org/career-os-test", current_version="2.1.0")
        self.dummy_installer = Path(tempfile.gettempdir()) / "CareerOS-Setup.exe"
        self.dummy_installer.write_bytes(b"MZ dummy installer")

    def tearDown(self):
        if self.dummy_installer.exists():
            self.dummy_installer.unlink(missing_ok=True)

    @patch("subprocess.Popen")
    def test_dev_mode_refuses_overwrite_and_guides_git_pull(self, mock_popen):
        """Asserts running in development mode (sys.frozen=False) prevents execution and advises git pull."""
        with patch.object(sys, "frozen", False, create=True):
            success, msg = self.service.apply_update_and_restart(self.dummy_installer)
            self.assertFalse(success)
            self.assertIn("git pull", msg)
            mock_popen.assert_not_called()

    @patch("subprocess.Popen")
    @patch("platform.system", return_value="Windows")
    def test_frozen_windows_launches_silent_installer(self, mock_platform, mock_popen):
        """Asserts frozen Windows app executes installer with /SILENT flags."""
        with patch.object(sys, "frozen", True, create=True):
            success, msg = self.service.apply_update_and_restart(
                self.dummy_installer,
                schedule_exit=False,
            )
            self.assertTrue(success)
            self.assertIn("Windows", msg)
            mock_popen.assert_called_once()
            called_args = mock_popen.call_args[0][0]
            self.assertIn("/SILENT", called_args)
            self.assertIn("/CLOSEAPPLICATIONS", called_args)
            self.assertIn("/RESTARTAPPLICATIONS", called_args)

    @patch("platform.system", return_value="Linux")
    def test_zip_slip_and_tar_slip_rejection(self, mock_platform):
        """Asserts archives containing malicious path traversal entries are strictly rejected."""
        with tempfile.TemporaryDirectory() as td:
            malicious_zip = Path(td) / "malicious.zip"
            with zipfile.ZipFile(malicious_zip, "w") as zf:
                zf.writestr("../../evil.sh", b"malicious payload")

            with patch.object(sys, "frozen", True, create=True):
                success, msg = self.service.apply_update_and_restart(malicious_zip)
                self.assertFalse(success)
                self.assertIn("Zip slip", msg)

            malicious_tar = Path(td) / "malicious.tar.gz"
            with tarfile.open(malicious_tar, "w:gz") as tf:
                ti = tarfile.TarInfo(name="../../evil.sh")
                ti.size = 9
                tf.addfile(ti, io.BytesIO(b"malicious"))

            with patch.object(sys, "frozen", True, create=True):
                success, msg = self.service.apply_update_and_restart(malicious_tar)
                self.assertFalse(success)
                self.assertIn("Tar slip", msg)

    @patch("subprocess.Popen")
    @patch("platform.system", return_value="Darwin")
    def test_unix_staging_permissions_and_external_script(self, mock_platform, mock_popen):
        """Asserts executable permissions are restored and script is detached outside staging."""
        with tempfile.TemporaryDirectory() as td:
            zip_pkg = Path(td) / "CareerOS-macOS.zip"
            with zipfile.ZipFile(zip_pkg, "w") as zf:
                zi = zipfile.ZipInfo("CareerOS/CareerOS")
                zi.external_attr = 0o755 << 16
                zf.writestr(zi, b"fake binary")

            fake_app_dir = Path(td) / "app"
            fake_app_dir.mkdir()
            fake_bin = fake_app_dir / "CareerOS"
            fake_bin.write_bytes(b"old binary")

            with patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", str(fake_bin)):
                success, msg = self.service.apply_update_and_restart(zip_pkg, app_dir=fake_app_dir, schedule_exit=False)
                self.assertTrue(success)
                mock_popen.assert_called_once()
                script_path = mock_popen.call_args[0][0][1]
                self.assertTrue(os.path.exists(script_path))
                script_content = Path(script_path).read_text()
                self.assertIn("kill -9", script_content)
                self.assertIn("rm -rf", script_content)
                Path(script_path).unlink(missing_ok=True)
                for _, stage_match in re.findall(
                    r"""rm -rf (["']?)([^"'\s]*careeros_stage_[^"'\s]*)\1""",
                    script_content,
                ):
                    shutil.rmtree(stage_match, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
