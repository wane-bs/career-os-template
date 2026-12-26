#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Tailoring Harness for CareerOS v2.0 (OOP Architecture)
Integrates LaTeXSafeAdapter and DeterministicGuardrailEvaluator to render
Harvard LaTeX resumes with complete numerical veracity and SSOT grounding.
"""

import sys
import re
import json
import argparse
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, List, Tuple, Any, Optional, Union

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from core.config import TemplateConfig, resolve_workspace_root
from core.latex_adapter import LaTeXSafeAdapter
from core.guardrails import DeterministicGuardrailEvaluator

WORKSPACE_ROOT = resolve_workspace_root(SCRIPT_DIR.parent)


@dataclass
class TailoredBulletSignature:
    """Represents a single verified, tailored bullet point."""
    id: str
    source_entity_id: str
    raw_text: str
    keywords: List[str]


class TailorEngine:
    """Orchestrates payload validation, SSOT grounding, and LaTeX block replacement."""

    def __init__(self, workspace_root: Path, config: Optional[TemplateConfig] = None):
        self.workspace_root = workspace_root
        self.config = config or TemplateConfig(workspace_root / "template.config.json")
        self.guardrail = DeterministicGuardrailEvaluator(self.config)

    def load_ssot_portfolio_registry(self) -> Dict[str, Dict[str, Any]]:
        """Scan metadata/portfolio/ for YAML Frontmatter and construct SSOT registry."""
        registry: Dict[str, Dict[str, Any]] = {}
        portfolio_dir = self.workspace_root / "metadata" / "portfolio"

        if not portfolio_dir.exists():
            return registry

        for md_file in portfolio_dir.glob("**/*.md"):
            if md_file.name == "AGENTS.md":
                continue
            try:
                content = md_file.read_text(encoding="utf-8")
                fm_match = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n(.*)$", content, re.DOTALL)
                if not fm_match:
                    continue

                fm_text, body = fm_match.groups()
                entry_data: Dict[str, Any] = {"raw_content": body, "file_path": str(md_file)}

                for line in fm_text.splitlines():
                    if line.startswith("id:"):
                        entry_data["id"] = line.split(":", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("verified_numbers:"):
                        raw_nums = re.findall(r'["\']([^"\']+)["\']', line)
                        entry_data["verified_numbers"] = raw_nums
                    elif line.startswith("role:"):
                        entry_data["role"] = line.split(":", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("company:"):
                        entry_data["company"] = line.split(":", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("name:"):
                        entry_data["name"] = line.split(":", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("tech_stack:"):
                        entry_data["tech_stack"] = line.split(":", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("repo_url:"):
                        entry_data["repo_url"] = line.split(":", 1)[1].strip().strip('"').strip("'")

                entity_id = entry_data.get("id")
                if entity_id:
                    registry[entity_id] = entry_data
            except Exception:
                pass

        return registry

    def parse_payload(self, payload_dict: Dict[str, Any]) -> Tuple[List[TailoredBulletSignature], List[Dict[str, Any]], List[Dict[str, Any]], str]:
        """Extract and structure data from tailored payload JSON."""
        all_bullets: List[TailoredBulletSignature] = []
        parsed_experiences: List[Dict[str, Any]] = []
        parsed_projects: List[Dict[str, Any]] = []

        summary = payload_dict.get("summary") or payload_dict.get("professional_summary", "")

        for exp in payload_dict.get("experiences", []):
            exp_bullets = []
            exp_entity_id = exp.get("entity_id") or exp.get("id", "")
            for b in exp.get("bullets", []):
                b_dict = b if isinstance(b, dict) else {}
                bullet_source_id = b_dict.get("source_entity_id") or exp_entity_id
                bullet_obj = TailoredBulletSignature(
                    id=b_dict.get("id", "b_anon") if isinstance(b, dict) else "b_anon",
                    source_entity_id=bullet_source_id,
                    raw_text=b_dict.get("text", "") if isinstance(b, dict) else str(b),
                    keywords=b_dict.get("keywords", []) if isinstance(b, dict) else [],
                )
                exp_bullets.append(bullet_obj)
                all_bullets.append(bullet_obj)

            parsed_experiences.append({
                "company": exp.get("company", "[COMPANY]"),
                "role": exp.get("role", "[ROLE]"),
                "duration": exp.get("duration", "[DURATION]"),
                "location": exp.get("location", "[LOCATION]"),
                "bullets": exp_bullets,
            })

        for proj in payload_dict.get("projects", []):
            proj_bullets = []
            proj_entity_id = proj.get("entity_id") or proj.get("id", "")
            for b in proj.get("bullets", []):
                b_dict = b if isinstance(b, dict) else {}
                bullet_source_id = b_dict.get("source_entity_id") or proj_entity_id
                bullet_obj = TailoredBulletSignature(
                    id=b_dict.get("id", "b_anon") if isinstance(b, dict) else "b_anon",
                    source_entity_id=bullet_source_id,
                    raw_text=b_dict.get("text", "") if isinstance(b, dict) else str(b),
                    keywords=b_dict.get("keywords", []) if isinstance(b, dict) else [],
                )
                proj_bullets.append(bullet_obj)
                all_bullets.append(bullet_obj)

            parsed_projects.append({
                "name": proj.get("name", "[PROJECT_NAME]"),
                "tech_stack": proj.get("tech_stack", "[TECH_STACK]"),
                "repo_url": proj.get("repo_url") or proj.get("repository", ""),
                "bullets": proj_bullets,
            })

        return (all_bullets, parsed_experiences, parsed_projects, summary)

    def normalize_payload(
        self,
        payload_data: Union[str, Dict[str, Any]],
        ssot_registry: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Normalizes various payload formats (e.g. tailored_bullets array) into canonical experiences/projects."""
        payload: Dict[str, Any] = (
            json.loads(payload_data) if isinstance(payload_data, str) else dict(payload_data)
        )
        if "experiences" in payload or "projects" in payload:
            return payload

        if "tailored_bullets" in payload:
            registry = ssot_registry or self.load_ssot_portfolio_registry()
            exps: Dict[str, Dict[str, Any]] = {}
            projs: Dict[str, Dict[str, Any]] = {}

            for b in payload.get("tailored_bullets", []):
                b_dict = b if isinstance(b, dict) else {}
                eid = b_dict.get("source_entity_id", "")
                meta = registry.get(eid, {})
                if eid.startswith("proj") or "tech_stack" in meta:
                    if eid not in projs:
                        projs[eid] = {
                            "name": meta.get("name", eid),
                            "tech_stack": meta.get("tech_stack", ""),
                            "repo_url": meta.get("repo_url", ""),
                            "entity_id": eid,
                            "bullets": [],
                        }
                    projs[eid]["bullets"].append(b_dict)
                else:
                    if eid not in exps:
                        exps[eid] = {
                            "company": meta.get("company", eid),
                            "role": meta.get("role", ""),
                            "duration": meta.get("duration", ""),
                            "location": meta.get("location", ""),
                            "entity_id": eid,
                            "bullets": [],
                        }
                    exps[eid]["bullets"].append(b_dict)

            payload["experiences"] = list(exps.values())
            payload["projects"] = list(projs.values())

        return payload

    def tailor_latex_template(
        self,
        template_input: Union[Path, str],
        payload_data: Union[str, Dict[str, Any]],
        ssot_registry: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Tuple[bool, str, List[str]]:
        """Convenience method combining registry loading, payload normalization, and LaTeX rendering."""
        reg = ssot_registry if ssot_registry is not None else self.load_ssot_portfolio_registry()

        if isinstance(template_input, Path):
            template_content = template_input.read_text(encoding="utf-8")
        elif isinstance(template_input, str) and "\n" not in template_input and Path(template_input).exists():
            template_content = Path(template_input).read_text(encoding="utf-8")
        else:
            template_content = str(template_input)

        normalized = self.normalize_payload(payload_data, reg)
        return self.render_latex_template(template_content, normalized, reg)

    def render_latex_template(
        self,
        template_content: str,
        payload_data: Dict[str, Any],
        ssot_registry: Dict[str, Dict[str, Any]],
    ) -> Tuple[bool, str, List[str]]:
        """Validate payload grounding and substitute blocks into LaTeX."""
        all_bullets, experiences, projects, summary = self.parse_payload(payload_data)

        # 1. Assert Complete & Grounded via Guardrails per entry
        all_errors: List[str] = []
        for exp in experiences:
            _, errs = self.guardrail.verify_groundedness(exp["bullets"], ssot_registry)
            all_errors.extend(errs)
        for proj in projects:
            _, errs = self.guardrail.verify_groundedness(proj["bullets"], ssot_registry)
            all_errors.extend(errs)

        rendered_tex = template_content

        # 2. Substitute Summary Block
        if summary:
            safe_summary = LaTeXSafeAdapter.escape_latex(summary)
            pattern = re.compile(
                r"%%% BLOCK:PROFESSIONAL_SUMMARY %%%(.*?)%%% END_BLOCK:PROFESSIONAL_SUMMARY %%%",
                re.DOTALL,
            )
            if pattern.search(rendered_tex):
                repl_summary = f"%%% BLOCK:PROFESSIONAL_SUMMARY %%%\n{safe_summary}\n%%% END_BLOCK:PROFESSIONAL_SUMMARY %%%"
                rendered_tex = pattern.sub(lambda _: repl_summary, rendered_tex)

        # 3. Substitute Experience Block
        if experiences:
            exp_blocks = [
                LaTeXSafeAdapter.format_experience_item(
                    exp["company"], exp["role"], exp["duration"], exp["location"], exp["bullets"]
                )
                for exp in experiences
            ]
            exp_combined = "\n\\vspace{2pt}\n".join(exp_blocks)
            pattern = re.compile(
                r"%%% BLOCK:EXPERIENCE_ITEMS %%%(.*?)%%% END_BLOCK:EXPERIENCE_ITEMS %%%",
                re.DOTALL,
            )
            if pattern.search(rendered_tex):
                repl_exp = f"%%% BLOCK:EXPERIENCE_ITEMS %%%\n{exp_combined}\n%%% END_BLOCK:EXPERIENCE_ITEMS %%%"
                rendered_tex = pattern.sub(lambda _: repl_exp, rendered_tex)

        # 4. Substitute Project Block
        if projects:
            proj_blocks = [
                LaTeXSafeAdapter.format_project_item(
                    proj["name"], proj["tech_stack"], proj["repo_url"], proj["bullets"]
                )
                for proj in projects
            ]
            proj_combined = "\n\\vspace{2pt}\n".join(proj_blocks)
            pattern = re.compile(
                r"%%% BLOCK:PROJECT_ITEMS %%%(.*?)%%% END_BLOCK:PROJECT_ITEMS %%%",
                re.DOTALL,
            )
            if pattern.search(rendered_tex):
                repl_proj = f"%%% BLOCK:PROJECT_ITEMS %%%\n{proj_combined}\n%%% END_BLOCK:PROJECT_ITEMS %%%"
                rendered_tex = pattern.sub(lambda _: repl_proj, rendered_tex)

        return (len(all_errors) == 0, rendered_tex, all_errors)


def run_self_test() -> int:
    """Execute built-in self-test verifying Adapter and Guardrail behavior."""
    print("=" * 70)
    print("🧪 RUNNING TAILOR PIPELINE DETERMINISTIC SELF-TEST (OOP)")
    print("=" * 70)

    # 1. LaTeX Escape Test (including # and %)
    raw_str = "Engineered ETL pipeline & saved 45% latency in C# & R&D {production}."
    escaped = LaTeXSafeAdapter.escape_latex(raw_str)
    expected_contains = [r"\&", r"\%", r"\#", r"\{production\}"]
    for ec in expected_contains:
        assert ec in escaped, f"Escape test failed: missing {ec} in {escaped}"
    print("✅ 1. LaTeXSafeAdapter escape test: PASSED")

    # 1.1 URL Escape Test
    test_url = "https://github.com/user/repo#section%20data"
    escaped_url = LaTeXSafeAdapter.escape_url(test_url)
    assert r"\#" in escaped_url and r"\%" in escaped_url
    print("✅ 1.1 LaTeXSafeAdapter URL escape test: PASSED")

    # 2. Guardrail Number Grounding Test
    config = TemplateConfig()
    guardrail = DeterministicGuardrailEvaluator(config)
    dummy_registry = {
        "exp_01": {
            "verified_numbers": ["45%", "12 hours", "15"],
            "raw_content": "- 1. Engineered pipeline with 0 audit errors across enterprise systems.",
        }
    }

    valid_bullet = TailoredBulletSignature(
        id="b1",
        source_entity_id="exp_01",
        raw_text="Engineered pipeline reducing latency by 45% across 15 accounts.",
        keywords=["pipeline"],
    )
    is_valid, errs = guardrail.verify_groundedness([valid_bullet], dummy_registry)
    assert is_valid and len(errs) == 0, f"Expected valid grounding, got errors: {errs}"
    print("✅ 2. DeterministicGuardrailEvaluator valid grounding check: PASSED")

    # 3. Hallucination Rejection Test
    hallucinated_bullet = TailoredBulletSignature(
        id="b2",
        source_entity_id="exp_01",
        raw_text="Engineered pipeline reducing latency by 99% saving $500K.",
        keywords=["pipeline"],
    )
    is_valid, errs = guardrail.verify_groundedness([hallucinated_bullet], dummy_registry)
    assert not is_valid and any("ERR_HALLUCINATED_NUMERIC" in e for e in errs)
    print("✅ 3. DeterministicGuardrailEvaluator hallucination rejection check: PASSED")

    # 4. Length Constraint Test
    long_bullet = TailoredBulletSignature(
        id="b3",
        source_entity_id="exp_01",
        raw_text="A" * 165,
        keywords=[],
    )
    is_valid, errs = guardrail.verify_groundedness([long_bullet], dummy_registry)
    assert not is_valid and any("ERR_RULE_OVERLENGTH" in e for e in errs)
    print("✅ 4. DeterministicGuardrailEvaluator length threshold check: PASSED")

    print("\n✨ ALL TAILOR PIPELINE TESTS PASSED SUCCESSFULLY!")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic Tailoring Harness for CareerOS v2.0 (OOP)")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic harness unit tests")
    parser.add_argument("--payload", type=Path, help="Path to tailored_payload.json")
    parser.add_argument("--template", type=Path, help="Path to Harvard LaTeX template file")
    parser.add_argument("--output", type=Path, help="Output path for rendered LaTeX file")
    parser.add_argument("--validate-only", action="store_true", help="Validate payload against SSOT without rendering")

    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    if not args.payload:
        parser.print_help()
        return 1

    engine = TailorEngine(WORKSPACE_ROOT)
    ssot_registry = engine.load_ssot_portfolio_registry()

    if not args.payload.exists():
        sys.stderr.write(f"❌ Error: Payload file not found at {args.payload}\n")
        return 1

    try:
        payload_data = json.loads(args.payload.read_text(encoding="utf-8"))
    except Exception as e:
        sys.stderr.write(f"❌ Error parsing payload JSON: {e}\n")
        return 1

    # Invert priority: use active master resume before falling back to template
    if args.template:
        template_path = args.template
    else:
        template_path = WORKSPACE_ROOT / "cv" / "Harvard_Master_Resume.tex"
        if not template_path.exists():
            template_path = WORKSPACE_ROOT / "cv" / "Harvard_Master_Resume.template.tex"

    if not template_path.exists():
        sys.stderr.write(f"❌ Error: Template LaTeX file not found at {template_path}\n")
        return 1

    template_content = template_path.read_text(encoding="utf-8")
    is_valid, rendered_latex, errors = engine.render_latex_template(template_content, payload_data, ssot_registry)

    if not is_valid:
        sys.stderr.write("❌ HARD ASSERTION FAILED — Structured errors for AI Agent Refine loop:\n")
        for err in errors:
            sys.stderr.write(f"  • {err}\n")
        return 1

    if args.validate_only:
        print("✅ Payload is 100% grounded and compliant with SSOT constraints.")
        return 0

    output_path = args.output or (WORKSPACE_ROOT / "dist" / "aux" / f"{template_path.stem}_tailored.tex")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered_latex, encoding="utf-8")
    print(f"✅ Rendered LaTeX written safely to {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
