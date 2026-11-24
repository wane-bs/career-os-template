#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for SSOTNormalizer (In-Form AI Auto-Fill and Bidirectional Normalization).
Tests heuristic entity extraction, Markdown table parsing, YAML frontmatter extraction,
and bidirectional serialization compliance.
"""

import unittest
from pathlib import Path

from scripts.core.ssot_normalizer import SSOTNormalizer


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


if __name__ == "__main__":
    unittest.main()
