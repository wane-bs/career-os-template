#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
One-Click Project Initializer & Bootstrap Sentinel (CareerOS Architecture v2.0 - OOP)
Scans repository for *.template.* files, substitutes candidate configuration
tokens using TemplateConfig, and generates active production files (*.md, *.tex) in one pass.
Supports dynamic CLI flags and custom template.config.json.
"""

import sys
import argparse
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple, Optional

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_ROOT / "scripts"))

from core.config import TemplateConfig


class BootstrapEngine:
    """Manages project instantiation, token substitution, and post-bootstrap sentinel runs."""

    def __init__(self, workspace_root: Path, config: Optional[TemplateConfig] = None):
        self.workspace_root = workspace_root
        self.config = config or TemplateConfig(workspace_root / "template.config.json")

    def find_template_files(self) -> List[Path]:
        """Find all files matching *.template.* in workspace."""
        template_files = []
        for p in self.workspace_root.glob("**/*"):
            if p.is_file() and ".template." in p.name:
                if any(part in p.parts for part in ["dist", ".git", "__pycache__"]):
                    continue
                template_files.append(p)
        return sorted(template_files)

    @staticmethod
    def compute_target_path(template_path: Path) -> Path:
        """Compute active filename by removing .template from filename."""
        new_name = template_path.name.replace(".template", "")
        return template_path.parent / new_name

    def instantiate_templates(
        self,
        token_overrides: Optional[Dict[str, str]] = None,
        dry_run: bool = False,
        force: bool = False,
    ) -> List[Tuple[Path, Path, int]]:
        """Instantiate template files by substituting tokens."""
        template_files = self.find_template_files()
        results = []

        for tmpl_path in template_files:
            target_path = self.compute_target_path(tmpl_path)
            content = tmpl_path.read_text(encoding="utf-8")
            replaced = self.config.substitute_tokens(content, overrides=token_overrides)

            # Count unreplaced placeholders (tokens matching [UPPERCASE_SNAKE])
            unreplaced_matches = re.findall(r"\[[A-Z0-9_]{3,}\]", replaced)
            unreplaced_count = len(unreplaced_matches)

            results.append((tmpl_path, target_path, unreplaced_count))

            if not dry_run:
                if target_path.exists() and not force:
                    continue
                target_path.write_text(replaced, encoding="utf-8")

        return results

    def run_sentinels(self) -> bool:
        """Execute post-bootstrap validation suite."""
        print("\n" + "=" * 70)
        print("🛡️ RUNNING POST-BOOTSTRAP SENTINEL SUITE")
        print("=" * 70)

        ssot_script = self.workspace_root / "scripts" / "validate_ssot.py"
        res1 = subprocess.run([sys.executable, str(ssot_script)], cwd=str(self.workspace_root))
        if res1.returncode != 0:
            print("❌ Post-bootstrap SSOT validation failed!")
            return False

        rules_script = self.workspace_root / "scripts" / "validate_cv_rules.py"
        res2 = subprocess.run([sys.executable, str(rules_script)], cwd=str(self.workspace_root))
        if res2.returncode != 0:
            print("❌ Post-bootstrap CV rules validation failed!")
            return False

        print("\n✨ BOOTSTRAP SUCCEEDED: Repository is fully initialized and all Sentinels passed!")
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description="CareerOS One-Click Initializer & Bootstrap Harness v2.0 (OOP)")
    parser.add_argument("--dry-run", action="store_true", help="Simulate instantiation without writing files")
    parser.add_argument("--force", action="store_true", help="Overwrite existing destination files")
    parser.add_argument("--config", type=Path, help="Path to custom template.config.json")

    # Dynamic CLI token overrides
    parser.add_argument("--name", type=str, help="Candidate Legal Name")
    parser.add_argument("--email", type=str, help="Canonical Professional Email")
    parser.add_argument("--phone", type=str, help="Phone Number")
    parser.add_argument("--role", type=str, help="Target Career Role")
    parser.add_argument("--university", type=str, help="University Name")
    parser.add_argument("--major", type=str, help="Degree Major")
    parser.add_argument("--grad-date", type=str, help="Expected Graduation Date")
    parser.add_argument("--grad-status", type=str, help="Graduation Status (e.g. Final-Year Student)")
    parser.add_argument("--location", type=str, help="Location (e.g. New York, NY)")
    parser.add_argument("--gpa", type=str, help="Official GPA")
    parser.add_argument("--github", type=str, help="GitHub Username")
    parser.add_argument("--linkedin", type=str, help="LinkedIn URL")
    parser.add_argument("--portfolio", type=str, help="Portfolio URL")

    args = parser.parse_args()

    config = TemplateConfig(args.config) if args.config else TemplateConfig()
    engine = BootstrapEngine(WORKSPACE_ROOT, config=config)

    overrides = {}
    if args.name: overrides["[CANDIDATE_NAME]"] = args.name
    if args.email: overrides["[CONTACT_EMAIL]"] = args.email
    if args.phone: overrides["[PHONE_NUMBER]"] = args.phone
    if args.role: overrides["[TARGET_ROLE]"] = args.role
    if args.university: overrides["[UNIVERSITY_NAME]"] = args.university
    if args.major: overrides["[DEGREE_MAJOR]"] = args.major
    if args.grad_date: overrides["[EXPECTED_GRADUATION_DATE]"] = args.grad_date
    if args.grad_status: overrides["[GRADUATION_STATUS]"] = args.grad_status
    if args.location: overrides["[LOCATION]"] = args.location
    if args.gpa: overrides["[GPA]"] = args.gpa
    if args.github: overrides["[GITHUB_USERNAME]"] = args.github
    if args.linkedin: overrides["[LINKEDIN_URL]"] = args.linkedin
    if args.portfolio: overrides["[PORTFOLIO_URL]"] = args.portfolio

    print("=" * 70)
    print("🚀 CAREEROS ONE-CLICK INITIALIZER & BOOTSTRAP HARNESS (OOP v2.0)")
    print("=" * 70)
    print(f"📁 Workspace Root: {WORKSPACE_ROOT}")
    print(f"🔧 Mode: {'SIMULATION (DRY-RUN)' if args.dry_run else 'ACTIVE INSTANTIATION'}")
    print(f"🔄 Token Overrides: {len(overrides)} parameters passed")

    results = engine.instantiate_templates(token_overrides=overrides, dry_run=args.dry_run, force=args.force)

    print("\n📄 TEMPLATE INSTANTIATION SUMMARY:")
    for tmpl_path, target_path, unreplaced in results:
        status_icon = "🧪 [SIMULATED]" if args.dry_run else ("⚠️ [SKIPPED (EXISTS)]" if target_path.exists() and not args.force else "✅ [CREATED]")
        unrep_warn = f" (⚠️ {unreplaced} tokens remaining)" if unreplaced > 0 else ""
        print(f"  {status_icon} {tmpl_path.name} -> {target_path.name}{unrep_warn}")

    if not args.dry_run:
        success = engine.run_sentinels()
        return 0 if success else 1

    return 0


if __name__ == "__main__":
    import re
    from typing import Tuple
    sys.exit(main())
