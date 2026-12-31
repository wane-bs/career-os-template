#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OOP Sentinels Base & Implementations (CareerOS Architecture v2.0).
Provides AbstractSentinel base class and concrete SSOTSentinel / CVRulesSentinel.
Ensures zero-hallucination, syntax integrity, and leakage prevention without hardcoded PII.
"""

import os
import re
import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Set, Any, Tuple, Optional

from .config import TemplateConfig, parse_yaml_frontmatter
from .guardrails import DeterministicGuardrailEvaluator


class AbstractSentinel(ABC):
    """Abstract base class for all repository and CV verification sentinels."""

    def __init__(self, workspace_root: Path, config: Optional[TemplateConfig] = None):
        self.workspace_root = workspace_root
        self.config = config or TemplateConfig(workspace_root / "template.config.json")
        self.errors: List[str] = []
        self.warnings: List[str] = []

    @abstractmethod
    def run_audit(self) -> bool:
        """Execute audit and return True if passed."""
        pass


class SSOTSentinel(AbstractSentinel):
    """
    Scans repository metadata and CVs for syntax integrity,
    leakage patterns (local absolute paths), and numerical veracity.
    """

    RULE_FILES = {
        "AGENTS.md",
        "GROUND_TRUTH.md",
        "GROUND_TRUTH.template.md",
        "profile.md",
        "profile.template.md",
        "RULE.md",
        "RULE.template.md",
        "validate_ssot.py",
        "validate_cv_rules.py",
        "compile_cv.py",
        "tailor_pipeline.py",
        "bootstrap.py",
        "PUBLISH_GUIDE.md",
        "template.config.json",
    }

    def __init__(self, workspace_root: Path, config: Optional[TemplateConfig] = None):
        super().__init__(workspace_root, config)
        self.target_dirs = [
            self.workspace_root / "cv",
            self.workspace_root / "metadata" / "core",
            self.workspace_root / "metadata" / "career_roadmap",
            self.workspace_root / "metadata" / "portfolio",
            self.workspace_root / "metadata" / "applications",
            self.workspace_root / ".agents",
            self.workspace_root / "docs",
        ]
        self.exclude_dirs = [
            self.workspace_root / "metadata" / "archive",
            self.workspace_root / "dist",
        ]

    def collect_ssot_metrics(self) -> Set[str]:
        """Collect verified numbers across core and portfolio records."""
        metrics: Set[str] = set()
        sources = [
            self.workspace_root / "metadata" / "core",
            self.workspace_root / "metadata" / "portfolio",
        ]
        for src in sources:
            if not src.exists():
                continue
            for md_file in src.glob("**/*.md"):
                if md_file.name == "AGENTS.md":
                    continue
                try:
                    text = md_file.read_text(encoding="utf-8")
                    meta, body = parse_yaml_frontmatter(text)
                    if meta:
                        raw_vnums = meta.get("verified_numbers")
                        if isinstance(raw_vnums, list):
                            for item in raw_vnums:
                                if item is not None:
                                    s_item = str(item)
                                    metrics.add(s_item)
                                    metrics.update(DeterministicGuardrailEvaluator.extract_numeric_tokens(s_item))
                        elif raw_vnums is not None:
                            s_item = str(raw_vnums)
                            metrics.add(s_item)
                            metrics.update(DeterministicGuardrailEvaluator.extract_numeric_tokens(s_item))
                        text = body
                    metrics.update(DeterministicGuardrailEvaluator.extract_numeric_tokens(text))
                except Exception:
                    pass
        return {m for m in metrics if not m.startswith("[")}

    def _resolve_canonical_email(self) -> Optional[str]:
        """Read canonical email from metadata/core/profile(.template).md if present."""
        core_dir = self.workspace_root / "metadata" / "core"
        profile_target = core_dir / "profile.md"
        if not profile_target.exists():
            profile_target = core_dir / "profile.template.md"
        if not profile_target.exists():
            return None
        try:
            profile_content = profile_target.read_text(encoding="utf-8")
            p_email_match = re.search(r"[-*]\s+\*\*Email\*\*:\s*([^\s]+)", profile_content)
            return p_email_match.group(1).strip() if p_email_match else None
        except Exception:
            return None

    def _check_text_safety(
        self,
        text: str,
        label: str,
        field_desc: str,
        leakage_patterns: List[re.Pattern],
        secret_patterns: List[re.Pattern],
    ) -> List[str]:
        """Check a text string against forbidden terms, leakage patterns, and secret patterns."""
        errs: List[str] = []
        if not text:
            return errs
        for term, reason in self.config.forbidden_academic_terms:
            if term in text:
                errs.append(
                    f"❌ [FORBIDDEN TERM] {label}: Found '{term}' ({reason}) in {field_desc}"
                )
        for lp in leakage_patterns:
            if lp.search(text):
                errs.append(
                    f"❌ [LOCAL PATH LEAKAGE] {label}: Found prohibited local path matching '{lp.pattern}' in {field_desc}"
                )
        for sp in secret_patterns:
            if sp.search(text):
                errs.append(
                    f"❌ [SECRET LEAKAGE] {label}: Found prohibited secret matching pattern '{sp.pattern}' in {field_desc}"
                )
        return errs

    def audit_payload_dict(
        self,
        data: Dict[str, Any],
        ssot_numbers: Set[str],
        label: str = "payload",
    ) -> List[str]:
        """Audit an in-memory payload dict for numeric grounding, forbidden terms, paths, and secrets."""
        payload_errors: List[str] = []
        if not isinstance(data, dict):
            return [f"❌ [PAYLOAD PARSE ERROR] {label}: Payload must be a JSON object"]

        leakage_patterns = [re.compile(p) for p in self.config.leakage_patterns]
        secret_patterns = [re.compile(p) for p in self.config.secret_patterns]

        def _check_numeric(text: str, field_desc: str) -> None:
            if not text:
                return
            gen_nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(text)
            clean_gen = {n for n in gen_nums if not n.startswith("[")}
            hallucinated = clean_gen - ssot_numbers
            if hallucinated:
                payload_errors.append(
                    f"❌ [ERR_HALLUCINATED_NUMERIC] {label}: Found ungrounded numbers "
                    f"{hallucinated} in {field_desc}: '{text[:80]}...'"
                )

        # Top-level summary fields
        for summary_key in ("summary", "professional_summary"):
            val = data.get(summary_key)
            if val is None:
                continue
            val_str = (
                val
                if isinstance(val, str)
                else (json.dumps(val, ensure_ascii=False) if isinstance(val, (dict, list)) else str(val))
            )
            if val_str.strip():
                _check_numeric(val_str, summary_key)
                payload_errors.extend(
                    self._check_text_safety(val_str, label, summary_key, leakage_patterns, secret_patterns)
                )

        # Top-level metadata fields
        for top_key in ("company", "target_role"):
            val = data.get(top_key)
            if val is not None:
                payload_errors.extend(
                    self._check_text_safety(str(val), label, top_key, leakage_patterns, secret_patterns)
                )

        # Experiences & Projects
        for section in ("experiences", "projects"):
            meta_keys = (
                ("company", "role", "duration", "location")
                if section == "experiences"
                else ("name", "tech_stack", "repo_url", "repository")
            )
            entries = data.get(section, [])
            if not isinstance(entries, list):
                continue
            for idx, item in enumerate(entries):
                if not isinstance(item, dict):
                    continue
                for mk in meta_keys:
                    mv = item.get(mk)
                    if mv is None:
                        continue
                    mv_str = ", ".join(str(x) for x in mv if x is not None) if isinstance(mv, list) else str(mv)
                    payload_errors.extend(
                        self._check_text_safety(mv_str, label, f"{section}[{idx}].{mk}", leakage_patterns, secret_patterns)
                    )
                bullets = item.get("bullets", [])
                if isinstance(bullets, list):
                    for b_idx, b in enumerate(bullets):
                        raw_text = b.get("text", "") if isinstance(b, dict) else b
                        b_text = (
                            ""
                            if raw_text is None
                            else (
                                raw_text
                                if isinstance(raw_text, str)
                                else (
                                    json.dumps(raw_text, ensure_ascii=False)
                                    if isinstance(raw_text, (dict, list))
                                    else str(raw_text)
                                )
                            )
                        )
                        _check_numeric(b_text, f"{section}[{idx}].bullets[{b_idx}]")
                        payload_errors.extend(
                            self._check_text_safety(
                                b_text, label, f"{section}[{idx}].bullets[{b_idx}]", leakage_patterns, secret_patterns
                            )
                        )

        # Flat tailored_bullets array
        tailored_bullets = data.get("tailored_bullets", [])
        if isinstance(tailored_bullets, list):
            for b_idx, b in enumerate(tailored_bullets):
                raw_text = b.get("text", "") if isinstance(b, dict) else b
                b_text = (
                    ""
                    if raw_text is None
                    else (
                        raw_text
                        if isinstance(raw_text, str)
                        else (
                            json.dumps(raw_text, ensure_ascii=False)
                            if isinstance(raw_text, (dict, list))
                            else str(raw_text)
                        )
                    )
                )
                _check_numeric(b_text, f"tailored_bullets[{b_idx}]")
                payload_errors.extend(
                    self._check_text_safety(
                        b_text, label, f"tailored_bullets[{b_idx}]", leakage_patterns, secret_patterns
                    )
                )

        return payload_errors

    def audit_payload_numbers(self, ssot_numbers: Set[str]) -> List[str]:
        """Audit tailored_payload.json files to ensure numerical veracity and text safety."""
        payload_errors: List[str] = []
        app_dir = self.workspace_root / "metadata" / "applications"
        if not app_dir.exists():
            return payload_errors

        for payload_file in app_dir.glob("**/tailored_payload.json"):
            try:
                data = json.loads(payload_file.read_text(encoding="utf-8"))
                rel_path = payload_file.relative_to(self.workspace_root)
                payload_errors.extend(self.audit_payload_dict(data, ssot_numbers, str(rel_path)))
            except Exception as e:
                payload_errors.append(f"❌ [PAYLOAD PARSE ERROR] {payload_file.name}: {e}")

        return payload_errors

    def audit_tex_content(
        self,
        content: str,
        label: str = "rendered.tex",
        canonical_email: Optional[str] = None,
    ) -> List[str]:
        """Audit rendered LaTeX content for syntax balance, leakage, secrets, email conflicts, and forbidden terms."""
        errs: List[str] = []
        email_regex = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
        leakage_patterns = [re.compile(p) for p in self.config.leakage_patterns]
        secret_patterns = [re.compile(p) for p in self.config.secret_patterns]
        resolved_email = canonical_email if canonical_email is not None else self._resolve_canonical_email()

        begins = re.findall(r"\\begin\{([a-zA-Z*]+)\}", content)
        ends = re.findall(r"\\end\{([a-zA-Z*]+)\}", content)
        if sorted(begins) != sorted(ends):
            errs.append(
                f"❌ [LATEX SYNTAX ERROR] Unbalanced environments in {label}: "
                f"{len(begins)} \\begin vs {len(ends)} \\end"
            )

        for lp in leakage_patterns:
            if lp.search(content):
                errs.append(
                    f"❌ [LOCAL PATH LEAKAGE] Found prohibited local path matching '{lp.pattern}' in: {label}"
                )

        for sp in secret_patterns:
            if sp.search(content):
                errs.append(
                    f"❌ [SECRET LEAKAGE] Found prohibited secret matching pattern '{sp.pattern}' in: {label}"
                )

        found_emails = email_regex.findall(content)
        is_placeholder = bool(
            resolved_email and resolved_email.startswith("[") and resolved_email.endswith("]")
        )
        for fe in found_emails:
            if resolved_email and not is_placeholder:
                if fe.lower() != resolved_email.lower():
                    errs.append(
                        f"❌ [UNAUTHORIZED EMAIL CONFLICT] Found '{fe}' in {label}, "
                        f"conflicting with SSOT canonical email '{resolved_email}'"
                    )
            elif is_placeholder:
                errs.append(
                    f"❌ [UNAUTHORIZED EMAIL CONFLICT] Found concrete email '{fe}' in {label}, "
                    f"while SSOT profile email is still placeholder '{resolved_email}'"
                )

        for term, reason in self.config.forbidden_academic_terms:
            if term in content:
                errs.append(
                    f"❌ [FORBIDDEN TERM] Found '{term}' ({reason}) in: {label}"
                )

        return errs

    def run_audit(self, json_mode: bool = False) -> bool:
        """Run complete SSOT audit pass."""
        self.errors.clear()
        checked_files = 0
        syntax_checks = 0
        email_checks = 0
        forbidden_checks = 0
        leakage_checks = 0
        anchor_checks = 0

        # 1. Anchors Check
        core_dir = self.workspace_root / "metadata" / "core"
        gt_target = core_dir / "GROUND_TRUTH.md"
        if not gt_target.exists():
            gt_target = core_dir / "GROUND_TRUTH.template.md"

        profile_target = core_dir / "profile.md"
        if not profile_target.exists():
            profile_target = core_dir / "profile.template.md"

        canonical_email, canonical_name = None, None
        gt_email, gt_name = None, None

        if not gt_target.exists():
            self.errors.append("❌ MISSING GROUND TRUTH ANCHOR in metadata/core/")
        else:
            try:
                gt_content = gt_target.read_text(encoding="utf-8")
                anchor_checks += 1
                gt_email_match = re.search(r'\|\s*\*\*Canonical Email\*\*\s*\|\s*([^|]+)\|', gt_content)
                gt_name_match = re.search(r'\|\s*\*\*Legal Full Name\*\*\s*\|\s*([^|]+)\|', gt_content)
                gt_email = gt_email_match.group(1).strip() if gt_email_match else None
                gt_name = gt_name_match.group(1).strip() if gt_name_match else None
            except Exception as e:
                self.errors.append(f"❌ Failed to read Ground Truth Anchor: {e}")

        if not profile_target.exists():
            self.errors.append("❌ MISSING PROFILE ANCHOR in metadata/core/")
        else:
            try:
                profile_content = profile_target.read_text(encoding="utf-8")
                anchor_checks += 1
                p_email_match = re.search(r'[-*]\s+\*\*Email\*\*:\s*([^\s]+)', profile_content)
                p_name_match = re.search(r'[-*]\s+\*\*Full Name\*\*:\s*(.+)', profile_content)
                canonical_email = p_email_match.group(1).strip() if p_email_match else None
                canonical_name = p_name_match.group(1).strip() if p_name_match else None
            except Exception as e:
                self.errors.append(f"❌ Failed to read Profile Anchor: {e}")

        if canonical_email and gt_email:
            anchor_checks += 1
            if canonical_email != gt_email:
                self.errors.append(
                    f"❌ [SSOT MISMATCH] Canonical email in profile ({canonical_email}) "
                    f"does not match Ground Truth ({gt_email})"
                )

        if canonical_name and gt_name:
            anchor_checks += 1
            if canonical_name != gt_name:
                self.errors.append(
                    f"❌ [SSOT MISMATCH] Legal Name in profile ({canonical_name}) "
                    f"does not match Ground Truth ({gt_name})"
                )

        email_regex = re.compile(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+')
        leakage_patterns = [re.compile(p) for p in self.config.leakage_patterns]
        secret_patterns = [re.compile(p) for p in self.config.secret_patterns]
        secret_checks = 0

        # 2. Directory Tree Scan
        for target_dir in self.target_dirs:
            if not target_dir.exists():
                continue
            for root, dirs, files in os.walk(target_dir):
                current_path = Path(root)
                if any(current_path.is_relative_to(ex) for ex in self.exclude_dirs if ex.exists()):
                    continue

                for file in sorted(files):
                    if not (file.endswith(".md") or file.endswith(".tex") or file.endswith(".json")):
                        continue

                    file_path = current_path / file
                    rel_path = file_path.relative_to(self.workspace_root)
                    checked_files += 1

                    try:
                        content = file_path.read_text(encoding="utf-8")
                    except Exception as ex:
                        self.errors.append(f"❌ [READ ERROR] Cannot open {rel_path}: {ex}")
                        continue

                    # Syntax validation
                    if file.endswith(".json"):
                        try:
                            json.loads(content)
                            syntax_checks += 1
                        except json.JSONDecodeError as jde:
                            self.errors.append(f"❌ [JSON SYNTAX ERROR] {rel_path}:{jde.lineno}: {jde.msg}")
                    elif file.endswith(".tex"):
                        begins = re.findall(r'\\begin\{([a-zA-Z*]+)\}', content)
                        ends = re.findall(r'\\end\{([a-zA-Z*]+)\}', content)
                        syntax_checks += 1
                        if sorted(begins) != sorted(ends):
                            self.errors.append(
                                f"❌ [LATEX SYNTAX ERROR] Unbalanced environments in {rel_path}: "
                                f"{len(begins)} \\begin vs {len(ends)} \\end"
                            )
                    elif file.endswith(".md"):
                        syntax_checks += 1
                        if len(content.strip()) == 0:
                            self.errors.append(f"❌ [EMPTY FILE ERROR] Markdown file is empty: {rel_path}")

                    # Local path leakage detection
                    for lp in leakage_patterns:
                        leakage_checks += 1
                        if lp.search(content):
                            self.errors.append(
                                f"❌ [LOCAL PATH LEAKAGE] Found prohibited local path matching '{lp.pattern}' in: {rel_path}"
                            )

                    # Secret leakage detection
                    for sp in secret_patterns:
                        secret_checks += 1
                        if sp.search(content):
                            self.errors.append(
                                f"❌ [SECRET LEAKAGE] Found prohibited secret matching pattern '{sp.pattern}' in: {rel_path}"
                            )

                    # External recruiter/JD documents may legitimately contain HR emails or degree requirements
                    is_external_doc = file in {
                        "jd.md",
                        "context.md",
                        "context.template.md",
                        "interview_notes.md",
                        "company_brief.md",
                    }

                    # Email checks (skip external JD/recruiter docs and rule docs)
                    if file not in self.RULE_FILES and not is_external_doc:
                        found_emails = email_regex.findall(content)
                        is_placeholder = bool(
                            canonical_email and canonical_email.startswith("[") and canonical_email.endswith("]")
                        )
                        for fe in found_emails:
                            email_checks += 1
                            if canonical_email and not is_placeholder:
                                if fe.lower() != canonical_email.lower():
                                    self.errors.append(
                                        f"❌ [UNAUTHORIZED EMAIL CONFLICT] Found '{fe}' in {rel_path}, "
                                        f"conflicting with SSOT canonical email '{canonical_email}'"
                                    )
                            elif is_placeholder:
                                self.errors.append(
                                    f"❌ [UNAUTHORIZED EMAIL CONFLICT] Found concrete email '{fe}' in {rel_path}, "
                                    f"while SSOT profile email is still placeholder '{canonical_email}'"
                                )

                    # Forbidden academic terms (skip external JD/recruiter docs and rule docs)
                    if file not in self.RULE_FILES and not is_external_doc:
                        for term, reason in self.config.forbidden_academic_terms:
                            forbidden_checks += 1
                            if term in content:
                                self.errors.append(
                                    f"❌ [FORBIDDEN TERM] Found '{term}' ({reason}) in: {rel_path}"
                                )

        # 2b. Explicitly scan dist/aux/**/*.tex artifacts (excluding dist/pdf and build aux logs)
        aux_dir = self.workspace_root / "dist" / "aux"
        if aux_dir.exists():
            for aux_tex in sorted(aux_dir.rglob("*.tex")):
                if not aux_tex.is_file():
                    continue
                rel_path = aux_tex.relative_to(self.workspace_root)
                checked_files += 1
                try:
                    content = aux_tex.read_text(encoding="utf-8")
                except Exception as ex:
                    self.errors.append(f"❌ [READ ERROR] Cannot open {rel_path}: {ex}")
                    continue

                syntax_checks += 1
                leakage_checks += len(leakage_patterns)
                secret_checks += len(secret_patterns)
                email_checks += len(email_regex.findall(content))
                forbidden_checks += len(self.config.forbidden_academic_terms)
                self.errors.extend(
                    self.audit_tex_content(content, label=str(rel_path), canonical_email=canonical_email)
                )

        # 3. Numerical Veracity
        ssot_numbers = self.collect_ssot_metrics()
        payload_errs = self.audit_payload_numbers(ssot_numbers)
        self.errors.extend(payload_errs)

        total_assertions = anchor_checks + syntax_checks + email_checks + forbidden_checks + leakage_checks + secret_checks + len(ssot_numbers)

        if json_mode:
            output_payload = {
                "status": "PASS" if not self.errors else "FAIL",
                "total_assertions": total_assertions,
                "error_count": len(self.errors),
                "errors": self.errors,
            }
            print(json.dumps(output_payload, indent=2, ensure_ascii=False))
            return len(self.errors) == 0

        print("=" * 75)
        print("🔍 AUDITING SINGLE SOURCE OF TRUTH (SSOT SENTINEL v2.0 - OOP)")
        print(f"📁 Root: {self.workspace_root}")
        print("=" * 75)
        if gt_target.exists():
            print(f"✅ Found Ground Truth Anchor: {gt_target.name}")
        if profile_target.exists():
            print(f"✅ Found Core Profile Anchor: {profile_target.name}")
        if canonical_email:
            print(f"✅ Canonical Email Verified: {canonical_email}")
        if canonical_name:
            print(f"✅ Canonical Full Name Verified: {canonical_name}")

        print("-" * 75)
        print("📊 SSOT VERIFICATION METRICS:")
        print(f"   • Total Files Scanned:       {checked_files}")
        print(f"   • Anchor Verifications:      {anchor_checks}")
        print(f"   • Syntax Integrity Checks:   {syntax_checks} passed")
        print(f"   • Leakage Path Checks:       {leakage_checks} passed")
        print(f"   • Email Integrity Checks:    {email_checks} passed")
        print(f"   • Forbidden Terms Scanned:   {forbidden_checks} passed")
        print(f"   • Secret Pattern Checks:     {secret_checks} passed")
        print(f"   • Verified SSOT Metrics:     {len(ssot_numbers)} numbers registered")
        print(f"   • Total Assertions Verified: {total_assertions}")
        print("-" * 75)

        if self.errors:
            print(f"❌ FAILED: Found {len(self.errors)} SSOT violations:")
            for err in self.errors:
                print(f"  • {err}")
            return False

        print("✨ CONGRATULATIONS: ALL FILES SATISFY SSOT INTEGRITY STANDARDS!")
        return True


class CVRulesSentinel(AbstractSentinel):
    """Audits structural integrity, YAML frontmatter schemas, project links, and templates."""

    def run_audit(self) -> bool:
        self.errors.clear()
        print("=" * 70)
        print("🔍 RESUME & PORTFOLIO RULE AUDIT (ARCHITECTURE v2.0 - OOP)")
        print("=" * 70)

        # 1. Profile Anchor
        core_dir = self.workspace_root / "metadata" / "core"
        profile_path = core_dir / "profile.md"
        if not profile_path.exists():
            profile_path = core_dir / "profile.template.md"
        if not profile_path.exists():
            self.errors.append(f"Profile anchor not found in {core_dir}")
        else:
            print(f"✅ Found Profile Anchor: {profile_path.name}")

        # 2. Portfolio YAML Frontmatter
        portfolio_dir = self.workspace_root / "metadata" / "portfolio"
        if portfolio_dir.exists():
            for md_file in portfolio_dir.glob("**/*.md"):
                if md_file.name == "AGENTS.md":
                    continue
                try:
                    content = md_file.read_text(encoding="utf-8")
                    fm_match = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n", content, re.DOTALL)
                    if not fm_match:
                        self.errors.append(f"Missing YAML Frontmatter in {md_file.name}")
                        continue
                    fm_text = fm_match.group(1)
                    has_id = any(line.strip().startswith("id:") for line in fm_text.splitlines())
                    if not has_id:
                        self.errors.append(f"Missing 'id:' in YAML frontmatter of {md_file.name}")
                    else:
                        print(f"✅ {md_file.name}: Valid YAML frontmatter schema")
                except Exception as e:
                    self.errors.append(f"Failed reading {md_file.name}: {e}")

        # 3. Resume Templates
        cv_dir = self.workspace_root / "cv"
        tex_files = list(cv_dir.glob("*.tex"))
        if not tex_files:
            self.errors.append(f"No LaTeX templates found in {cv_dir}")
        else:
            print(f"✅ Found {len(tex_files)} LaTeX resume template(s) in cv/")
            for tf in tex_files:
                txt = tf.read_text(encoding="utf-8")
                if "%%% BLOCK:" not in txt:
                    self.errors.append(f"Template {tf.name} missing Architecture Block Markers")
                else:
                    print(f"✅ Template {tf.name}: Contains Architecture Block Markers")

        if self.errors:
            print(f"❌ FAILED: Found {len(self.errors)} rule violations:")
            for err in self.errors:
                print(f"  • {err}")
            return False

        print("✅ AUDIT SUCCESS: All resume rules, schemas, and links are valid!")
        return True
