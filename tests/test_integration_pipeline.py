#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
End-to-End Pipeline Integration Test Suite (CareerOS v2.0 - Hybrid Runtime).
Validates the complete cryptographic Stage Token chain across an isolated workspace:
S0 (Init SSOT Grounding) -> S1 (Tailor Payload) -> S2 (Sentinel Audit) -> S3 (Compilation).
Audits JWT RFC 7519 HS256 signatures, prev_jti continuity, payload SHA-256 tampering rejection,
Zero-API Prompt Bridge advance, and frozen safe in-process script execution.
"""

import sys
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TEMPLATE_ROOT))
sys.path.insert(0, str(TEMPLATE_ROOT / "scripts"))

from scripts.core.config import TemplateConfig
from scripts.core.secret_vault import CompliantSecretVault
from scripts.core.stage_token import StageTokenManager
from scripts.core.sentinels import SSOTSentinel, CVRulesSentinel
from scripts.core.adk_orchestrator import AIProviderGateway, AIMode
from scripts.tailor_pipeline import TailorEngine
from scripts.ui.shared import SafeProcessAdapter, EnvironmentTelemetrySentinel


class TestIntegrationPipeline(unittest.TestCase):
    """Integration test suite executing full pipeline transitions with cryptographic JWT chain verification."""

    def setUp(self):
        """Scaffolds an isolated temporary workspace with valid SSOT metadata and LaTeX templates."""
        self.temp_dir_obj = tempfile.TemporaryDirectory()
        self.workspace_dir = Path(self.temp_dir_obj.name).resolve()

        # Copy essential template files to workspace
        shutil.copy(TEMPLATE_ROOT / "template.config.json", self.workspace_dir / "template.config.json")

        # Copy metadata
        shutil.copytree(TEMPLATE_ROOT / "metadata", self.workspace_dir / "metadata")

        # Copy scripts
        shutil.copytree(TEMPLATE_ROOT / "scripts", self.workspace_dir / "scripts")

        # Setup cv directory
        cv_dest = self.workspace_dir / "cv"
        cv_dest.mkdir(parents=True, exist_ok=True)
        orig_tex = TEMPLATE_ROOT / "cv" / "Harvard_Master_Resume.template.tex"
        if not orig_tex.exists():
            orig_tex = TEMPLATE_ROOT / "cv" / "Harvard_Master_Resume.tex"
        shutil.copy(orig_tex, cv_dest / "Harvard_Master_Resume.template.tex")
        shutil.copy(orig_tex, cv_dest / "Harvard_Master_Resume.tex")

        # Setup dist directories
        (self.workspace_dir / "dist" / "aux").mkdir(parents=True, exist_ok=True)
        (self.workspace_dir / "dist" / "pdf").mkdir(parents=True, exist_ok=True)

        self.vault = CompliantSecretVault(isolated=True)
        self.vault._use_ephemeral_only = True
        self.token_mgr = StageTokenManager(vault=self.vault)
        self.config = TemplateConfig(self.workspace_dir / "template.config.json")

    def tearDown(self):
        """Cleans up isolated temporary workspace."""
        self.temp_dir_obj.cleanup()

    def test_complete_cryptographic_pipeline_chain(self):
        """
        Tests complete transition: S0 -> S1 (offline) -> S2 (Sentinels) -> S3 (mocked pdflatex/pdfinfo).
        Verifies prev_jti continuity, HMAC-SHA256 signatures, and state integrity.
        """
        run_id = "integration-run-001"

        # -------------------------------------------------------------
        # STAGE S0: Grounding SSOT Context
        # -------------------------------------------------------------
        ssot_files = list((self.workspace_dir / "metadata").rglob("*.md"))
        self.assertTrue(len(ssot_files) > 0, "SSOT metadata files must exist.")
        context_data = {f.stem: f.read_text(encoding="utf-8") for f in ssot_files if f.name != "AGENTS.md"}
        s0_payload_bytes = json.dumps(context_data, sort_keys=True).encode("utf-8")

        s0_token = self.token_mgr.issue_token(
            run_id=run_id,
            stage="S0",
            payload_bytes=s0_payload_bytes,
            ai_mode="BYOK",
        )
        claims_s0 = self.token_mgr.verify_token(s0_token, expected_stage="S0", payload_bytes=s0_payload_bytes)
        self.assertEqual(claims_s0["stage"], "S0")
        self.assertEqual(claims_s0["run_id"], run_id)
        s0_jti = claims_s0["jti"]
        self.assertTrue(bool(s0_jti))

        # -------------------------------------------------------------
        # STAGE S1: Tailored Payload Generation (Mocked / Offline)
        # -------------------------------------------------------------
        sample_payload = {
            "tailored_bullets": [
                {
                    "id": "b1",
                    "source_entity_id": "exp_sample_01",
                    "text": "Engineered automated reporting pipeline using Python and SQL, eliminating 12 hours of weekly reconciliation overhead.",
                    "keywords": ["Python", "SQL", "reconciliation"],
                }
            ]
        }
        s1_payload_bytes = json.dumps(sample_payload, sort_keys=True).encode("utf-8")

        s1_token = self.token_mgr.issue_token(
            run_id=run_id,
            stage="S1",
            payload_bytes=s1_payload_bytes,
            ai_mode="BYOK",
            prev_jti=s0_jti,
        )
        claims_s1 = self.token_mgr.verify_token(s1_token, expected_stage="S1", payload_bytes=s1_payload_bytes)
        self.assertEqual(claims_s1["stage"], "S1")
        self.assertEqual(claims_s1["prev_jti"], s0_jti)
        s1_jti = claims_s1["jti"]

        # -------------------------------------------------------------
        # STAGE S2: Sentinel Audit & Grounding Verification
        # -------------------------------------------------------------
        engine = TailorEngine(self.workspace_dir, config=self.config)
        template_tex = self.workspace_dir / "cv" / "Harvard_Master_Resume.tex"
        tailored_ok, rendered_tex, tailor_errors = engine.tailor_latex_template(template_tex, sample_payload)
        self.assertTrue(tailored_ok, f"TailorEngine failed: {tailor_errors}")

        ssot_sentinel = SSOTSentinel(self.workspace_dir, config=self.config)
        ssot_ok = ssot_sentinel.run_audit(json_mode=True)
        self.assertTrue(ssot_ok, f"SSOTSentinel audit failed: {ssot_sentinel.errors}")

        cv_sentinel = CVRulesSentinel(self.workspace_dir, config=self.config)
        cv_ok = cv_sentinel.run_audit()
        self.assertTrue(cv_ok, f"CVRulesSentinel audit failed: {cv_sentinel.errors}")

        s2_payload_bytes = json.dumps({"tailored": True, "ssot_audit": True, "cv_audit": True}, sort_keys=True).encode("utf-8")
        s2_token = self.token_mgr.issue_token(
            run_id=run_id,
            stage="S2",
            payload_bytes=s2_payload_bytes,
            ai_mode="BYOK",
            prev_jti=s1_jti,
        )
        claims_s2 = self.token_mgr.verify_token(s2_token, expected_stage="S2", payload_bytes=s2_payload_bytes)
        self.assertEqual(claims_s2["stage"], "S2")
        self.assertEqual(claims_s2["prev_jti"], s1_jti)
        s2_jti = claims_s2["jti"]

        # -------------------------------------------------------------
        # STAGE S3: Compilation Step (Mocked pdflatex & pdfinfo)
        # -------------------------------------------------------------
        target_pdf = self.workspace_dir / "dist" / "pdf" / "Harvard_Master_Resume.pdf"

        # Mock compiler execution
        def mock_compile_side_effect(tex_file, output_stem=None):
            stem = output_stem or Path(tex_file).stem
            pdf_out = self.workspace_dir / "dist" / "pdf" / f"{stem}.pdf"
            pdf_out.write_bytes(b"%PDF-1.4 Mock Single Page Resume")
            return True

        import compile_cv
        with patch.object(compile_cv, "compile_tex_file", side_effect=mock_compile_side_effect):
            compile_success = compile_cv.compile_tex_file(template_tex)
            self.assertTrue(compile_success)

        s3_payload_bytes = json.dumps({"compiled_pdf": "Harvard_Master_Resume.pdf", "pages": 1}, sort_keys=True).encode("utf-8")
        s3_token = self.token_mgr.issue_token(
            run_id=run_id,
            stage="S3",
            payload_bytes=s3_payload_bytes,
            ai_mode="BYOK",
            prev_jti=s2_jti,
        )
        claims_s3 = self.token_mgr.verify_token(s3_token, expected_stage="S3", payload_bytes=s3_payload_bytes)
        self.assertEqual(claims_s3["stage"], "S3")
        self.assertEqual(claims_s3["prev_jti"], s2_jti)

        # Full Chain Integrity Assertions
        chain = [claims_s0, claims_s1, claims_s2, claims_s3]
        self.assertEqual(chain[0]["stage"], "S0")
        self.assertEqual(chain[1]["prev_jti"], chain[0]["jti"])
        self.assertEqual(chain[2]["prev_jti"], chain[1]["jti"])
        self.assertEqual(chain[3]["prev_jti"], chain[2]["jti"])

    def test_stage_token_tampering_rejections(self):
        """Asserts that corrupted payloads, modified HMAC signatures, and invalid stages are strictly rejected."""
        run_id = "tamper-run"
        payload = b"original valid payload"
        token = self.token_mgr.issue_token(run_id=run_id, stage="S1", payload_bytes=payload, ai_mode="MCP")

        # 1. Payload tampering rejection
        with self.assertRaises(ValueError) as ctx:
            self.token_mgr.verify_token(token, expected_stage="S1", payload_bytes=b"tampered malicious payload")
        self.assertIn("tampered payload", str(ctx.exception))

        # 2. Stage mismatch rejection
        with self.assertRaises(ValueError) as ctx:
            self.token_mgr.verify_token(token, expected_stage="S2", payload_bytes=payload)
        self.assertIn("Stage mismatch", str(ctx.exception))

        # 3. Signature tampering rejection
        parts = token.split(".")
        corrupted_sig = parts[2][:-4] + "xxxx"
        corrupted_token = f"{parts[0]}.{parts[1]}.{corrupted_sig}"
        with self.assertRaises(ValueError) as ctx:
            self.token_mgr.verify_token(corrupted_token, expected_stage="S1")
        self.assertIn("HMAC verification failed", str(ctx.exception))

        # 4. Expired token rejection
        expired_token = self.token_mgr.issue_token(
            run_id=run_id, stage="S0", payload_bytes=b"expired", ai_mode="MCP", ttl_sec=-5
        )
        with self.assertRaises(ValueError) as ctx:
            self.token_mgr.verify_token(expired_token, expected_stage="S0")
        self.assertIn("Token expired", str(ctx.exception))

    def test_zero_api_prompt_bridge_advance_flow(self):
        """Tests the complete Zero-API Prompt Bridge flow from S0 signed package to S3 advance."""
        gateway = AIProviderGateway(
            mode=AIMode.BRIDGE,
            vault=self.vault,
            token_mgr=self.token_mgr,
            workspace_dir=self.workspace_dir,
        )

        jd_text = "Looking for Quantitative Analyst skilled in Python, risk models, and data analytics."
        pkg = gateway.generate_bridge_package(run_id="bridge-test-1", job_description=jd_text)

        self.assertEqual(pkg["stage"], "S0")
        self.assertIn("stage_token", pkg)
        self.assertIn("prompt", pkg)

        # Verify S0 token in package
        claims_s0 = self.token_mgr.verify_token(pkg["stage_token"], expected_stage="S0")
        self.assertEqual(claims_s0["run_id"], "bridge-test-1")

        # Simulate valid LLM output conforming to SSOT
        llm_response = {
            "tailored_bullets": [
                {
                    "id": "b1",
                    "source_entity_id": "exp_sample_01",
                    "text": "Engineered automated reporting pipeline using Python and SQL, eliminating 12 hours of weekly reconciliation overhead.",
                    "keywords": ["Python", "SQL", "pipeline"],
                }
            ]
        }

        advance_result = gateway.verify_and_advance_bridge(
            bridge_output_json=json.dumps(llm_response),
            stage_token=pkg["stage_token"],
        )

        self.assertTrue(advance_result["success"])
        self.assertEqual(advance_result["stage"], "S3")
        self.assertIn("stage_token", advance_result)

        # Verify advanced token claims
        claims_s3 = self.token_mgr.verify_token(advance_result["stage_token"], expected_stage="S3")
        self.assertEqual(claims_s3["run_id"], "bridge-test-1")
        self.assertEqual(claims_s3["prev_jti"], claims_s0["jti"])

    def test_safe_process_adapter_in_process_mode(self):
        """Verifies SafeProcessAdapter execution in-process without invoking subprocess."""
        adapter = SafeProcessAdapter(project_root=self.workspace_dir)

        # Run validate_ssot in-process with --json flag and string path
        ok, stdout, stderr = adapter.run_script(
            "scripts/validate_ssot.py",
            args=["--json"],
            force_in_process=True,
        )
        self.assertTrue(ok, f"In-process execution failed: {stderr}")
        self.assertIn("PASS", stdout)

    def test_safe_process_adapter_frozen_mode(self):
        """Verifies SafeProcessAdapter execution in frozen mode (sys.frozen) automatically executes in-process."""
        adapter = SafeProcessAdapter(project_root=self.workspace_dir)
        with patch.object(sys, "frozen", True, create=True):
            ok, stdout, stderr = adapter.run_script(
                "scripts/validate_ssot.py",
                args=["--json"],
            )
            self.assertTrue(ok, f"Frozen mode in-process execution failed: {stderr}")
            self.assertIn("PASS", stdout)

    def test_safe_process_adapter_pyinstaller_meipass(self):
        """Verifies SafeProcessAdapter and SecurityGuardrailEvaluator accept scripts inside sys._MEIPASS."""
        with tempfile.TemporaryDirectory() as meipass_dir:
            meipass_path = Path(meipass_dir)
            script_in_mei = meipass_path / "scripts" / "mock_script.py"
            script_in_mei.parent.mkdir(parents=True, exist_ok=True)
            script_in_mei.write_text("import sys\nprint('MEIPASS_SUCCESS')\nsys.exit(0)\n", encoding="utf-8")

            with patch.object(sys, "_MEIPASS", str(meipass_path), create=True):
                adapter = SafeProcessAdapter(project_root=self.workspace_dir)
                ok, stdout, stderr = adapter.run_script(
                    "scripts/mock_script.py",
                    force_in_process=True,
                )
                self.assertTrue(ok, f"MEIPASS execution failed: {stderr}")
                self.assertIn("MEIPASS_SUCCESS", stdout)

    def test_safe_storage_adapter_string_paths(self):
        """Verifies SafeStorageAdapter works with both string paths and Path objects without AttributeError."""
        from scripts.ui.shared import SafeStorageAdapter
        storage = SafeStorageAdapter(project_root=self.workspace_dir)

        # Write and read using string paths
        self.assertTrue(storage.write_text("test_file.txt", "CareerOS String Test"))
        content = storage.read_text("test_file.txt")
        self.assertEqual(content, "CareerOS String Test")

        # Verify anti-path-traversal still blocks string escape attempts
        with self.assertRaises(ValueError):
            storage.read_text("../../outside.txt")

    def test_environment_telemetry_sentinel_strategy_b(self):
        """Verifies EnvironmentTelemetrySentinel returns correct OS and Strategy B guide when binaries are missing."""
        sentinel = EnvironmentTelemetrySentinel(project_root=self.workspace_dir)

        # Mock shutil.which to simulate missing pdflatex and pdfinfo
        with patch("shutil.which", return_value=None):
            telem = sentinel.inspect_telemetry()
            self.assertFalse(telem["has_pdflatex"])
            self.assertFalse(telem["has_pdfinfo"])
            self.assertTrue(len(telem["missing_binaries"]) > 0)
            self.assertIn("Strategy B", telem["latex_install_guide"])

        # Mock shutil.which to simulate present binaries
        with patch("shutil.which", return_value="/usr/bin/mocked"):
            telem_ok = sentinel.inspect_telemetry()
            self.assertTrue(telem_ok["has_pdflatex"])
            self.assertTrue(telem_ok["has_pdfinfo"])
            self.assertEqual(telem_ok["missing_binaries"], [])
            self.assertEqual(telem_ok["latex_install_guide"], "")


if __name__ == "__main__":
    unittest.main()
