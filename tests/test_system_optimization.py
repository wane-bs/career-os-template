#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
System Optimization & Cross-Platform Regression Test Suite (CareerOS v2.1).
Verifies:
1. Lazy PEP 562 imports in scripts.core keep heavy stacks (Google ADK, FastMCP) out of memory.
2. ensure_workspace() whitelist prevents copying PyInstaller _MEIPASS binary bloat.
3. CompliantSecretVault erases STITCH_API_KEY and enforces bounded PII cache without collisions.
4. CRLF frontmatter resilience across sentinels/PDK/tailor and POSIX ZIP arcnames in backups.
5. Windows Portable .zip auto-updater staging script and Zip-Slip protection.
6. CoreToolRegistry.validate_ssot returns structured dict without AttributeError.
"""

import os
import sys
import json
import shutil
import zipfile
import tempfile
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
if str(TEMPLATE_ROOT) not in sys.path:
    sys.path.insert(0, str(TEMPLATE_ROOT))
scripts_dir = TEMPLATE_ROOT / "scripts"
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

from scripts.core.config import ensure_workspace
from scripts.core.secret_vault import CompliantSecretVault
from scripts.core.sentinels import CVRulesSentinel
from scripts.core.skill_manager import PDKSkillValidator
from scripts.core.backup_manager import WorkspaceBackupManager
from scripts.core.updater import AutoUpdaterService
from scripts.core.adk_orchestrator import CoreToolRegistry
from scripts.tailor_pipeline import TailorEngine


class TestSystemOptimization(unittest.TestCase):
    """Regression suite covering memory orchestration, workspace hygiene, and cross-platform safety."""

    def test_lazy_core_imports_and_memory_ceiling(self):
        """Assert importing scripts.core and scripts.core.config does not load ADK or FastMCP eagerly."""
        probe = (
            "import sys, json; "
            f"sys.path.insert(0, {str(TEMPLATE_ROOT)!r}); "
            "import scripts.core as core; "
            "import scripts.core.config; "
            "import scripts.core.sentinels; "
            "loaded = {"
            "'google_adk': any(m == 'google.adk' or m.startswith('google.adk.') for m in sys.modules), "
            "'mcp_server': any(m == 'mcp.server.mcpserver' or m.startswith('mcp.server.') for m in sys.modules), "
            "'all_count': len(core.__all__), "
            "'has_version': bool(core.APP_VERSION)"
            "}; "
            "print(json.dumps(loaded))"
        )
        res = subprocess.run(
            [sys.executable, "-B", "-c", probe],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=True,
        )
        data = json.loads(res.stdout.strip())
        self.assertFalse(data["google_adk"], "google.adk must not be loaded eagerly by scripts.core")
        self.assertFalse(data["mcp_server"], "mcp.server must not be loaded eagerly by scripts.core")
        self.assertGreaterEqual(data["all_count"], 20)
        self.assertTrue(data["has_version"])

    def test_ensure_workspace_whitelist_blocks_meipass_bloat(self):
        """Assert ensure_workspace only copies whitelisted workspace assets and ignores binary bloat."""
        with tempfile.TemporaryDirectory() as bundle_td, tempfile.TemporaryDirectory() as ws_td:
            bundle_dir = Path(bundle_td)
            ws_dir = Path(ws_td)

            # Allowed workspace files and directories
            (bundle_dir / "template.config.json").write_text('{"version": "2.1.0"}', encoding="utf-8")
            cv_file = bundle_dir / "cv" / "Harvard_Master_Resume.template.tex"
            cv_file.parent.mkdir(parents=True, exist_ok=True)
            cv_file.write_text("% template", encoding="utf-8")
            skill_file = bundle_dir / ".agents" / "skills" / "cv-ssot" / "SKILL.md"
            skill_file.parent.mkdir(parents=True, exist_ok=True)
            skill_file.write_text("---\nname: cv-ssot\ndescription: test\n---\n", encoding="utf-8")

            # Simulated PyInstaller _MEIPASS bloat
            (bundle_dir / "libpython3.11.so").write_bytes(b"\x7fELF")
            (bundle_dir / "base_library.zip").write_bytes(b"PK")
            pyarrow_lib = bundle_dir / "pyarrow" / "libarrow.so"
            pyarrow_lib.parent.mkdir(parents=True, exist_ok=True)
            pyarrow_lib.write_bytes(b"\x7fELF")
            dist_info = bundle_dir / "streamlit-1.67.0.dist-info" / "METADATA"
            dist_info.parent.mkdir(parents=True, exist_ok=True)
            dist_info.write_text("Name: streamlit\n", encoding="utf-8")

            ensure_workspace(bundle_dir=bundle_dir, workspace_dir=ws_dir, force_copy=True)

            # Whitelisted assets copied
            self.assertTrue((ws_dir / "template.config.json").exists())
            self.assertTrue((ws_dir / "cv" / "Harvard_Master_Resume.template.tex").exists())
            self.assertTrue((ws_dir / ".agents" / "skills" / "cv-ssot" / "SKILL.md").exists())

            # Binary bloat excluded
            self.assertFalse((ws_dir / "libpython3.11.so").exists())
            self.assertFalse((ws_dir / "base_library.zip").exists())
            self.assertFalse((ws_dir / "pyarrow").exists())
            self.assertFalse((ws_dir / "streamlit-1.67.0.dist-info").exists())

    def test_secret_vault_stitch_erasure_and_bounded_pii_cache(self):
        """Assert STITCH_API_KEY is wiped and PII cache never exceeds MAX_PII_CACHE_ENTRIES."""
        vault = CompliantSecretVault(isolated=True)
        vault._use_ephemeral_only = True
        try:
            self.assertIn("STITCH_API_KEY", vault.KNOWN_KEYS)
            vault.set_secret("STITCH_API_KEY", "stitch_ephemeral_test_value")
            os.environ["STITCH_API_KEY"] = "stitch_ephemeral_env_value"
            status = vault.wipe_all_secrets()
            self.assertTrue(status.get("STITCH_API_KEY"))
            self.assertIsNone(vault.get_secret("STITCH_API_KEY"))
            self.assertNotIn("STITCH_API_KEY", os.environ)

            total_entries = vault.MAX_PII_CACHE_ENTRIES + 20
            seen_placeholders = set()
            for i in range(total_entries):
                email = f"candidate{i}@example.com"
                masked = vault.mask_pii_payload(f"Email: {email}")
                self.assertEqual(len(masked.mapping), 1)
                placeholder = next(iter(masked.mapping.keys()))
                self.assertNotIn(placeholder, seen_placeholders, "Evicted PII placeholder must not collide")
                seen_placeholders.add(placeholder)
                self.assertLessEqual(len(vault._pii_vault), vault.MAX_PII_CACHE_ENTRIES)
                self.assertLessEqual(len(vault._reverse_pii_vault), vault.MAX_PII_CACHE_ENTRIES)
        finally:
            vault.wipe_all_secrets()
            os.environ.pop("STITCH_API_KEY", None)

    def test_crlf_frontmatter_and_posix_zip_arcnames(self):
        """Assert CRLF markdown files parse cleanly and backup ZIPs contain POSIX forward slashes only."""
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td).resolve()
            (ws / "template.config.json").write_text(
                (TEMPLATE_ROOT / "template.config.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            core_dir = ws / "metadata" / "core"
            core_dir.mkdir(parents=True, exist_ok=True)
            (core_dir / "profile.md").write_bytes(b"# Profile\r\n- **Email**: candidate@example.com\r\n")

            exp_dir = ws / "metadata" / "portfolio" / "experiences"
            exp_dir.mkdir(parents=True, exist_ok=True)
            exp_crlf = (
                "---\r\n"
                'id: "exp_crlf_01"\r\n'
                'company: "Acme Corp"\r\n'
                'role: "Analyst"\r\n'
                'verified_numbers: ["25%"]\r\n'
                "---\r\n\r\n"
                "# Experience\r\n- Improved speed by 25%.\r\n"
            )
            (exp_dir / "exp_crlf.md").write_bytes(exp_crlf.encode("utf-8"))

            cv_dir = ws / "cv"
            cv_dir.mkdir(parents=True, exist_ok=True)
            (cv_dir / "Harvard_Master_Resume.template.tex").write_text(
                "%%% BLOCK:EXPERIENCE_ITEMS %%%\n%%% END_BLOCK:EXPERIENCE_ITEMS %%%\n",
                encoding="utf-8",
            )

            skill_dir = ws / ".agents" / "skills" / "crlf-skill"
            skill_dir.mkdir(parents=True, exist_ok=True)
            skill_crlf = (
                "---\r\n"
                "name: crlf-skill\r\n"
                "description: Valid CRLF skill test\r\n"
                "---\r\n\r\n"
                "# CRLF Skill\r\n"
            )
            (skill_dir / "SKILL.md").write_bytes(skill_crlf.encode("utf-8"))

            # 1. CVRulesSentinel parses CRLF portfolio file
            sentinel = CVRulesSentinel(ws)
            self.assertTrue(sentinel.run_audit(), f"CVRulesSentinel failed on CRLF: {sentinel.errors}")

            # 2. TailorEngine parses CRLF frontmatter
            engine = TailorEngine(ws)
            registry = engine.load_ssot_portfolio_registry()
            self.assertIn("exp_crlf_01", registry)
            self.assertEqual(registry["exp_crlf_01"]["verified_numbers"], ["25%"])

            # 3. PDKSkillValidator parses CRLF SKILL.md
            is_valid, errs, meta = PDKSkillValidator.validate_skill_directory(skill_dir, ws)
            self.assertTrue(is_valid, f"PDKSkillValidator failed on CRLF: {errs}")
            self.assertEqual(meta["name"], "crlf-skill")

            # 4. WorkspaceBackupManager writes POSIX arcnames only
            snap_path = WorkspaceBackupManager(ws).create_snapshot(reason="posix_check")
            with zipfile.ZipFile(snap_path, "r") as zf:
                names = zf.namelist()
                self.assertGreater(len(names), 0)
                for member_name in names:
                    self.assertNotIn("\\", member_name, f"Backslash in ZIP entry: {member_name}")

    def test_windows_portable_zip_updater_and_zip_slip(self):
        """Assert Windows portable .zip updater spawns cmd.exe script and blocks Zip-Slip payloads."""
        service = AutoUpdaterService(repo="example-org/career-os-test", current_version="2.1.0")
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            fake_app_dir = td_path / "app"
            fake_app_dir.mkdir()
            fake_bin = fake_app_dir / "CareerOS.exe"
            fake_bin.write_bytes(b"MZ old")

            # 1. Valid portable ZIP
            valid_zip = td_path / "CareerOS-Windows-Portable.zip"
            with zipfile.ZipFile(valid_zip, "w") as zf:
                zf.writestr("CareerOS/CareerOS.exe", b"MZ new")

            script_to_clean = None
            with patch("platform.system", return_value="Windows"), \
                 patch.object(sys, "frozen", True, create=True), \
                 patch.object(sys, "executable", str(fake_bin)), \
                 patch("subprocess.Popen") as mock_popen:
                ok, msg = service.apply_update_and_restart(valid_zip, app_dir=fake_app_dir, schedule_exit=False)
                self.assertTrue(ok, f"Expected Windows portable update to succeed, got: {msg}")
                mock_popen.assert_called_once()
                called_args = mock_popen.call_args[0][0]
                self.assertEqual(called_args[0], "cmd.exe")
                self.assertEqual(called_args[1], "/c")
                script_to_clean = Path(called_args[2])
                self.assertTrue(script_to_clean.exists())
                content = script_to_clean.read_text(encoding="utf-8")
                self.assertIn("tasklist", content)
                self.assertIn("taskkill /F /PID", content)
                script_to_clean.unlink(missing_ok=True)
                for line in content.splitlines():
                    if "careeros_stage_" in line and "rmdir /s /q" in line:
                        parts = line.split('"')
                        if len(parts) >= 2:
                            shutil.rmtree(parts[1], ignore_errors=True)

            # 2. Malicious Zip-Slip archive rejected
            malicious_zip = td_path / "malicious.zip"
            with zipfile.ZipFile(malicious_zip, "w") as zf:
                zf.writestr("../../evil.dll", b"malicious")

            with patch("platform.system", return_value="Windows"), \
                 patch.object(sys, "frozen", True, create=True), \
                 patch.object(sys, "executable", str(fake_bin)), \
                 patch("subprocess.Popen") as mock_popen:
                ok, msg = service.apply_update_and_restart(malicious_zip, app_dir=fake_app_dir, schedule_exit=False)
                self.assertFalse(ok)
                self.assertIn("Zip slip", msg)
                mock_popen.assert_not_called()

    def test_core_tool_registry_validate_ssot_no_attribute_error(self):
        """Assert CoreToolRegistry.validate_ssot returns structured dict including warnings list."""
        registry = CoreToolRegistry(workspace_dir=TEMPLATE_ROOT)
        result = registry.validate_ssot(json_errors=True)
        self.assertEqual(result["tool"], "validate_ssot")
        self.assertTrue(result["success"])
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["warnings"], [])


if __name__ == "__main__":
    unittest.main()
