#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Longitudinal 1-Profile Evolution & Multi-JD Campaign Analytics Engine (Architecture v2.2 - OOP).

Integrates the anonymized 7-sheet 'theme cho xóm' analytical model directly into CareerOS SQLite:
- Layer 1: CampaignConfigManager       — Dynamic protocol schema loader & status mapper.
- Layer 2: CampaignGuardrailEvaluator  — Zero-secret checks, enum/date guards, CSV formula defense,
                                         deterministic priority scoring (0..100, p0..p3), SLA & round derivation.
- Layer 3: CampaignSQLiteAdapter       — Normalized 4-table extension schema (profile_revisions,
                                         application_tracker_meta, interview_rounds, followup_logs)
                                         + FTS5 optimize & WAL checkpoint compaction.
- Layer 4: CampaignAnalyticsSentinel   — AbstractSentinel auditing FK integrity, contiguous revisions,
                                         zero secrets, enum compliance, and priority bounds.
- Facade:  CampaignTrackerEngine       — 1-profile revision snapshots, stale-CV impact detection,
                                         Weekly SLA Cockpit, 4-Round Funnel Bottleneck Diagnostics,
                                         Keyword/Role/Level/Domain Conversion ROI, and CSV round-trip.

Zero third-party dependencies (pure Python stdlib). Zero PII. Zero hardcoded local paths.
"""

import csv
import io
import json
import re
import sqlite3
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from .config import normalize_slug, resolve_workspace_root
from .database import CareerOSDatabase, DatabaseGuardrailEvaluator, _sha256_bytes, _utc_now_iso
from .sentinels import AbstractSentinel

CAMPAIGN_TABLES: Tuple[str, ...] = (
    "profile_revisions",
    "application_tracker_meta",
    "interview_rounds",
    "followup_logs",
)

CAMPAIGN_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS profile_revisions (
    id                     TEXT PRIMARY KEY,
    profile_id             TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    revision_num           INTEGER NOT NULL,
    ssot_manifest_sha256   TEXT NOT NULL,
    changed_docs_count     INTEGER NOT NULL DEFAULT 0,
    total_docs_count       INTEGER NOT NULL DEFAULT 0,
    total_chunks_count     INTEGER NOT NULL DEFAULT 0,
    verified_metrics_count INTEGER NOT NULL DEFAULT 0,
    upgrade_note           TEXT NOT NULL DEFAULT '',
    created_at             TEXT NOT NULL,
    UNIQUE(profile_id, revision_num)
);

CREATE TABLE IF NOT EXISTS application_tracker_meta (
    application_id         TEXT PRIMARY KEY REFERENCES applications(id) ON DELETE CASCADE,
    profile_id             TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    app_code               TEXT NOT NULL,
    level_group            TEXT NOT NULL DEFAULT 'middle',
    work_mode              TEXT NOT NULL DEFAULT 'hybrid',
    location               TEXT NOT NULL DEFAULT '',
    domain                 TEXT NOT NULL DEFAULT 'Other',
    salary_min             REAL NOT NULL DEFAULT 0.0,
    salary_max             REAL NOT NULL DEFAULT 0.0,
    application_source     TEXT NOT NULL DEFAULT 'linkedin',
    hr_contact_alias       TEXT NOT NULL DEFAULT '',
    jd_saved_date          TEXT NOT NULL DEFAULT '',
    application_deadline   TEXT NOT NULL DEFAULT '',
    custom_cv_status       TEXT NOT NULL DEFAULT 'not_created',
    ats_check_status       TEXT NOT NULL DEFAULT 'not_checked',
    compiled_ssot_revision INTEGER NOT NULL DEFAULT 0,
    campaign_status        TEXT NOT NULL DEFAULT 'preparing_cv',
    cv_submitted_date      TEXT NOT NULL DEFAULT '',
    next_action            TEXT NOT NULL DEFAULT '',
    action_due_date        TEXT NOT NULL DEFAULT '',
    interest_level         INTEGER NOT NULL DEFAULT 3 CHECK (interest_level BETWEEN 1 AND 5),
    jd_match_score         INTEGER NOT NULL DEFAULT 3 CHECK (jd_match_score BETWEEN 1 AND 5),
    has_offer              INTEGER NOT NULL DEFAULT 0 CHECK (has_offer IN (0, 1)),
    offer_package_text     TEXT NOT NULL DEFAULT '',
    offer_deadline         TEXT NOT NULL DEFAULT '',
    final_decision         TEXT NOT NULL DEFAULT 'not_applicable',
    rejection_reason       TEXT NOT NULL DEFAULT 'none',
    jd_keywords_json       TEXT NOT NULL DEFAULT '{"required":[],"preferred":[],"domain":[]}',
    updated_at             TEXT NOT NULL,
    UNIQUE(profile_id, app_code)
);

CREATE TABLE IF NOT EXISTS interview_rounds (
    id                 TEXT PRIMARY KEY,
    application_id     TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    round_number       INTEGER NOT NULL CHECK (round_number BETWEEN 1 AND 4),
    interview_date     TEXT NOT NULL DEFAULT '',
    format_interviewer TEXT NOT NULL DEFAULT '',
    result             TEXT NOT NULL DEFAULT 'not_started',
    notes              TEXT NOT NULL DEFAULT '',
    updated_at         TEXT NOT NULL,
    UNIQUE(application_id, round_number)
);

CREATE TABLE IF NOT EXISTS followup_logs (
    id                TEXT PRIMARY KEY,
    application_id    TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    profile_id        TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    interview_round   TEXT NOT NULL DEFAULT 'general',
    interaction_date  TEXT NOT NULL,
    channel           TEXT NOT NULL DEFAULT 'email',
    summary_questions TEXT NOT NULL DEFAULT '',
    key_learnings     TEXT NOT NULL DEFAULT '',
    next_step         TEXT NOT NULL DEFAULT '',
    created_at        TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_prof_rev_profile_num ON profile_revisions(profile_id, revision_num DESC);
CREATE INDEX IF NOT EXISTS idx_app_meta_profile_status ON application_tracker_meta(profile_id, campaign_status);
CREATE INDEX IF NOT EXISTS idx_app_meta_domain ON application_tracker_meta(profile_id, domain);
CREATE INDEX IF NOT EXISTS idx_app_meta_compiled_rev ON application_tracker_meta(profile_id, compiled_ssot_revision);
CREATE INDEX IF NOT EXISTS idx_rounds_app ON interview_rounds(application_id, round_number);
CREATE INDEX IF NOT EXISTS idx_followup_profile_date ON followup_logs(profile_id, interaction_date DESC);
CREATE INDEX IF NOT EXISTS idx_followup_app ON followup_logs(application_id, interaction_date DESC);
"""

CSV_EXPORT_COLUMNS: Tuple[str, ...] = (
    "app_code",
    "company",
    "role_title",
    "level_group",
    "work_mode",
    "location",
    "domain",
    "salary_min",
    "salary_max",
    "application_source",
    "hr_contact_alias",
    "jd_saved_date",
    "application_deadline",
    "custom_cv_status",
    "ats_check_status",
    "compiled_ssot_revision",
    "campaign_status",
    "current_round",
    "cv_submitted_date",
    "next_action",
    "action_due_date",
    "next_step_alert",
    "interest_level",
    "jd_match_score",
    "priority_score",
    "priority_tier",
    "last_touchpoint_date",
    "days_waiting",
    "hr_response_status",
    "r1_date",
    "r1_format",
    "r1_result",
    "r2_date",
    "r2_format",
    "r2_result",
    "r3_date",
    "r3_format",
    "r3_result",
    "r4_date",
    "r4_format",
    "r4_result",
    "final_interview_round",
    "has_offer",
    "offer_package_text",
    "offer_deadline",
    "final_decision",
    "rejection_reason",
    "skill_keywords",
)


def _today_date() -> date:
    return datetime.now(timezone.utc).date()


def _coerce_date(ref: Optional[Union[date, str]]) -> date:
    if ref is None:
        return _today_date()
    if isinstance(ref, date):
        return ref
    parsed = CampaignGuardrailEvaluator.parse_iso_date(str(ref))
    return parsed if parsed is not None else _today_date()


def _deep_merge_dict(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge_dict(merged[k], v)
        else:
            merged[k] = v
    return merged


# =============================================================================
# LAYER 1: CampaignConfigManager
# =============================================================================

class CampaignConfigManager:
    """Loads centralized campaign analytics protocol with zero-dependency built-in fallback."""

    PROTOCOL_REL_PATH = ".agents/protocols/campaign_tracker_xom_schema.json"

    DEFAULT_SCHEMA: Dict[str, Any] = {
        "schema_version": "1.0.0",
        "template_codename": "theme_xom_campaign_analytics",
        "controlled_vocabularies": {
            "level_groups": [
                "intern",
                "fresher",
                "junior",
                "middle",
                "senior",
                "lead",
                "manager",
                "director",
                "fullstack",
            ],
            "work_modes": ["onsite", "hybrid", "remote"],
            "application_sources": [
                "linkedin",
                "topcv",
                "vietnamworks",
                "itviec",
                "careerbuilder",
                "company_website",
                "referral",
                "headhunter",
                "other",
            ],
            "domains": [
                "E-commerce",
                "Fintech",
                "Banking & Finance",
                "Software & IT Services",
                "Mobility & SuperApp",
                "Gaming & Digital Media",
                "SaaS & Enterprise",
                "Retail & FMCG",
                "Other",
            ],
            "custom_cv_statuses": ["not_created", "drafting", "ready_to_send", "sent"],
            "ats_check_statuses": ["not_checked", "passed", "needs_revision"],
            "open_statuses": [
                "preparing_cv",
                "cv_submitted",
                "waiting_response",
                "interviewing",
                "offer_received",
                "negotiating",
            ],
            "closed_statuses": [
                "rejected",
                "withdrawn",
                "closed_expired",
                "offer_accepted",
                "offer_declined",
                "ghosted",
            ],
            "round_results": [
                "not_started",
                "pending_schedule",
                "pending_result",
                "passed",
                "failed",
                "cancelled",
            ],
            "final_decisions": ["not_applicable", "considering", "accepted", "declined"],
            "rejection_reasons": [
                "none",
                "jd_mismatch",
                "technical_skills",
                "culture_fit",
                "salary_mismatch",
                "ghosted",
                "role_closed",
                "other",
            ],
            "followup_channels": [
                "online_video_call",
                "online_live_coding",
                "email",
                "linkedin",
                "phone",
                "onsite",
                "other",
            ],
        },
        "priority_scoring": {
            "stage_weights": {
                "offer": 35,
                "offer_received": 35,
                "negotiating": 35,
                "round_4": 30,
                "round_3": 25,
                "round_2": 20,
                "round_1": 15,
                "preparing_cv": 12,
                "cv_submitted": 10,
                "waiting_response": 10,
                "closed": 0,
            },
            "urgency_weights": {
                "overdue_or_today_max_days": 0,
                "overdue_or_today_points": 25,
                "short_window_max_days": 3,
                "short_window_points": 20,
                "week_window_max_days": 7,
                "week_window_points": 12,
                "default_points": 5,
            },
            "interest_multiplier": 4,
            "jd_match_multiplier": 4,
            "tier_thresholds": {
                "p0": 80,
                "p1": 60,
                "p2": 40,
                "p3": 0,
            },
        },
        "sla_thresholds": {
            "due_soon_days": 2,
            "hr_followup_days": 7,
            "hr_ghosted_days": 14,
            "offer_expiring_days": 7,
            "weekly_window_days": 7,
            "top_priority_queue_limit": 16,
        },
        "longitudinal_maintenance": {
            "optimize_every_n_revisions": 25,
            "wal_checkpoint_mode": "TRUNCATE",
            "incremental_vacuum_pages": 32,
        },
    }

    CAMPAIGN_TO_CORE_STATUS: Dict[str, str] = {
        "preparing_cv": "draft",
        "cv_submitted": "applied",
        "waiting_response": "applied",
        "interviewing": "interviewing",
        "offer_received": "offered",
        "negotiating": "offered",
        "offer_accepted": "archived",
        "rejected": "rejected",
        "offer_declined": "rejected",
        "withdrawn": "archived",
        "closed_expired": "archived",
        "ghosted": "archived",
    }

    CORE_TO_CAMPAIGN_STATUS: Dict[str, str] = {
        "draft": "preparing_cv",
        "tailored": "preparing_cv",
        "validated": "preparing_cv",
        "compiled": "preparing_cv",
        "applied": "cv_submitted",
        "interviewing": "interviewing",
        "offered": "offer_received",
        "rejected": "rejected",
        "archived": "closed_expired",
    }

    def __init__(self, workspace_dir: Optional[Path] = None):
        self.workspace_dir = (workspace_dir or resolve_workspace_root()).resolve()
        self.schema_path = self.workspace_dir / self.PROTOCOL_REL_PATH
        self.schema: Dict[str, Any] = self._load_schema()

    def _load_schema(self) -> Dict[str, Any]:
        if self.schema_path.is_file():
            try:
                loaded = json.loads(self.schema_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    return _deep_merge_dict(self.DEFAULT_SCHEMA, loaded)
            except (OSError, json.JSONDecodeError):
                pass
        return _deep_merge_dict(self.DEFAULT_SCHEMA, {})

    @property
    def vocab(self) -> Dict[str, List[str]]:
        return self.schema["controlled_vocabularies"]

    @property
    def open_statuses(self) -> set:
        return set(self.vocab["open_statuses"])

    @property
    def closed_statuses(self) -> set:
        return set(self.vocab["closed_statuses"])

    @property
    def all_campaign_statuses(self) -> set:
        return self.open_statuses | self.closed_statuses

    @property
    def scoring(self) -> Dict[str, Any]:
        return self.schema["priority_scoring"]

    @property
    def sla(self) -> Dict[str, Any]:
        return self.schema["sla_thresholds"]

    @property
    def maintenance(self) -> Dict[str, Any]:
        return self.schema["longitudinal_maintenance"]

    def map_to_core_status(self, campaign_status: str) -> str:
        return self.CAMPAIGN_TO_CORE_STATUS.get(campaign_status, "draft")

    def map_from_core_status(self, core_status: str) -> str:
        return self.CORE_TO_CAMPAIGN_STATUS.get(core_status, "preparing_cv")


# =============================================================================
# LAYER 2: CampaignGuardrailEvaluator
# =============================================================================

class CampaignGuardrailEvaluator:
    """Enforces zero-secret checks, enum/date guards, CSV safety, and exact scoring formulas."""

    ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
    ROUND_ORDER: Tuple[int, ...] = (4, 3, 2, 1)

    def __init__(self, workspace_dir: Path, config_mgr: CampaignConfigManager):
        self.workspace_dir = workspace_dir.resolve()
        self.config_mgr = config_mgr
        self.db_guardrail = DatabaseGuardrailEvaluator(self.workspace_dir)

    def assert_no_secrets(self, context_label: str, field_map: Dict[str, Any]) -> None:
        for key, value in field_map.items():
            if value is not None:
                self.db_guardrail.assert_no_secrets(context_label, key, value)

    @classmethod
    def parse_iso_date(cls, raw: Optional[str]) -> Optional[date]:
        if not raw:
            return None
        s = str(raw).strip()
        if not s:
            return None
        if not cls.ISO_DATE_RE.fullmatch(s):
            return None
        try:
            return date.fromisoformat(s)
        except ValueError:
            return None

    def validate_iso_date(self, field_name: str, raw: Optional[str]) -> str:
        if raw is None or not str(raw).strip():
            return ""
        s = str(raw).strip()
        if not self.parse_iso_date(s):
            raise ValueError(
                f"Campaign Guardrail: Invalid ISO date '{s}' for '{field_name}'. Expected YYYY-MM-DD."
            )
        return s

    def validate_enum(self, field_name: str, value: str, allowed: Sequence[str], default: str) -> str:
        clean = (value or "").strip()
        if not clean:
            return default
        lookup = {a.lower(): a for a in allowed}
        if clean.lower() not in lookup:
            raise ValueError(
                f"Campaign Guardrail: Invalid value '{clean}' for '{field_name}'. Allowed: {list(allowed)}."
            )
        return lookup[clean.lower()]

    def validate_score_1_5(self, field_name: str, value: Any, default: int = 3) -> int:
        if value is None or str(value).strip() == "":
            return default
        parsed = int(value)
        if parsed < 1 or parsed > 5:
            raise ValueError(f"Campaign Guardrail: '{field_name}' must be between 1 and 5 (got {parsed}).")
        return parsed

    def validate_non_negative_float(self, field_name: str, value: Any) -> float:
        if value is None or str(value).strip() == "":
            return 0.0
        parsed = float(value)
        if parsed < 0:
            raise ValueError(f"Campaign Guardrail: '{field_name}' cannot be negative (got {parsed}).")
        return parsed

    def sanitize_csv_cell(self, value: Any) -> str:
        """Neutralizes spreadsheet formula injection (CWE-1236) on CSV export."""
        text = "" if value is None else str(value)
        if text and text[0] in self.CSV_FORMULA_PREFIXES:
            return "'" + text
        return text

    @staticmethod
    def normalize_skill_keywords(
        raw_keywords: Optional[Union[str, List[str], Dict[str, List[str]]]]
    ) -> Dict[str, List[str]]:
        """Normalizes keyword inputs into structured {required, preferred, domain} lists."""
        def _clean_list(items: Sequence[Any]) -> List[str]:
            seen = set()
            out: List[str] = []
            for item in items:
                tok = str(item).strip()
                if not tok:
                    continue
                low = tok.casefold()
                if low not in seen:
                    seen.add(low)
                    out.append(tok)
            return out

        if raw_keywords is None:
            return {"required": [], "preferred": [], "domain": []}
        if isinstance(raw_keywords, dict):
            return {
                "required": _clean_list(raw_keywords.get("required") or []),
                "preferred": _clean_list(raw_keywords.get("preferred") or []),
                "domain": _clean_list(raw_keywords.get("domain") or []),
            }
        if isinstance(raw_keywords, list):
            return {"required": _clean_list(raw_keywords), "preferred": [], "domain": []}
        text = str(raw_keywords).strip()
        if not text:
            return {"required": [], "preferred": [], "domain": []}
        if text.startswith("{"):
            try:
                loaded = json.loads(text)
                if isinstance(loaded, dict):
                    return CampaignGuardrailEvaluator.normalize_skill_keywords(loaded)
            except json.JSONDecodeError:
                pass
        if text.startswith("["):
            try:
                loaded = json.loads(text)
                if isinstance(loaded, list):
                    return CampaignGuardrailEvaluator.normalize_skill_keywords(loaded)
            except json.JSONDecodeError:
                pass
        parts = [p.strip() for p in re.split(r"[,;|/]\s*", text) if p.strip()]
        return {"required": _clean_list(parts), "preferred": [], "domain": []}

    @staticmethod
    def flatten_keywords(kw_struct: Dict[str, List[str]]) -> List[str]:
        seen = set()
        out: List[str] = []
        for bucket in ("required", "preferred", "domain"):
            for tok in kw_struct.get(bucket) or []:
                low = tok.casefold()
                if low not in seen:
                    seen.add(low)
                    out.append(tok)
        return out

    def derive_current_round(
        self,
        is_open: bool,
        campaign_status: str,
        has_offer: bool,
        round_results: Dict[int, str],
    ) -> str:
        if not is_open:
            return "closed"
        if has_offer or campaign_status in ("offer_received", "negotiating"):
            return "offer"
        for r in self.ROUND_ORDER:
            res = str(round_results.get(r, "not_started"))
            if res and res != "not_started":
                return f"round_{r}"
        if campaign_status == "preparing_cv":
            return "preparing_cv"
        return "cv_submitted"

    def derive_final_interview_round(
        self,
        campaign_status: str,
        cv_submitted_date: str,
        round_results: Dict[int, str],
    ) -> str:
        for r in self.ROUND_ORDER:
            res = str(round_results.get(r, "not_started"))
            if res and res != "not_started":
                return f"round_{r}"
        if cv_submitted_date or campaign_status != "preparing_cv":
            return "cv_scan"
        return "cv_not_submitted"

    def _earliest_due_delta_days(self, due_dates: Sequence[str], ref_date: date) -> Optional[int]:
        parsed_dates = [d for d in (self.parse_iso_date(x) for x in due_dates) if d is not None]
        if not parsed_dates:
            return None
        earliest = min(parsed_dates)
        return (earliest - ref_date).days

    def compute_next_step_alert(
        self,
        is_open: bool,
        due_dates: Sequence[str],
        ref_date: date,
    ) -> str:
        if not is_open:
            return "closed"
        delta = self._earliest_due_delta_days(due_dates, ref_date)
        if delta is None:
            return "no_deadline"
        if delta < 0:
            return "overdue"
        if delta == 0:
            return "today"
        if delta <= int(self.config_mgr.sla["due_soon_days"]):
            return "due_soon"
        return "on_track"

    def compute_hr_response_sla(
        self,
        is_open: bool,
        campaign_status: str,
        has_offer: bool,
        cv_submitted_date: str,
        rounds: Sequence[Dict[str, Any]],
        ref_date: date,
    ) -> Tuple[str, int, str]:
        """Returns (last_touchpoint_date_iso, days_waiting, hr_response_status)."""
        ref_iso = ref_date.isoformat()
        touchpoints: List[date] = []
        sub_dt = self.parse_iso_date(cv_submitted_date)
        if sub_dt is not None and sub_dt <= ref_date:
            touchpoints.append(sub_dt)

        has_future_or_pending_sched = False
        for rnd in rounds:
            r_res = str(rnd.get("result") or "not_started")
            r_dt_str = str(rnd.get("interview_date") or "")
            r_dt = self.parse_iso_date(r_dt_str)
            if r_res == "pending_schedule":
                has_future_or_pending_sched = True
            if r_dt is not None:
                if r_dt_str > ref_iso:
                    has_future_or_pending_sched = True
                else:
                    touchpoints.append(r_dt)

        if touchpoints:
            last_dt = max(touchpoints)
            last_iso = last_dt.isoformat()
            days_waiting = max(0, (ref_date - last_dt).days)
        else:
            last_iso = ""
            days_waiting = 0

        if not is_open:
            return last_iso, days_waiting, "closed"
        if has_offer or campaign_status in ("offer_received", "negotiating"):
            return last_iso, days_waiting, "offer_received"
        if has_future_or_pending_sched:
            return last_iso, days_waiting, "interview_scheduled"
        if campaign_status == "preparing_cv" and not cv_submitted_date:
            return last_iso, days_waiting, "cv_not_submitted"

        ghost_days = int(self.config_mgr.sla["hr_ghosted_days"])
        followup_days = int(self.config_mgr.sla["hr_followup_days"])
        if days_waiting >= ghost_days:
            return last_iso, days_waiting, "ghosted_14d_plus"
        if days_waiting >= followup_days:
            return last_iso, days_waiting, "follow_up_hr_7d_plus"
        return last_iso, days_waiting, "waiting_under_7d"

    def compute_priority_score_and_tier(
        self,
        is_open: bool,
        current_round: str,
        campaign_status: str,
        has_offer: bool,
        due_dates: Sequence[str],
        interest_level: int,
        jd_match_score: int,
        ref_date: date,
    ) -> Tuple[int, str]:
        """Exact 'theme cho xóm' 0..100 formula: stage(<=35) + urgency(<=25) + 4*interest + 4*match."""
        if not is_open:
            return 0, "closed"

        scoring = self.config_mgr.scoring
        sw = scoring["stage_weights"]
        if has_offer or current_round == "offer":
            stage_score = int(sw.get("offer_received", 35))
        else:
            stage_score = int(sw.get(current_round, sw.get(campaign_status, 10)))

        uw = scoring["urgency_weights"]
        delta = self._earliest_due_delta_days(due_dates, ref_date)
        if delta is None:
            urgency_score = int(uw["default_points"])
        elif delta <= int(uw["overdue_or_today_max_days"]):
            urgency_score = int(uw["overdue_or_today_points"])
        elif delta <= int(uw["short_window_max_days"]):
            urgency_score = int(uw["short_window_points"])
        elif delta <= int(uw["week_window_max_days"]):
            urgency_score = int(uw["week_window_points"])
        else:
            urgency_score = int(uw["default_points"])

        raw_score = (
            stage_score
            + urgency_score
            + int(scoring["interest_multiplier"]) * int(interest_level)
            + int(scoring["jd_match_multiplier"]) * int(jd_match_score)
        )
        score = max(0, min(100, raw_score))
        tiers = scoring["tier_thresholds"]
        if score >= int(tiers["p0"]):
            tier = "p0"
        elif score >= int(tiers["p1"]):
            tier = "p1"
        elif score >= int(tiers["p2"]):
            tier = "p2"
        else:
            tier = "p3"
        return score, tier


# =============================================================================
# LAYER 3: CampaignSQLiteAdapter
# =============================================================================

class CampaignSQLiteAdapter:
    """Manages idempotent campaign extension tables and single-profile storage compaction."""

    ALLOWED_CHECKPOINT_MODES = {"PASSIVE", "FULL", "RESTART", "TRUNCATE"}

    def __init__(self, db: CareerOSDatabase, config_mgr: CampaignConfigManager):
        self.db = db
        self.config_mgr = config_mgr

    def ensure_schema(self) -> None:
        self.db.initialize()
        with self.db.adapter.connect() as conn:
            conn.executescript(CAMPAIGN_SCHEMA_SQL)
            self.db.adapter._apply_pragmas(conn, is_new=False)

    def has_campaign_tables(self) -> bool:
        if not self.db.is_initialized():
            return False
        with self.db.adapter.connect() as conn:
            rows = {
                str(r[0])
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
            }
            return all(t in rows for t in CAMPAIGN_TABLES)

    def optimize_single_profile_storage(self) -> Dict[str, Any]:
        """Compacts FTS5 inverted segments, runs incremental vacuum, and truncates WAL."""
        maint = self.config_mgr.maintenance
        mode = str(maint.get("wal_checkpoint_mode", "TRUNCATE")).upper()
        if mode not in self.ALLOWED_CHECKPOINT_MODES:
            mode = "TRUNCATE"
        vac_pages = max(1, min(1024, int(maint.get("incremental_vacuum_pages", 32))))

        fts_optimized = False
        wal_result: Tuple[int, int, int] = (0, 0, 0)
        with self.db.adapter.connect() as conn:
            if self.db.adapter.supports_fts5(conn):
                try:
                    conn.execute("INSERT INTO ssot_chunks_fts(ssot_chunks_fts) VALUES('optimize');")
                    fts_optimized = True
                except sqlite3.Error:
                    fts_optimized = False
            try:
                conn.execute(f"PRAGMA incremental_vacuum({vac_pages});")
            except sqlite3.Error:
                pass
            try:
                row = conn.execute(f"PRAGMA wal_checkpoint({mode});").fetchone()
                if row:
                    wal_result = (int(row[0]), int(row[1]), int(row[2]))
            except sqlite3.Error:
                pass

        return {
            "fts_optimized": fts_optimized,
            "wal_checkpoint_mode": mode,
            "wal_busy": wal_result[0],
            "wal_log_pages": wal_result[1],
            "wal_checkpointed_pages": wal_result[2],
            "vacuum_pages": vac_pages,
        }


# =============================================================================
# LAYER 4: CampaignAnalyticsSentinel (AbstractSentinel Subclass)
# =============================================================================

class CampaignAnalyticsSentinel(AbstractSentinel):
    """Audits campaign extension tables for zero secrets, enum validity, FK health, and contiguous revisions."""

    def __init__(self, workspace_root: Path, db: Optional[CareerOSDatabase] = None):
        super().__init__(workspace_root)
        self.db = db or CareerOSDatabase(self.workspace_root)
        self.config_mgr = CampaignConfigManager(self.workspace_root)
        self.guardrail = CampaignGuardrailEvaluator(self.workspace_root, self.config_mgr)
        self.sql_adapter = CampaignSQLiteAdapter(self.db, self.config_mgr)

    def run_audit(self, json_mode: bool = False) -> bool:
        self.errors.clear()
        self.warnings.clear()

        if not self.sql_adapter.has_campaign_tables():
            if json_mode:
                print(json.dumps({"status": "PASS", "initialized": False, "error_count": 0, "errors": []}))
            return True

        try:
            with self.db.adapter.connect() as conn:
                fk_rows = conn.execute("PRAGMA foreign_key_check;").fetchall()
                if fk_rows:
                    self.errors.append(f"[CAMPAIGN FK VIOLATION] Found {len(fk_rows)} broken FK row(s).")

                # Contiguous revision_num per profile
                rev_rows = conn.execute(
                    "SELECT profile_id, revision_num FROM profile_revisions ORDER BY profile_id, revision_num ASC;"
                ).fetchall()
                expected_by_profile: Dict[str, int] = defaultdict(lambda: 1)
                for r in rev_rows:
                    pid = str(r["profile_id"])
                    rev_num = int(r["revision_num"])
                    if rev_num != expected_by_profile[pid]:
                        self.errors.append(
                            f"[REVISION GAP] profile={pid} expected revision {expected_by_profile[pid]}, got {rev_num}."
                        )
                    expected_by_profile[pid] = rev_num + 1

                # Check secrets & enums in application_tracker_meta
                valid_statuses = self.config_mgr.all_campaign_statuses
                meta_rows = conn.execute("SELECT * FROM application_tracker_meta;").fetchall()
                for row in meta_rows:
                    if str(row["campaign_status"]) not in valid_statuses:
                        self.errors.append(
                            f"[ENUM VIOLATION] app_code={row['app_code']} invalid status '{row['campaign_status']}'."
                        )
                    try:
                        self.guardrail.assert_no_secrets(
                            f"application_tracker_meta:{row['app_code']}",
                            {
                                "hr_contact_alias": row["hr_contact_alias"],
                                "next_action": row["next_action"],
                                "offer_package_text": row["offer_package_text"],
                                "jd_keywords_json": row["jd_keywords_json"],
                            },
                        )
                    except ValueError as err:
                        self.errors.append(str(err))

                # Check secrets in interview_rounds
                for row in conn.execute("SELECT id, format_interviewer, notes FROM interview_rounds;").fetchall():
                    try:
                        self.guardrail.assert_no_secrets(
                            f"interview_rounds:{row['id']}",
                            {"format_interviewer": row["format_interviewer"], "notes": row["notes"]},
                        )
                    except ValueError as err:
                        self.errors.append(str(err))

                # Check secrets in followup_logs
                for row in conn.execute(
                    "SELECT id, summary_questions, key_learnings, next_step FROM followup_logs;"
                ).fetchall():
                    try:
                        self.guardrail.assert_no_secrets(
                            f"followup_logs:{row['id']}",
                            {
                                "summary_questions": row["summary_questions"],
                                "key_learnings": row["key_learnings"],
                                "next_step": row["next_step"],
                            },
                        )
                    except ValueError as err:
                        self.errors.append(str(err))
        except Exception as exc:
            self.errors.append(f"[CAMPAIGN AUDIT EXCEPTION] {exc}")

        passed = len(self.errors) == 0
        if json_mode:
            print(json.dumps({
                "status": "PASS" if passed else "FAIL",
                "initialized": True,
                "error_count": len(self.errors),
                "errors": self.errors,
            }, indent=2, ensure_ascii=False))
        return passed


# =============================================================================
# UNIFIED FACADE: CampaignTrackerEngine
# =============================================================================

class CampaignTrackerEngine:
    """
    Orchestrates 1-User 1-Profile longitudinal upgrades, stale-CV detection,
    and full 'theme cho xóm' 7-sheet multi-JD campaign analytics on top of CareerOSDatabase.
    """

    def __init__(
        self,
        workspace_dir: Optional[Path] = None,
        db: Optional[CareerOSDatabase] = None,
    ):
        self.workspace_dir = (workspace_dir or (db.workspace_dir if db else resolve_workspace_root())).resolve()
        self.db = db or CareerOSDatabase(workspace_dir=self.workspace_dir)
        self.config_mgr = CampaignConfigManager(self.workspace_dir)
        self.guardrail = CampaignGuardrailEvaluator(self.workspace_dir, self.config_mgr)
        self.sql_adapter = CampaignSQLiteAdapter(self.db, self.config_mgr)

    def ensure_schema(self) -> None:
        self.sql_adapter.ensure_schema()

    def is_ready(self) -> bool:
        return self.sql_adapter.has_campaign_tables()

    # -------------------------------------------------------------------------
    # PART A: 1-USER, 1-PROFILE LONGITUDINAL EVOLUTION & STALE-CV DETECTION
    # -------------------------------------------------------------------------

    def _compute_profile_manifest(
        self, conn: sqlite3.Connection, profile_id: str
    ) -> Tuple[str, int, int, int]:
        """Computes deterministic SHA-256 manifest digest of all SSOT docs in a single profile."""
        rows = conn.execute(
            "SELECT rel_path, content_sha256, verified_numbers_json FROM ssot_documents "
            "WHERE profile_id = ? ORDER BY rel_path ASC;",
            (profile_id,),
        ).fetchall()
        hasher_lines: List[str] = []
        unique_metrics = set()
        for r in rows:
            hasher_lines.append(f"{r['rel_path']}:{r['content_sha256']}")
            try:
                for num in json.loads(r["verified_numbers_json"] or "[]"):
                    unique_metrics.add(str(num))
            except json.JSONDecodeError:
                pass
        chunks_cnt = int(
            conn.execute(
                "SELECT COUNT(*) FROM ssot_chunks WHERE profile_id = ?;",
                (profile_id,),
            ).fetchone()[0]
        )
        manifest_sha = _sha256_bytes("\n".join(hasher_lines).encode("utf-8"))
        return manifest_sha, len(rows), chunks_cnt, len(unique_metrics)

    def record_profile_upgrade(
        self,
        upgrade_note: str = "",
        sync_first: bool = True,
        auto_optimize: bool = True,
        profile_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Snapshots a canonical profile upgrade revision; deduplicates identical manifests."""
        self.guardrail.assert_no_secrets("profile_revisions", {"upgrade_note": upgrade_note})
        self.ensure_schema()

        sync_stats = {"indexed_docs": 0, "skipped_unchanged": 0, "pruned_docs": 0, "indexed_chunks": 0}
        if sync_first:
            sync_stats = self.db.sync_ssot_index(profile_id=profile_id)

        created_new = False
        rev_record: Dict[str, Any]
        now = _utc_now_iso()
        with self.db.adapter.transaction() as conn:
            profile_row = self.db._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            manifest_sha, total_docs, total_chunks, metrics_cnt = self._compute_profile_manifest(conn, p_id)

            latest = conn.execute(
                "SELECT * FROM profile_revisions WHERE profile_id = ? ORDER BY revision_num DESC LIMIT 1;",
                (p_id,),
            ).fetchone()
            if latest and str(latest["ssot_manifest_sha256"]) == manifest_sha:
                rev_record = dict(latest)
                rev_record["created_new"] = False
            else:
                next_rev = int(latest["revision_num"]) + 1 if latest else 1
                rev_id = str(uuid.uuid4())
                changed_docs = int(sync_stats.get("indexed_docs", 0)) + int(sync_stats.get("pruned_docs", 0))
                conn.execute(
                    "INSERT INTO profile_revisions "
                    "(id, profile_id, revision_num, ssot_manifest_sha256, changed_docs_count, total_docs_count, total_chunks_count, verified_metrics_count, upgrade_note, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    (
                        rev_id,
                        p_id,
                        next_rev,
                        manifest_sha,
                        changed_docs,
                        total_docs,
                        total_chunks,
                        metrics_cnt,
                        upgrade_note.strip()[:240],
                        now,
                    ),
                )
                self.db._append_audit(
                    conn,
                    actor="user",
                    action="RECORD_PROFILE_UPGRADE",
                    entity_type="profile_revision",
                    entity_id=rev_id,
                    details={"revision_num": next_rev, "changed_docs": changed_docs, "manifest_sha": manifest_sha[:12]},
                )
                rev_record = dict(
                    conn.execute("SELECT * FROM profile_revisions WHERE id = ?;", (rev_id,)).fetchone()
                )
                rev_record["created_new"] = True
                created_new = True

        optimize_every = max(1, int(self.config_mgr.maintenance.get("optimize_every_n_revisions", 25)))
        if auto_optimize and created_new and (int(rev_record["revision_num"]) % optimize_every == 0):
            rev_record["storage_compaction"] = self.sql_adapter.optimize_single_profile_storage()
        else:
            rev_record["storage_compaction"] = None
        rev_record["sync_stats"] = sync_stats
        return rev_record

    def optimize_single_profile_storage(self) -> Dict[str, Any]:
        self.ensure_schema()
        return self.sql_adapter.optimize_single_profile_storage()

    def get_latest_profile_revision(self, profile_id: Optional[str] = None) -> int:
        if not self.is_ready():
            return 0
        with self.db.adapter.connect() as conn:
            profile_row = self.db._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            row = conn.execute(
                "SELECT COALESCE(MAX(revision_num), 0) AS max_rev FROM profile_revisions WHERE profile_id = ?;",
                (p_id,),
            ).fetchone()
            return int(row["max_rev"]) if row else 0

    def get_profile_evolution_history(
        self, limit: int = 50, profile_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if not self.is_ready():
            return []
        bounded = max(1, min(500, int(limit)))
        with self.db.adapter.connect() as conn:
            profile_row = self.db._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            rows = conn.execute(
                "SELECT * FROM profile_revisions WHERE profile_id = ? ORDER BY revision_num DESC LIMIT ?;",
                (p_id, bounded),
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_application_compiled_at_latest_revision(
        self,
        slug_or_id: str,
        ats_check_status: str = "passed",
        custom_cv_status: str = "ready_to_send",
        profile_id: Optional[str] = None,
    ) -> int:
        """Links an application's compiled CV metadata to the active profile's latest SSOT revision."""
        self.ensure_schema()
        clean_ats = self.guardrail.validate_enum(
            "ats_check_status", ats_check_status, self.config_mgr.vocab["ats_check_statuses"], "passed"
        )
        clean_cv = self.guardrail.validate_enum(
            "custom_cv_status", custom_cv_status, self.config_mgr.vocab["custom_cv_statuses"], "ready_to_send"
        )
        now = _utc_now_iso()
        with self.db.adapter.transaction() as conn:
            profile_row = self.db._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            app_row = conn.execute(
                "SELECT id, status FROM applications WHERE profile_id = ? AND (id = ? OR slug = ?);",
                (p_id, slug_or_id, slug_or_id),
            ).fetchone()
            if not app_row:
                raise ValueError(f"Application '{slug_or_id}' not found.")
            app_id = str(app_row["id"])
            rev_row = conn.execute(
                "SELECT COALESCE(MAX(revision_num), 0) AS max_rev FROM profile_revisions WHERE profile_id = ?;",
                (p_id,),
            ).fetchone()
            latest_rev = int(rev_row["max_rev"]) if rev_row else 0

            existing = conn.execute(
                "SELECT application_id FROM application_tracker_meta WHERE application_id = ?;",
                (app_id,),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE application_tracker_meta "
                    "SET compiled_ssot_revision = ?, ats_check_status = ?, custom_cv_status = ?, updated_at = ? "
                    "WHERE application_id = ?;",
                    (latest_rev, clean_ats, clean_cv, now, app_id),
                )
            else:
                app_code = self._next_app_code(conn, p_id)
                c_status = self.config_mgr.map_from_core_status(str(app_row["status"]))
                conn.execute(
                    "INSERT INTO application_tracker_meta "
                    "(application_id, profile_id, app_code, compiled_ssot_revision, ats_check_status, custom_cv_status, campaign_status, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
                    (app_id, p_id, app_code, latest_rev, clean_ats, clean_cv, c_status, now),
                )
            return latest_rev

    def detect_stale_applications(
        self,
        ref_date: Optional[Union[date, str]] = None,
        profile_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Finds all active open JDs whose compiled SSOT revision lags the profile's latest revision."""
        latest_rev = self.get_latest_profile_revision(profile_id=profile_id)
        if not self.is_ready() or latest_rev == 0:
            return {
                "latest_revision": latest_rev,
                "open_applications": 0,
                "stale_count": 0,
                "stale_applications": [],
            }
        enriched = self.list_enriched_applications(ref_date=ref_date, include_closed=False, profile_id=profile_id)
        stale_items = []
        for item in enriched:
            compiled_rev = int(item.get("compiled_ssot_revision") or 0)
            if compiled_rev < latest_rev:
                stale_items.append({
                    "app_code": item["app_code"],
                    "slug": item["slug"],
                    "company": item["company"],
                    "role_title": item["role_title"],
                    "campaign_status": item["campaign_status"],
                    "compiled_ssot_revision": compiled_rev,
                    "revisions_behind": latest_rev - compiled_rev,
                    "priority_score": item["priority_score"],
                    "priority_tier": item["priority_tier"],
                })
        stale_items.sort(key=lambda x: (-x["priority_score"], -x["revisions_behind"], x["app_code"]))
        return {
            "latest_revision": latest_rev,
            "open_applications": len(enriched),
            "stale_count": len(stale_items),
            "stale_applications": stale_items,
        }

    # -------------------------------------------------------------------------
    # PART B: APPLICATION TRACKER, INTERVIEW ROUNDS & FOLLOW-UP LOG CRUD
    # -------------------------------------------------------------------------

    @staticmethod
    def _next_app_code(conn: sqlite3.Connection, profile_id: str) -> str:
        rows = conn.execute(
            "SELECT app_code FROM application_tracker_meta WHERE profile_id = ?;",
            (profile_id,),
        ).fetchall()
        max_num = 0
        for r in rows:
            m = re.search(r"(\d+)$", str(r["app_code"]))
            if m:
                max_num = max(max_num, int(m.group(1)))
        return f"APP-{max_num + 1:03d}"

    def upsert_application_tracker(
        self,
        company: str,
        role_title: str,
        *,
        app_code: Optional[str] = None,
        level_group: str = "middle",
        work_mode: str = "hybrid",
        location: str = "",
        domain: str = "Other",
        salary_min: float = 0.0,
        salary_max: float = 0.0,
        application_source: str = "linkedin",
        hr_contact_alias: str = "",
        jd_saved_date: str = "",
        application_deadline: str = "",
        custom_cv_status: str = "not_created",
        ats_check_status: str = "not_checked",
        compiled_ssot_revision: Optional[int] = None,
        campaign_status: str = "preparing_cv",
        cv_submitted_date: str = "",
        next_action: str = "",
        action_due_date: str = "",
        interest_level: int = 3,
        jd_match_score: int = 3,
        has_offer: bool = False,
        offer_package_text: str = "",
        offer_deadline: str = "",
        final_decision: str = "not_applicable",
        rejection_reason: str = "none",
        skill_keywords: Optional[Union[str, List[str], Dict[str, List[str]]]] = None,
        rounds: Optional[Sequence[Dict[str, Any]]] = None,
        profile_id: Optional[str] = None,
        create_fs_scaffold: bool = False,
    ) -> Dict[str, Any]:
        """Atomically creates or updates an application's 'theme cho xóm' tracker record and rounds."""
        clean_company = company.strip()
        clean_role = role_title.strip()
        if not clean_company or not clean_role:
            raise ValueError("Both company and role_title are required.")

        self.guardrail.assert_no_secrets(
            "upsert_application_tracker",
            {
                "company": clean_company,
                "role_title": clean_role,
                "location": location,
                "hr_contact_alias": hr_contact_alias,
                "next_action": next_action,
                "offer_package_text": offer_package_text,
            },
        )
        vocab = self.config_mgr.vocab
        v_level = self.guardrail.validate_enum("level_group", level_group, vocab["level_groups"], "middle")
        v_mode = self.guardrail.validate_enum("work_mode", work_mode, vocab["work_modes"], "hybrid")
        v_domain = self.guardrail.validate_enum("domain", domain, vocab["domains"], "Other")
        v_source = self.guardrail.validate_enum("application_source", application_source, vocab["application_sources"], "linkedin")
        v_cv_status = self.guardrail.validate_enum("custom_cv_status", custom_cv_status, vocab["custom_cv_statuses"], "not_created")
        v_ats_status = self.guardrail.validate_enum("ats_check_status", ats_check_status, vocab["ats_check_statuses"], "not_checked")
        v_status = self.guardrail.validate_enum(
            "campaign_status", campaign_status, sorted(self.config_mgr.all_campaign_statuses), "preparing_cv"
        )
        v_decision = self.guardrail.validate_enum("final_decision", final_decision, vocab["final_decisions"], "not_applicable")
        v_reject = self.guardrail.validate_enum("rejection_reason", rejection_reason, vocab["rejection_reasons"], "none")
        v_interest = self.guardrail.validate_score_1_5("interest_level", interest_level, 3)
        v_match = self.guardrail.validate_score_1_5("jd_match_score", jd_match_score, 3)
        v_sal_min = self.guardrail.validate_non_negative_float("salary_min", salary_min)
        v_sal_max = self.guardrail.validate_non_negative_float("salary_max", salary_max)
        if v_sal_max and v_sal_min > v_sal_max:
            raise ValueError(f"salary_min ({v_sal_min}) cannot exceed salary_max ({v_sal_max}).")

        v_jd_saved = self.guardrail.validate_iso_date("jd_saved_date", jd_saved_date)
        v_app_dl = self.guardrail.validate_iso_date("application_deadline", application_deadline)
        v_cv_sub = self.guardrail.validate_iso_date("cv_submitted_date", cv_submitted_date)
        v_act_due = self.guardrail.validate_iso_date("action_due_date", action_due_date)
        v_offer_dl = self.guardrail.validate_iso_date("offer_deadline", offer_deadline)

        kw_struct = self.guardrail.normalize_skill_keywords(skill_keywords)
        kw_json = json.dumps(kw_struct, ensure_ascii=False)
        self.guardrail.assert_no_secrets("upsert_application_tracker", {"jd_keywords_json": kw_json})
        flat_kws = self.guardrail.flatten_keywords(kw_struct)

        self.ensure_schema()

        if create_fs_scaffold:
            base_app = self.db.create_application(clean_company, clean_role, profile_id=profile_id)
            slug = str(base_app["slug"])
        else:
            slug = normalize_slug(f"{clean_company}_{clean_role}", default=f"app_{uuid.uuid4().hex[:8]}")

        now = _utc_now_iso()
        core_status = self.config_mgr.map_to_core_status(v_status)
        core_zone = "active" if v_status in self.config_mgr.open_statuses else "archived"

        with self.db.adapter.transaction() as conn:
            profile_row = self.db._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])

            app_row = conn.execute(
                "SELECT id FROM applications WHERE profile_id = ? AND slug = ?;",
                (p_id, slug),
            ).fetchone()
            if app_row:
                app_id = str(app_row["id"])
                conn.execute(
                    "UPDATE applications SET company=?, role_title=?, status=?, storage_zone=?, ats_keywords_json=?, updated_at=? "
                    "WHERE id=?;",
                    (clean_company, clean_role, core_status, core_zone, json.dumps(flat_kws, ensure_ascii=False), now, app_id),
                )
            else:
                app_id = str(uuid.uuid4())
                rel_dir = f"metadata/applications/{core_zone}/{slug}"
                conn.execute(
                    "INSERT INTO applications (id, profile_id, slug, company, role_title, status, storage_zone, rel_dir_path, template_version_id, ats_keywords_json, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?);",
                    (app_id, p_id, slug, clean_company, clean_role, core_status, core_zone, rel_dir, json.dumps(flat_kws, ensure_ascii=False), now, now),
                )

            existing_meta = conn.execute(
                "SELECT app_code, compiled_ssot_revision FROM application_tracker_meta WHERE application_id = ?;",
                (app_id,),
            ).fetchone()
            final_code = (app_code.strip().upper() if app_code and app_code.strip() else (
                str(existing_meta["app_code"]) if existing_meta else self._next_app_code(conn, p_id)
            ))
            if compiled_ssot_revision is not None:
                final_rev = max(0, int(compiled_ssot_revision))
            elif existing_meta:
                final_rev = int(existing_meta["compiled_ssot_revision"])
            else:
                final_rev = 0

            conn.execute(
                "INSERT INTO application_tracker_meta ("
                "application_id, profile_id, app_code, level_group, work_mode, location, domain, "
                "salary_min, salary_max, application_source, hr_contact_alias, jd_saved_date, "
                "application_deadline, custom_cv_status, ats_check_status, compiled_ssot_revision, "
                "campaign_status, cv_submitted_date, next_action, action_due_date, "
                "interest_level, jd_match_score, has_offer, offer_package_text, offer_deadline, "
                "final_decision, rejection_reason, jd_keywords_json, updated_at"
                ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(application_id) DO UPDATE SET "
                "app_code=excluded.app_code, level_group=excluded.level_group, work_mode=excluded.work_mode, "
                "location=excluded.location, domain=excluded.domain, salary_min=excluded.salary_min, "
                "salary_max=excluded.salary_max, application_source=excluded.application_source, "
                "hr_contact_alias=excluded.hr_contact_alias, jd_saved_date=excluded.jd_saved_date, "
                "application_deadline=excluded.application_deadline, custom_cv_status=excluded.custom_cv_status, "
                "ats_check_status=excluded.ats_check_status, compiled_ssot_revision=excluded.compiled_ssot_revision, "
                "campaign_status=excluded.campaign_status, cv_submitted_date=excluded.cv_submitted_date, "
                "next_action=excluded.next_action, action_due_date=excluded.action_due_date, "
                "interest_level=excluded.interest_level, jd_match_score=excluded.jd_match_score, "
                "has_offer=excluded.has_offer, offer_package_text=excluded.offer_package_text, "
                "offer_deadline=excluded.offer_deadline, final_decision=excluded.final_decision, "
                "rejection_reason=excluded.rejection_reason, jd_keywords_json=excluded.jd_keywords_json, "
                "updated_at=excluded.updated_at;",
                (
                    app_id, p_id, final_code, v_level, v_mode, location.strip(), v_domain,
                    v_sal_min, v_sal_max, v_source, hr_contact_alias.strip(), v_jd_saved,
                    v_app_dl, v_cv_status, v_ats_status, final_rev,
                    v_status, v_cv_sub, next_action.strip(), v_act_due,
                    v_interest, v_match, 1 if has_offer else 0, offer_package_text.strip(), v_offer_dl,
                    v_decision, v_reject, kw_json, now,
                ),
            )

            if rounds:
                for rnd in rounds:
                    self._upsert_round_conn(conn, app_id, rnd, now)

            return {"application_id": app_id, "slug": slug, "app_code": final_code, "campaign_status": v_status}

    def _upsert_round_conn(
        self, conn: sqlite3.Connection, application_id: str, rnd: Dict[str, Any], now: str
    ) -> None:
        r_num = int(rnd.get("round_number", 0))
        if r_num < 1 or r_num > 4:
            raise ValueError(f"Interview round_number must be 1..4 (got {r_num}).")
        r_date = self.guardrail.validate_iso_date(f"r{r_num}_date", rnd.get("interview_date", ""))
        r_fmt = str(rnd.get("format_interviewer", "")).strip()
        r_res = self.guardrail.validate_enum(
            f"r{r_num}_result",
            str(rnd.get("result", "not_started")),
            self.config_mgr.vocab["round_results"],
            "not_started",
        )
        r_notes = str(rnd.get("notes", "")).strip()
        self.guardrail.assert_no_secrets(
            f"interview_round_{r_num}",
            {"format_interviewer": r_fmt, "notes": r_notes},
        )
        conn.execute(
            "INSERT INTO interview_rounds (id, application_id, round_number, interview_date, format_interviewer, result, notes, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(application_id, round_number) DO UPDATE SET "
            "interview_date=excluded.interview_date, format_interviewer=excluded.format_interviewer, "
            "result=excluded.result, notes=excluded.notes, updated_at=excluded.updated_at;",
            (str(uuid.uuid4()), application_id, r_num, r_date, r_fmt, r_res, r_notes, now),
        )

    def record_interview_round(
        self,
        slug_or_code_or_id: str,
        round_number: int,
        interview_date: str = "",
        format_interviewer: str = "",
        result: str = "not_started",
        notes: str = "",
        profile_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        self.ensure_schema()
        now = _utc_now_iso()
        with self.db.adapter.transaction() as conn:
            profile_row = self.db._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            app_id = self._resolve_app_id(conn, p_id, slug_or_code_or_id)
            self._upsert_round_conn(
                conn,
                app_id,
                {
                    "round_number": round_number,
                    "interview_date": interview_date,
                    "format_interviewer": format_interviewer,
                    "result": result,
                    "notes": notes,
                },
                now,
            )
            row = conn.execute(
                "SELECT * FROM interview_rounds WHERE application_id = ? AND round_number = ?;",
                (app_id, int(round_number)),
            ).fetchone()
            return dict(row)

    def add_followup_log(
        self,
        slug_or_code_or_id: str,
        interaction_date: str,
        channel: str = "email",
        interview_round: str = "general",
        summary_questions: str = "",
        key_learnings: str = "",
        next_step: str = "",
        profile_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        self.ensure_schema()
        v_date = self.guardrail.validate_iso_date("interaction_date", interaction_date) or _today_date().isoformat()
        v_chan = self.guardrail.validate_enum(
            "channel", channel, self.config_mgr.vocab["followup_channels"], "email"
        )
        self.guardrail.assert_no_secrets(
            "followup_logs",
            {
                "interview_round": interview_round,
                "summary_questions": summary_questions,
                "key_learnings": key_learnings,
                "next_step": next_step,
            },
        )
        now = _utc_now_iso()
        log_id = str(uuid.uuid4())
        with self.db.adapter.transaction() as conn:
            profile_row = self.db._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            app_id = self._resolve_app_id(conn, p_id, slug_or_code_or_id)
            conn.execute(
                "INSERT INTO followup_logs "
                "(id, application_id, profile_id, interview_round, interaction_date, channel, summary_questions, key_learnings, next_step, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (
                    log_id,
                    app_id,
                    p_id,
                    interview_round.strip() or "general",
                    v_date,
                    v_chan,
                    summary_questions.strip(),
                    key_learnings.strip(),
                    next_step.strip(),
                    now,
                ),
            )
            return dict(conn.execute("SELECT * FROM followup_logs WHERE id = ?;", (log_id,)).fetchone())

    def list_followup_logs(
        self,
        slug_or_code_or_id: Optional[str] = None,
        limit: int = 50,
        profile_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if not self.is_ready():
            return []
        bounded = max(1, min(500, int(limit)))
        with self.db.adapter.connect() as conn:
            profile_row = self.db._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            if slug_or_code_or_id:
                app_id = self._resolve_app_id(conn, p_id, slug_or_code_or_id)
                rows = conn.execute(
                    "SELECT f.*, a.company, a.role_title, m.app_code FROM followup_logs f "
                    "JOIN applications a ON a.id = f.application_id "
                    "LEFT JOIN application_tracker_meta m ON m.application_id = f.application_id "
                    "WHERE f.profile_id = ? AND f.application_id = ? "
                    "ORDER BY f.interaction_date DESC, f.created_at DESC LIMIT ?;",
                    (p_id, app_id, bounded),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT f.*, a.company, a.role_title, m.app_code FROM followup_logs f "
                    "JOIN applications a ON a.id = f.application_id "
                    "LEFT JOIN application_tracker_meta m ON m.application_id = f.application_id "
                    "WHERE f.profile_id = ? "
                    "ORDER BY f.interaction_date DESC, f.created_at DESC LIMIT ?;",
                    (p_id, bounded),
                ).fetchall()
            return [dict(r) for r in rows]

    @staticmethod
    def _resolve_app_id(conn: sqlite3.Connection, profile_id: str, identifier: str) -> str:
        row = conn.execute(
            "SELECT a.id FROM applications a "
            "LEFT JOIN application_tracker_meta m ON m.application_id = a.id "
            "WHERE a.profile_id = ? AND (a.id = ? OR a.slug = ? OR UPPER(m.app_code) = UPPER(?));",
            (profile_id, identifier, identifier, identifier),
        ).fetchone()
        if not row:
            raise ValueError(f"Application '{identifier}' not found in active profile.")
        return str(row["id"])

    # -------------------------------------------------------------------------
    # PART C: 'THEME CHO XÓM' 3-DASHBOARD INDEXED ANALYTICS ENGINE (NO 99-ROW CAP)
    # -------------------------------------------------------------------------

    def list_enriched_applications(
        self,
        ref_date: Optional[Union[date, str]] = None,
        include_closed: bool = True,
        profile_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Fetches all tracker applications and interview rounds in 2 batched queries (zero N+1)."""
        if not self.is_ready():
            return []
        today = _coerce_date(ref_date)
        open_set = self.config_mgr.open_statuses

        with self.db.adapter.connect() as conn:
            profile_row = self.db._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            rows = conn.execute(
                "SELECT a.id AS application_id, a.slug, a.company, a.role_title, a.status AS core_status, "
                "a.storage_zone, a.ats_keywords_json, a.updated_at AS app_updated_at, "
                "m.app_code, m.level_group, m.work_mode, m.location, m.domain, "
                "m.salary_min, m.salary_max, m.application_source, m.hr_contact_alias, "
                "m.jd_saved_date, m.application_deadline, m.custom_cv_status, m.ats_check_status, "
                "m.compiled_ssot_revision, m.campaign_status, m.cv_submitted_date, "
                "m.next_action, m.action_due_date, m.interest_level, m.jd_match_score, "
                "m.has_offer, m.offer_package_text, m.offer_deadline, m.final_decision, "
                "m.rejection_reason, m.jd_keywords_json "
                "FROM applications a "
                "LEFT JOIN application_tracker_meta m ON m.application_id = a.id "
                "WHERE a.profile_id = ? "
                "ORDER BY a.updated_at DESC;",
                (p_id,),
            ).fetchall()

            round_rows = conn.execute(
                "SELECT ir.* FROM interview_rounds ir "
                "JOIN applications a ON a.id = ir.application_id "
                "WHERE a.profile_id = ? "
                "ORDER BY ir.application_id, ir.round_number ASC;",
                (p_id,),
            ).fetchall()

        rounds_by_app: Dict[str, Dict[int, Dict[str, Any]]] = defaultdict(dict)
        for rr in round_rows:
            rounds_by_app[str(rr["application_id"])][int(rr["round_number"])] = dict(rr)

        enriched: List[Dict[str, Any]] = []
        for idx, r in enumerate(rows, start=1):
            app_id = str(r["application_id"])
            c_status = str(r["campaign_status"] or self.config_mgr.map_from_core_status(str(r["core_status"])))
            is_open = c_status in open_set
            if not include_closed and not is_open:
                continue

            app_rounds_map = rounds_by_app.get(app_id, {})
            rounds_list = [app_rounds_map[n] for n in (1, 2, 3, 4) if n in app_rounds_map]
            round_results = {n: str(app_rounds_map[n]["result"]) for n in app_rounds_map}

            has_offer = bool(r["has_offer"]) or c_status in ("offer_received", "negotiating", "offer_accepted")
            cv_sub_date = str(r["cv_submitted_date"] or "")
            app_dl = str(r["application_deadline"] or "")
            act_dl = str(r["action_due_date"] or "")
            offer_dl = str(r["offer_deadline"] or "")
            due_dates = [offer_dl, act_dl, app_dl]
            interest = int(r["interest_level"]) if r["interest_level"] is not None else 3
            match_score = int(r["jd_match_score"]) if r["jd_match_score"] is not None else 3

            current_round = self.guardrail.derive_current_round(is_open, c_status, has_offer, round_results)
            final_round = self.guardrail.derive_final_interview_round(c_status, cv_sub_date, round_results)
            next_alert = self.guardrail.compute_next_step_alert(is_open, due_dates, today)
            last_touch, days_waiting, hr_status = self.guardrail.compute_hr_response_sla(
                is_open, c_status, has_offer, cv_sub_date, rounds_list, today
            )
            priority_score, priority_tier = self.guardrail.compute_priority_score_and_tier(
                is_open, current_round, c_status, has_offer, due_dates, interest, match_score, today
            )

            kw_raw = str(r["jd_keywords_json"] or "")
            if kw_raw:
                kw_struct = self.guardrail.normalize_skill_keywords(kw_raw)
            else:
                kw_struct = self.guardrail.normalize_skill_keywords(str(r["ats_keywords_json"] or "[]"))

            enriched.append({
                "application_id": app_id,
                "slug": str(r["slug"]),
                "app_code": str(r["app_code"] or f"LEGACY-{idx:03d}"),
                "company": str(r["company"]),
                "role_title": str(r["role_title"]),
                "level_group": str(r["level_group"] or "middle"),
                "work_mode": str(r["work_mode"] or "hybrid"),
                "location": str(r["location"] or ""),
                "domain": str(r["domain"] or "Other"),
                "salary_min": float(r["salary_min"] or 0.0),
                "salary_max": float(r["salary_max"] or 0.0),
                "application_source": str(r["application_source"] or "linkedin"),
                "hr_contact_alias": str(r["hr_contact_alias"] or ""),
                "jd_saved_date": str(r["jd_saved_date"] or ""),
                "application_deadline": app_dl,
                "custom_cv_status": str(r["custom_cv_status"] or "not_created"),
                "ats_check_status": str(r["ats_check_status"] or "not_checked"),
                "compiled_ssot_revision": int(r["compiled_ssot_revision"] or 0),
                "campaign_status": c_status,
                "is_open": is_open,
                "current_round": current_round,
                "final_interview_round": final_round,
                "cv_submitted_date": cv_sub_date,
                "next_action": str(r["next_action"] or ""),
                "action_due_date": act_dl,
                "next_step_alert": next_alert,
                "interest_level": interest,
                "jd_match_score": match_score,
                "priority_score": priority_score,
                "priority_tier": priority_tier,
                "last_touchpoint_date": last_touch,
                "days_waiting": days_waiting,
                "hr_response_status": hr_status,
                "has_offer": has_offer,
                "offer_package_text": str(r["offer_package_text"] or ""),
                "offer_deadline": offer_dl,
                "final_decision": str(r["final_decision"] or "not_applicable"),
                "rejection_reason": str(r["rejection_reason"] or "none"),
                "keywords_struct": kw_struct,
                "keywords_flat": self.guardrail.flatten_keywords(kw_struct),
                "rounds": app_rounds_map,
            })

        return enriched

    def get_weekly_tracking_cockpit(
        self,
        ref_date: Optional[Union[date, str]] = None,
        profile_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Replicates 'theme cho xóm' Sheet 1 (Tracking — Weekly Ops & SLA Cockpit)."""
        today = _coerce_date(ref_date)
        win_days = int(self.config_mgr.sla["weekly_window_days"])
        offer_exp_days = int(self.config_mgr.sla["offer_expiring_days"])
        top_n = int(self.config_mgr.sla["top_priority_queue_limit"])
        win_end = today + timedelta(days=win_days)
        win_start = today - timedelta(days=win_days - 1)

        items = self.list_enriched_applications(ref_date=today, include_closed=True, profile_id=profile_id)
        latest_rev = self.get_latest_profile_revision(profile_id=profile_id)

        open_items = [x for x in items if x["is_open"]]
        overdue_cnt = sum(1 for x in open_items if x["next_step_alert"] == "overdue")
        today_cnt = sum(1 for x in open_items if x["next_step_alert"] == "today")
        followup_7d = [x for x in open_items if x["hr_response_status"] == "follow_up_hr_7d_plus"]
        ghosted_14d = [x for x in open_items if x["hr_response_status"] == "ghosted_14d_plus"]

        upcoming_interviews_7d = 0
        past_7d_interviews = 0
        upcoming_deadlines_7d = 0
        submitted_last_7d = 0
        pending_offers = 0
        offers_expiring_7d = 0
        stale_cv_count = 0

        for x in items:
            sub_dt = self.guardrail.parse_iso_date(x["cv_submitted_date"])
            if sub_dt and win_start <= sub_dt <= today:
                submitted_last_7d += 1
            for rnd in x["rounds"].values():
                r_dt = self.guardrail.parse_iso_date(rnd.get("interview_date", ""))
                if not r_dt:
                    continue
                if x["is_open"] and today <= r_dt <= win_end:
                    upcoming_interviews_7d += 1
                if win_start <= r_dt <= today:
                    past_7d_interviews += 1
            if x["is_open"]:
                for dl_str in (x["application_deadline"], x["action_due_date"], x["offer_deadline"]):
                    dl = self.guardrail.parse_iso_date(dl_str)
                    if dl and today <= dl <= win_end:
                        upcoming_deadlines_7d += 1
                        break
                if x["has_offer"]:
                    pending_offers += 1
                    o_dl = self.guardrail.parse_iso_date(x["offer_deadline"])
                    if o_dl and today <= o_dl <= today + timedelta(days=offer_exp_days):
                        offers_expiring_7d += 1
                if latest_rev > 0 and x["compiled_ssot_revision"] < latest_rev:
                    stale_cv_count += 1

        priority_queue = sorted(
            open_items,
            key=lambda x: (-x["priority_score"], x["action_due_date"] or "9999-12-31", x["app_code"]),
        )[:top_n]
        hr_watchtable = sorted(
            followup_7d + ghosted_14d,
            key=lambda x: (-x["days_waiting"], -x["priority_score"], x["app_code"]),
        )

        return {
            "reference_date": today.isoformat(),
            "latest_profile_revision": latest_rev,
            "total_applications": len(items),
            "open_applications": len(open_items),
            "closed_applications": len(items) - len(open_items),
            "overdue_count": overdue_cnt,
            "due_today_count": today_cnt,
            "upcoming_deadlines_7d": upcoming_deadlines_7d,
            "upcoming_interviews_7d": upcoming_interviews_7d,
            "submitted_last_7d": submitted_last_7d,
            "interviews_last_7d": past_7d_interviews,
            "pending_offers": pending_offers,
            "offers_expiring_7d": offers_expiring_7d,
            "hr_followup_7d_count": len(followup_7d),
            "hr_ghosted_14d_count": len(ghosted_14d),
            "stale_cv_count": stale_cv_count,
            "top_priority_queue": [
                {
                    "app_code": x["app_code"],
                    "company": x["company"],
                    "role_title": x["role_title"],
                    "current_round": x["current_round"],
                    "priority_score": x["priority_score"],
                    "priority_tier": x["priority_tier"],
                    "next_step_alert": x["next_step_alert"],
                    "hr_response_status": x["hr_response_status"],
                    "days_waiting": x["days_waiting"],
                    "compiled_ssot_revision": x["compiled_ssot_revision"],
                }
                for x in priority_queue
            ],
            "hr_sla_watchtable": [
                {
                    "app_code": x["app_code"],
                    "company": x["company"],
                    "role_title": x["role_title"],
                    "last_touchpoint_date": x["last_touchpoint_date"],
                    "days_waiting": x["days_waiting"],
                    "hr_response_status": x["hr_response_status"],
                }
                for x in hr_watchtable[:20]
            ],
        }

    def get_funnel_and_bottleneck_diagnostics(
        self,
        ref_date: Optional[Union[date, str]] = None,
        profile_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Replicates 'theme cho xóm' Sheet 2 (4-Round Funnel, Drop-off %, Transition Days & Bottlenecks)."""
        items = self.list_enriched_applications(ref_date=ref_date, include_closed=True, profile_id=profile_id)
        rank_map = {
            "cv_not_submitted": 0,
            "cv_scan": 1,
            "round_1": 2,
            "round_2": 3,
            "round_3": 4,
            "round_4": 5,
        }

        reached = {k: 0 for k in ("not_submitted", "cv_scan", "round_1", "round_2", "round_3", "round_4", "offer")}
        stuck_open = {k: 0 for k in ("cv_scan", "round_1", "round_2", "round_3", "round_4", "offer")}
        transitions: Dict[str, List[int]] = {
            "submit_to_r1": [],
            "r1_to_r2": [],
            "r2_to_r3": [],
            "r3_to_r4": [],
        }
        reject_counter: Counter = Counter()

        for x in items:
            f_round = x["final_interview_round"]
            r_rank = rank_map.get(f_round, 0)
            if r_rank == 0:
                reached["not_submitted"] += 1
            if r_rank >= 1:
                reached["cv_scan"] += 1
            if r_rank >= 2:
                reached["round_1"] += 1
            if r_rank >= 3:
                reached["round_2"] += 1
            if r_rank >= 4:
                reached["round_3"] += 1
            if r_rank >= 5:
                reached["round_4"] += 1
            if x["has_offer"]:
                reached["offer"] += 1

            if x["is_open"]:
                cur = x["current_round"]
                if cur == "cv_submitted":
                    stuck_open["cv_scan"] += 1
                elif cur in stuck_open:
                    stuck_open[cur] += 1

            if x["rejection_reason"] and x["rejection_reason"] != "none":
                reject_counter[x["rejection_reason"]] += 1

            sub_dt = self.guardrail.parse_iso_date(x["cv_submitted_date"])
            r_dates = {
                n: self.guardrail.parse_iso_date(x["rounds"][n].get("interview_date", ""))
                for n in x["rounds"]
            }
            pairs = (
                ("submit_to_r1", sub_dt, r_dates.get(1)),
                ("r1_to_r2", r_dates.get(1), r_dates.get(2)),
                ("r2_to_r3", r_dates.get(2), r_dates.get(3)),
                ("r3_to_r4", r_dates.get(3), r_dates.get(4)),
            )
            for label, d_start, d_end in pairs:
                if d_start and d_end and d_end >= d_start:
                    transitions[label].append((d_end - d_start).days)

        stage_defs = [
            ("cv_scan_to_r1", "cv_scan", "round_1", "submit_to_r1"),
            ("r1_to_r2", "round_1", "round_2", "r1_to_r2"),
            ("r2_to_r3", "round_2", "round_3", "r2_to_r3"),
            ("r3_to_r4", "round_3", "round_4", "r3_to_r4"),
            ("r4_to_offer", "round_4", "offer", None),
        ]
        funnel_stages: List[Dict[str, Any]] = []
        main_bottleneck = None
        max_dropoff = -1.0
        slowest_transition = None
        max_avg_days = -1.0

        for label, src_key, dst_key, trans_key in stage_defs:
            src_cnt = reached[src_key]
            dst_cnt = reached[dst_key]
            pass_rate = round((dst_cnt / src_cnt) * 100.0, 1) if src_cnt > 0 else 0.0
            drop_rate = round(100.0 - pass_rate, 1) if src_cnt > 0 else 0.0
            avg_days = (
                round(sum(transitions[trans_key]) / len(transitions[trans_key]), 1)
                if trans_key and transitions[trans_key]
                else None
            )
            funnel_stages.append({
                "transition": label,
                "entered_count": src_cnt,
                "advanced_count": dst_cnt,
                "pass_rate_pct": pass_rate,
                "drop_off_pct": drop_rate,
                "active_stuck_count": stuck_open.get(src_key, 0),
                "avg_days": avg_days,
            })
            if src_cnt > 0 and drop_rate > max_dropoff:
                max_dropoff = drop_rate
                main_bottleneck = {"transition": label, "drop_off_pct": drop_rate}
            if avg_days is not None and avg_days > max_avg_days:
                max_avg_days = avg_days
                slowest_transition = {"transition": label, "avg_days": avg_days}

        top_rejection = reject_counter.most_common(1)[0] if reject_counter else None
        return {
            "total_applications": len(items),
            "stage_counts": reached,
            "active_stuck_counts": stuck_open,
            "funnel_stages": funnel_stages,
            "overall_interview_rate_pct": (
                round((reached["round_1"] / reached["cv_scan"]) * 100.0, 1)
                if reached["cv_scan"] > 0
                else 0.0
            ),
            "overall_offer_rate_pct": (
                round((reached["offer"] / reached["cv_scan"]) * 100.0, 1)
                if reached["cv_scan"] > 0
                else 0.0
            ),
            "diagnostics": {
                "main_bottleneck_stage": main_bottleneck,
                "slowest_transition": slowest_transition,
                "top_rejection_reason": (
                    {"reason": top_rejection[0], "count": top_rejection[1]} if top_rejection else None
                ),
            },
            "rejection_breakdown": dict(reject_counter.most_common()),
        }

    def get_keyword_and_demand_analytics(
        self,
        top_k: int = 20,
        ref_date: Optional[Union[date, str]] = None,
        profile_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Replicates 'theme cho xóm' Sheet 3 (Keywords, Seniority, Conversion ROI & Market Demand)."""
        items = self.list_enriched_applications(ref_date=ref_date, include_closed=True, profile_id=profile_id)
        total_jds = len(items)

        kw_stats: Dict[str, Dict[str, Any]] = {}
        by_role: Counter = Counter()
        by_level: Counter = Counter()
        by_mode: Counter = Counter()
        by_location: Counter = Counter()
        by_domain: Counter = Counter()
        by_source: Counter = Counter()

        for x in items:
            by_role[x["role_title"]] += 1
            by_level[x["level_group"]] += 1
            by_mode[x["work_mode"]] += 1
            by_location[x["location"] or "unspecified"] += 1
            by_domain[x["domain"]] += 1
            by_source[x["application_source"]] += 1

            got_interview = x["final_interview_round"] in ("round_1", "round_2", "round_3", "round_4")
            got_offer = bool(x["has_offer"])
            lvl = x["level_group"]

            for kw in x["keywords_flat"]:
                norm = kw.casefold()
                if norm not in kw_stats:
                    kw_stats[norm] = {
                        "keyword": kw,
                        "count": 0,
                        "junior_count": 0,
                        "middle_count": 0,
                        "senior_plus_count": 0,
                        "match_sum": 0.0,
                        "interviews": 0,
                        "offers": 0,
                    }
                st_rec = kw_stats[norm]
                st_rec["count"] += 1
                st_rec["match_sum"] += float(x["jd_match_score"])
                if lvl in ("intern", "fresher", "junior"):
                    st_rec["junior_count"] += 1
                elif lvl == "middle":
                    st_rec["middle_count"] += 1
                else:
                    st_rec["senior_plus_count"] += 1
                if got_interview:
                    st_rec["interviews"] += 1
                if got_offer:
                    st_rec["offers"] += 1

        ranked_keywords: List[Dict[str, Any]] = []
        for rec in kw_stats.values():
            cnt = rec["count"]
            ranked_keywords.append({
                "keyword": rec["keyword"],
                "jd_count": cnt,
                "pct_of_jds": round((cnt / total_jds) * 100.0, 1) if total_jds > 0 else 0.0,
                "junior_count": rec["junior_count"],
                "middle_count": rec["middle_count"],
                "senior_plus_count": rec["senior_plus_count"],
                "avg_jd_match": round(rec["match_sum"] / cnt, 2) if cnt > 0 else 0.0,
                "interview_count": rec["interviews"],
                "offer_count": rec["offers"],
                "interview_rate_pct": round((rec["interviews"] / cnt) * 100.0, 1) if cnt > 0 else 0.0,
                "offer_rate_pct": round((rec["offers"] / cnt) * 100.0, 1) if cnt > 0 else 0.0,
            })
        ranked_keywords.sort(key=lambda r: (-r["jd_count"], -r["interview_rate_pct"], r["keyword"].casefold()))

        return {
            "total_jds": total_jds,
            "unique_keywords": len(ranked_keywords),
            "exceeds_sheet_99_row_cap": total_jds > 99,
            "top_keywords": ranked_keywords[: max(1, int(top_k))],
            "demand_by_role": dict(by_role.most_common(15)),
            "demand_by_level": dict(by_level.most_common()),
            "demand_by_work_mode": dict(by_mode.most_common()),
            "demand_by_location": dict(by_location.most_common(15)),
            "demand_by_domain": dict(by_domain.most_common()),
            "demand_by_source": dict(by_source.most_common()),
        }

    # -------------------------------------------------------------------------
    # PART D: CSV EXPORT & IMPORT (FORMULA-INJECTION SAFE)
    # -------------------------------------------------------------------------

    def export_tracker_csv(
        self,
        include_closed: bool = True,
        ref_date: Optional[Union[date, str]] = None,
        profile_id: Optional[str] = None,
    ) -> str:
        items = self.list_enriched_applications(
            ref_date=ref_date, include_closed=include_closed, profile_id=profile_id
        )
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(CSV_EXPORT_COLUMNS), lineterminator="\n")
        writer.writeheader()
        for x in items:
            row: Dict[str, str] = {}
            for col in CSV_EXPORT_COLUMNS:
                if col == "has_offer":
                    val: Any = "yes" if x["has_offer"] else "no"
                elif col == "skill_keywords":
                    val = ", ".join(x["keywords_flat"])
                elif re.fullmatch(r"r([1-4])_(date|format|result)", col):
                    m = re.fullmatch(r"r([1-4])_(date|format|result)", col)
                    assert m is not None
                    r_idx = int(m.group(1))
                    r_field = m.group(2)
                    rnd = x["rounds"].get(r_idx, {})
                    if r_field == "date":
                        val = rnd.get("interview_date", "")
                    elif r_field == "format":
                        val = rnd.get("format_interviewer", "")
                    else:
                        val = rnd.get("result", "not_started")
                else:
                    val = x.get(col, "")
                row[col] = self.guardrail.sanitize_csv_cell(val)
            writer.writerow(row)
        return buf.getvalue()

    def import_tracker_csv(
        self, csv_text: str, profile_id: Optional[str] = None
    ) -> Dict[str, int]:
        """Imports rows from an anonymized 'theme cho xóm'-compatible CSV safely."""
        self.ensure_schema()
        reader = csv.DictReader(io.StringIO(csv_text))
        imported = 0
        skipped = 0
        for raw_row in reader:
            company = (raw_row.get("company") or raw_row.get("company_name") or "").strip().lstrip("'")
            role = (raw_row.get("role_title") or raw_row.get("job_title") or "").strip().lstrip("'")
            if not company or not role:
                skipped += 1
                continue

            def _clean(k: str, default: str = "") -> str:
                v = (raw_row.get(k) or default).strip()
                return v[1:] if len(v) >= 2 and v[0] == "'" and v[1] in self.guardrail.CSV_FORMULA_PREFIXES else v

            rounds: List[Dict[str, Any]] = []
            for r_num in (1, 2, 3, 4):
                r_date = _clean(f"r{r_num}_date")
                r_fmt = _clean(f"r{r_num}_format")
                r_res = _clean(f"r{r_num}_result", "not_started")
                if r_date or r_fmt or (r_res and r_res != "not_started"):
                    rounds.append({
                        "round_number": r_num,
                        "interview_date": r_date,
                        "format_interviewer": r_fmt,
                        "result": r_res or "not_started",
                    })

            has_offer_raw = _clean("has_offer", "no").lower()
            self.upsert_application_tracker(
                company=company,
                role_title=role,
                app_code=_clean("app_code") or None,
                level_group=_clean("level_group", "middle"),
                work_mode=_clean("work_mode", "hybrid"),
                location=_clean("location"),
                domain=_clean("domain", "Other"),
                salary_min=float(_clean("salary_min", "0") or 0),
                salary_max=float(_clean("salary_max", "0") or 0),
                application_source=_clean("application_source", "linkedin"),
                hr_contact_alias=_clean("hr_contact_alias"),
                jd_saved_date=_clean("jd_saved_date"),
                application_deadline=_clean("application_deadline"),
                custom_cv_status=_clean("custom_cv_status", "not_created"),
                ats_check_status=_clean("ats_check_status", "not_checked"),
                compiled_ssot_revision=int(_clean("compiled_ssot_revision", "0") or 0),
                campaign_status=_clean("campaign_status", "preparing_cv"),
                cv_submitted_date=_clean("cv_submitted_date"),
                next_action=_clean("next_action"),
                action_due_date=_clean("action_due_date"),
                interest_level=int(_clean("interest_level", "3") or 3),
                jd_match_score=int(_clean("jd_match_score", "3") or 3),
                has_offer=has_offer_raw in ("yes", "true", "1"),
                offer_package_text=_clean("offer_package_text"),
                offer_deadline=_clean("offer_deadline"),
                final_decision=_clean("final_decision", "not_applicable"),
                rejection_reason=_clean("rejection_reason", "none"),
                skill_keywords=_clean("skill_keywords"),
                rounds=rounds or None,
                profile_id=profile_id,
            )
            imported += 1
        return {"imported": imported, "skipped": skipped}
