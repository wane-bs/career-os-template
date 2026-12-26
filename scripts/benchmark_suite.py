#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Empirical Multi-Scale Performance Benchmark Suite (CareerOS Architecture v2.2 - OOP).

Measures 5 operational axes inside isolated temporary workspaces (never touches user metadata/):
1. Dossier Self-Organization & Management (Flat-File O(N) scan vs SQLite Keyset + O(1) Profile Switch).
2. SSOT Update & Sync (Full-Zip Backup + Full Scan vs Incremental Hash SQLite Sync).
3. JD Parsing & 4-Part Matrix Decoding (DOM pruning + precompiled regex + complex tokens).
4. Coordinated JD-to-CV Tailoring & Ranking (Legacy frontmatter-only vs Hybrid FTS5 + Full-Text + TailorEngine).
5. Human Writing & Anti-AI-Slop Optimization (Before/After score, AI-tells remaining, numeric fidelity, latency).
"""

import re
import sys
import json
import time
import shutil
import argparse
import tempfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))
SCRIPT_DIR = WORKSPACE_ROOT / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from core.database import CareerOSDatabase
from core.campaign_tracker import CampaignTrackerEngine
from core.backup_manager import WorkspaceBackupManager
from core.sentinels import SSOTSentinel, AbstractSentinel
from core.guardrails import DeterministicGuardrailEvaluator
from core.human_writer import HumanWritingAdapter, WritingQualityEvaluator
from tailor_pipeline import TailorEngine
import one_click_tailor as oct_mod


# =============================================================================
# LAYER 1: BenchmarkConfig
# =============================================================================

class BenchmarkConfig:
    """Centralizes benchmark scales, synthetic HTML JDs, and noisy AI bullet inputs."""

    DEFAULT_SCALES: Tuple[Tuple[str, int], ...] = (
        ("S", 10),
        ("M", 50),
        ("L", 200),
    )
    QUICK_SCALES: Tuple[Tuple[str, int], ...] = (
        ("QUICK", 6),
    )
    LONGITUDINAL_SCALES: Tuple[Tuple[str, int, int], ...] = (
        ("XOM_60", 20, 60),
        ("EVOLVE_200", 100, 200),
        ("LONGITUDINAL_500", 300, 500),
    )
    QUICK_LONGITUDINAL_SCALES: Tuple[Tuple[str, int, int], ...] = (
        ("QUICK_XOM", 10, 30),
    )

    SAMPLE_JD_HTML = """
    <html>
      <head><title>Senior Quant &amp; AI Engineer</title><style>.ad{display:none;}</style></head>
      <body>
        <nav><a href="/jobs">Back</a></nav>
        <main>
          <h1>Quantitative Risk &amp; AI Systems Engineer</h1>
          <p>Stack: Python, SQL, C++, C#, .NET, CI/CD, FastAPI, Docker, PostgreSQL.</p>
          <h2>Core Mandate</h2>
          <ul>
            <li>Architect automated ETL pipelines delivering Monte Carlo stress testing and DCF models.</li>
            <li>Maintain IFRS reconciliation frameworks and VaR backtesting dashboards with zero audit drift.</li>
            <li>Collaborate across cross-functional engineering and risk leadership teams.</li>
          </ul>
        </main>
        <footer>Privacy</footer>
      </body>
    </html>
    """

    NOISY_AI_PAYLOAD: Dict[str, Any] = {
        "professional_summary": (
            "Results-oriented Quantitative Engineer with a proven track record of building "
            "cutting-edge systems in today's fast-paced environment and seamlessly delivering 45% gains."
        ),
        "experiences": [
            {
                "id": "exp_bench_01",
                "company": "QuantFirm",
                "role": "Analyst",
                "bullets": [
                    {
                        "id": "b1",
                        "text": "Responsible for building automated Python ETL pipeline reducing latency by 45% across 15 feeds.",
                    },
                    {
                        "id": "b2",
                        "text": "Engineered SQL reconciliation checks seamlessly eliminating 12 hours of manual audit work.",
                    },
                    {
                        "id": "b3",
                        "text": "Engineered synergistic FastAPI service with Docker delivering 500ms p95 response time.",
                    },
                    {
                        "id": "b4",
                        "text": "Utilized C++ and Monte Carlo simulation to evaluate 1000 scenarios accurately.",
                    },
                ],
            }
        ],
    }

    def __init__(self, quick: bool = False):
        self.scales = self.QUICK_SCALES if quick else self.DEFAULT_SCALES
        self.longitudinal_scales = (
            self.QUICK_LONGITUDINAL_SCALES if quick else self.LONGITUDINAL_SCALES
        )


# =============================================================================
# LAYER 2: SyntheticWorkloadAdapter
# =============================================================================

class SyntheticWorkloadAdapter:
    """Scaffolds isolated synthetic workspaces with controlled dossier counts."""

    def __init__(self, template_root: Path):
        self.template_root = template_root.resolve()

    def build_workspace(self, target_root: Path, n_dossiers: int) -> Tuple[CareerOSDatabase, List[Dict[str, Any]], List[Dict[str, Any]]]:
        shutil.copy2(self.template_root / "template.config.json", target_root / "template.config.json")
        shutil.copytree(self.template_root / "cv", target_root / "cv")
        for sub in (
            "metadata/core",
            "metadata/career_roadmap",
            "metadata/portfolio/experiences",
            "metadata/portfolio/projects",
            "metadata/portfolio/credentials",
            "metadata/applications/active",
            "metadata/applications/archived",
            ".agents/hooks",
        ):
            (target_root / sub).mkdir(parents=True, exist_ok=True)

        shutil.copy2(
            self.template_root / "metadata" / "core" / "GROUND_TRUTH.template.md",
            target_root / "metadata" / "core" / "GROUND_TRUTH.template.md",
        )
        shutil.copy2(
            self.template_root / "metadata" / "core" / "profile.template.md",
            target_root / "metadata" / "core" / "profile.template.md",
        )
        shutil.copy2(
            self.template_root / ".agents" / "hooks" / "applications_filter.json",
            target_root / ".agents" / "hooks" / "applications_filter.json",
        )

        # Populate synthetic applications
        active_base = target_root / "metadata" / "applications" / "active"
        for i in range(n_dossiers):
            slug = f"firm_{i:03d}_quant_analyst"
            app_dir = active_base / slug
            app_dir.mkdir(parents=True, exist_ok=True)
            (app_dir / "context.md").write_text(
                f"---\napplication_id: \"app_{slug}\"\ncompany: \"Firm{i:03d}\"\n"
                f"role: \"Quant Analyst\"\nstatus: \"draft\"\n---\n# Context {i}\n",
                encoding="utf-8",
            )
            (app_dir / "jd.md").write_text(
                f"# JD Firm{i:03d}\nRequires Python, SQL, C++, Monte Carlo, DCF, and IFRS.\n",
                encoding="utf-8",
            )

        # Populate portfolio entities (n_dossiers experience entries, 3 bullets each)
        # Intentionally simulate UI-saved legacy keywords = [company, role] to test hybrid recall
        exp_base = target_root / "metadata" / "portfolio" / "experiences"
        topics = [
            ("Python SQL Monte Carlo stress testing reducing latency by 45% across 12 desks", ["45%", "12"]),
            ("C++ and .NET pricing engine deployed via CI/CD achieving 500ms execution", ["500ms"]),
            ("IFRS audit reconciliation dashboard eliminating 15 hours of manual close work", ["15"]),
            ("Stakeholder reporting presentation for internal quarterly team alignment", []),
        ]
        experiences_meta: List[Dict[str, Any]] = []
        for i in range(n_dossiers):
            topic_text, nums = topics[i % len(topics)]
            alt_text = "Coordinated office logistics and general team meeting notes for 3 units"
            exp_id = f"exp_bench_{i:03d}"
            company = f"BenchCo{i:03d}"
            role = "Analyst"
            md = (
                "---\n"
                f'id: "{exp_id}"\n'
                f'company: "{company}"\n'
                f'role: "{role}"\n'
                'duration: "2024 – Present"\n'
                'location: "New York, NY"\n'
                f"verified_numbers: {json.dumps(nums + ['3'])}\n"
                "---\n\n"
                f"# {company}\n"
                f"- {alt_text}.\n"
                f"- {alt_text} in Q2.\n"
                f"- {topic_text}.\n"
            )
            (exp_base / f"{exp_id}.md").write_text(md, encoding="utf-8")
            experiences_meta.append({
                "id": exp_id,
                "company": company,
                "role": role,
                "duration": "2024 – Present",
                "location": "New York, NY",
                "bullet_pool": [
                    {"id": "b1", "text": f"{alt_text}.", "keywords": [company, role]},
                    {"id": "b2", "text": f"{alt_text} in Q2.", "keywords": [company, role]},
                    {"id": "b3", "text": f"{topic_text}.", "keywords": [company, role]},
                ],
            })

        db = CareerOSDatabase(workspace_dir=target_root)
        db.initialize()
        db.sync_filesystem_applications()
        db.sync_ssot_index()
        return db, experiences_meta, []


# =============================================================================
# LAYER 3: BenchmarkEvaluator
# =============================================================================

class BenchmarkEvaluator:
    """Executes timed measurements across all 5 operational axes."""

    @staticmethod
    def _ms(start_ns: int, end_ns: int) -> float:
        return round((end_ns - start_ns) / 1_000_000.0, 3)

    @staticmethod
    def _legacy_flat_list_top25(ws: Path) -> List[Dict[str, str]]:
        active_dir = ws / "metadata" / "applications" / "active"
        items: List[Dict[str, str]] = []
        for d in active_dir.iterdir():
            if not d.is_dir():
                continue
            ctx = d / "context.md"
            text = ctx.read_text(encoding="utf-8") if ctx.exists() else ""
            c_m = re.search(r"^company:\s*[\"']?([^\"'\n]+)", text, re.MULTILINE)
            r_m = re.search(r"^role:\s*[\"']?([^\"'\n]+)", text, re.MULTILINE)
            items.append({
                "slug": d.name,
                "company": c_m.group(1).strip() if c_m else d.name,
                "role": r_m.group(1).strip() if r_m else "",
            })
        items.sort(key=lambda x: x["slug"], reverse=True)
        return items[:25]

    @staticmethod
    def _legacy_keyword_only_tailor(
        jd_matrix: Dict[str, Any],
        experiences: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        ats_kws = {k.lower() for k in jd_matrix.get("ats_keywords", [])}
        out_exps = []
        for exp in experiences:
            bullets = exp.get("bullet_pool", [])
            scored = [
                (len(ats_kws.intersection({k.lower() for k in b.get("keywords", [])})), b)
                for b in bullets
            ]
            scored.sort(key=lambda x: x[0], reverse=True)
            out_exps.append({"id": exp["id"], "bullets": [x[1] for x in scored[:1]]})
        return {"experiences": out_exps}

    @staticmethod
    def _compute_keyword_recall(payload: Dict[str, Any], target_kws: List[str]) -> float:
        if not target_kws:
            return 100.0
        corpus = " ".join(
            b.get("text", "")
            for exp in payload.get("experiences", [])
            for b in exp.get("bullets", [])
        )
        matched = 0
        for kw in target_kws:
            pat = r"(?<![a-zA-Z0-9_])" + re.escape(kw) + r"(?![a-zA-Z0-9_])"
            if re.search(pat, corpus, re.IGNORECASE):
                matched += 1
        return round((matched / len(target_kws)) * 100.0, 1)

    def run_scale(self, scale_label: str, n_dossiers: int, cfg: BenchmarkConfig, adapter: SyntheticWorkloadAdapter) -> Dict[str, Any]:
        with tempfile.TemporaryDirectory(prefix=f"careeros_bench_{scale_label}_") as td:
            ws = Path(td).resolve()
            db, exps, projs = adapter.build_workspace(ws, n_dossiers)

            # Axis 1: Dossier Self-Organization & Management
            t0 = time.perf_counter_ns()
            _ = self._legacy_flat_list_top25(ws)
            t1 = time.perf_counter_ns()
            legacy_list_ms = self._ms(t0, t1)

            t0 = time.perf_counter_ns()
            _ = db.list_applications(storage_zone="active", limit=25)
            t1 = time.perf_counter_ns()
            sqlite_list_ms = self._ms(t0, t1)

            db.create_profile("alt_track", "Alt Track", target_track="AI Engineer")
            t0 = time.perf_counter_ns()
            db.switch_profile("alt_track")
            db.switch_profile("default")
            t1 = time.perf_counter_ns()
            profile_switch_ms = round(self._ms(t0, t1) / 2.0, 3)

            target_slug = f"firm_{n_dossiers - 1:03d}_quant_analyst"
            t0 = time.perf_counter_ns()
            db.transition_application(target_slug, "archived")
            db.transition_application(target_slug, "draft")
            t1 = time.perf_counter_ns()
            archive_restore_ms = round(self._ms(t0, t1) / 2.0, 3)

            # Axis 2: SSOT Update & Sync (modify 1 experience file)
            target_exp = ws / "metadata" / "portfolio" / "experiences" / "exp_bench_000.md"
            target_exp.write_text(
                target_exp.read_text(encoding="utf-8") + "\n- Added SQLite audit benchmark.\n",
                encoding="utf-8",
            )
            backup_mgr = WorkspaceBackupManager(ws, max_backups=5)
            t0 = time.perf_counter_ns()
            snap_path = backup_mgr.create_snapshot(reason="bench")
            _ = SSOTSentinel(ws).collect_ssot_metrics()
            t1 = time.perf_counter_ns()
            legacy_update_ms = self._ms(t0, t1)
            legacy_write_kb = round(snap_path.stat().st_size / 1024.0, 2)

            db_size_before = db.config_mgr.db_path.stat().st_size if db.config_mgr.db_path.exists() else 0
            t0 = time.perf_counter_ns()
            sync_stats = db.sync_ssot_index()
            t1 = time.perf_counter_ns()
            sqlite_update_ms = self._ms(t0, t1)
            db_size_after = db.config_mgr.db_path.stat().st_size if db.config_mgr.db_path.exists() else 0
            sqlite_delta_kb = round(max(0, db_size_after - db_size_before) / 1024.0, 2)

            # Axis 3: JD Parsing & 4-Part Matrix Decoding
            iterations = 20 if scale_label == "QUICK" else 100
            t0 = time.perf_counter_ns()
            jd_matrix: Dict[str, Any] = {}
            for _ in range(iterations):
                md = oct_mod.html_to_clean_markdown(cfg.SAMPLE_JD_HTML)
                jd_matrix = oct_mod.decode_jd_matrix(md)
            t1 = time.perf_counter_ns()
            jd_parse_ms = round(self._ms(t0, t1) / iterations, 3)
            jd_throughput = round(iterations / max(0.0001, (t1 - t0) / 1e9), 1)
            expected_complex = {"C++", "C#", ".NET", "CI/CD", "Monte Carlo", "DCF", "IFRS"}
            detected_upper = {k.upper() for k in jd_matrix.get("ats_keywords", [])}
            complex_hits = sum(1 for tok in expected_complex if tok.upper() in detected_upper)

            # Axis 4: Coordinated JD-to-CV Tailoring & Ranking (Recall & Grounding)
            eval_kws = ["Python", "SQL", "C++", ".NET", "CI/CD", "Monte Carlo", "IFRS"]
            t0 = time.perf_counter_ns()
            legacy_payload = self._legacy_keyword_only_tailor(jd_matrix, exps)
            t1 = time.perf_counter_ns()
            legacy_tailor_ms = self._ms(t0, t1)
            legacy_recall = self._compute_keyword_recall(legacy_payload, eval_kws)

            # For fair top-1 vs top-1 bullet selection comparison, inspect the hybrid ranked result
            t0 = time.perf_counter_ns()
            hybrid_payload = oct_mod.generate_tailored_payload(
                "BenchTarget",
                "Quant Engineer",
                jd_matrix,
                exps,
                projs,
                workspace_dir=ws,
                apply_human_writing=True,
            )
            t1 = time.perf_counter_ns()
            hybrid_tailor_ms = self._ms(t0, t1)
            hybrid_recall = self._compute_keyword_recall(hybrid_payload, eval_kws)

            # Verify TailorEngine SSOT grounding on a representative top entry
            engine = TailorEngine(ws)
            tmpl = ws / "cv" / "Harvard_Master_Resume.template.tex"
            sample_render_payload = {
                "professional_summary": hybrid_payload["professional_summary"],
                "experiences": [
                    {
                        "entity_id": hybrid_payload["experiences"][0]["id"],
                        "company": hybrid_payload["experiences"][0]["company"],
                        "role": hybrid_payload["experiences"][0]["role"],
                        "duration": "2024 – Present",
                        "location": "New York, NY",
                        "bullets": hybrid_payload["experiences"][0]["bullets"][:3],
                    }
                ],
            }
            grounding_ok, _, grounding_errs = engine.tailor_latex_template(tmpl, sample_render_payload)
            if not grounding_ok:
                raise AssertionError(f"Grounding failed during benchmark: {grounding_errs}")

            return {
                "scale": scale_label,
                "n_dossiers": n_dossiers,
                "axis1_management": {
                    "legacy_list_ms": legacy_list_ms,
                    "sqlite_list_ms": sqlite_list_ms,
                    "profile_switch_ms": profile_switch_ms,
                    "archive_restore_ms": archive_restore_ms,
                },
                "axis2_update": {
                    "legacy_fullzip_scan_ms": legacy_update_ms,
                    "legacy_write_kb": legacy_write_kb,
                    "sqlite_incremental_ms": sqlite_update_ms,
                    "sqlite_delta_kb": sqlite_delta_kb,
                    "skipped_unchanged": sync_stats["skipped_unchanged"],
                },
                "axis3_jd_decode": {
                    "parse_decode_ms": jd_parse_ms,
                    "throughput_per_sec": jd_throughput,
                    "complex_tokens_hit": f"{complex_hits}/{len(expected_complex)}",
                },
                "axis4_tailoring": {
                    "legacy_tailor_ms": legacy_tailor_ms,
                    "legacy_recall_pct": legacy_recall,
                    "hybrid_tailor_ms": hybrid_tailor_ms,
                    "hybrid_recall_pct": hybrid_recall,
                    "grounding_pass": grounding_ok,
                },
            }

    @staticmethod
    def _current_rss_mb() -> float:
        proc_status = Path("/proc/self/status")
        if proc_status.is_file():
            try:
                for line in proc_status.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if line.startswith("VmRSS:"):
                        kb = float(line.split()[1])
                        return round(kb / 1024.0, 2)
            except (OSError, ValueError, IndexError):
                pass
        try:
            import resource
            usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            # macOS returns bytes; Linux returns KB
            if sys.platform == "darwin":
                return round(usage / (1024.0 * 1024.0), 2)
            return round(usage / 1024.0, 2)
        except Exception:
            return 0.0

    @staticmethod
    def _simulate_sheet_formula_recalc(
        rows: List[Dict[str, Any]],
        vocab_keywords: List[str],
        ref_date: date,
    ) -> float:
        """Simulates Google Sheet cell-by-cell SUMPRODUCT(SEARCH(...)) + COUNTIFS + SLA scans."""
        t0 = time.perf_counter_ns()
        # 1. Keyword matrix: K x J substring scans (case-insensitive SEARCH)
        kw_hits = {}
        for kw in vocab_keywords:
            kw_low = kw.lower()
            cnt = 0
            iv_cnt = 0
            for r in rows:
                if kw_low in r["kw_blob_lower"]:
                    cnt += 1
                    if r["has_iv"]:
                        iv_cnt += 1
            kw_hits[kw] = (cnt, iv_cnt)
        # 2. 6-stage COUNTIFS scans
        for stage in ("preparing_cv", "cv_submitted", "waiting_response", "interviewing", "offer_received", "rejected"):
            _ = sum(1 for r in rows if r["campaign_status"] == stage)
        # 3. Priority + HR SLA date scan across every row
        ref_ord = ref_date.toordinal()
        for r in rows:
            _ = ref_ord - r["last_ord"]
        t1 = time.perf_counter_ns()
        return round((t1 - t0) / 1_000_000.0, 3)

    def run_longitudinal_single_profile_axis(
        self,
        label: str,
        r_upgrades: int,
        j_jds: int,
        adapter: SyntheticWorkloadAdapter,
    ) -> Dict[str, Any]:
        """Benchmarks 1 user, 1 canonical profile undergoing R upgrades while managing J JDs."""
        ref_dt = date(2026, 6, 15)
        domains = ["Fintech", "Banking & Finance", "E-commerce", "SaaS & Enterprise", "Mobility & SuperApp", "Software & IT Services"]
        levels = ["junior", "middle", "senior", "lead"]
        modes = ["hybrid", "onsite", "remote"]
        sources = ["linkedin", "topcv", "itviec", "referral", "company_website"]
        roles = ["Data Analyst", "BI Analyst", "Analytics Engineer", "Data Engineer", "Quant Analyst"]
        vocab_pool = [
            "Python", "SQL", "dbt", "Airflow", "BigQuery", "Spark", "Snowflake", "Looker",
            "Power BI", "Tableau", "Docker", "Kubernetes", "PostgreSQL", "ClickHouse", "Kafka",
            "FastAPI", "Terraform", "CI/CD", "Git", "C++", "Scala", "AWS", "GCP", "Azure",
            "IFRS", "DCF", "Monte Carlo", "VaR", "FP&A", "ETL", "ELT", "Data Modeling",
            "A/B Testing", "Statistics", "Forecasting", "NLP", "LLMs", "RAG", "Redis", "MongoDB",
        ]
        statuses = [
            "preparing_cv",
            "cv_submitted",
            "waiting_response",
            "interviewing",
            "offer_received",
            "rejected",
            "ghosted",
        ]
        reject_reasons = ["jd_mismatch", "technical_skills", "culture_fit", "salary_mismatch", "ghosted"]

        with tempfile.TemporaryDirectory(prefix=f"careeros_long_{label}_") as td:
            ws = Path(td).resolve()
            db, _, _ = adapter.build_workspace(ws, n_dossiers=4)
            tracker = CampaignTrackerEngine(workspace_dir=ws, db=db)
            tracker.ensure_schema()
            tracker.record_profile_upgrade(upgrade_note="Initial canonical baseline", auto_optimize=False)

            # Seed J realistic JDs in a single profile
            sim_rows: List[Dict[str, Any]] = []
            for j in range(j_jds):
                st_choice = statuses[j % len(statuses)]
                sub_dt = ref_dt - timedelta(days=(j % 24) + 1)
                due_dt = ref_dt + timedelta(days=(j % 12) - 4)
                kws = [vocab_pool[(j + k * 3) % len(vocab_pool)] for k in range(8)]
                rounds = []
                if st_choice in ("interviewing", "offer_received") or (st_choice == "rejected" and j % 2 == 0):
                    r_count = 4 if st_choice == "offer_received" else ((j % 3) + 1)
                    for r_num in range(1, r_count + 1):
                        rounds.append({
                            "round_number": r_num,
                            "interview_date": (sub_dt + timedelta(days=r_num * 3)).isoformat(),
                            "format_interviewer": f"Round {r_num} Panel",
                            "result": "passed" if (r_num < r_count or st_choice == "offer_received") else ("failed" if st_choice == "rejected" else "pending_result"),
                            "notes": "Structured technical review",
                        })

                compiled_rev = 1 if (j % 3 != 0) else 0
                tracker.upsert_application_tracker(
                    company=f"CampFirm{j:03d}",
                    role_title=roles[j % len(roles)],
                    level_group=levels[j % len(levels)],
                    work_mode=modes[j % len(modes)],
                    location="HCMC" if j % 2 == 0 else "Hanoi",
                    domain=domains[j % len(domains)],
                    salary_min=1500.0 + (j % 5) * 300.0,
                    salary_max=2500.0 + (j % 5) * 500.0,
                    application_source=sources[j % len(sources)],
                    jd_saved_date=(sub_dt - timedelta(days=2)).isoformat(),
                    application_deadline=due_dt.isoformat(),
                    custom_cv_status="sent" if st_choice != "preparing_cv" else "drafting",
                    ats_check_status="passed",
                    compiled_ssot_revision=compiled_rev,
                    campaign_status=st_choice,
                    cv_submitted_date="" if st_choice == "preparing_cv" else sub_dt.isoformat(),
                    next_action="Follow up" if st_choice in ("waiting_response", "interviewing") else "Prepare CV",
                    action_due_date=due_dt.isoformat(),
                    interest_level=(j % 5) + 1,
                    jd_match_score=((j + 2) % 5) + 1,
                    has_offer=(st_choice == "offer_received"),
                    offer_deadline=(ref_dt + timedelta(days=5)).isoformat() if st_choice == "offer_received" else "",
                    rejection_reason=reject_reasons[j % len(reject_reasons)] if st_choice in ("rejected", "ghosted") else "none",
                    skill_keywords={"required": kws[:5], "preferred": kws[5:], "domain": [domains[j % len(domains)]]},
                    rounds=rounds or None,
                )
                if j % 4 == 0:
                    tracker.add_followup_log(
                        f"APP-{j + 1:03d}",
                        interaction_date=sub_dt.isoformat(),
                        channel="online_video_call" if rounds else "email",
                        interview_round="round_1" if rounds else "general",
                        summary_questions="SQL window functions and metric design",
                        key_learnings="Emphasize latency and audit metrics",
                        next_step="Send thank-you note",
                    )
                sim_rows.append({
                    "kw_blob_lower": ", ".join(kws).lower(),
                    "has_iv": bool(rounds),
                    "campaign_status": st_choice,
                    "last_ord": sub_dt.toordinal(),
                })

            # Perform R sequential SSOT profile upgrades on the SINGLE canonical profile
            exp_file = ws / "metadata" / "portfolio" / "experiences" / "exp_bench_000.md"
            base_exp_text = exp_file.read_text(encoding="utf-8")
            t_up_start = time.perf_counter_ns()
            for r_idx in range(1, r_upgrades):
                exp_file.write_text(
                    f"{base_exp_text}\n- Iteration {r_idx}: Refined SQL & Python pipeline saving {r_idx + 5}% runtime.\n",
                    encoding="utf-8",
                )
                tracker.record_profile_upgrade(
                    upgrade_note=f"Profile upgrade v{r_idx + 1}",
                    sync_first=True,
                    auto_optimize=True,
                )
            t_up_end = time.perf_counter_ns()
            avg_upgrade_ms = round(self._ms(t_up_start, t_up_end) / max(1, r_upgrades - 1), 3)

            # Explicit FTS5 optimize + WAL truncate compaction latency
            t_opt0 = time.perf_counter_ns()
            _ = tracker.optimize_single_profile_storage()
            t_opt1 = time.perf_counter_ns()
            optimize_wal_ms = self._ms(t_opt0, t_opt1)

            # FTS5 BM25 query latency after R upgrades
            t_fts0 = time.perf_counter_ns()
            _ = db.query_ssot_chunks("Python SQL pipeline latency", limit=10)
            t_fts1 = time.perf_counter_ns()
            fts5_search_ms = self._ms(t_fts0, t_fts1)

            # Stale-CV detection latency
            t_st0 = time.perf_counter_ns()
            stale_report = tracker.detect_stale_applications(ref_date=ref_dt)
            t_st1 = time.perf_counter_ns()
            stale_detect_ms = self._ms(t_st0, t_st1)

            # SQLite 'theme cho xóm' 3-dashboard analytics latency vs simulated Sheet formula scan
            t_d0 = time.perf_counter_ns()
            cockpit = tracker.get_weekly_tracking_cockpit(ref_date=ref_dt)
            funnel = tracker.get_funnel_and_bottleneck_diagnostics(ref_date=ref_dt)
            demand = tracker.get_keyword_and_demand_analytics(top_k=20, ref_date=ref_dt)
            t_d1 = time.perf_counter_ns()
            sqlite_3dash_ms = self._ms(t_d0, t_d1)
            sheet_sim_ms = self._simulate_sheet_formula_recalc(sim_rows, vocab_pool, ref_dt)

            db_path = db.config_mgr.db_path
            wal_path = Path(f"{db_path}-wal")
            final_db_kb = round(db_path.stat().st_size / 1024.0, 2) if db_path.exists() else 0.0
            final_wal_kb = round(wal_path.stat().st_size / 1024.0, 2) if wal_path.exists() else 0.0
            rss_mb = self._current_rss_mb()

            return {
                "label": label,
                "r_upgrades": r_upgrades,
                "j_jds": j_jds,
                "latest_revision": stale_report["latest_revision"],
                "open_jds": cockpit["open_applications"],
                "stale_cv_count": stale_report["stale_count"],
                "avg_upgrade_ms": avg_upgrade_ms,
                "optimize_wal_ms": optimize_wal_ms,
                "fts5_search_ms": fts5_search_ms,
                "stale_detect_ms": stale_detect_ms,
                "sqlite_3dashboards_ms": sqlite_3dash_ms,
                "sheet_formula_sim_ms": sheet_sim_ms,
                "sheet_99_row_cap_exceeded": j_jds > 99,
                "final_db_kb": final_db_kb,
                "final_wal_kb": final_wal_kb,
                "rss_mb": rss_mb,
                "unique_keywords": demand["unique_keywords"],
                "main_bottleneck": (funnel["diagnostics"].get("main_bottleneck_stage") or {}).get("transition", "n/a"),
            }

    def run_human_writing_axis(self, cfg: BenchmarkConfig) -> Dict[str, Any]:
        writer = HumanWritingAdapter()
        evaluator = WritingQualityEvaluator()
        before_report = evaluator.evaluate_payload(cfg.NOISY_AI_PAYLOAD)

        t0 = time.perf_counter_ns()
        polished = writer.polish_payload(cfg.NOISY_AI_PAYLOAD)
        t1 = time.perf_counter_ns()
        after_report = evaluator.evaluate_payload(polished)

        # Verify 100% numeric invariance
        orig_nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(
            json.dumps(cfg.NOISY_AI_PAYLOAD)
        )
        post_nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(json.dumps(polished))
        num_fidelity = 100.0 if orig_nums == post_nums else 0.0

        n_bullets = max(1, before_report["items_evaluated"])
        per_bullet_us = round(((t1 - t0) / 1000.0) / n_bullets, 1)

        return {
            "before_score": before_report["overall_score"],
            "after_score": after_report["overall_score"],
            "before_ai_tells": before_report["ai_tell_count"],
            "after_ai_tells": after_report["ai_tell_count"],
            "before_weak_openers": before_report["weak_opener_count"],
            "after_weak_openers": after_report["weak_opener_count"],
            "before_dup_verbs": before_report["duplicate_verb_count"],
            "after_dup_verbs": after_report["duplicate_verb_count"],
            "numeric_fidelity_pct": num_fidelity,
            "per_bullet_us": per_bullet_us,
        }


# =============================================================================
# LAYER 4: BenchmarkSentinel (AbstractSentinel Subclass)
# =============================================================================

class BenchmarkSentinel(AbstractSentinel):
    """Runs complete empirical benchmark suite and prints Markdown or JSON report."""

    def __init__(self, workspace_root: Path, quick: bool = False, longitudinal_only: bool = False):
        super().__init__(workspace_root)
        self.cfg = BenchmarkConfig(quick=quick)
        self.longitudinal_only = longitudinal_only
        self.adapter = SyntheticWorkloadAdapter(self.workspace_root)
        self.evaluator = BenchmarkEvaluator()
        self.results: Dict[str, Any] = {}

    def run_audit(self, json_mode: bool = False) -> bool:
        scale_reports = []
        writing_report = None
        if not self.longitudinal_only:
            scale_reports = [
                self.evaluator.run_scale(label, count, self.cfg, self.adapter)
                for label, count in self.cfg.scales
            ]
            writing_report = self.evaluator.run_human_writing_axis(self.cfg)

        longitudinal_reports = [
            self.evaluator.run_longitudinal_single_profile_axis(lbl, r_cnt, j_cnt, self.adapter)
            for lbl, r_cnt, j_cnt in self.cfg.longitudinal_scales
        ]
        self.results = {
            "scales": scale_reports,
            "axis5_human_writing": writing_report,
            "axis6_longitudinal_xom": longitudinal_reports,
        }

        if json_mode:
            print(json.dumps(self.results, indent=2, ensure_ascii=False))
        else:
            self._print_markdown_report()
        return True

    def _print_markdown_report(self) -> None:
        print("=== CAREEROS v2.2 EMPIRICAL PERFORMANCE BENCHMARK ===")
        if self.results["scales"]:
            print("\n| Scale | N | Legacy List (ms) | SQLite Keyset (ms) | Profile Switch (ms) | Archive/Restore (ms) |")
            print("| :--- | :---: | :---: | :---: | :---: | :---: |")
            for r in self.results["scales"]:
                a1 = r["axis1_management"]
                print(
                    f"| {r['scale']} | {r['n_dossiers']} | {a1['legacy_list_ms']} | "
                    f"{a1['sqlite_list_ms']} | {a1['profile_switch_ms']} | {a1['archive_restore_ms']} |"
                )

            print("\n| Scale | Legacy Full-Zip+Scan (ms) | Legacy Write (KB) | SQLite Incr Sync (ms) | DB Delta (KB) | Skipped Unchanged |")
            print("| :--- | :---: | :---: | :---: | :---: | :---: |")
            for r in self.results["scales"]:
                a2 = r["axis2_update"]
                print(
                    f"| {r['scale']} | {a2['legacy_fullzip_scan_ms']} | {a2['legacy_write_kb']} | "
                    f"{a2['sqlite_incremental_ms']} | {a2['sqlite_delta_kb']} | {a2['skipped_unchanged']} |"
                )

            print("\n| Scale | JD Parse+Decode (ms) | JD Throughput (/s) | Complex Tokens | Legacy Recall | Hybrid FTS5 Recall | Hybrid Tailor (ms) | Grounding |")
            print("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
            for r in self.results["scales"]:
                a3 = r["axis3_jd_decode"]
                a4 = r["axis4_tailoring"]
                print(
                    f"| {r['scale']} | {a3['parse_decode_ms']} | {a3['throughput_per_sec']} | "
                    f"{a3['complex_tokens_hit']} | {a4['legacy_recall_pct']}% | "
                    f"{a4['hybrid_recall_pct']}% | {a4['hybrid_tailor_ms']} | "
                    f"{'100%' if a4['grounding_pass'] else 'FAIL'} |"
                )

        if self.results["axis5_human_writing"]:
            w = self.results["axis5_human_writing"]
            print("\n=== AXIS 5: HUMAN WRITING & ANTI-AI-SLOP ===")
            print(
                f"Score: {w['before_score']} -> {w['after_score']} / 100 | "
                f"AI-tells: {w['before_ai_tells']} -> {w['after_ai_tells']} | "
                f"Weak openers: {w['before_weak_openers']} -> {w['after_weak_openers']} | "
                f"Dup verbs: {w['before_dup_verbs']} -> {w['after_dup_verbs']} | "
                f"Numeric fidelity: {w['numeric_fidelity_pct']}% | "
                f"Latency: {w['per_bullet_us']} us/bullet"
            )

        if self.results["axis6_longitudinal_xom"]:
            print("\n=== AXIS 6: 1-USER 1-PROFILE (R UPGRADES x J JDs) & THEME XOM ANALYTICS ===")
            print(
                "| Scenario | R | J | Avg Upgrade (ms) | Optimize+WAL (ms) | FTS5 Search (ms) | "
                "Stale Detect (ms) | 3-Dash SQLite (ms) | Sheet Sim (ms) | >99 Cap | DB / WAL (KB) | RSS (MB) |"
            )
            print("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
            for x in self.results["axis6_longitudinal_xom"]:
                cap_flag = "EXCEEDED" if x["sheet_99_row_cap_exceeded"] else "OK"
                print(
                    f"| {x['label']} | {x['r_upgrades']} | {x['j_jds']} | {x['avg_upgrade_ms']} | "
                    f"{x['optimize_wal_ms']} | {x['fts5_search_ms']} | {x['stale_detect_ms']} | "
                    f"{x['sqlite_3dashboards_ms']} | {x['sheet_formula_sim_ms']} | {cap_flag} | "
                    f"{x['final_db_kb']} / {x['final_wal_kb']} | {x['rss_mb']} |"
                )


def main() -> int:
    parser = argparse.ArgumentParser(description="CareerOS v2.2 Empirical Benchmark Suite")
    parser.add_argument("--quick", action="store_true", help="Run fast single-scale benchmark")
    parser.add_argument("--longitudinal", action="store_true", help="Run Axis 6 (1-profile R x J) only")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    sentinel = BenchmarkSentinel(WORKSPACE_ROOT, quick=args.quick, longitudinal_only=args.longitudinal)
    return 0 if sentinel.run_audit(json_mode=args.json) else 1


if __name__ == "__main__":
    sys.exit(main())
