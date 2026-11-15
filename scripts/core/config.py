#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Centralized Configuration & Dynamic Token Registry (OOP Data Model).
Loads template.config.json and provides structured access to placeholders,
guardrail rules, leakage patterns, and token substitution utilities.
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional


class TemplateConfig:
    """Manages template-level dynamic parameters, tokens, and safety guardrails."""

    _DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "template.config.json"

    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or self._DEFAULT_CONFIG_PATH
        self.raw_data: Dict[str, Any] = self._load_config()

        self.version: str = self.raw_data.get("version", "2.0.0")
        self.placeholders: Dict[str, str] = dict(self.raw_data.get("placeholders", {}))
        self.guardrails: Dict[str, Any] = dict(self.raw_data.get("guardrails", {}))

    def _load_config(self) -> Dict[str, Any]:
        """Load and parse template.config.json safely."""
        if not self.config_path.exists():
            return {
                "version": "2.0.0",
                "placeholders": {
                    "[CANDIDATE_NAME]": "Candidate Name",
                    "[CONTACT_EMAIL]": "candidate@example.com",
                    "[PHONE_NUMBER]": "+1 (555) 019-2834",
                    "[LOCATION]": "New York, NY",
                    "[TARGET_ROLE]": "Quantitative Analyst",
                    "[UNIVERSITY_NAME]": "Columbia University",
                    "[DEGREE_MAJOR]": "Bachelor of Science in Financial Engineering",
                    "[EXPECTED_GRADUATION_DATE]": "May 2026",
                    "[GRADUATION_STATUS]": "Final-Year Student",
                    "[GPA]": "3.85 / 4.0",
                    "[LINKEDIN_URL]": "linkedin.com/in/candidate",
                    "[GITHUB_USERNAME]": "candidate-dev",
                    "[PORTFOLIO_URL]": "candidate.io",
                },
                "guardrails": {
                    "forbidden_academic_terms": [
                        ["Senior Student", "Misleading role title; use [GRADUATION_STATUS] or 'Final-Year Student'"],
                        ["Passed CFA Level 1", "Self-study curriculum; cannot declare passed without official verification"],
                        ["CFA Level 1 Certified", "CFA Level 1 cannot be declared certified"],
                        ["Bachelor of", "Degree not yet conferred; use [GRADUATION_STATUS] or 'Candidate for...'"],
                    ],
                    "disallowed_email_domains": ["example.local"],
                    "leakage_patterns": [
                        r"/media/[a-zA-Z0-9_-]+",
                        r"/home/[a-zA-Z0-9_-]+",
                        r"[A-Z]:\\Users\\[a-zA-Z0-9_.-]+",
                    ],
                    "max_char_per_bullet": 160,
                    "max_bullets_per_entry": 4,
                },
            }

        try:
            return json.loads(self.config_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def get_token_map(self, overrides: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        """Return the complete token map merged with explicit overrides."""
        merged = dict(self.placeholders)
        if overrides:
            for k, v in overrides.items():
                if v is not None:
                    merged[k] = v
        return merged

    def substitute_tokens(self, text: str, overrides: Optional[Dict[str, str]] = None) -> str:
        """Replace all known placeholder tokens in text with configured values."""
        tokens = self.get_token_map(overrides)
        result = text
        for token, val in tokens.items():
            result = result.replace(token, val)
        return result

    @property
    def forbidden_academic_terms(self) -> List[Tuple[str, str]]:
        """Return list of forbidden academic tuples (term, reason)."""
        raw_list = self.guardrails.get("forbidden_academic_terms", [])
        return [(item[0], item[1]) for item in raw_list if len(item) >= 2]

    @property
    def leakage_patterns(self) -> List[str]:
        """Return list of regex patterns identifying local path leakages."""
        return self.guardrails.get("leakage_patterns", [])

    @property
    def max_char_per_bullet(self) -> int:
        return self.guardrails.get("max_char_per_bullet", 160)

    @property
    def max_bullets_per_entry(self) -> int:
        return self.guardrails.get("max_bullets_per_entry", 4)
