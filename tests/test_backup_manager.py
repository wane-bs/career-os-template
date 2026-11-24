#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test Suite for WorkspaceBackupManager (CareerOS Architecture v2.1)
Verifies:
1. Snapshot creation and 5-snapshot retention policy (creating 7 snapshots retains newest 5).
2. Data fidelity upon restoration (recovers modified or deleted metadata files).
3. Anti-Zip Slip security defenses (rejects malicious zip entries like '../../evil.txt').
4. Anti-Zip Slip cross-platform backslash defenses ('metadata\\..\\..\\evil.txt').
5. Confinement to metadata/ directory (rejects entries escaping metadata into workspace root).
6. Anti-Path Traversal defenses on snapshot_name (rejects relative, absolute, or drive-letter paths).
7. External symlink defense during snapshot creation (skips symlinks resolving outside workspace).
8. Collision resilience for rapid succession snapshot generation.
9. Snapshot metadata listing integrity and schema correctness.
10. Atomic cleanup on failure during archive creation.
"""

import os
import sys
import time
import zipfile
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

# Insert project scripts into sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from core.backup_manager import WorkspaceBackupManager


class TestWorkspaceBackupManager(unittest.TestCase):
    """Automated unit & security tests for WorkspaceBackupManager in isolated temp directories."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace_dir = Path(self.temp_dir.name).resolve()

        # Initialize mock metadata structure
        self.meta_dir = self.workspace_dir / "metadata"
        self.core_dir = self.meta_dir / "core"
        self.core_dir.mkdir(parents=True, exist_ok=True)

        self.gt_file = self.core_dir / "GROUND_TRUTH.md"
        self.gt_file.write_text("# Ground Truth\nname: Test Candidate\ngpa: 3.90\n", encoding="utf-8")

        self.exp_dir = self.meta_dir / "portfolio" / "experiences"
        self.exp_dir.mkdir(parents=True, exist_ok=True)
        self.exp_file = self.exp_dir / "exp_sample.md"
        self.exp_file.write_text("# Experience\nrole: Quant Engineer\n", encoding="utf-8")

        self.mgr = WorkspaceBackupManager(self.workspace_dir, max_backups=5)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_retention_policy_seven_snapshots_keeps_latest_five(self):
        """
        Asserts that creating 7 consecutive snapshots prunes the 2 oldest
        and retains exactly the 5 newest snapshots.
        """
        created_paths = []
        for i in range(7):
            time.sleep(0.02)
            snap = self.mgr.create_snapshot(reason=f"step_{i}")
            created_paths.append(snap)

        backups = self.mgr.list_snapshots()
        self.assertEqual(
            len(backups),
            5,
            f"Expected exactly 5 snapshots retained, but found {len(backups)}",
        )

        backup_filenames = [b["filename"] for b in backups]

        # The 2 oldest snapshots (step_0, step_1) must have been pruned from disk
        self.assertFalse(created_paths[0].exists(), f"Oldest snapshot {created_paths[0]} was not pruned")
        self.assertFalse(created_paths[1].exists(), f"Second oldest snapshot {created_paths[1]} was not pruned")

        # The 5 newest snapshots (step_2 through step_6) must still exist
        for snap_path in created_paths[2:]:
            self.assertTrue(snap_path.exists(), f"Newer snapshot {snap_path} was unexpectedly deleted")
            self.assertIn(snap_path.name, backup_filenames)

    def test_restore_snapshot_recovers_modified_and_deleted_files(self):
        """
        Asserts that restore_snapshot faithfully recovers modified and deleted files
        in the metadata/ directory.
        """
        # 1. Create baseline snapshot
        snap = self.mgr.create_snapshot(reason="baseline")

        # 2. Modify an existing file and delete another
        original_gt_content = self.gt_file.read_text(encoding="utf-8")
        self.gt_file.write_text("# Corrupted Ground Truth\nname: Hacker\n", encoding="utf-8")

        original_exp_content = self.exp_file.read_text(encoding="utf-8")
        self.exp_file.unlink()
        self.assertFalse(self.exp_file.exists())

        # 3. Perform restoration
        restored = self.mgr.restore_snapshot(snap.name)
        self.assertTrue(restored, "restore_snapshot returned False")

        # 4. Verify original content is restored
        self.assertEqual(
            self.gt_file.read_text(encoding="utf-8"),
            original_gt_content,
            "Modified file was not restored to original content",
        )
        self.assertTrue(self.exp_file.exists(), "Deleted file was not recreated")
        self.assertEqual(
            self.exp_file.read_text(encoding="utf-8"),
            original_exp_content,
            "Deleted file content does not match original",
        )

    def test_zip_slip_security_prevention(self):
        """
        Asserts that restore_snapshot strictly blocks and raises ValueError when
        encountering a malicious Zip archive containing path traversal entries like '../../evil.txt'.
        """
        malicious_zip_path = self.mgr.backup_dir / "ssot_malicious_test.zip"
        self.mgr.backup_dir.mkdir(parents=True, exist_ok=True)

        outside_target = self.workspace_dir.parent / "evil.txt"
        if outside_target.exists():
            outside_target.unlink()

        # Craft malicious zip with Zip Slip payload
        with zipfile.ZipFile(malicious_zip_path, "w") as zf:
            zf.writestr("../../evil.txt", "MALICIOUS PAYLOAD ESCAPING WORKSPACE")
            zf.writestr("metadata/core/innocent.md", "Safe file content")

        with self.assertRaises(ValueError) as ctx:
            self.mgr.restore_snapshot(malicious_zip_path.name)

        self.assertIn("Zip slip", str(ctx.exception))
        self.assertFalse(
            outside_target.exists(),
            "Zip slip vulnerability exploited! File was extracted outside workspace boundary.",
        )

    def test_zip_slip_backslash_security_prevention(self):
        """
        Asserts that restore_snapshot detects and blocks Windows-style backslash traversal
        entries like 'metadata\\..\\..\\evil.txt' even on POSIX platforms.
        """
        malicious_zip_path = self.mgr.backup_dir / "ssot_malicious_backslash.zip"
        self.mgr.backup_dir.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(malicious_zip_path, "w") as zf:
            zf.writestr("metadata\\..\\..\\evil_win.txt", "MALICIOUS WIN TRAVERSAL")

        with self.assertRaises(ValueError) as ctx:
            self.mgr.restore_snapshot(malicious_zip_path.name)

        self.assertIn("Zip slip", str(ctx.exception))

    def test_restore_rejects_entry_escaping_metadata_boundary(self):
        """
        Asserts that restore_snapshot strictly confines restoration to metadata/
        and blocks entries attempting to overwrite files in the workspace root.
        """
        crafted_zip_path = self.mgr.backup_dir / "ssot_escape_metadata.zip"
        self.mgr.backup_dir.mkdir(parents=True, exist_ok=True)

        # Zip entry that is inside workspace but outside metadata/ (e.g. launcher.py)
        with zipfile.ZipFile(crafted_zip_path, "w") as zf:
            zf.writestr("launcher.py", "# OVERWRITTEN LAUNCHER")

        with self.assertRaises(ValueError) as ctx:
            self.mgr.restore_snapshot(crafted_zip_path.name)

        self.assertIn("Zip slip", str(ctx.exception))

    def test_snapshot_name_path_traversal_rejection(self):
        """Asserts that snapshot_name containing directory traversal components or absolute paths is blocked."""
        with self.assertRaises(ValueError):
            self.mgr.restore_snapshot("../../../etc/shadow")

        with self.assertRaises(ValueError):
            self.mgr.restore_snapshot("/tmp/evil.zip")

        with self.assertRaises(ValueError):
            self.mgr.restore_snapshot("C:\\evil.zip")

    def test_create_snapshot_skips_external_symlinks(self):
        """
        Asserts that create_snapshot does not package files or directories
        linked via symlinks pointing outside the workspace.
        """
        outside_file = self.workspace_dir.parent / "secret_outside.txt"
        outside_file.write_text("SENSITIVE OUTSIDE DATA", encoding="utf-8")

        # Create symlink inside metadata pointing outside workspace
        symlink_in_meta = self.core_dir / "symlinked_secret.md"
        try:
            os.symlink(outside_file, symlink_in_meta)
        except OSError:
            # On platforms without symlink permission, skip symlink test
            outside_file.unlink(missing_ok=True)
            return

        snap = self.mgr.create_snapshot(reason="symlink_test")

        # Verify the symlinked file was excluded from zip
        with zipfile.ZipFile(snap, "r") as zf:
            archived_names = zf.namelist()
            self.assertNotIn("metadata/core/symlinked_secret.md", archived_names)

        # Cleanup
        symlink_in_meta.unlink(missing_ok=True)
        outside_file.unlink(missing_ok=True)

    def test_rapid_succession_snapshot_creation(self):
        """Asserts that multiple snapshots created in the same second with identical reason do not collide."""
        snap1 = self.mgr.create_snapshot(reason="auto")
        snap2 = self.mgr.create_snapshot(reason="auto")
        self.assertNotEqual(snap1.name, snap2.name)
        self.assertTrue(snap1.exists())
        self.assertTrue(snap2.exists())

    def test_list_snapshots_schema_and_ordering(self):
        """Asserts list_snapshots returns correctly formatted metadata dictionaries."""
        snap1 = self.mgr.create_snapshot(reason="first")
        time.sleep(0.02)
        snap2 = self.mgr.create_snapshot(reason="second")

        snapshots = self.mgr.list_snapshots()
        self.assertEqual(len(snapshots), 2)

        # Newest must come first
        self.assertEqual(snapshots[0]["filename"], snap2.name)
        self.assertEqual(snapshots[1]["filename"], snap1.name)

        # Validate schema keys
        for s in snapshots:
            self.assertIn("filename", s)
            self.assertIn("created_at", s)
            self.assertIn("size_kb", s)
            self.assertIn("path", s)
            self.assertGreaterEqual(s["size_kb"], 0)

    def test_create_snapshot_cleans_up_on_failure(self):
        """Asserts that create_snapshot deletes incomplete zip file if writing fails."""
        with patch("zipfile.ZipFile.write", side_effect=IOError("Simulated Disk Full")):
            with self.assertRaises(IOError):
                self.mgr.create_snapshot(reason="fail_test")

        # Confirm no corrupt zip file remained in .backups
        leftover = list(self.mgr.backup_dir.glob("ssot_*fail_test*.zip"))
        self.assertEqual(len(leftover), 0, f"Leftover corrupt file found: {leftover}")


if __name__ == "__main__":
    unittest.main()
