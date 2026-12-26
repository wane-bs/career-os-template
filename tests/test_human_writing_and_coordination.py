#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Human Writing Skill Compliance, Anti-AI-Slop & Coordinated JD-to-CV Test Suite.
"""

import sys
import json
import shutil
import tempfile
import unittest
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
if str(TEMPLATE_ROOT) not in sys.path:
    sys.path.insert(0, str(TEMPLATE_ROOT))
scripts_dir = TEMPLATE_ROOT / "scripts"
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

from scripts.core.skill_manager import SkillManager
from scripts.core.human_writer import (
    HumanWritingAdapter,
    WritingQualityEvaluator,
    HumanWritingSentinel,
)
from scripts.core.guardrails import DeterministicGuardrailEvaluator
from scripts.core.ssot_normalizer import SSOTNormalizer
from scripts.core.database import CareerOSDatabase
from scripts.tailor_pipeline import TailorEngine
import scripts.one_click_tailor as oct_mod
from scripts.benchmark_suite import BenchmarkSentinel


class TestHumanWritingAndCoordination(unittest.TestCase):
    """Validates writing skills, anti-AI polish, complex JD parsing, and FTS5 hybrid tailoring."""

    def test_curated_writing_skills_loaded_and_pdk_valid(self):
        """Assert copywriting and human-writing are registered as valid core skills."""
        mgr = SkillManager(workspace_dir=TEMPLATE_ROOT)
        skills = {s["name"]: s for s in mgr.list_installed_skills()}
        for name in ("copywriting", "human-writing"):
            self.assertIn(name, skills, f"Expected skill '{name}' to be installed")
            self.assertTrue(skills[name]["is_core"], f"Skill '{name}' must be in CORE_SKILL_NAMES")
            self.assertTrue(
                skills[name]["is_valid"],
                f"Skill '{name}' failed PDK validation: {skills[name]['errors']}",
            )

    def test_human_writing_adapter_scrubs_ai_slop_and_preserves_numbers(self):
        """Assert passive openers, AI-tells, and duplicate verbs are rewritten with 0 numeric drift."""
        adapter = HumanWritingAdapter()
        evaluator = WritingQualityEvaluator()

        noisy = {
            "professional_summary": (
                "Results-oriented engineer with a proven track record of delivering cutting-edge "
                "pipelines seamlessly across 15 systems."
            ),
            "experiences": [
                {
                    "id": "exp_01",
                    "company": "Acme",
                    "bullets": [
                        {
                            "id": "b1",
                            "text": "Responsible for building ETL pipeline cutting latency by 45% across 15 feeds.",
                        },
                        {
                            "id": "b2",
                            "text": "Engineered SQL checks seamlessly eliminating 12 hours of manual close work.",
                        },
                        {
                            "id": "b3",
                            "text": "Engineered synergistic FastAPI API serving 500ms p95 latency.",
                        },
                        {
                            "id": "b4",
                            "text": "Utilized C++ for Monte Carlo pricing over 1000 paths.",
                        },
                    ],
                }
            ],
        }
        before = evaluator.evaluate_payload(noisy)
        polished = adapter.polish_payload(noisy)
        after = evaluator.evaluate_payload(polished)

        self.assertGreater(after["overall_score"], before["overall_score"])
        self.assertEqual(after["ai_tell_count"], 0)
        self.assertEqual(after["weak_opener_count"], 0)
        self.assertEqual(after["duplicate_verb_count"], 0)

        # Numeric tokens identical
        orig_nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(json.dumps(noisy))
        post_nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(json.dumps(polished))
        self.assertEqual(orig_nums, post_nums)

        # All bullets within 160 chars
        for b in polished["experiences"][0]["bullets"]:
            self.assertLessEqual(len(b["text"]), 160)

    def test_grounded_summary_eliminates_boilerplate_cliches(self):
        """Assert compose_grounded_summary emits zero AI clichés and scores >= 90."""
        adapter = HumanWritingAdapter()
        evaluator = WritingQualityEvaluator()
        summary = adapter.compose_grounded_summary(
            role="Quantitative_Analyst",
            hard_skills=["Python", "SQL", "C++"],
            domain_skills=["Monte Carlo", "DCF"],
            deliverables=["Automated ETL pipelines", "Risk dashboards"],
        )
        ev = evaluator.evaluate_text(summary, is_summary=True)
        self.assertEqual(ev["ai_tells_found"], [])
        self.assertGreaterEqual(ev["score"], 90)
        self.assertNotIn("Results-oriented", summary)
        self.assertNotIn("proven track record", summary.lower())

    def test_jd_decoder_matches_cpp_csharp_cicd_and_extracts_deliverables(self):
        """Assert boundary-safe decoder captures C++, C#, .NET, CI/CD, and Part 4 deliverables."""
        jd_text = (
            "Requirements: Python, SQL, C++, C#, .NET, CI/CD, Monte Carlo, DCF, IFRS.\n"
            "- Build automated ETL pipelines for real-time VaR monitoring\n"
            "- Deliver reconciled financial variance dashboards for leadership\n"
        )
        matrix = oct_mod.decode_jd_matrix(jd_text)
        ats_upper = {k.upper() for k in matrix["ats_keywords"]}
        for expected in ("C++", "C#", ".NET", "CI/CD", "MONTE CARLO", "DCF", "IFRS"):
            self.assertIn(expected, ats_upper, f"Missing token '{expected}' in {matrix['ats_keywords']}")
        self.assertTrue(any("ETL pipelines" in d for d in matrix["part4_deliverables"]))

    def test_coordinated_fts5_tailoring_improves_recall_on_ui_saved_entries(self):
        """Assert hybrid FTS5 + full-text matcher outperforms legacy metadata-only keyword matching."""
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td).resolve()
            shutil.copy2(TEMPLATE_ROOT / "template.config.json", ws / "template.config.json")
            shutil.copytree(TEMPLATE_ROOT / "cv", ws / "cv")
            (ws / "metadata" / "core").mkdir(parents=True, exist_ok=True)
            (ws / "metadata" / "portfolio" / "experiences").mkdir(parents=True, exist_ok=True)
            shutil.copy2(
                TEMPLATE_ROOT / "metadata" / "core" / "profile.template.md",
                ws / "metadata" / "core" / "profile.template.md",
            )

            # UI-serialized experience (enrich keywords automatically!)
            exp_md = SSOTNormalizer.serialize_experience({
                "id": "exp_ui_01",
                "company": "QuantFirm",
                "role": "Analyst",
                "duration": "2024 – Present",
                "location": "New York, NY",
                "bullets": [
                    "Organized internal meeting schedules and office notes.",
                    "Engineered Python and Monte Carlo stress pipeline reducing latency by 45%.",
                    "Automated SQL and IFRS reconciliation checks saving 12 hours weekly.",
                    "Maintained documentation templates for 3 internal teams.",
                ],
            })
            (ws / "metadata" / "portfolio" / "experiences" / "exp_ui_01.md").write_text(exp_md, encoding="utf-8")

            # Assert SSOTNormalizer now enriches bullet keywords beyond [company, role]
            self.assertIn("Python", exp_md)
            self.assertIn("Monte Carlo", exp_md)

            db = CareerOSDatabase(workspace_dir=ws)
            db.initialize()
            db.sync_ssot_index()

            # Simulate legacy bullets with ONLY [company, role] keywords
            legacy_exps = [
                {
                    "id": "exp_ui_01",
                    "company": "QuantFirm",
                    "role": "Analyst",
                    "duration": "2024 – Present",
                    "location": "New York, NY",
                    "bullet_pool": [
                        {"id": "b1", "text": "Organized internal meeting schedules and office notes.", "keywords": ["QuantFirm", "Analyst"]},
                        {"id": "b2", "text": "Engineered Python and Monte Carlo stress pipeline reducing latency by 45%.", "keywords": ["QuantFirm", "Analyst"]},
                        {"id": "b3", "text": "Automated SQL and IFRS reconciliation checks saving 12 hours weekly.", "keywords": ["QuantFirm", "Analyst"]},
                        {"id": "b4", "text": "Maintained documentation templates for 3 internal teams.", "keywords": ["QuantFirm", "Analyst"]},
                    ],
                }
            ]
            jd_matrix = oct_mod.decode_jd_matrix(
                "Need Python, SQL, Monte Carlo, IFRS reconciliation pipelines."
            )
            payload = oct_mod.generate_tailored_payload(
                "TargetCo",
                "Quant Analyst",
                jd_matrix,
                legacy_exps,
                [],
                workspace_dir=ws,
            )
            top_texts = " ".join(b["text"] for b in payload["experiences"][0]["bullets"][:2])
            self.assertIn("Monte Carlo", top_texts)
            self.assertIn("IFRS", top_texts)

            # Verify TailorEngine grounding passes
            engine = TailorEngine(ws)
            ok, _, errs = engine.tailor_latex_template(ws / "cv" / "Harvard_Master_Resume.template.tex", payload)
            self.assertTrue(ok, f"TailorEngine grounding failed: {errs}")

    def test_benchmark_suite_quick_mode(self):
        """Assert BenchmarkSentinel runs cleanly in quick mode and emits all 5 axes."""
        sentinel = BenchmarkSentinel(TEMPLATE_ROOT, quick=True)
        self.assertTrue(sentinel.run_audit(json_mode=False))
        self.assertEqual(len(sentinel.results["scales"]), 1)
        w = sentinel.results["axis5_human_writing"]
        self.assertEqual(w["after_ai_tells"], 0)
        self.assertEqual(w["numeric_fidelity_pct"], 100.0)


if __name__ == "__main__":
    unittest.main()
