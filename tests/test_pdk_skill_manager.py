#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for PDK Skill Manager, Skill Validator, and Developer CLI (CareerOS v2.1).
Asserts pluggable skill discovery, scaffolding, safety guardrails, zero PII,
anti-traversal, and prompt context export.
"""

import sys
import tempfile
import unittest
from pathlib import Path

from scripts.core.skill_manager import SkillManager, PDKSkillValidator
from scripts.core.pdk_cli import PDKCommandLineInterface


class TestPDKSkillManager(unittest.TestCase):
    """Test suite for PDK Skill Manager and Validator."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="career_os_pdk_test_")
        self.workspace_dir = Path(self.tmp_dir.name).resolve()

        # Create .agents/skills directory
        self.skills_dir = self.workspace_dir / ".agents" / "skills"
        self.skills_dir.mkdir(parents=True, exist_ok=True)

        self.mgr = SkillManager(workspace_dir=self.workspace_dir)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_list_installed_core_skills(self):
        """Asserts that core skills from repository root are discovered and valid."""
        repo_mgr = SkillManager()
        skills = repo_mgr.list_installed_skills()
        skill_names = {s["name"] for s in skills}

        self.assertIn("cv-ssot", skill_names)
        self.assertIn("job-application-architect", skill_names)
        self.assertIn("cv-generator", skill_names)
        self.assertIn("core-planning", skill_names)

        for s in skills:
            if s["name"] in SkillManager.CORE_SKILL_NAMES:
                self.assertTrue(s["is_core"])
                self.assertTrue(s["is_valid"], f"Core skill '{s['name']}' failed validation: {s['errors']}")

    def test_scaffold_custom_skill_success(self):
        """Asserts that scaffolding a new user custom skill succeeds and passes validation."""
        skill_dir = self.mgr.scaffold_custom_skill(
            name="system-design-coach",
            description="Coaches candidates on scalable system architecture interviews",
            author="TestAuthor",
            category="interview",
        )
        self.assertTrue(skill_dir.exists())
        self.assertTrue((skill_dir / "SKILL.md").exists())

        is_valid, errors = self.mgr.validate_skill("system-design-coach")
        self.assertTrue(is_valid, f"Validation failed with errors: {errors}")

        skills = self.mgr.list_installed_skills()
        self.assertEqual(len(skills), 1)
        self.assertEqual(skills[0]["name"], "system-design-coach")
        self.assertFalse(skills[0]["is_core"])
        self.assertEqual(skills[0]["author"], "TestAuthor")

    def test_scaffold_duplicate_or_invalid_name_raises(self):
        """Asserts that invalid naming or duplicate registration raises appropriate exceptions."""
        with self.assertRaises(ValueError):
            self.mgr.scaffold_custom_skill("Invalid Name With Spaces!")

        with self.assertRaises(ValueError):
            self.mgr.scaffold_custom_skill("-starts-with-hyphen")

        self.mgr.scaffold_custom_skill("unique-skill")
        with self.assertRaises(FileExistsError):
            self.mgr.scaffold_custom_skill("unique-skill")

    def test_validator_rejects_missing_frontmatter(self):
        """Asserts that SKILL.md without YAML frontmatter is marked invalid."""
        bad_skill_dir = self.skills_dir / "broken-skill"
        bad_skill_dir.mkdir(parents=True, exist_ok=True)
        (bad_skill_dir / "SKILL.md").write_text("# No Frontmatter Here\nJust plain text.")

        is_valid, errors, _ = PDKSkillValidator.validate_skill_directory(bad_skill_dir, self.workspace_dir)
        self.assertFalse(is_valid)
        self.assertTrue(any("Missing YAML frontmatter" in e for e in errors))

    def test_validator_detects_pii_leakage(self):
        """Asserts that skills containing hardcoded concrete PII strings are rejected."""
        leaky_dir = self.skills_dir / "leaky-skill"
        leaky_dir.mkdir(parents=True, exist_ok=True)
        content = """---
name: leaky-skill
description: Leaks confidential email
version: 1.0.0
---

Contact the author directly at john.secret@company.org or call 0987654321.
"""
        (leaky_dir / "SKILL.md").write_text(content, encoding="utf-8")

        is_valid, errors, _ = PDKSkillValidator.validate_skill_directory(leaky_dir, self.workspace_dir)
        self.assertFalse(is_valid)
        self.assertTrue(any("Privacy Violation" in e for e in errors))

    def test_validator_detects_local_paths(self):
        """Asserts that skills containing operating system absolute paths are rejected."""
        leaky_dir = self.skills_dir / "path-leak-skill"
        leaky_dir.mkdir(parents=True, exist_ok=True)
        content = """---
name: path-leak-skill
description: References machine absolute path
version: 1.0.0
---

Data stored locally at /home/developer/workspace/cache/records.json.
"""
        (leaky_dir / "SKILL.md").write_text(content, encoding="utf-8")

        is_valid, errors, _ = PDKSkillValidator.validate_skill_directory(leaky_dir, self.workspace_dir)
        self.assertFalse(is_valid)
        self.assertTrue(any("Security Violation: Contains hardcoded absolute" in e for e in errors))

    def test_validator_anti_path_traversal(self):
        """Asserts that target directories escaping workspace root are blocked."""
        with tempfile.TemporaryDirectory() as outside_dir:
            out_path = Path(outside_dir)
            is_valid, errors, _ = PDKSkillValidator.validate_skill_directory(out_path, self.workspace_dir)
            self.assertFalse(is_valid)
            self.assertTrue(any("escapes workspace root" in e for e in errors))

    def test_export_skills_prompt_context(self):
        """Asserts that valid skills are cleanly bundled into prompt context."""
        self.mgr.scaffold_custom_skill("test-skill-one", description="Skill one description")
        self.mgr.scaffold_custom_skill("test-skill-two", description="Skill two description")

        context_str = self.mgr.export_skills_prompt_context()
        self.assertIn("AVAILABLE WORKSPACE SKILLS", context_str)
        self.assertIn("test-skill-one", context_str)
        self.assertIn("Skill one description", context_str)
        self.assertIn("test-skill-two", context_str)

    def test_pdk_cli_commands(self):
        """Asserts that PDK CLI execution handles subcommands with exit code 0."""
        cli = PDKCommandLineInterface(workspace_dir=self.workspace_dir)

        # 1. pdk info
        code = cli.run(["info"])
        self.assertEqual(code, 0)

        # 2. pdk create-skill
        code = cli.run(["create-skill", "cli-test-skill", "--desc", "Test skill via CLI"])
        self.assertEqual(code, 0)

        # 3. pdk list
        code = cli.run(["list"])
        self.assertEqual(code, 0)

        # 4. pdk validate-skill
        code = cli.run(["validate-skill", "cli-test-skill"])
        self.assertEqual(code, 0)

        # 5. pdk export-mcp-config
        code = cli.run(["export-mcp-config", "--client", "cursor"])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
