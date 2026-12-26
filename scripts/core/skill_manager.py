#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Product Development Kit (PDK) Skill Manager & Extensible Gateway (CareerOS v2.1).
Provides:
- Pluggable Skill Discovery & Registration from `.agents/skills/`.
- Strict PDK Skill Validation (YAML Frontmatter schema, zero PII, zero local paths, anti-traversal).
- Custom Skill Scaffolder generating standardized boilerplate for end-users.
- Dynamic Skill Prompt Context Exporter for Google ADK and FastMCP.
"""

import os
import re
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union

from .config import WORKSPACE_DIR


class PDKSkillValidator:
    """Validates skill packages for structural integrity, schema compliance, and security guardrails."""

    REQUIRED_FRONTMATTER_FIELDS = ["name", "description"]
    VALID_NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")

    FORBIDDEN_PATH_PATTERNS = [
        re.compile(r"/home/[a-zA-Z0-9_-]+", re.IGNORECASE),
        re.compile(r"[A-Z]:\\[Users|Documents|Desktop]", re.IGNORECASE),
        re.compile(r"/Users/[a-zA-Z0-9_-]+", re.IGNORECASE),
    ]

    FORBIDDEN_PII_PATTERNS = [
        re.compile(r"\b[A-Za-z0-9._%+-]+@(?!example\.com)[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
        re.compile(r"(?:\+?84|0)[1-9][0-9]{8}\b"),
    ]

    @classmethod
    def validate_skill_directory(cls, skill_dir: Path, workspace_root: Path) -> Tuple[bool, List[str], Dict[str, Any]]:
        """
        Validates an individual skill directory.
        Returns: (is_valid, list_of_errors, parsed_metadata)
        """
        errors: List[str] = []
        metadata: Dict[str, Any] = {}

        # 1. Anti-Path Traversal Check
        try:
            resolved_root = workspace_root.resolve()
            resolved_dir = skill_dir.resolve()
            resolved_dir.relative_to(resolved_root)
        except Exception:
            return False, [f"Security Violation: Skill directory '{skill_dir}' escapes workspace root."], {}

        if not resolved_dir.is_dir():
            return False, [f"Path '{skill_dir}' is not a directory."], {}

        skill_file = resolved_dir / "SKILL.md"
        if not skill_file.is_file():
            return False, [f"Missing required 'SKILL.md' specification file in '{resolved_dir.name}'."], {}

        # 2. Parse and Validate SKILL.md Frontmatter
        try:
            content = skill_file.read_text(encoding="utf-8")
        except Exception as e:
            return False, [f"Failed to read SKILL.md: {e}"], {}

        frontmatter_match = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n(.*)$", content, re.DOTALL)
        if not frontmatter_match:
            return False, ["Invalid SKILL.md format: Missing YAML frontmatter delimited by '---'."], {}

        fm_text = frontmatter_match.group(1)
        body_text = frontmatter_match.group(2)

        try:
            parsed_fm = yaml.safe_load(fm_text)
            if not isinstance(parsed_fm, dict):
                return False, ["YAML frontmatter must evaluate to a dictionary/mapping."], {}
            metadata = parsed_fm
        except Exception as e:
            return False, [f"YAML frontmatter syntax error: {e}"], {}

        # 3. Check Required Schema Fields
        for req_field in cls.REQUIRED_FRONTMATTER_FIELDS:
            val = metadata.get(req_field)
            if not val or not str(val).strip():
                errors.append(f"Missing or empty required frontmatter field: '{req_field}'.")

        # 4. Check Skill Name Matching Directory
        declared_name = str(metadata.get("name", "")).strip()
        dir_name = resolved_dir.name
        if declared_name != dir_name:
            errors.append(f"Skill name mismatch: frontmatter declares '{declared_name}' but folder is '{dir_name}'.")

        if declared_name and not cls.VALID_NAME_PATTERN.match(declared_name):
            errors.append(
                f"Invalid skill name '{declared_name}'. Must match pattern '^[a-z0-9][a-z0-9_-]{{1,63}}$'."
            )

        # 5. Security Guardrails: Zero Absolute Paths & Zero PII Leakage
        full_text = content
        for pat in cls.FORBIDDEN_PATH_PATTERNS:
            if pat.search(full_text):
                errors.append("Security Violation: Contains hardcoded absolute operating system paths.")
                break

        for pat in cls.FORBIDDEN_PII_PATTERNS:
            m = pat.search(full_text)
            if m:
                errors.append(f"Privacy Violation: Contains concrete non-template PII entity: '{m.group(0)}'.")
                break

        # 6. Check for dangerous content / scripts
        for forbidden in ["__import__('os').system", "eval(", "exec(", "subprocess.Popen"]:
            if forbidden in body_text:
                errors.append(f"Security Guardrail: Forbidden dangerous invocation pattern detected: '{forbidden}'.")

        is_valid = len(errors) == 0
        return is_valid, errors, metadata


class SkillManager:
    """Manages pluggable skill packages, discovery, validation, and prompt context generation."""

    CORE_SKILL_NAMES = {
        "cv-ssot",
        "job-application-architect",
        "cv-generator",
        "core-planning",
        "copywriting",
        "human-writing",
    }

    def __init__(self, workspace_dir: Optional[Path] = None):
        self.workspace_dir = (workspace_dir or WORKSPACE_DIR).resolve()
        self.skills_dir = self.workspace_dir / ".agents" / "skills"
        self.validator = PDKSkillValidator()

    def ensure_skills_directory(self) -> Path:
        """Ensures that .agents/skills exists."""
        self.skills_dir.mkdir(parents=True, exist_ok=True)
        return self.skills_dir

    def list_installed_skills(self) -> List[Dict[str, Any]]:
        """Scans and lists all skills present in .agents/skills/ with validation status."""
        if not self.skills_dir.exists():
            return []

        results: List[Dict[str, Any]] = []
        for child in sorted(self.skills_dir.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                is_valid, errors, metadata = self.validator.validate_skill_directory(child, self.workspace_dir)
                is_core = child.name in self.CORE_SKILL_NAMES

                skill_info = {
                    "name": child.name,
                    "path": child.relative_to(self.workspace_dir).as_posix(),
                    "version": str(metadata.get("version", "1.0.0")),
                    "author": str(metadata.get("author", "Community")),
                    "description": str(metadata.get("description", "")),
                    "tags": metadata.get("tags", []),
                    "is_core": is_core,
                    "is_valid": is_valid,
                    "errors": errors,
                }
                results.append(skill_info)

        return results

    def get_skill(self, skill_name: str) -> Optional[Dict[str, Any]]:
        """Retrieves metadata and instructions for a specific skill."""
        target_dir = self.skills_dir / skill_name
        if not target_dir.is_dir():
            return None

        is_valid, errors, metadata = self.validator.validate_skill_directory(target_dir, self.workspace_dir)
        skill_file = target_dir / "SKILL.md"
        content = skill_file.read_text(encoding="utf-8") if skill_file.is_file() else ""

        return {
            "name": skill_name,
            "dir_path": target_dir,
            "is_valid": is_valid,
            "errors": errors,
            "metadata": metadata,
            "content": content,
            "is_core": skill_name in self.CORE_SKILL_NAMES,
        }

    def scaffold_custom_skill(
        self,
        name: str,
        description: str = "",
        author: str = "User",
        category: str = "custom",
    ) -> Path:
        """
        Scaffolds a clean, standardized boilerplate for a new custom skill.
        Returns the path to the newly created skill directory.
        """
        clean_name = name.strip().lower().replace(" ", "-")
        if not self.validator.VALID_NAME_PATTERN.match(clean_name):
            raise ValueError(
                f"Invalid skill name '{clean_name}'. Must contain only lowercase letters, digits, hyphens, and underscores."
            )

        self.ensure_skills_directory()
        target_dir = self.skills_dir / clean_name
        if target_dir.exists():
            raise FileExistsError(f"Skill directory already exists: '{clean_name}'.")

        target_dir.mkdir(parents=True, exist_ok=False)

        desc = description.strip() or f"Custom user skill for {clean_name} career operations."
        template_content = f"""---
name: {clean_name}
description: {desc}
version: 1.0.0
author: {author}
tags: [{category}, custom]
---

# {clean_name.replace('-', ' ').title()} Protocol

> {desc}

---

## 1. Overview & Objective
Briefly describe what this custom skill accomplishes and when it should be triggered.

---

## 2. Input Requirements
Define the required inputs (e.g., candidate goals, specific project metadata, or analytical benchmarks).

---

## 3. Step-by-Step Execution Procedure
1. **Step 1: Input Analysis** — Inspect and validate candidate context.
2. **Step 2: Processing & Transformation** — Perform specialized reasoning.
3. **Step 3: Verification & Output** — Ensure zero-hallucination and format compliance.

---

## 4. Safety Guardrails
- Maintain strict SSOT alignment (no unverified claims).
- Do not hardcode private credentials or absolute machine paths.
"""
        skill_file = target_dir / "SKILL.md"
        skill_file.write_text(template_content, encoding="utf-8")
        return target_dir

    def validate_skill(self, name_or_path: Union[str, Path]) -> Tuple[bool, List[str]]:
        """Validates a skill by name or path."""
        if isinstance(name_or_path, str):
            target_dir = self.skills_dir / name_or_path
        else:
            target_dir = name_or_path

        is_valid, errors, _ = self.validator.validate_skill_directory(target_dir, self.workspace_dir)
        return is_valid, errors

    def export_skills_prompt_context(self, filter_skills: Optional[List[str]] = None) -> str:
        """
        Formats available valid skills into a structured prompt context bundle
        ready for injection into Google ADK instructions or FastMCP server context.
        """
        skills = self.list_installed_skills()
        if not skills:
            return ""

        lines = [
            "### AVAILABLE WORKSPACE SKILLS (CareerOS Pluggable PDK)",
            "The following specialized skill protocols are registered and validated in the workspace:",
            "",
        ]

        for s in skills:
            if not s["is_valid"]:
                continue
            if filter_skills and s["name"] not in filter_skills:
                continue

            tag_str = ", ".join(s["tags"]) if s["tags"] else "general"
            lines.append(f"- **Skill `{s['name']}`** (v{s['version']} by {s['author']}) [{tag_str}]:")
            lines.append(f"  {s['description']}")

        lines.append("")
        lines.append("To execute these protocols, adhere strictly to their respective guidelines in `.agents/skills/`.")
        return "\n".join(lines)
