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

from core.config import (
    TemplateConfig,
    resolve_workspace_root,
    resolve_active_profile_root,
    parse_yaml_frontmatter,
)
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

    def __init__(self, workspace_root: Optional[Path] = None, config: Optional[TemplateConfig] = None):
        self.workspace_root = (workspace_root or resolve_workspace_root(SCRIPT_DIR.parent)).resolve()
        self.config = config or TemplateConfig(self.workspace_root / "template.config.json")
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
                meta, body = parse_yaml_frontmatter(content)
                if not meta:
                    continue

                raw_id = meta.get("id")
                if raw_id is None:
                    continue
                entity_id = str(raw_id).strip()
                if not entity_id:
                    continue

                entry_data: Dict[str, Any] = {
                    "id": entity_id,
                    "raw_content": body,
                    "file_path": str(md_file),
                }

                raw_vnums = meta.get("verified_numbers")
                if isinstance(raw_vnums, list):
                    entry_data["verified_numbers"] = [str(x) for x in raw_vnums if x is not None]
                elif raw_vnums is not None:
                    entry_data["verified_numbers"] = [str(raw_vnums)]
                else:
                    entry_data["verified_numbers"] = []

                for scalar_key in ("role", "company", "name", "duration", "location"):
                    val = meta.get(scalar_key)
                    if val is not None:
                        entry_data[scalar_key] = str(val)

                raw_tech = meta.get("tech_stack") if meta.get("tech_stack") is not None else meta.get("technologies")
                if isinstance(raw_tech, list):
                    entry_data["tech_stack"] = ", ".join(str(x) for x in raw_tech if x is not None)
                elif raw_tech is not None:
                    entry_data["tech_stack"] = str(raw_tech)

                raw_repo = meta.get("repo_url") if meta.get("repo_url") is not None else meta.get("repository")
                if raw_repo is not None:
                    entry_data["repo_url"] = str(raw_repo)

                registry[entity_id] = entry_data
            except Exception:
                pass

        return registry

    def parse_payload(self, payload_dict: Dict[str, Any]) -> Tuple[List[TailoredBulletSignature], List[Dict[str, Any]], List[Dict[str, Any]], str]:
        """Extract and structure data from tailored payload JSON."""
        all_bullets: List[TailoredBulletSignature] = []
        parsed_experiences: List[Dict[str, Any]] = []
        parsed_projects: List[Dict[str, Any]] = []

        raw_summary = payload_dict.get("summary")
        if raw_summary is None:
            raw_summary = payload_dict.get("professional_summary")
        if raw_summary is None:
            summary = ""
        elif isinstance(raw_summary, str):
            summary = raw_summary
        elif isinstance(raw_summary, (dict, list)):
            summary = json.dumps(raw_summary, ensure_ascii=False)
        else:
            summary = str(raw_summary)

        def _coerce_bullet_text(b_item: Any) -> str:
            raw_t = b_item.get("text", "") if isinstance(b_item, dict) else b_item
            if raw_t is None:
                return ""
            if isinstance(raw_t, str):
                return raw_t
            if isinstance(raw_t, (dict, list)):
                return json.dumps(raw_t, ensure_ascii=False)
            return str(raw_t)

        for exp in payload_dict.get("experiences", []):
            if not isinstance(exp, dict):
                continue
            exp_bullets = []
            exp_entity_id = str(exp.get("entity_id") or exp.get("id") or "")
            for b in exp.get("bullets", []):
                b_dict = b if isinstance(b, dict) else {}
                bullet_source_id = str(b_dict.get("source_entity_id") or exp_entity_id)
                bullet_obj = TailoredBulletSignature(
                    id=str(b_dict.get("id", "b_anon")) if isinstance(b, dict) else "b_anon",
                    source_entity_id=bullet_source_id,
                    raw_text=_coerce_bullet_text(b),
                    keywords=b_dict.get("keywords", []) if isinstance(b, dict) else [],
                )
                exp_bullets.append(bullet_obj)
                all_bullets.append(bullet_obj)

            parsed_experiences.append({
                "company": str(exp.get("company", "[COMPANY]")) if exp.get("company") is not None else "[COMPANY]",
                "role": str(exp.get("role", "[ROLE]")) if exp.get("role") is not None else "[ROLE]",
                "duration": str(exp.get("duration", "[DURATION]")) if exp.get("duration") is not None else "[DURATION]",
                "location": str(exp.get("location", "[LOCATION]")) if exp.get("location") is not None else "[LOCATION]",
                "bullets": exp_bullets,
            })

        for proj in payload_dict.get("projects", []):
            if not isinstance(proj, dict):
                continue
            proj_bullets = []
            proj_entity_id = str(proj.get("entity_id") or proj.get("id") or "")
            for b in proj.get("bullets", []):
                b_dict = b if isinstance(b, dict) else {}
                bullet_source_id = str(b_dict.get("source_entity_id") or proj_entity_id)
                bullet_obj = TailoredBulletSignature(
                    id=str(b_dict.get("id", "b_anon")) if isinstance(b, dict) else "b_anon",
                    source_entity_id=bullet_source_id,
                    raw_text=_coerce_bullet_text(b),
                    keywords=b_dict.get("keywords", []) if isinstance(b, dict) else [],
                )
                proj_bullets.append(bullet_obj)
                all_bullets.append(bullet_obj)

            raw_tech = proj.get("tech_stack", "[TECH_STACK]")
            if isinstance(raw_tech, list):
                tech_str = ", ".join(str(x) for x in raw_tech if x is not None)
            elif raw_tech is None:
                tech_str = "[TECH_STACK]"
            else:
                tech_str = str(raw_tech)

            raw_repo = proj.get("repo_url") if proj.get("repo_url") is not None else proj.get("repository", "")
            parsed_projects.append({
                "name": str(proj.get("name", "[PROJECT_NAME]")) if proj.get("name") is not None else "[PROJECT_NAME]",
                "tech_stack": tech_str,
                "repo_url": str(raw_repo) if raw_repo is not None else "",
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
            registry = ssot_registry if ssot_registry is not None else self.load_ssot_portfolio_registry()
            exps: Dict[str, Dict[str, Any]] = {}
            projs: Dict[str, Dict[str, Any]] = {}

            for b in payload.get("tailored_bullets", []):
                b_dict = b if isinstance(b, dict) else {"text": str(b)}
                eid = str(b_dict.get("source_entity_id", ""))
                meta = registry.get(eid, {})
                if eid.startswith("proj") or "tech_stack" in meta:
                    if eid not in projs:
                        raw_tech = meta.get("tech_stack", "")
                        tech_val = ", ".join(str(x) for x in raw_tech) if isinstance(raw_tech, list) else str(raw_tech or "")
                        projs[eid] = {
                            "name": str(meta.get("name", eid)),
                            "tech_stack": tech_val,
                            "repo_url": str(meta.get("repo_url") or meta.get("repository") or ""),
                            "entity_id": eid,
                            "bullets": [],
                        }
                    projs[eid]["bullets"].append(b_dict)
                else:
                    if eid not in exps:
                        exps[eid] = {
                            "company": str(meta.get("company", eid)),
                            "role": str(meta.get("role", "")),
                            "duration": str(meta.get("duration", "")),
                            "location": str(meta.get("location", "")),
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

    def _collect_summary_ssot_numbers(self, ssot_registry: Dict[str, Dict[str, Any]]) -> set:
        """Collect all grounded numeric tokens from ssot_registry and metadata/core/."""
        all_ssot_nums = set()
        for entity in ssot_registry.values():
            for v in entity.get("verified_numbers", []):
                if v is not None:
                    v_str = str(v)
                    all_ssot_nums.add(v_str)
                    all_ssot_nums.update(DeterministicGuardrailEvaluator.extract_numeric_tokens(v_str))
            raw_content = entity.get("raw_content", "")
            if raw_content:
                all_ssot_nums.update(
                    DeterministicGuardrailEvaluator.extract_clean_metrics_from_content(str(raw_content))
                )

        core_dir = self.workspace_root / "metadata" / "core"
        if core_dir.exists():
            for md_file in core_dir.glob("*.md"):
                if md_file.name == "AGENTS.md":
                    continue
                try:
                    raw = md_file.read_text(encoding="utf-8")
                    _, body = parse_yaml_frontmatter(raw)
                    all_ssot_nums.update(
                        DeterministicGuardrailEvaluator.extract_numeric_tokens(body or raw)
                    )
                except Exception:
                    pass

        return {n for n in all_ssot_nums if not n.startswith("[")}

    def _check_text_safety(self, text: str, context_label: str) -> List[str]:
        """Validate a text field for forbidden academic terms, local path leakage, and secrets."""
        errs: List[str] = []
        if not text:
            return errs
        for term, reason in self.config.forbidden_academic_terms:
            if term in text:
                errs.append(f"[ERR_FORBIDDEN_TERM - {context_label}] Found forbidden term '{term}' ({reason}).")
        for lp in self.config.leakage_patterns:
            if re.search(lp, text):
                errs.append(f"[ERR_LOCAL_PATH_LEAKAGE - {context_label}] Matches prohibited path pattern '{lp}'.")
        for sp in self.config.secret_patterns:
            if re.search(sp, text):
                errs.append(f"[ERR_SECRET_LEAKAGE - {context_label}] Matches prohibited secret pattern '{sp}'.")
        return errs

    def render_latex_template(
        self,
        template_content: str,
        payload_data: Dict[str, Any],
        ssot_registry: Dict[str, Dict[str, Any]],
    ) -> Tuple[bool, str, List[str]]:
        """Validate payload grounding, summary veracity, text safety, and substitute blocks into LaTeX."""
        has_tailored_bullets = "tailored_bullets" in payload_data
        has_structured_sections = "experiences" in payload_data or "projects" in payload_data

        working_payload = payload_data
        if has_tailored_bullets and not has_structured_sections:
            working_payload = self.normalize_payload(payload_data, ssot_registry)

        all_bullets, experiences, projects, summary = self.parse_payload(working_payload)

        # 1. Assert Complete & Grounded via Guardrails per entry
        all_errors: List[str] = []
        for exp in experiences:
            _, errs = self.guardrail.verify_groundedness(exp["bullets"], ssot_registry)
            all_errors.extend(errs)
        for proj in projects:
            _, errs = self.guardrail.verify_groundedness(proj["bullets"], ssot_registry)
            all_errors.extend(errs)

        # Also validate tailored_bullets when supplied alongside experiences/projects
        if has_tailored_bullets and has_structured_sections:
            tb_raw = working_payload.get("tailored_bullets", [])
            if isinstance(tb_raw, list) and tb_raw:
                tb_sigs = []
                for idx, b in enumerate(tb_raw, start=1):
                    b_dict = b if isinstance(b, dict) else {}
                    raw_tb_text = b_dict.get("text", "") if isinstance(b, dict) else b
                    tb_text = (
                        ""
                        if raw_tb_text is None
                        else (
                            raw_tb_text
                            if isinstance(raw_tb_text, str)
                            else (
                                json.dumps(raw_tb_text, ensure_ascii=False)
                                if isinstance(raw_tb_text, (dict, list))
                                else str(raw_tb_text)
                            )
                        )
                    )
                    sig = TailoredBulletSignature(
                        id=str(b_dict.get("id", f"tb_{idx}")),
                        source_entity_id=str(b_dict.get("source_entity_id", "")),
                        raw_text=tb_text,
                        keywords=b_dict.get("keywords", []) if isinstance(b_dict.get("keywords"), list) else [],
                    )
                    tb_sigs.append(sig)
                    all_errors.extend(self._check_text_safety(sig.raw_text, f"tailored_bullets[{idx}]"))
                _, tb_errs = self.guardrail.verify_groundedness(tb_sigs, ssot_registry)
                all_errors.extend(tb_errs)

        # 1b. Validate summary / professional_summary numeric grounding and safety
        summary_candidates: List[Tuple[str, str]] = []
        for key in ("summary", "professional_summary"):
            val = working_payload.get(key)
            if val is None:
                continue
            val_str = (
                val
                if isinstance(val, str)
                else (json.dumps(val, ensure_ascii=False) if isinstance(val, (dict, list)) else str(val))
            )
            if val_str.strip():
                summary_candidates.append((key, val_str))

        if summary_candidates:
            all_ssot_nums = self._collect_summary_ssot_numbers(ssot_registry)
            for s_key, s_val in summary_candidates:
                gen_nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(s_val)
                clean_summary_nums = {n for n in gen_nums if not n.startswith("[")}
                hallucinated = clean_summary_nums - all_ssot_nums
                if hallucinated:
                    all_errors.append(
                        f"[ERR_HALLUCINATED_NUMERIC - Summary] Detected unverified numbers "
                        f"{sorted(hallucinated)} in '{s_key}'."
                    )
                all_errors.extend(self._check_text_safety(s_val, s_key))

        # 1c. Validate top-level & entry metadata + all bullet texts for forbidden terms, leakage, and secrets
        for top_key in ("company", "target_role"):
            val = working_payload.get(top_key)
            if val is not None:
                all_errors.extend(self._check_text_safety(str(val), top_key))

        for idx, exp in enumerate(experiences):
            for mk in ("company", "role", "duration", "location"):
                all_errors.extend(self._check_text_safety(str(exp.get(mk, "")), f"experiences[{idx}].{mk}"))
            for b_idx, b in enumerate(exp["bullets"]):
                all_errors.extend(self._check_text_safety(b.raw_text, f"experiences[{idx}].bullets[{b_idx}]"))

        for idx, proj in enumerate(projects):
            for mk in ("name", "tech_stack", "repo_url"):
                all_errors.extend(self._check_text_safety(str(proj.get(mk, "")), f"projects[{idx}].{mk}"))
            for b_idx, b in enumerate(proj["bullets"]):
                all_errors.extend(self._check_text_safety(b.raw_text, f"projects[{idx}].bullets[{b_idx}]"))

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

    ws_root = resolve_workspace_root(SCRIPT_DIR.parent)
    active_root = resolve_active_profile_root(ws_root)
    config = TemplateConfig(ws_root / "template.config.json")
    engine = TailorEngine(active_root, config=config)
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
        template_path = active_root / "cv" / "Harvard_Master_Resume.tex"
        if not template_path.exists():
            template_path = active_root / "cv" / "Harvard_Master_Resume.template.tex"

    if not template_path.exists():
        sys.stderr.write(f"❌ Error: Template LaTeX file not found at {template_path}\n")
        return 1

    template_content = template_path.read_text(encoding="utf-8")
    normalized_payload = engine.normalize_payload(payload_data, ssot_registry)
    is_valid, rendered_latex, errors = engine.render_latex_template(template_content, normalized_payload, ssot_registry)

    if not is_valid:
        sys.stderr.write("❌ HARD ASSERTION FAILED — Structured errors for AI Agent Refine loop:\n")
        for err in errors:
            sys.stderr.write(f"  • {err}\n")
        return 1

    if args.validate_only:
        print("✅ Payload is 100% grounded and compliant with SSOT constraints.")
        return 0

    output_path = args.output or (ws_root / "dist" / "aux" / f"{template_path.stem}_tailored.tex")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered_latex, encoding="utf-8")
    print(f"✅ Rendered LaTeX written safely to {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
