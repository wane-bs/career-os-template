#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit & Integration Test Suite for Longitudinal 1-Profile Evolution & 'theme cho xóm' Campaign Engine.
Covers:
1. Protocol JSON schema integrity & zero '@' / zero PII compliance.
2. Exact 'theme cho xóm' priority scoring formula (0..100, tiers p0..p3, closed = 0).
3. HR response SLA radar (waiting <7d, follow-up >=7d, ghosted >=14d, interview_scheduled, offer).
4. 4-round funnel conversion rates, main bottleneck detection, avg transition days & rejection pareto.
5. Keyword, role, level, work mode, and domain conversion ROI beyond the 99-row spreadsheet cap (150 JDs).
6. 1-User, 1-Profile R=30 longitudinal upgrades, manifest deduplication, stale-CV detection & compaction.
7. FollowUp_Log CRUD, CSV round-trip, and spreadsheet formula-injection neutralization (CWE-1236).
8. Zero-secret hard blocks across all campaign tables + CampaignAnalyticsSentinel & DatabaseIntegritySentinel.
9. PDK CLI `campaign-stats` read-only safety on uninitialized workspace and JSON output when initialized.
"""

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, timedelta
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
if str(TEMPLATE_ROOT) not in sys.path:
    sys.path.insert(0, str(TEMPLATE_ROOT))
scripts_dir = TEMPLATE_ROOT / "scripts"
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

from scripts.core.campaign_tracker import (
    CampaignAnalyticsSentinel,
    CampaignConfigManager,
    CampaignGuardrailEvaluator,
    CampaignTrackerEngine,
)
from scripts.core.database import CareerOSDatabase, DatabaseIntegritySentinel
from scripts.core.pdk_cli import PDKCommandLineInterface


def _seed_workspace(ws: Path) -> None:
    shutil.copy2(TEMPLATE_ROOT / "template.config.json", ws / "template.config.json")
    shutil.copytree(TEMPLATE_ROOT / "metadata", ws / "metadata")
    shutil.copytree(TEMPLATE_ROOT / "cv", ws / "cv")
    proto_dst = ws / ".agents" / "protocols"
    proto_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        TEMPLATE_ROOT / ".agents" / "protocols" / "campaign_tracker_xom_schema.json",
        proto_dst / "campaign_tracker_xom_schema.json",
    )
    hooks_dst = ws / ".agents" / "hooks"
    hooks_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        TEMPLATE_ROOT / ".agents" / "hooks" / "applications_filter.json",
        hooks_dst / "applications_filter.json",
    )


class TestCampaignTrackerXom(unittest.TestCase):
    """Validates all scoring formulas, analytics dashboards, longitudinal evolution & security gates."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="careeros_xom_test_")
        self.ws = Path(self.tmp.name).resolve()
        _seed_workspace(self.ws)
        self.engine = CampaignTrackerEngine(workspace_dir=self.ws)
        self.ref_date = date(2026, 6, 15)

    def tearDown(self):
        self.tmp.cleanup()

    def test_protocol_schema_zero_at_and_valid_json(self):
        proto_path = TEMPLATE_ROOT / ".agents" / "protocols" / "campaign_tracker_xom_schema.json"
        self.assertTrue(proto_path.is_file())
        raw = proto_path.read_text(encoding="utf-8")
        self.assertNotIn("@", raw, "Protocol schema must contain zero '@' email characters for SSOTSentinel")
        data = json.loads(raw)
        self.assertIn("controlled_vocabularies", data)
        self.assertIn("priority_scoring", data)
        self.assertIn("sla_thresholds", data)

    def test_priority_scoring_formula_and_tiers(self):
        cfg = CampaignConfigManager(self.ws)
        g = CampaignGuardrailEvaluator(self.ws, cfg)

        # P0: offer (35) + overdue/today (25) + 4*5 + 4*5 = 100
        s0, t0 = g.compute_priority_score_and_tier(
            True, "offer", "offer_received", True, [self.ref_date.isoformat()], 5, 5, self.ref_date
        )
        self.assertEqual((s0, t0), (100, "p0"))

        # P1: round_2 (20) + 2 days left (20) + 4*4 + 4*3 = 68
        s1, t1 = g.compute_priority_score_and_tier(
            True, "round_2", "interviewing", False, [(self.ref_date + timedelta(days=2)).isoformat()], 4, 3, self.ref_date
        )
        self.assertEqual((s1, t1), (68, "p1"))

        # P2: round_1 (15) + 6 days left (12) + 4*3 + 4*2 = 47
        s2, t2 = g.compute_priority_score_and_tier(
            True, "round_1", "interviewing", False, [(self.ref_date + timedelta(days=6)).isoformat()], 3, 2, self.ref_date
        )
        self.assertEqual((s2, t2), (47, "p2"))

        # P3: cv_submitted (10) + no deadline (5) + 4*1 + 4*2 = 27
        s3, t3 = g.compute_priority_score_and_tier(
            True, "cv_submitted", "cv_submitted", False, [], 1, 2, self.ref_date
        )
        self.assertEqual((s3, t3), (27, "p3"))

        # Closed = 0
        sc, tc = g.compute_priority_score_and_tier(
            False, "closed", "rejected", False, [self.ref_date.isoformat()], 5, 5, self.ref_date
        )
        self.assertEqual((sc, tc), (0, "closed"))

    def test_hr_sla_radar_7d_14d_ghosted(self):
        self.engine.upsert_application_tracker(
            company="WaitUnder7", role_title="DA", campaign_status="waiting_response",
            cv_submitted_date=(self.ref_date - timedelta(days=4)).isoformat(),
        )
        self.engine.upsert_application_tracker(
            company="FollowUp7", role_title="BI", campaign_status="waiting_response",
            cv_submitted_date=(self.ref_date - timedelta(days=9)).isoformat(),
        )
        self.engine.upsert_application_tracker(
            company="Ghosted14", role_title="AE", campaign_status="cv_submitted",
            cv_submitted_date=(self.ref_date - timedelta(days=16)).isoformat(),
        )
        self.engine.upsert_application_tracker(
            company="ScheduledIv", role_title="DE", campaign_status="interviewing",
            cv_submitted_date=(self.ref_date - timedelta(days=15)).isoformat(),
            rounds=[{"round_number": 1, "interview_date": (self.ref_date + timedelta(days=2)).isoformat(), "result": "pending_schedule"}],
        )
        self.engine.upsert_application_tracker(
            company="OfferReady", role_title="QA", campaign_status="offer_received",
            cv_submitted_date=(self.ref_date - timedelta(days=20)).isoformat(),
            has_offer=True, offer_deadline=(self.ref_date + timedelta(days=3)).isoformat(),
        )

        cockpit = self.engine.get_weekly_tracking_cockpit(ref_date=self.ref_date)
        self.assertEqual(cockpit["hr_followup_7d_count"], 1)
        self.assertEqual(cockpit["hr_ghosted_14d_count"], 1)
        self.assertEqual(cockpit["pending_offers"], 1)
        self.assertEqual(cockpit["offers_expiring_7d"], 1)
        self.assertEqual(cockpit["upcoming_interviews_7d"], 1)

        enriched = {x["company"]: x for x in self.engine.list_enriched_applications(ref_date=self.ref_date)}
        self.assertEqual(enriched["WaitUnder7"]["hr_response_status"], "waiting_under_7d")
        self.assertEqual(enriched["FollowUp7"]["hr_response_status"], "follow_up_hr_7d_plus")
        self.assertEqual(enriched["Ghosted14"]["hr_response_status"], "ghosted_14d_plus")
        self.assertEqual(enriched["ScheduledIv"]["hr_response_status"], "interview_scheduled")
        self.assertEqual(enriched["OfferReady"]["hr_response_status"], "offer_received")

    def test_funnel_bottleneck_and_transition_days(self):
        # 4 apps reach cv_scan; only 2 reach R1; 1 reaches R2; 1 reaches R3+R4+Offer
        self.engine.upsert_application_tracker(
            company="RejectScan1", role_title="DA", campaign_status="rejected",
            cv_submitted_date="2026-05-01", rejection_reason="jd_mismatch",
        )
        self.engine.upsert_application_tracker(
            company="RejectScan2", role_title="DA", campaign_status="rejected",
            cv_submitted_date="2026-05-02", rejection_reason="jd_mismatch",
        )
        self.engine.upsert_application_tracker(
            company="FailR1", role_title="DA", campaign_status="rejected",
            cv_submitted_date="2026-05-01", rejection_reason="technical_skills",
            rounds=[{"round_number": 1, "interview_date": "2026-05-06", "result": "failed"}],
        )
        self.engine.upsert_application_tracker(
            company="WinnerOffer", role_title="DA", campaign_status="offer_received",
            cv_submitted_date="2026-05-01", has_offer=True,
            rounds=[
                {"round_number": 1, "interview_date": "2026-05-04", "result": "passed"},
                {"round_number": 2, "interview_date": "2026-05-14", "result": "passed"},
                {"round_number": 3, "interview_date": "2026-05-18", "result": "passed"},
                {"round_number": 4, "interview_date": "2026-05-20", "result": "passed"},
            ],
        )

        funnel = self.engine.get_funnel_and_bottleneck_diagnostics(ref_date=self.ref_date)
        self.assertEqual(funnel["stage_counts"]["cv_scan"], 4)
        self.assertEqual(funnel["stage_counts"]["round_1"], 2)
        self.assertEqual(funnel["stage_counts"]["offer"], 1)
        self.assertEqual(funnel["overall_interview_rate_pct"], 50.0)
        self.assertEqual(funnel["overall_offer_rate_pct"], 25.0)
        self.assertEqual(funnel["diagnostics"]["top_rejection_reason"]["reason"], "jd_mismatch")
        self.assertEqual(funnel["diagnostics"]["slowest_transition"]["transition"], "r1_to_r2")
        self.assertEqual(funnel["diagnostics"]["slowest_transition"]["avg_days"], 10.0)

    def test_keyword_and_demand_analytics_beyond_99_row_cap(self):
        for i in range(150):
            kws = ["Python", "SQL"]
            if i % 2 == 0:
                kws.append("dbt")
            if i % 3 == 0:
                kws.append("BigQuery")
            self.engine.upsert_application_tracker(
                company=f"Firm{i:03d}",
                role_title="Analytics Engineer" if i % 2 == 0 else "BI Analyst",
                level_group="middle" if i % 3 else "senior",
                work_mode="hybrid" if i % 2 == 0 else "remote",
                domain="Fintech" if i % 3 == 0 else "E-commerce",
                campaign_status="interviewing" if i < 30 else "cv_submitted",
                cv_submitted_date="2026-06-01",
                skill_keywords=kws,
                rounds=[{"round_number": 1, "interview_date": "2026-06-05", "result": "pending_result"}] if i < 30 else None,
            )

        demand = self.engine.get_keyword_and_demand_analytics(top_k=10, ref_date=self.ref_date)
        self.assertEqual(demand["total_jds"], 150)
        self.assertTrue(demand["exceeds_sheet_99_row_cap"])
        top_map = {k["keyword"]: k for k in demand["top_keywords"]}
        self.assertEqual(top_map["Python"]["jd_count"], 150)
        self.assertEqual(top_map["dbt"]["jd_count"], 75)
        self.assertEqual(top_map["BigQuery"]["jd_count"], 50)
        self.assertEqual(demand["demand_by_domain"]["Fintech"], 50)
        self.assertEqual(demand["demand_by_work_mode"]["hybrid"], 75)

    def test_longitudinal_single_profile_r30_upgrades_and_stale_cv(self):
        rev1 = self.engine.record_profile_upgrade(upgrade_note="Baseline v1")
        self.assertEqual(rev1["revision_num"], 1)
        self.assertTrue(rev1["created_new"])

        # Identical manifest must deduplicate
        rev_dup = self.engine.record_profile_upgrade(upgrade_note="No-op repeat")
        self.assertEqual(rev_dup["revision_num"], 1)
        self.assertFalse(rev_dup["created_new"])

        self.engine.upsert_application_tracker(
            company="OpenOld", role_title="DA", campaign_status="preparing_cv", compiled_ssot_revision=1
        )
        self.engine.upsert_application_tracker(
            company="OpenFresh", role_title="BI", campaign_status="cv_submitted", compiled_ssot_revision=1
        )
        self.engine.upsert_application_tracker(
            company="ClosedOld", role_title="DE", campaign_status="rejected", compiled_ssot_revision=1
        )

        # Perform 29 real upgrades -> revision 30 (triggers auto compaction at 25)
        exp_path = self.ws / "metadata" / "portfolio" / "experiences" / "exp_sample.template.md"
        base_text = exp_path.read_text(encoding="utf-8")
        for idx in range(2, 31):
            exp_path.write_text(f"{base_text}\n- Upgrade step {idx} improving recall by {idx}%.\n", encoding="utf-8")
            rev = self.engine.record_profile_upgrade(upgrade_note=f"Rev {idx}", auto_optimize=True)
            self.assertEqual(rev["revision_num"], idx)

        stale = self.engine.detect_stale_applications(ref_date=self.ref_date)
        self.assertEqual(stale["latest_revision"], 30)
        self.assertEqual(stale["stale_count"], 2)  # ClosedOld excluded

        # Recompile OpenFresh at rev 30
        updated_rev = self.engine.mark_application_compiled_at_latest_revision("openfresh_bi")
        self.assertEqual(updated_rev, 30)
        stale_after = self.engine.detect_stale_applications(ref_date=self.ref_date)
        self.assertEqual(stale_after["stale_count"], 1)
        self.assertEqual(stale_after["stale_applications"][0]["company"], "OpenOld")

    def test_followup_csv_roundtrip_and_formula_injection_defense(self):
        self.engine.upsert_application_tracker(
            company="=HYPERLINK(\"bad\")",
            role_title="Analyst",
            domain="Fintech",
            campaign_status="interviewing",
            cv_submitted_date="2026-06-01",
            skill_keywords={"required": ["Python", "SQL"], "preferred": ["dbt"], "domain": ["Fintech"]},
            rounds=[{"round_number": 1, "interview_date": "2026-06-05", "format_interviewer": "Tech Lead", "result": "passed"}],
        )
        log = self.engine.add_followup_log(
            "APP-001",
            interaction_date="2026-06-05",
            channel="online_video_call",
            interview_round="round_1",
            summary_questions="Explain window functions",
            key_learnings="Show execution plans",
            next_step="Prepare case study",
        )
        self.assertEqual(log["channel"], "online_video_call")
        logs = self.engine.list_followup_logs("APP-001")
        self.assertEqual(len(logs), 1)

        csv_text = self.engine.export_tracker_csv(ref_date=self.ref_date)
        self.assertIn("'=HYPERLINK", csv_text, "Formula injection prefix must be neutralized")

        # Re-import into clean workspace
        with tempfile.TemporaryDirectory() as td2:
            ws2 = Path(td2).resolve()
            _seed_workspace(ws2)
            eng2 = CampaignTrackerEngine(workspace_dir=ws2)
            stats = eng2.import_tracker_csv(csv_text)
            self.assertEqual(stats["imported"], 1)
            self.assertEqual(stats["skipped"], 0)
            items = eng2.list_enriched_applications(ref_date=self.ref_date)
            self.assertEqual(items[0]["rounds"][1]["result"], "passed")

    def test_zero_secret_guardrail_and_sentinels_pass(self):
        fake_gh = "ghp_" + ("X" * 36)
        fake_ai = "AIza" + ("Y" * 35)
        with self.assertRaises(ValueError):
            self.engine.upsert_application_tracker(
                company="SafeCo", role_title="DA", hr_contact_alias=fake_gh
            )
        self.engine.upsert_application_tracker(company="SafeCo", role_title="DA", domain="Fintech")
        with self.assertRaises(ValueError):
            self.engine.add_followup_log("APP-001", "2026-06-10", summary_questions=fake_ai)

        self.assertTrue(CampaignAnalyticsSentinel(self.ws, db=self.engine.db).run_audit())
        self.assertTrue(DatabaseIntegritySentinel(self.ws).run_audit())

    def test_pdk_campaign_stats_readonly_and_json(self):
        # 1. Fresh uninitialized workspace must NOT create .state/career_os.db
        with tempfile.TemporaryDirectory() as td_fresh:
            ws_fresh = Path(td_fresh).resolve()
            _seed_workspace(ws_fresh)
            cli = PDKCommandLineInterface(workspace_dir=ws_fresh)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.run(["campaign-stats", "--json"])
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            self.assertFalse(data["initialized"])
            self.assertFalse((ws_fresh / ".state" / "career_os.db").exists())

        # 2. Initialized workspace with campaign data returns full JSON stats
        self.engine.record_profile_upgrade(upgrade_note="v1")
        self.engine.upsert_application_tracker(
            company="StatCo", role_title="DA", campaign_status="cv_submitted",
            cv_submitted_date="2026-06-01", skill_keywords=["Python", "SQL"],
        )
        cli2 = PDKCommandLineInterface(workspace_dir=self.ws)
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = cli2.run(["campaign-stats", "--json"])
        self.assertEqual(rc2, 0)
        data2 = json.loads(buf2.getvalue())
        self.assertTrue(data2["campaign_ready"])
        self.assertEqual(data2["weekly_cockpit"]["total_applications"], 1)


if __name__ == "__main__":
    unittest.main()
