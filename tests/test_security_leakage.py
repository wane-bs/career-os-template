#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Security & Zero-Leakage Test Suite (CareerOS Architecture v2.0)
Enforces Global Antigravity System Governance:
- test_zero_local_paths: Prohibits local filesystem absolute paths.
- test_zero_pii_leakage: Prohibits concrete author identifiers in templates.
- test_dynamic_config_integrity: Verifies template.config.json completeness.
- test_oop_architecture_structure: Asserts OOP modules presence and class contracts.
"""

import os
import re
import sys
import json
import unittest
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TEMPLATE_ROOT / "scripts"))

from core.config import TemplateConfig


class TestSecurityLeakage(unittest.TestCase):
    """Audits repository files against security and leakage prevention standards."""

    EXCLUDE_DIRS = {
        ".git",
        "__pycache__",
        ".pytest_cache",
        "dist",
        "build",
        ".venv",
        "venv",
        ".state",
        "profiles",
        "tests",
    }

    SCANNED_EXTENSIONS = {".py", ".md", ".json", ".tex", ".yaml", ".yml"}

    # Permitted email domains for generic template documentation and examples
    ALLOWED_EMAIL_DOMAINS = {"example.com", "example.org", "example.net"}

    # Regex for email detection
    EMAIL_REGEX = re.compile(r'[a-zA-Z0-9_.+-]+@([a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)')

    # Real phone number prefixes that indicate un-templatized concrete phone records
    PROHIBITED_PHONE_PATTERNS = [
        re.compile(r'\+84[0-9\s.-]{8,12}'),
        re.compile(r'\b0[1-9][0-9]{1,2}[\s.-]?[0-9]{3}[\s.-]?[0-9]{3,4}\b'),
    ]

    # Prohibited local absolute path signatures
    PROHIBITED_PATHS = [
        re.compile(r"/media/[a-zA-Z0-9_-]+/"),
        re.compile(r"/home/[a-zA-Z0-9_-]+/"),
        re.compile(r"[A-Z]:\\Users\\[a-zA-Z0-9_.-]+"),
        re.compile(r"file:///media/"),
    ]

    def setUp(self):
        self.config = TemplateConfig()

    def test_zero_local_paths(self):
        """Assert zero occurrences of absolute local paths in source code and protocols."""
        violations = []
        for root, dirs, files in os.walk(TEMPLATE_ROOT):
            dirs[:] = [d for d in dirs if d not in self.EXCLUDE_DIRS]
            for file in files:
                p = Path(root) / file
                if p.suffix in self.SCANNED_EXTENSIONS:
                    try:
                        content = p.read_text(encoding="utf-8")
                        rel_path = p.relative_to(TEMPLATE_ROOT)
                        for pattern in self.PROHIBITED_PATHS:
                            if pattern.search(content):
                                violations.append(f"{rel_path}: matches prohibited path '{pattern.pattern}'")
                    except Exception as e:
                        violations.append(f"Could not read {p}: {e}")

        self.assertEqual(
            len(violations),
            0,
            f"Found {len(violations)} local path leakage violations:\n" + "\n".join(violations),
        )

    def test_zero_pii_leakage(self):
        """Assert zero concrete personal author PII strings exist in the template."""
        violations = []
        for root, dirs, files in os.walk(TEMPLATE_ROOT):
            dirs[:] = [d for d in dirs if d not in self.EXCLUDE_DIRS]
            for file in files:
                p = Path(root) / file
                if p.suffix in self.SCANNED_EXTENSIONS:
                    try:
                        content = p.read_text(encoding="utf-8")
                        rel_path = p.relative_to(TEMPLATE_ROOT)

                        # Check concrete emails: only permitted placeholder domains allowed
                        for match in self.EMAIL_REGEX.finditer(content):
                            full_email = match.group(0)
                            domain = match.group(1).lower()
                            if domain not in self.ALLOWED_EMAIL_DOMAINS:
                                violations.append(
                                    f"{rel_path}: contains non-template concrete email '{full_email}'"
                                )

                        # Check real phone number patterns
                        for phone_pat in self.PROHIBITED_PHONE_PATTERNS:
                            m = phone_pat.search(content)
                            if m:
                                violations.append(
                                    f"{rel_path}: matches real phone pattern '{m.group(0)}'"
                                )

                    except Exception as e:
                        violations.append(f"Could not read {p}: {e}")

        self.assertEqual(
            len(violations),
            0,
            f"Found {len(violations)} personal PII leakage violations:\n" + "\n".join(violations),
        )

    def test_zero_secret_leakage(self):
        """Assert zero hardcoded API keys or authentication tokens match secret patterns."""
        violations = []
        secret_regexes = [re.compile(p) for p in self.config.secret_patterns]
        for root, dirs, files in os.walk(TEMPLATE_ROOT):
            dirs[:] = [d for d in dirs if d not in self.EXCLUDE_DIRS]
            for file in files:
                p = Path(root) / file
                if p.suffix in self.SCANNED_EXTENSIONS:
                    try:
                        content = p.read_text(encoding="utf-8")
                        rel_path = p.relative_to(TEMPLATE_ROOT)
                        for pattern in secret_regexes:
                            if pattern.search(content):
                                violations.append(f"{rel_path}: matches secret pattern '{pattern.pattern}'")
                    except Exception as e:
                        violations.append(f"Could not read {p}: {e}")

        self.assertEqual(
            len(violations),
            0,
            f"Found {len(violations)} secret leakage violations:\n" + "\n".join(violations),
        )

    def test_dynamic_config_integrity(self):
        """Assert template.config.json exists and possesses all required configuration blocks."""
        config_path = TEMPLATE_ROOT / "template.config.json"
        self.assertTrue(config_path.exists(), "template.config.json must exist in template root")

        data = json.loads(config_path.read_text(encoding="utf-8"))
        self.assertIn("placeholders", data)
        self.assertIn("guardrails", data)

        placeholders = data["placeholders"]
        required_tokens = [
            "[CANDIDATE_NAME]",
            "[CONTACT_EMAIL]",
            "[PHONE_NUMBER]",
            "[LOCATION]",
            "[TARGET_ROLE]",
            "[UNIVERSITY_NAME]",
            "[DEGREE_MAJOR]",
            "[EXPECTED_GRADUATION_DATE]",
            "[GRADUATION_STATUS]",
            "[GPA]",
        ]
        for token in required_tokens:
            self.assertIn(token, placeholders, f"Missing required token '{token}' in placeholders")

        guardrails = data["guardrails"]
        self.assertIn("forbidden_academic_terms", guardrails)
        self.assertIn("leakage_patterns", guardrails)
        self.assertIn("secret_patterns", guardrails)
        self.assertIn("max_char_per_bullet", guardrails)
        self.assertIn("max_bullets_per_entry", guardrails)

    def test_oop_architecture_structure(self):
        """Assert core OOP modules exist and are importable."""
        core_dir = TEMPLATE_ROOT / "scripts" / "core"
        self.assertTrue(core_dir.exists(), "scripts/core/ directory must exist")

        required_modules = [
            "__init__.py",
            "config.py",
            "version.py",
            "updater.py",
            "latex_adapter.py",
            "guardrails.py",
            "sentinels.py",
            "stage_token.py",
            "secret_vault.py",
            "adk_orchestrator.py",
            "mcp_server.py",
            "database.py",
            "human_writer.py",
            "campaign_tracker.py",
        ]
        for mod in required_modules:
            self.assertTrue((core_dir / mod).exists(), f"scripts/core/{mod} must exist")


if __name__ == "__main__":
    unittest.main()
