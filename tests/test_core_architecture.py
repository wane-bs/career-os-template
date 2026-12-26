#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Core Architecture Test Suite (CareerOS v2.0 - Hybrid Agent Runtime).
Verifies:
1. StageTokenManager: RFC 7519 HS256 signing, verification, stage enforcement,
   payload tampering protection (SHA-256), and TTL expiration.
2. CompliantSecretVault: OS Keyring mocking, RAM fallback, Right-to-Erasure
   (wipe_all_secrets), and reversible PII masking/restoring.
3. BootstrapEngine: external invocation without NameError (re top-level import).
4. Frozen Workspace Isolation: separation of BUNDLE_DIR and WORKSPACE_DIR.
5. ADK Orchestrator & MCP Server: Bridge mode packaging, anti-path traversal,
   and desktop MCP config generation.
"""

import sys
import json
import time
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TEMPLATE_ROOT / "scripts"))

from core.config import TemplateConfig, BUNDLE_DIR, WORKSPACE_DIR, ensure_workspace
from core.secret_vault import CompliantSecretVault, MaskedText
from core.stage_token import StageTokenManager
from core.adk_orchestrator import AIProviderGateway, AIMode, CoreToolRegistry
from core.mcp_server import generate_desktop_mcp_config, _verify_path_within_root, create_mcp_server
import bootstrap


class TestStageTokenManager(unittest.TestCase):
    """Audits cryptographic integrity and invariant enforcement of StageTokenManager."""

    def setUp(self):
        self.vault = CompliantSecretVault()
        self.vault._use_ephemeral_only = True
        self.token_mgr = StageTokenManager(vault=self.vault)

    def test_issue_and_verify_token_success(self):
        """Assert valid token is successfully issued and verified with claims preserved."""
        run_id = "test-run-101"
        payload = b"{\"action\": \"tailor_resume\", \"target\": \"analyst\"}"
        token = self.token_mgr.issue_token(
            run_id=run_id,
            stage="S1",
            payload_bytes=payload,
            ai_mode="BYOK",
        )

        claims = self.token_mgr.verify_token(token, expected_stage="S1", payload_bytes=payload)
        self.assertEqual(claims["run_id"], run_id)
        self.assertEqual(claims["stage"], "S1")
        self.assertEqual(claims["ai_mode"], "BYOK")
        self.assertIn("jti", claims)
        self.assertIn("iat", claims)
        self.assertIn("exp", claims)

    def test_reject_wrong_stage(self):
        """Assert verifying a token against an unexpected stage raises ValueError."""
        token = self.token_mgr.issue_token(
            run_id="run-102",
            stage="S1",
            payload_bytes=b"data",
            ai_mode="MCP",
        )
        with self.assertRaises(ValueError) as ctx:
            self.token_mgr.verify_token(token, expected_stage="S2", payload_bytes=b"data")
        self.assertIn("Stage mismatch", str(ctx.exception))

    def test_reject_tampered_payload(self):
        """Assert verifying a token with tampered payload raises ValueError."""
        original_payload = b"original un-tampered resume payload"
        tampered_payload = b"malicious injected content"
        token = self.token_mgr.issue_token(
            run_id="run-103",
            stage="S2",
            payload_bytes=original_payload,
            ai_mode="BRIDGE",
        )
        with self.assertRaises(ValueError) as ctx:
            self.token_mgr.verify_token(token, expected_stage="S2", payload_bytes=tampered_payload)
        self.assertIn("Payload SHA-256 digest mismatch", str(ctx.exception))

    def test_reject_expired_token(self):
        """Assert token with negative TTL is immediately rejected as expired."""
        token = self.token_mgr.issue_token(
            run_id="run-104",
            stage="S0",
            payload_bytes=b"quick",
            ai_mode="MCP",
            ttl_sec=-10,
        )
        with self.assertRaises(ValueError) as ctx:
            self.token_mgr.verify_token(token, expected_stage="S0")
        self.assertIn("Token expired", str(ctx.exception))

    def test_reject_invalid_signature(self):
        """Assert token with altered signature bytes is rejected by HMAC check."""
        token = self.token_mgr.issue_token(
            run_id="run-105",
            stage="S0",
            payload_bytes=b"data",
            ai_mode="BYOK",
        )
        parts = token.split(".")
        corrupted_sig = ("A" if parts[2][0] != "A" else "B") + parts[2][1:]
        tampered_token = f"{parts[0]}.{parts[1]}.{corrupted_sig}"
        with self.assertRaises(ValueError) as ctx:
            self.token_mgr.verify_token(tampered_token, expected_stage="S0")
        self.assertIn("Invalid token signature", str(ctx.exception))

    def test_token_chaining_with_prev_jti(self):
        """Assert sequential stage transition links previous token JTI."""
        tok1 = self.token_mgr.issue_token(run_id="run-106", stage="S0", payload_bytes=b"1", ai_mode="MCP")
        claims1 = self.token_mgr.verify_token(tok1, expected_stage="S0")

        tok2 = self.token_mgr.issue_token(
            run_id="run-106",
            stage="S1",
            payload_bytes=b"2",
            ai_mode="MCP",
            prev_jti=claims1["jti"],
        )
        claims2 = self.token_mgr.verify_token(tok2, expected_stage="S1")
        self.assertEqual(claims2.get("prev_jti"), claims1["jti"])


class TestCompliantSecretVault(unittest.TestCase):
    """Audits credential isolation, RAM fallback, erasure, and PII masking."""

    def setUp(self):
        import os
        os.environ.pop("GEMINI_API_KEY", None)
        os.environ.pop("OPENAI_API_KEY", None)
        self.vault = CompliantSecretVault(isolated=True)

    def tearDown(self):
        import os
        self.vault.wipe_all_secrets()
        os.environ.pop("GEMINI_API_KEY", None)
        os.environ.pop("OPENAI_API_KEY", None)

    def test_ram_fallback_operations(self):
        """Assert secret setting, retrieval, and deletion function in RAM fallback mode."""
        self.vault._use_ephemeral_only = True
        self.vault.set_secret("TEST_API_KEY", "secret_value_12345")
        self.assertEqual(self.vault.get_secret("TEST_API_KEY"), "secret_value_12345")

        deleted = self.vault.delete_secret("TEST_API_KEY")
        self.assertTrue(deleted)
        self.assertIsNone(self.vault.get_secret("TEST_API_KEY"))

    def test_mock_keyring_backend(self):
        """Assert interaction with OS Keyring calls set_password and get_password."""
        mock_store = {}

        def mock_set(service, key, val):
            mock_store[f"{service}:{key}"] = val

        def mock_get(service, key):
            return mock_store.get(f"{service}:{key}")

        def mock_del(service, key):
            mock_store.pop(f"{service}:{key}", None)

        with patch("keyring.set_password", side_effect=mock_set), \
             patch("keyring.get_password", side_effect=mock_get), \
             patch("keyring.delete_password", side_effect=mock_del):

            vault = CompliantSecretVault()
            vault._use_ephemeral_only = False

            vault.set_secret("GEMINI_API_KEY", "mock_gemini_key_999")
            self.assertEqual(vault.get_secret("GEMINI_API_KEY"), "mock_gemini_key_999")

            vault.delete_secret("GEMINI_API_KEY")
            self.assertIsNone(vault.get_secret("GEMINI_API_KEY"))

    def test_wipe_all_secrets(self):
        """Assert Right-to-Erasure clears all credential slots and in-memory stores."""
        self.vault._use_ephemeral_only = True
        self.vault.set_secret("GEMINI_API_KEY", "key1")
        self.vault.set_secret("OPENAI_API_KEY", "key2")
        self.vault.set_secret("STAGE_SIGNING_KEY", "key3")
        self.vault.set_secret("CUSTOM_SECRET", "key4")

        status = self.vault.wipe_all_secrets()
        self.assertTrue(status.get("GEMINI_API_KEY"))
        self.assertTrue(status.get("OPENAI_API_KEY"))
        self.assertTrue(status.get("STAGE_SIGNING_KEY"))
        self.assertEqual(len(self.vault._ephemeral_store), 0)
        self.assertIsNone(self.vault.get_secret("GEMINI_API_KEY"))

    def test_wipe_all_secrets_clears_environ(self):
        """Assert Right-to-Erasure also purges secrets present in os.environ."""
        import os
        os.environ["GEMINI_API_KEY"] = "ephemeral_env_key"
        self.assertEqual(self.vault.get_secret("GEMINI_API_KEY"), "ephemeral_env_key")
        self.vault.wipe_all_secrets()
        self.assertNotIn("GEMINI_API_KEY", os.environ)
        self.assertIsNone(self.vault.get_secret("GEMINI_API_KEY"))

    def test_mask_and_restore_pii_payload(self):
        """Assert PII masking replaces emails and phones and faithfully restores them."""
        raw_text = (
            "Contact Candidate at candidate.dev@example.com or phone +1 (555) 019-2834 "
            "for the quantitative developer position."
        )
        masked = self.vault.mask_pii_payload(raw_text)

        self.assertIsInstance(masked, MaskedText)
        self.assertNotIn("candidate.dev@example.com", masked)
        self.assertNotIn("+1 (555) 019-2834", masked)
        self.assertIn("[MASKED_EMAIL_1]", masked)
        self.assertIn("[MASKED_PHONE_1]", masked)

        restored = self.vault.restore_pii_payload(masked)
        self.assertEqual(restored, raw_text)

    def test_pii_masking_no_cross_collision(self):
        """Assert multiple PII masking invocations assign distinct placeholders without collisions."""
        t1 = self.vault.mask_pii_payload("Email alice@example.com")
        t2 = self.vault.mask_pii_payload("Email bob@example.com")
        self.assertIn("[MASKED_EMAIL_1]", t1)
        self.assertIn("[MASKED_EMAIL_2]", t2)

        # Plain response strings restored via vault registry
        r1 = self.vault.restore_pii_payload("Email is [MASKED_EMAIL_1]")
        r2 = self.vault.restore_pii_payload("Email is [MASKED_EMAIL_2]")
        self.assertEqual(r1, "Email is alice@example.com")
        self.assertEqual(r2, "Email is bob@example.com")

    def test_phone_masking_international_and_year_range(self):
        """Assert international phone numbers are masked and year ranges are preserved."""
        text = "Phone: (+84) 812-339-125; Worked from 2023-2024 at Company."
        masked = self.vault.mask_pii_payload(text)
        self.assertNotIn("(+84) 812-339-125", masked)
        self.assertIn("2023-2024", masked)
        restored = self.vault.restore_pii_payload(masked)
        self.assertEqual(restored, text)

    def test_headless_shared_vault_signing_key(self):
        """Assert independent StageTokenManager instances in headless mode verify tokens."""
        import scripts.core.secret_vault as sv
        old_keyring = sv.keyring
        try:
            sv.keyring = None
            m1 = StageTokenManager()
            m2 = StageTokenManager()
            tok = m1.issue_token("run-headless", "S0", b"test", "MCP")
            claims = m2.verify_token(tok, "S0", b"test")
            self.assertEqual(claims["run_id"], "run-headless")
        finally:
            sv.keyring = old_keyring


class TestBootstrapAndWorkspaceDynamics(unittest.TestCase):
    """Audits external bootstrap module invocation and workspace separation."""

    def test_bootstrap_external_call_no_name_error(self):
        """Assert importing bootstrap and executing instantiate_templates causes zero NameError."""
        engine = bootstrap.BootstrapEngine(TEMPLATE_ROOT)
        results = engine.instantiate_templates(dry_run=True)
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0)

    def test_ensure_workspace_copies_template_assets(self):
        """Assert ensure_workspace initializes missing files from BUNDLE_DIR into separate workspace."""
        temp_dir = Path(tempfile.mkdtemp())
        try:
            workspace = ensure_workspace(bundle_dir=TEMPLATE_ROOT, workspace_dir=temp_dir, force_copy=True)
            self.assertEqual(workspace, temp_dir)
            self.assertTrue((temp_dir / "template.config.json").exists())
            self.assertTrue((temp_dir / "cv").exists())
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


class TestADKOrchestratorAndMCP(unittest.TestCase):
    """Audits ADK Bridge packaging, MCP anti-path traversal, and desktop config generator."""

    def setUp(self):
        import os
        os.environ.pop("GEMINI_API_KEY", None)
        self.vault = CompliantSecretVault(isolated=True)
        self.vault._use_ephemeral_only = True
        self.gateway = AIProviderGateway(mode=AIMode.BRIDGE, vault=self.vault)

    def tearDown(self):
        import os
        self.vault.wipe_all_secrets()
        os.environ.pop("GEMINI_API_KEY", None)

    def test_bridge_package_generation(self):
        """Assert BRIDGE mode generates S0 token and structured prompt package."""
        pkg = self.gateway.generate_bridge_package("run-bridge-01", "Seeking Python Architect")
        self.assertEqual(pkg["stage"], "S0")
        self.assertIn("stage_token", pkg)
        self.assertIn("prompt", pkg)

        # Verify token in package
        claims = self.gateway.token_mgr.verify_token(pkg["stage_token"], expected_stage="S0")
        self.assertEqual(claims["run_id"], "run-bridge-01")

    def test_mcp_anti_path_traversal(self):
        """Assert path verification helper strictly blocks traversal out of workspace."""
        with self.assertRaises(ValueError) as ctx:
            _verify_path_within_root(Path("../../etc/passwd"), TEMPLATE_ROOT)
        self.assertIn("Path traversal detected", str(ctx.exception))

    def test_generate_desktop_mcp_config(self):
        """Assert desktop MCP config generator creates valid JSON schema."""
        cfg = generate_desktop_mcp_config("/usr/bin/python3")
        self.assertIn("mcpServers", cfg)
        self.assertIn("career-os", cfg["mcpServers"])
        server_def = cfg["mcpServers"]["career-os"]
        self.assertEqual(server_def["command"], "/usr/bin/python3")
        self.assertEqual(server_def["env"]["CAREER_OS_HOME"], "${CAREER_OS_HOME}")

    def test_tailor_pipeline_tool_execution(self):
        """Assert CoreToolRegistry.tailor_pipeline executes without AttributeError and succeeds."""
        payload = {
            "experiences": [
                {
                    "company": "Quant Firm",
                    "role": "Analyst",
                    "duration": "2023-2024",
                    "location": "New York",
                    "entity_id": "exp_sample_01",
                    "bullets": [
                        {
                            "id": "b1",
                            "source_entity_id": "exp_sample_01",
                            "text": "Automated data ingestion reducing processing time by 45% across 15 pipelines.",
                            "keywords": ["Python"],
                        }
                    ],
                }
            ]
        }
        res = self.gateway.registry.tailor_pipeline(payload)
        self.assertTrue(res.get("success"), f"tailor_pipeline failed: {res}")
        self.assertGreater(res.get("rendered_length", 0), 0)

    def test_verify_and_advance_bridge_success(self):
        """Assert verify_and_advance_bridge validates payload, audits SSOT, and advances to S3."""
        pkg = self.gateway.generate_bridge_package("run-bridge-adv", "Quantitative Developer")
        s0_token = pkg["stage_token"]

        bridge_output = {
            "tailored_bullets": [
                {
                    "id": "b1",
                    "source_entity_id": "exp_sample_01",
                    "text": "Automated data ingestion reducing processing time by 45% across 15 pipelines.",
                    "keywords": ["Python"],
                }
            ]
        }
        adv_res = self.gateway.verify_and_advance_bridge(bridge_output, s0_token)
        self.assertTrue(adv_res.get("success"), f"Bridge advancement failed: {adv_res}")
        self.assertEqual(adv_res.get("stage"), "S3")
        self.assertIn("stage_token", adv_res)

        # Verify S3 token
        claims = self.gateway.token_mgr.verify_token(adv_res["stage_token"], expected_stage="S3")
        self.assertEqual(claims["stage"], "S3")

    def test_gemini_web_import_package_generation_and_roundtrip(self):
        """Assert GEMINI_WEB_IMPORT generates codebase-aware S0 package, masks PII, and preserves ai_mode on S3."""
        gw = AIProviderGateway(mode=AIMode.GEMINI_WEB_IMPORT, vault=self.vault, workspace_dir=TEMPLATE_ROOT)
        jd_with_pii = "Contact recruiter@example.com or +1 (555) 019-2834 for Quantitative Developer role."

        pkg = gw.generate_gemini_web_import_package(
            run_id="run-gemini-import-01",
            job_description=jd_with_pii,
            task_type="GW_TASK_TAILOR_CV",
            role_slug="sample_role",
            company="QuantFirm",
            role_title="Quantitative Developer",
        )
        self.assertEqual(pkg["ai_mode"], AIMode.GEMINI_WEB_IMPORT)
        self.assertEqual(pkg["stage"], "S0")
        self.assertEqual(pkg["task_type"], "GW_TASK_TAILOR_CV")
        self.assertIn("BOOT_GEMINI_WEB_IMPORT", pkg["handshake_prompt"])
        self.assertIn("GW_TASK_TAILOR_CV", pkg["prompt"])
        self.assertNotIn("recruiter@example.com", pkg["prompt"])
        self.assertNotIn("+1 (555) 019-2834", pkg["prompt"])
        self.assertIn("template.config.json", pkg["manifest"]["config"])
        # Ensure forbidden zones and absolute paths never enter the manifest
        all_manifest_paths = [p for paths in pkg["manifest"].values() for p in paths]
        for rel_path in all_manifest_paths:
            self.assertFalse(rel_path.startswith("/"), f"Absolute path leaked in manifest: {rel_path}")
            self.assertNotIn("archive", rel_path.lower())
            self.assertNotIn(".env", rel_path.lower())

        # Verify S0 claims
        s0_claims = gw.token_mgr.verify_token(pkg["stage_token"], expected_stage="S0")
        self.assertEqual(s0_claims["ai_mode"], AIMode.GEMINI_WEB_IMPORT)

        # Round-trip advance through verify_and_advance_bridge preserving ai_mode
        gemini_output = {
            "tailored_bullets": [
                {
                    "id": "b1",
                    "source_entity_id": "exp_sample_01",
                    "text": "Automated data ingestion reducing processing time by 45% across 15 pipelines.",
                    "keywords": ["Python"],
                }
            ]
        }
        adv_res = gw.verify_and_advance_bridge(gemini_output, pkg["stage_token"])
        self.assertTrue(adv_res.get("success"), f"Gemini Web Import advancement failed: {adv_res}")
        self.assertEqual(adv_res.get("stage"), "S3")
        self.assertEqual(adv_res.get("ai_mode"), AIMode.GEMINI_WEB_IMPORT)

        s3_claims = gw.token_mgr.verify_token(adv_res["stage_token"], expected_stage="S3")
        self.assertEqual(s3_claims["ai_mode"], AIMode.GEMINI_WEB_IMPORT)

    def test_gemini_web_import_rejects_invalid_task_type(self):
        """Assert generate_gemini_web_import_package rejects unsupported task types."""
        gw = AIProviderGateway(mode=AIMode.GEMINI_WEB_IMPORT, vault=self.vault, workspace_dir=TEMPLATE_ROOT)
        with self.assertRaises(ValueError):
            gw.generate_gemini_web_import_package("run-invalid", "JD text", task_type="INVALID_TASK")

    def test_build_adk_agent_modes(self):
        """Assert AIProviderGateway builds ADK LlmAgent and LoopAgent."""
        self.vault.set_secret("GEMINI_API_KEY", "mock_key")
        agent = self.gateway.build_adk_agent()
        self.assertIsNotNone(agent)
        self.assertEqual(agent.name, "CareerOSOrchestrator")

        loop_agent = self.gateway.build_adk_agent(loop_mode=True, max_iterations=3)
        self.assertIsNotNone(loop_agent)
        self.assertEqual(loop_agent.name, "CareerOSOrchestratorLoop")

    def test_mcp_server_tool_calling_lifecycle(self):
        """Assert MCP server executes tool calling lifecycle through asyncio."""
        import asyncio
        server = create_mcp_server(workspace_dir=TEMPLATE_ROOT, token_mgr=self.gateway.token_mgr, vault=self.vault)

        async def run_lifecycle():
            # 1. get_ssot_context
            res1 = await server.call_tool("get_ssot_context", {})
            d1 = json.loads(res1.content[0].text)
            self.assertTrue(d1["success"])
            self.assertEqual(d1["stage"], "S0")
            s0_token = d1["stage_token"]

            # 2. submit_tailored_payload
            payload = {
                "experiences": [
                    {
                        "company": "Quant Firm",
                        "role": "Analyst",
                        "duration": "2023-2024",
                        "location": "New York",
                        "entity_id": "exp_sample_01",
                        "bullets": [
                            {
                                "id": "b1",
                                "source_entity_id": "exp_sample_01",
                                "text": "Automated data ingestion reducing processing time by 45% across 15 pipelines.",
                                "keywords": ["Python"],
                            }
                        ],
                    }
                ]
            }
            res2 = await server.call_tool("submit_tailored_payload", {
                "stage_token": s0_token,
                "tailored_payload": json.dumps(payload),
            })
            d2 = json.loads(res2.content[0].text)
            self.assertTrue(d2["success"])
            self.assertEqual(d2["stage"], "S2")
            self.assertIn("rendered_path", d2)
            s2_token = d2["stage_token"]

            # 3. run_sentinel_audit
            res3 = await server.call_tool("run_sentinel_audit", {"stage_token": s2_token})
            d3 = json.loads(res3.content[0].text)
            self.assertTrue(d3["success"])
            self.assertEqual(d3["stage"], "S3")

        tailored_out = TEMPLATE_ROOT / "dist" / "aux" / "Harvard_Master_Resume_tailored.tex"
        existed_before = tailored_out.exists()
        try:
            asyncio.run(run_lifecycle())
        finally:
            if not existed_before and tailored_out.exists():
                tailored_out.unlink(missing_ok=True)
            for parent_dir in (TEMPLATE_ROOT / "dist" / "aux", TEMPLATE_ROOT / "dist"):
                try:
                    if parent_dir.exists() and not any(parent_dir.iterdir()):
                        parent_dir.rmdir()
                except OSError:
                    pass

    def test_mcp_get_ssot_context_rejects_tampered_token(self):
        """Assert get_ssot_context strictly rejects an invalid/tampered token."""
        import asyncio
        server = create_mcp_server(workspace_dir=TEMPLATE_ROOT, token_mgr=self.gateway.token_mgr, vault=self.vault)

        async def run_tampered():
            with self.assertRaises(Exception):
                await server.call_tool("get_ssot_context", {"stage_token": "tampered.jwt.token"})

        asyncio.run(run_tampered())


if __name__ == "__main__":
    unittest.main()
