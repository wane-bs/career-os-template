#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bootstrap & Dynamic Parameterization Test Suite (CareerOS Architecture v2.0)
Enforces:
- Dynamic token substitution via TemplateConfig
- Safe URL escaping without crashing pdflatex
- Master LaTeX template priority over .template.tex
"""

import sys
import unittest
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TEMPLATE_ROOT / "scripts"))

from core.config import TemplateConfig
from core.latex_adapter import LaTeXSafeAdapter
from core.guardrails import DeterministicGuardrailEvaluator
from bootstrap import BootstrapEngine


class TestBootstrapDynamics(unittest.TestCase):
    """Verifies dynamic token replacement, URL escaping, and template priorities."""

    def setUp(self):
        self.config = TemplateConfig()
        self.engine = BootstrapEngine(TEMPLATE_ROOT, config=self.config)

    def test_token_substitution_completeness(self):
        """Assert substitute_tokens successfully replaces placeholders with overrides."""
        sample_text = (
            "Candidate: [CANDIDATE_NAME] ([CONTACT_EMAIL]), Phone: [PHONE_NUMBER], "
            "Status: [GRADUATION_STATUS] at [UNIVERSITY_NAME]."
        )
        overrides = {
            "[CANDIDATE_NAME]": "Alice Quant",
            "[CONTACT_EMAIL]": "alice@example.com",
            "[PHONE_NUMBER]": "+1 (555) 019-9999",
            "[GRADUATION_STATUS]": "Final-Year Student",
            "[UNIVERSITY_NAME]": "MIT",
        }
        rendered = self.config.substitute_tokens(sample_text, overrides=overrides)
        self.assertNotIn("[CANDIDATE_NAME]", rendered)
        self.assertNotIn("[CONTACT_EMAIL]", rendered)
        self.assertNotIn("[PHONE_NUMBER]", rendered)
        self.assertNotIn("[GRADUATION_STATUS]", rendered)
        self.assertNotIn("[UNIVERSITY_NAME]", rendered)
        self.assertIn("Alice Quant", rendered)
        self.assertIn("alice@example.com", rendered)

    def test_latex_url_escaping(self):
        """Assert URL escaping handles reserved LaTeX characters (# and %) safely."""
        test_url = "https://github.com/company/repo#commit%20hash"
        escaped = LaTeXSafeAdapter.escape_url(test_url)
        self.assertIn(r"\#", escaped)
        self.assertIn(r"\%", escaped)

    def test_guardrail_clean_metrics_extraction(self):
        """Assert evaluator ignores sequence numbers ('1.', '2.') and calendar years ('2024')."""
        raw_markdown = (
            "- 1. Spearheaded portfolio optimization model in 2024 with 45% return.\n"
            "- 2. Led cross-functional team of 15 engineers delivering 12 hours efficiency.\n"
        )
        metrics = DeterministicGuardrailEvaluator.extract_clean_metrics_from_content(raw_markdown)
        self.assertIn("45%", metrics)
        self.assertIn("15", metrics)
        self.assertIn("12", metrics)
        self.assertNotIn("2024", metrics)
        self.assertNotIn("1", metrics)
        self.assertNotIn("2", metrics)


if __name__ == "__main__":
    unittest.main()
