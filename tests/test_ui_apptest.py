#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Streamlit AppTest Verification Suite (CareerOS v2.0 - Hybrid UI).
Uses streamlit.testing.v1.AppTest to simulate user interaction, verifying:
1. Smoke rendering of ui_app.py without uncaught exceptions.
2. Dynamic switching across all 3 AI Modes (Direct API, Local MCP, Zero-API Bridge).
3. Seamless rendering and interaction across all 3 core tabs (SSOT Manager, Auto CV Compiler, Interview Prep).
4. End-to-end UI execution of Zero-API Prompt Bridge workflow (S0 -> S1 -> S2 -> S3).
5. Graceful resilience when API keys are absent (Zero-Leakage display: 'Chưa cấu hình').
6. Graceful resilience when LaTeX toolchain (pdflatex, pdfinfo) is absent with Strategy B guidance.
7. Secret Vault Right-to-Erasure execution.
"""

import os
import sys
import json
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TEMPLATE_ROOT))
sys.path.insert(0, str(TEMPLATE_ROOT / "scripts"))

try:
    from streamlit.testing.v1 import AppTest
    STREAMLIT_APPTEST_AVAILABLE = True
except ImportError:
    AppTest = None  # type: ignore
    STREAMLIT_APPTEST_AVAILABLE = False


@unittest.skipUnless(STREAMLIT_APPTEST_AVAILABLE, "streamlit.testing.v1.AppTest is required for UI tests.")
class TestUIAppTest(unittest.TestCase):
    """End-to-End Streamlit AppTest simulation suite for Career OS."""

    def setUp(self):
        self.app_file = str(TEMPLATE_ROOT / "ui_app.py")
        self.sample_dir = TEMPLATE_ROOT / "metadata" / "applications" / "active" / "sample_role"
        self.jd_file = self.sample_dir / "jd.md"
        self.payload_file = self.sample_dir / "tailored_payload.json"
        self.orig_jd = self.jd_file.read_text(encoding="utf-8") if self.jd_file.exists() else None
        self.orig_payload = self.payload_file.read_text(encoding="utf-8") if self.payload_file.exists() else None

    def tearDown(self):
        if self.orig_jd is not None:
            self.jd_file.write_text(self.orig_jd, encoding="utf-8")
        elif self.jd_file.exists():
            self.jd_file.unlink()

        if self.orig_payload is not None:
            self.payload_file.write_text(self.orig_payload, encoding="utf-8")
        elif self.payload_file.exists():
            self.payload_file.unlink()

    def test_initial_render_no_crash(self):
        """Asserts ui_app.py mounts cleanly and initial components render without exception."""
        at = AppTest.from_file(self.app_file).run()
        self.assertFalse(at.exception, f"AppTest threw unexpected exception: {at.exception}")
        self.assertTrue(len(at.sidebar) > 0, "Sidebar should contain rendered widgets.")

    def test_switch_all_three_ai_modes(self):
        """Asserts switching across all 3 AI modes updates session state cleanly without crashing."""
        at = AppTest.from_file(self.app_file).run()
        self.assertFalse(at.exception)

        mode_select = at.sidebar.selectbox(key="sidebar_ai_mode_select")
        self.assertIsNotNone(mode_select)

        # 1. Switch to Local MCP Server
        at = mode_select.select("Local MCP Server").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["ai_mode"], "Local MCP Server")

        # 2. Switch to Zero-API Prompt Bridge
        mode_select = at.sidebar.selectbox(key="sidebar_ai_mode_select")
        at = mode_select.select("Zero-API Prompt Bridge").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["ai_mode"], "Zero-API Prompt Bridge")

        # 3. Switch back to Direct API (BYOK)
        mode_select = at.sidebar.selectbox(key="sidebar_ai_mode_select")
        at = mode_select.select("Direct API (BYOK)").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["ai_mode"], "Direct API (BYOK)")

    def test_switch_and_interact_all_three_tabs(self):
        """Asserts that all 3 tabs (SSOT, CV Compiler, Interview) render and support user interaction."""
        at = AppTest.from_file(self.app_file).run()
        self.assertFalse(at.exception)

        # Verify tabs exist
        tabs = at.tabs
        self.assertTrue(len(tabs) >= 3, "Application should have 3 main functional tabs.")

        # Tab 0: SSOT Manager interaction (switch category, trigger validation)
        cat_select = at.selectbox(key="ssot_category_select")
        self.assertIsNotNone(cat_select)
        at = cat_select.select("Core Profile (metadata/core)").run()
        self.assertFalse(at.exception)

        val_btn = at.button(key="ssot_validate_btn")
        self.assertIsNotNone(val_btn)
        at = val_btn.click().run()
        self.assertFalse(at.exception)
        self.assertIn("S0", at.session_state.get("stage_tokens", {}))

        # Tab 1: CV Compiler interaction (switch mode radio)
        mode_radio = at.radio(key="cv_mode_radio")
        self.assertIsNotNone(mode_radio)
        at = mode_radio.set_value("Tạo đợt ứng tuyển mới").run()
        self.assertFalse(at.exception)
        self.assertIsNotNone(at.text_input(key="cv_company_input"))

        # Tab 2: Interview Prep interaction (filter question category)
        iv_cat_radio = at.radio(key="iv_question_category")
        self.assertIsNotNone(iv_cat_radio)
        if len(iv_cat_radio.options) > 1:
            at = iv_cat_radio.set_value(iv_cat_radio.options[1]).run()
            self.assertFalse(at.exception)

    def test_zero_api_prompt_bridge_ui_workflow(self):
        """Asserts that Zero-API Prompt Bridge generates S0 and advances to S3 upon pasting valid JSON."""
        at = AppTest.from_file(self.app_file).run()
        self.assertFalse(at.exception)

        # Switch to Zero-API Prompt Bridge
        mode_select = at.sidebar.selectbox(key="sidebar_ai_mode_select")
        at = mode_select.select("Zero-API Prompt Bridge").run()
        self.assertFalse(at.exception)

        # 1. Click Copy Signed Payload (Stage S0)
        gen_btn = at.button(key="cv_bridge_gen_payload_btn")
        self.assertIsNotNone(gen_btn)
        at = gen_btn.click().run()
        self.assertFalse(at.exception)
        tokens = at.session_state.get("stage_tokens", {})
        self.assertIn("S0", tokens)

        # 2. Input valid tailored JSON conforming to SSOT
        resp_area = at.text_area(key="cv_bridge_response_input")
        self.assertIsNotNone(resp_area)
        valid_llm_json = json.dumps({
            "tailored_bullets": [
                {
                    "id": "b1",
                    "source_entity_id": "exp_sample_01",
                    "text": "Engineered automated reporting pipeline using Python and SQL, eliminating 12 hours of weekly reconciliation overhead.",
                    "keywords": ["Python", "SQL"]
                }
            ]
        })
        at = resp_area.input(valid_llm_json).run()
        self.assertFalse(at.exception)

        # 3. Advance to S2 & S3
        advance_btn = at.button(key="cv_bridge_advance_btn")
        self.assertIsNotNone(advance_btn)
        at = advance_btn.click().run()
        self.assertFalse(at.exception)

        updated_tokens = at.session_state.get("stage_tokens", {})
        self.assertIn("S0", updated_tokens)
        self.assertIn("S1", updated_tokens)
        self.assertIn("S2", updated_tokens)
        self.assertIn("S3", updated_tokens)

    def test_resilience_when_missing_api_keys(self):
        """Asserts application displays 'Chưa cấu hình' and does not crash when all API keys are missing."""
        clean_env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
        with patch.dict(os.environ, clean_env, clear=True):
            at = AppTest.from_file(self.app_file).run()
            self.assertFalse(at.exception)
            # Verify markdown contains status indicator
            sidebar_text = "".join([m.value for m in at.sidebar.markdown])
            self.assertIn("Chưa cấu hình", sidebar_text)

    def test_resilience_when_missing_latex_toolchain(self):
        """Asserts application shows warning and Strategy B instructions when LaTeX binaries are absent."""
        # Mock shutil.which to simulate missing pdflatex and pdfinfo
        with patch("shutil.which", return_value=None):
            at = AppTest.from_file(self.app_file).run()
            self.assertFalse(at.exception)
            sidebar_errors = [e.value for e in at.sidebar.error]
            has_error_banner = any("Cảnh báo LaTeX" in e for e in sidebar_errors)
            all_markdown = "".join([m.value for m in at.sidebar.markdown] + [m.value for m in at.markdown])
            self.assertTrue(
                has_error_banner or "Chưa phát hiện" in all_markdown or "⚠️" in all_markdown,
                "Expected LaTeX missing status warning when binaries are absent."
            )

    def test_secret_vault_right_to_erasure_button(self):
        """Asserts clicking 'Xóa toàn bộ Keys (Right to Erasure)' executes safely."""
        at = AppTest.from_file(self.app_file).run()
        self.assertFalse(at.exception)

        wipe_button = at.sidebar.button(key="vault_wipe_keys_btn")
        self.assertIsNotNone(wipe_button)

        at = wipe_button.click().run()
        self.assertFalse(at.exception)


if __name__ == "__main__":
    unittest.main()
