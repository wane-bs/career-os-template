#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Security-First SQLite Engine Test Suite (CareerOS Architecture v2.2).
Verifies:
1. Full 17 relational tables + FTS5 virtual table, WAL mode, 8 MB cache cap, FK=ON, POSIX 0o700/0o600.
2. Zero-Secret hard blocks on setting keys, credential token patterns, and feature models.
3. Anti-path-traversal and zero-absolute-path enforcement across all database path columns.
4. SQL injection and hostile FTS5 query immunity.
5. Immutable SHA-256 hash-chained audit_log (ABORT triggers + offline tamper detection).
6. Non-destructive multi-profile creation and O(1) atomic switching.
7. Incremental (mtime_ns, sha256) SSOT sync and FTS5 BM25 grounded bullet search.
8. Two-phase ACID application creation, archive/restore lifecycle, aux cleanup & hook sync.
9. Illegal FSM transition rejection and filesystem rollback compensation on I/O failure.
10. StageToken run_steps, grounded citations (FK), approval gating, memories, and telemetry.
11. Keyset pagination on applications list.
"""

import os
import stat
import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
import sys
if str(TEMPLATE_ROOT) not in sys.path:
    sys.path.insert(0, str(TEMPLATE_ROOT))
scripts_dir = TEMPLATE_ROOT / "scripts"
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

from scripts.core.database import (
    CareerOSDatabase,
    DatabaseConfigManager,
    SafeSQLiteAdapter,
    DatabaseGuardrailEvaluator,
    DatabaseIntegritySentinel,
    RELATIONAL_TABLES,
)


def _seed_isolated_workspace(root: Path) -> None:
    """Copies template config, metadata, cv, and hooks into an isolated temp workspace."""
    shutil.copy2(TEMPLATE_ROOT / "template.config.json", root / "template.config.json")
    shutil.copytree(TEMPLATE_ROOT / "metadata", root / "metadata")
    shutil.copytree(TEMPLATE_ROOT / "cv", root / "cv")
    hooks_dst = root / ".agents" / "hooks"
    hooks_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        TEMPLATE_ROOT / ".agents" / "hooks" / "applications_filter.json",
        hooks_dst / "applications_filter.json",
    )


class TestCareerOSDatabaseSecurityAndLifecycle(unittest.TestCase):
    """Comprehensive security, ACID, multi-profile, and memory-cap verification suite."""

    def setUp(self):
        self.tmp_dir_obj = tempfile.TemporaryDirectory(prefix="careeros_db_test_")
        self.ws = Path(self.tmp_dir_obj.name).resolve()
        _seed_isolated_workspace(self.ws)
        self.db = CareerOSDatabase(workspace_dir=self.ws)

    def tearDown(self):
        self.tmp_dir_obj.cleanup()

    def test_schema_18_tables_and_pragmas_enforced(self):
        """Assert lazy init, full 17 relational + FTS5 tables, WAL, 8MB cache cap, and POSIX perms."""
        self.assertFalse(self.db.is_initialized(), "DB file must not be created before initialize()")
        self.db.initialize()
        self.assertTrue(self.db.is_initialized())

        with self.db.adapter.connect() as conn:
            tables = {
                str(r[0])
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
            }
            for tbl in RELATIONAL_TABLES:
                self.assertIn(tbl, tables, f"Missing required table '{tbl}'")
            if self.db.adapter.supports_fts5(conn):
                self.assertIn("ssot_chunks_fts", tables)

            fk_val = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
            jm_val = str(conn.execute("PRAGMA journal_mode;").fetchone()[0]).lower()
            cache_val = int(conn.execute("PRAGMA cache_size;").fetchone()[0])
            self.assertEqual(fk_val, 1)
            self.assertEqual(jm_val, "wal")
            self.assertEqual(cache_val, -8000)

        if os.name == "posix":
            dir_mode = stat.S_IMODE(self.db.config_mgr.db_path.parent.stat().st_mode)
            db_mode = stat.S_IMODE(self.db.config_mgr.db_path.stat().st_mode)
            self.assertEqual(dir_mode, 0o700)
            self.assertEqual(db_mode, 0o600)

    def test_zero_secret_guardrail_blocks_api_keys_and_tokens(self):
        """Assert secret key names and token signatures are rejected across settings & models."""
        self.db.initialize()
        with self.assertRaises(ValueError):
            self.db.set_setting("GEMINI_API_KEY", "not-allowed-value")
        with self.assertRaises(ValueError):
            self.db.set_setting("openai_secret_backup", "placeholder")
        with self.assertRaises(ValueError):
            fake_gh_token = "ghp_" + ("A" * 36)
            self.db.set_setting("harmless_note", fake_gh_token)
        with self.assertRaises(ValueError):
            fake_google_key = "AIza" + ("B" * 35)
            self.db.configure_feature_model("cv_tailor", "google", fake_google_key)
        with self.assertRaises(ValueError):
            fake_sk_token = "sk-" + ("C" * 24)
            self.db.save_memory("star_note", "Note", f"leaked {fake_sk_token}")

    def test_anti_path_traversal_and_zero_absolute_paths(self):
        """Assert relative POSIX path enforcement blocks absolutes, drive letters, escapes & symlinks."""
        g = DatabaseGuardrailEvaluator(self.ws)
        for bad_path in ("/etc/passwd", r"C:\Users\admin\secret.txt", "../../outside.md", "foo\x00bar"):
            with self.assertRaises(ValueError, msg=f"Should reject path: {bad_path}"):
                g.normalize_rel_path(bad_path)

        with tempfile.TemporaryDirectory() as outside_td:
            outside_file = Path(outside_td) / "secret.md"
            outside_file.write_text("secret", encoding="utf-8")
            link_path = self.ws / "escape_link.md"
            try:
                os.symlink(outside_file, link_path)
                with self.assertRaises(ValueError):
                    g.normalize_rel_path("escape_link.md")
            except OSError:
                pass

        self.assertEqual(g.normalize_rel_path("."), ".")
        self.assertEqual(g.normalize_rel_path("metadata/core/profile.template.md"), "metadata/core/profile.template.md")

    def test_sql_injection_and_fts5_hostile_query_immunity(self):
        """Assert hostile SQLi and malformed FTS5 queries never crash or alter schema."""
        self.db.initialize()
        self.db.sync_ssot_index()

        hostile_sqli = '\'"; DROP TABLE profiles; --'
        hits = self.db.query_ssot_chunks(hostile_sqli)
        self.assertIsInstance(hits, list)

        hostile_fts = 'NEAR(a b) * ^ : "unclosed ((( AND OR NOT'
        hits2 = self.db.query_ssot_chunks(hostile_fts)
        self.assertIsInstance(hits2, list)

        app = self.db.create_application(hostile_sqli, "Quant Analyst", "Python SQL")
        self.assertEqual(app["company"], hostile_sqli)
        self.assertEqual(app["storage_zone"], "active")

        with self.assertRaises(ValueError):
            self.db.switch_profile(hostile_sqli)

        # Profiles table intact
        self.assertGreaterEqual(len(self.db.list_profiles()), 1)

    def test_immutable_hash_chained_audit_log_and_tamper_detection(self):
        """Assert SQLite triggers abort UPDATE/DELETE and sentinel detects offline hash tampering."""
        self.db.initialize()
        self.db.set_setting("ui_locale", "vi")

        # 1. Direct UPDATE/DELETE must be blocked by SQLite ABORT triggers
        with self.db.adapter.connect() as conn:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE audit_log SET action = 'FORGED' WHERE id = 1;")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM audit_log WHERE id = 1;")

        sentinel = DatabaseIntegritySentinel(self.ws)
        self.assertTrue(sentinel.run_audit(json_mode=False))

        # 2. Simulate offline attacker who drops trigger and alters a row without recomputing chain
        tamper_conn = sqlite3.connect(str(self.db.config_mgr.db_path))
        try:
            tamper_conn.execute("DROP TRIGGER trg_audit_log_no_update;")
            tamper_conn.execute("UPDATE audit_log SET action = 'TAMPERED_OFFLINE' WHERE id = 1;")
            tamper_conn.commit()
        finally:
            tamper_conn.close()

        self.assertFalse(sentinel.run_audit(json_mode=False))
        self.assertTrue(any("AUDIT TAMPER DETECTED" in e for e in sentinel.errors))

    def test_multi_profile_create_and_switch_non_destructive(self):
        """Assert secondary profile is isolated under profiles/<slug>/ and root metadata is untouched."""
        self.db.initialize()
        root_profile_before = (self.ws / "metadata" / "core" / "profile.template.md").read_text(encoding="utf-8")

        new_prof = self.db.create_profile(
            slug="quant_track",
            display_name="Quant Candidate",
            target_track="Quantitative Researcher",
            canonical_email="quant@example.com",
            activate=False,
        )
        self.assertEqual(new_prof["slug"], "quant_track")
        self.assertEqual(new_prof["rel_root"], "profiles/quant_track")
        self.assertTrue((self.ws / "profiles" / "quant_track" / "metadata" / "core" / "profile.md").exists())
        self.assertEqual(self.db.get_active_profile()["slug"], "default")

        # Atomic switch to quant_track and back
        switched = self.db.switch_profile("quant_track")
        self.assertEqual(switched["slug"], "quant_track")
        self.assertEqual(self.db.get_active_profile()["slug"], "quant_track")

        switched_back = self.db.switch_profile("default")
        self.assertEqual(switched_back["slug"], "default")

        # Root metadata untouched
        root_profile_after = (self.ws / "metadata" / "core" / "profile.template.md").read_text(encoding="utf-8")
        self.assertEqual(root_profile_before, root_profile_after)

        # Cannot reserve 'default'
        with self.assertRaises(ValueError):
            self.db.create_profile("default", "Duplicate Default")

    def test_incremental_ssot_sync_skips_unchanged_and_fts5_bm25_ranks(self):
        """Assert second SSOT sync skips unchanged files and FTS5 returns grounded bullets."""
        self.db.initialize()
        stats1 = self.db.sync_ssot_index()
        self.assertGreater(stats1["indexed_docs"], 0)
        self.assertGreater(stats1["indexed_chunks"], 0)
        self.assertGreater(stats1["indexed_templates"], 0)

        stats2 = self.db.sync_ssot_index()
        self.assertEqual(stats2["indexed_docs"], 0)
        self.assertGreater(stats2["skipped_unchanged"], 0)

        hits = self.db.query_ssot_chunks("Python reconciliation", limit=5)
        self.assertGreater(len(hits), 0)
        top = hits[0]
        self.assertIn("verified_numbers", top)
        self.assertTrue(top["rel_path"].startswith("metadata/"))

    def test_application_create_and_atomic_archive_restore_lifecycle(self):
        """Assert create -> compiled -> applied -> archived -> restored moves dirs, cleans aux, syncs hook."""
        self.db.initialize()
        app = self.db.create_application("AlphaFirm", "Quant Engineer", "Python SQL Monte Carlo")
        slug = app["slug"]
        active_dir = self.ws / "metadata" / "applications" / "active" / slug
        archived_dir = self.ws / "metadata" / "applications" / "archived" / slug
        self.assertTrue(active_dir.exists())

        # Create dummy aux artifact to verify cleanup upon archival
        aux_dir = self.ws / "dist" / "aux"
        aux_dir.mkdir(parents=True, exist_ok=True)
        aux_file = aux_dir / f"{slug}_Resume.aux"
        aux_file.write_text("aux data", encoding="utf-8")

        self.db.transition_application(slug, "compiled")
        self.db.transition_application(slug, "applied")
        archived = self.db.transition_application(slug, "archived")
        self.assertEqual(archived["status"], "archived")
        self.assertEqual(archived["storage_zone"], "archived")
        self.assertFalse(active_dir.exists())
        self.assertTrue(archived_dir.exists())
        self.assertFalse(aux_file.exists(), "Aux file should be cleaned on archive")

        hook_data = json.loads((self.ws / ".agents" / "hooks" / "applications_filter.json").read_text(encoding="utf-8"))
        self.assertIn(f"metadata/applications/archived/{slug}", hook_data["auto_skip_archived"])

        # Restore archived -> draft moves folder back to active/
        restored = self.db.transition_application(slug, "draft")
        self.assertEqual(restored["storage_zone"], "active")
        self.assertTrue(active_dir.exists())
        self.assertFalse(archived_dir.exists())

    def test_illegal_fsm_transition_and_rollback_compensation_on_io_failure(self):
        """Assert illegal FSM transition raises and failed move leaves DB/filesystem consistent."""
        self.db.initialize()
        app = self.db.create_application("BetaBank", "Risk Analyst", "VaR Python")
        slug = app["slug"]

        # Illegal: draft -> offered
        with self.assertRaises(ValueError):
            self.db.transition_application(slug, "offered")

        # Simulate hook sync failure after shutil.move succeeded to verify compensating rollback
        with patch.object(self.db, "_sync_hooks_filter_file", side_effect=OSError("Simulated disk full")):
            with self.assertRaises(OSError):
                self.db.transition_application(slug, "archived")

        # Both DB and filesystem must remain in active / draft
        active_dir = self.ws / "metadata" / "applications" / "active" / slug
        archived_dir = self.ws / "metadata" / "applications" / "archived" / slug
        self.assertTrue(active_dir.exists(), "Compensating rollback must restore folder to active/")
        self.assertFalse(archived_dir.exists())
        apps = self.db.list_applications(storage_zone="active")
        matched = [a for a in apps if a["slug"] == slug]
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["status"], "draft")

    def test_stage_token_run_steps_citations_and_approvals_workflow(self):
        """Assert runs, run_steps, grounded citations (FK), and approval gating work end-to-end."""
        self.db.initialize()
        self.db.sync_ssot_index()
        hits = self.db.query_ssot_chunks("Python", limit=1)
        self.assertGreater(len(hits), 0)
        chunk_id = hits[0]["chunk_id"]

        app = self.db.create_application("GammaFund", "AI Engineer", "Python SQL")
        session_id = self.db.start_session("MCP")
        self.assertTrue(bool(session_id))

        run_id = self.db.start_run("MCP", application_id=app["id"])
        step0 = self.db.record_run_step(run_id, "S0", "get_ssot_context", "jti-0", "sha-0")
        step1 = self.db.record_run_step(run_id, "S1", "submit_tailored_payload", "jti-1", "sha-1", prev_jti="jti-0")
        cit_id = self.db.record_citation(step1, chunk_id, "b1", ["12", "45%"], relevance_score=0.95)
        self.assertTrue(bool(cit_id))

        citations = self.db.list_run_citations(run_id)
        self.assertEqual(len(citations), 1)
        self.assertEqual(citations[0]["chunk_id"], chunk_id)
        self.assertEqual(citations[0]["matched_numbers"], ["12", "45%"])

        # Approval gate enforcement
        approval_id = self.db.request_approval("archive_application", "Confirm archive", run_step_id=step1)
        with self.assertRaises(ValueError):
            self.db.transition_application(app["slug"], "archived", require_approval_id=approval_id)

        decided = self.db.decide_approval(approval_id, approved=True)
        self.assertEqual(decided["status"], "approved")
        archived = self.db.transition_application(app["slug"], "archived", require_approval_id=approval_id)
        self.assertEqual(archived["storage_zone"], "archived")

        step4 = self.db.record_run_step(run_id, "S4_COMPLETE", "compile_cv_pdf", "jti-4", "sha-4", prev_jti="jti-1")
        self.assertTrue(bool(step4))
        self.assertTrue(step0 != step4)

    def test_memories_settings_and_device_storage_telemetry(self):
        """Assert memories, app_settings, keyset pagination, and telemetry operate within limits."""
        self.db.initialize()
        for idx in range(4):
            self.db.create_application(f"Co{idx}", "Analyst", "SQL")

        page1 = self.db.list_applications(storage_zone="active", limit=2)
        self.assertEqual(len(page1), 2)
        page2 = self.db.list_applications(
            storage_zone="active", limit=2, after_updated_at=page1[-1]["updated_at"]
        )
        self.assertEqual(len(page2), 2)
        self.assertTrue({a["id"] for a in page1}.isdisjoint({a["id"] for a in page2}))

        self.db.set_setting("theme", "compact")
        self.assertEqual(self.db.get_setting("theme"), "compact")

        mem_id = self.db.save_memory("star_note", "Pipeline story", "Reduced latency by 45%.", tags=["python"])
        self.assertTrue(bool(mem_id))
        mems = self.db.list_memories()
        self.assertEqual(len(mems), 1)
        self.assertEqual(mems[0]["title"], "Pipeline story")

        telem = self.db.get_device_storage_telemetry()
        self.assertTrue(telem["initialized"])
        self.assertEqual(telem["cache_ceiling_kb"], 8000)
        self.assertEqual(telem["journal_mode"], "wal")
        self.assertTrue(telem["audit_chain_valid"])
        self.assertEqual(len(telem["table_counts"]), len(RELATIONAL_TABLES))


if __name__ == "__main__":
    unittest.main()
