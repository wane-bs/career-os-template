#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for SSOTNormalizer (In-Form AI Auto-Fill and Bidirectional Normalization).
Tests heuristic entity extraction, Markdown table parsing, YAML frontmatter extraction,
and bidirectional serialization compliance.
"""

import io
import json
import ssl
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts.core.llm_client import LLMClientAdapter, LLMConfigManager, SafeSSLContextBuilder
from scripts.core.ssot_normalizer import SSOTNormalizer
from scripts.ui.tab_ssot import SSOTTabController


class TestSSOTNormalizer(unittest.TestCase):
    """Test suite for SSOT Normalizer engine."""

    def test_parse_ground_truth_table(self):
        """Verify parsing of standard pipe-table in GROUND_TRUTH.md."""
        sample_gt = """# GROUND TRUTH
| Field | Canonical Value |
| :--- | :--- |
| **Legal Full Name** | Nguyen Van A |
| **Canonical Email** | nguyenvana@gmail.com |
| **Phone Number** | (+84) 912-345-678 |
| **Degree & Academic Status** | Final-Year Student - HUST |
| **Official GPA** | 3.65 / 4.0 |
| **Target Track** | AI Engineer |

### Verified Certifications Registry
1. AWS Certified Solutions Architect (Amazon / 2025)
2. Google Data Analytics (Google / 2024)
"""
        parsed = SSOTNormalizer.parse_ground_truth(sample_gt)
        self.assertEqual(parsed.get("full_name"), "Nguyen Van A")
        self.assertEqual(parsed.get("email"), "nguyenvana@gmail.com")
        self.assertEqual(parsed.get("phone"), "(+84) 912-345-678")
        self.assertEqual(parsed.get("gpa"), "3.65 / 4.0")
        self.assertEqual(parsed.get("target_track"), "AI Engineer")
        self.assertIn("HUST", parsed.get("university", ""))
        self.assertTrue(any("AWS Certified" in c for c in parsed.get("certifications", [])))

    def test_heuristic_autofill_profile(self):
        """Verify natural language heuristic scanning and auto-filling for profile fields."""
        natural_text = (
            "Chào bạn, tôi là Trần Minh Tuấn, tốt nghiệp ĐH Bách Khoa Hà Nội loại xuất sắc GPA 3.82/4.0. "
            "Hiện tôi đang nhắm đến vị trí Senior AI Engineer. "
            "Liên hệ tôi qua email minhtuan.tran@gmail.com hoặc số điện thoại (+84) 987654321. "
            "Tôi đã có chứng chỉ AWS Solutions Architect và TensorFlow Developer Certificate."
        )
        autofilled = SSOTNormalizer.scan_and_autofill_profile(
            raw_text=natural_text,
            current_data={},
            api_key=None,  # Offline heuristic mode
        )
        self.assertEqual(autofilled.get("full_name"), "Trần Minh Tuấn")
        self.assertEqual(autofilled.get("email"), "minhtuan.tran@gmail.com")
        self.assertIn("987654321", autofilled.get("phone", ""))
        self.assertIn("3.82", autofilled.get("gpa", ""))
        self.assertIn("Bách Khoa", autofilled.get("university", ""))
        self.assertIn("AI Engineer", autofilled.get("target_track", ""))
        self.assertIn("AWS Solutions Architect", autofilled.get("certifications", ""))

    def test_serialize_ground_truth_and_profile(self):
        """Verify that serialization preserves SSOT table standards."""
        form_data = {
            "full_name": "Le Thi B",
            "email": "lethib@example.com",
            "phone": "0901234567",
            "degree_status": "Final-Year Student",
            "university": "HUIT",
            "gpa": "3.5 / 4.0",
            "target_track": "Data Analyst",
            "certifications": "1. Google Data Analytics (Google / 2024)\n2. MOS Word (Certiport)",
        }
        gt_content = SSOTNormalizer.serialize_ground_truth(form_data)
        self.assertIn("| **Legal Full Name** | Le Thi B |", gt_content)
        self.assertIn("| **Canonical Email** | lethib@example.com |", gt_content)
        self.assertIn("| **Official GPA** | 3.5 / 4.0 |", gt_content)
        self.assertIn("Google Data Analytics", gt_content)

        profile_content = SSOTNormalizer.serialize_profile(form_data)
        self.assertIn("- **Full Name**: Le Thi B", profile_content)
        self.assertIn("- **Email**: lethib@example.com", profile_content)
        self.assertIn("- **Cumulative GPA**: 3.5 / 4.0", profile_content)

    def test_parse_and_serialize_experience(self):
        """Verify parsing and serialization of experience files with YAML frontmatter."""
        sample_exp_raw = """---
id: "sample_tech_corp"
company: "Tech Corp Inc"
role: "Backend Engineer Intern"
location: "Ho Chi Minh City"
start_date: "06/2024"
end_date: "12/2024"
verified_numbers:
  - "40%"
  - "10,000"
---

# Tech Corp Inc - Backend Engineer Intern

### Core Responsibilities & Achievements
- Designed REST APIs serving 10,000 active users with 99.9% uptime.
- Optimized database indexing, reducing query response times by 40%.
"""
        parsed = SSOTNormalizer.parse_experience(sample_exp_raw)
        self.assertEqual(parsed.get("id"), "sample_tech_corp")
        self.assertEqual(parsed.get("company"), "Tech Corp Inc")
        self.assertEqual(parsed.get("role"), "Backend Engineer Intern")
        self.assertIn("40%", parsed.get("verified_numbers", []))

        # Modify and serialize back
        parsed["role"] = "Senior Backend Engineer"
        serialized = SSOTNormalizer.serialize_experience(parsed)
        self.assertTrue(serialized.startswith("---\n"))
        self.assertIn('role: "Senior Backend Engineer"', serialized)
        self.assertIn('verified_numbers:', serialized)
        self.assertIn('"40%"', serialized)

    def test_parse_and_serialize_project(self):
        """Verify parsing and serialization of project files."""
        sample_proj_raw = """---
id: "fintech_dashboard"
title: "Real-Time FinTech Dashboard"
technologies:
  - "Python"
  - "Streamlit"
  - "FastAPI"
verified_numbers:
  - "500ms"
---

# Real-Time FinTech Dashboard

### Highlights
- Engineered interactive dashboard processing real-time stock feeds under 500ms latency.
"""
        parsed = SSOTNormalizer.parse_project(sample_proj_raw)
        self.assertEqual(parsed.get("id"), "fintech_dashboard")
        self.assertEqual(parsed.get("name"), "Real-Time FinTech Dashboard")
        self.assertIn("Streamlit", parsed.get("tech_stack", ""))

        serialized = SSOTNormalizer.serialize_project(parsed)
        self.assertTrue(serialized.startswith("---\n"))
        self.assertIn('id: "fintech_dashboard"', serialized)
        self.assertIn('Real-Time FinTech Dashboard', serialized)

    def test_heuristic_autofill_english_cv_header(self):
        """Verify offline heuristic extracts name and role from English CV header without prefixes."""
        cv_header = (
            "Jordan, Tran Minh\n"
            "Data Engineer | ETL Specialist | Data Governance\n"
            "SUMMARY\n"
            "Engineering-focused data platform builder who can also enable AI/ML systems."
        )
        updated, meta = SSOTNormalizer.scan_and_autofill_profile_with_meta(
            raw_text=cv_header,
            current_data={"full_name": "[CANDIDATE_NAME]", "target_role": "[TARGET_ROLE]"},
            api_key=None,
            openai_api_key=None,
        )
        self.assertEqual(updated.get("full_name"), "Jordan, Tran Minh")
        self.assertIn("Data Engineer", updated.get("target_role", ""))
        self.assertEqual(meta.get("provider"), "heuristic")
        self.assertIn("full_name", meta.get("changed_fields", []))
        self.assertIn("target_role", meta.get("changed_fields", []))

    def test_rescan_overwrites_previous_values(self):
        """Verify a second active scan overwrites non-placeholder fields while preserving unmentioned ones."""
        existing = {
            "full_name": "Old Candidate Name",
            "email": "old@example.com",
            "gpa": "3.50/4.0",
            "target_role": "Junior Analyst",
        }
        new_bio = "Name: Alex Nguyen\nTarget Role: Senior Data Engineer\nLocation: Ho Chi Minh City"
        updated, meta = SSOTNormalizer.scan_and_autofill_profile_with_meta(
            raw_text=new_bio,
            current_data=existing,
            api_key=None,
        )
        self.assertEqual(updated.get("full_name"), "Alex Nguyen")
        self.assertEqual(updated.get("target_role"), "Senior Data Engineer")
        self.assertEqual(updated.get("location"), "Ho Chi Minh City")
        # Unmentioned fields remain intact
        self.assertEqual(updated.get("email"), "old@example.com")
        self.assertEqual(updated.get("gpa"), "3.50/4.0")
        self.assertIn("full_name", meta.get("changed_fields", []))

    def test_llm_adapter_fallback_gemini_to_openai_and_redaction(self):
        """Verify Gemini HTTP failure automatically falls back to OpenAI and never leaks API keys."""
        fake_gemini_key = "AIzaSyFAKEKEY12345678901234567890123"
        fake_openai_key = "sk-FAKEOPENAIKEY12345678901234567890"

        openai_body = json.dumps({
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "full_name": "Jordan, Tran Minh",
                        "target_role": "Data Engineer",
                        "email": "",
                    })
                }
            }]
        }).encode("utf-8")

        class _FakeResp:
            def __init__(self, payload: bytes):
                self._payload = payload

            def read(self) -> bytes:
                return self._payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def _fake_urlopen(req, timeout=20, context=None):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "generativelanguage.googleapis.com" in url:
                raise urllib.error.HTTPError(
                    url=url,
                    code=404,
                    msg="Not Found",
                    hdrs=None,
                    fp=io.BytesIO(b'{"error":{"message":"Model not found"}}'),
                )
            if "api.openai.com" in url:
                return _FakeResp(openai_body)
            raise AssertionError(f"Unexpected URL: {url}")

        with patch("urllib.request.urlopen", side_effect=_fake_urlopen):
            updated, meta = SSOTNormalizer.scan_and_autofill_profile_with_meta(
                raw_text="Jordan, Tran Minh\nData Engineer",
                current_data={"full_name": "[CANDIDATE_NAME]", "target_role": "[TARGET_ROLE]"},
                api_key=fake_gemini_key,
                openai_api_key=fake_openai_key,
            )

        self.assertEqual(meta.get("provider"), "openai")
        self.assertEqual(updated.get("full_name"), "Jordan, Tran Minh")
        self.assertEqual(updated.get("target_role"), "Data Engineer")
        self.assertNotIn(fake_gemini_key, str(meta))
        self.assertNotIn(fake_openai_key, str(meta))

    def test_llm_adapter_error_reporting_redacts_keys(self):
        """Verify error messages redact API keys when all providers fail."""
        fake_key = "AIzaSySECRETKEY999999999999999999999"
        adapter = LLMClientAdapter()

        with patch("urllib.request.urlopen", side_effect=RuntimeError(f"SSL failure with key {fake_key}")):
            res = adapter.extract_json(
                prompt="test",
                target_schema={"full_name": "string"},
                system_instruction="extract",
                gemini_api_key=fake_key,
            )

        self.assertFalse(res.ok)
        self.assertIsNotNone(res.error)
        self.assertNotIn(fake_key, res.error or "")
        self.assertIn("[REDACTED_KEY]", res.error or "")

    def test_safe_ssl_context_and_config_manager(self):
        """Verify SafeSSLContextBuilder returns SSLContext and LLMConfigManager loads template.config.json."""
        ctx = SafeSSLContextBuilder.build()
        self.assertIsInstance(ctx, ssl.SSLContext)
        cfg = LLMConfigManager()
        self.assertTrue(len(cfg.get_gemini_models()) >= 1)
        self.assertTrue(len(cfg.get_openai_models()) >= 1)
        self.assertGreater(cfg.get_timeout_seconds(), 0)

    def test_streamlit_widget_key_sync_helpers(self):
        """Verify SSOTTabController syncs profile, experience, and project dicts into widget session_state keys."""
        fake_state = {
            "ssot_input_name": "[CANDIDATE_NAME]",
            "ssot_input_role": "[TARGET_ROLE]",
            "ssot_exp_comp": "",
            "ssot_proj_name": "",
        }
        SSOTTabController._sync_profile_widget_keys(
            {
                "full_name": "Jordan, Tran Minh",
                "email": "jordan@example.com",
                "target_role": "Data Engineer",
                "certifications": ["Cert A", "Cert B"],
            },
            session_state=fake_state,
        )
        self.assertEqual(fake_state["ssot_input_name"], "Jordan, Tran Minh")
        self.assertEqual(fake_state["ssot_input_email"], "jordan@example.com")
        self.assertEqual(fake_state["ssot_input_role"], "Data Engineer")
        self.assertEqual(fake_state["ssot_input_certs"], "Cert A\nCert B")

        SSOTTabController._sync_experience_widget_keys(
            {"company": "DataCorp", "role": "ETL Engineer", "verified_numbers": ["40%"], "bullets": ["Built ETL."]},
            session_state=fake_state,
        )
        self.assertEqual(fake_state["ssot_exp_comp"], "DataCorp")
        self.assertEqual(fake_state["ssot_exp_role"], "ETL Engineer")
        self.assertEqual(fake_state["ssot_exp_nums"], "40%")
        self.assertEqual(fake_state["ssot_exp_bullets"], "Built ETL.")

        SSOTTabController._sync_project_widget_keys(
            {"name": "Lakehouse Engine", "tech_stack": ["Python", "SQL"], "bullets": ["Reduced latency by 30%."]},
            session_state=fake_state,
        )
        self.assertEqual(fake_state["ssot_proj_name"], "Lakehouse Engine")
        self.assertEqual(fake_state["ssot_proj_tech"], "Python, SQL")
        self.assertEqual(fake_state["ssot_proj_bullets"], "Reduced latency by 30%.")


if __name__ == "__main__":
    unittest.main()
