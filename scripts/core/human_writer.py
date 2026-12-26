#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Human Writing & Anti-AI-Tell Editorial Engine (CareerOS Architecture v2.2 - OOP).

Implements 4 SRP/OOP layers:
1. WritingConfigManager: Dynamic thresholds, AI-tell lexicons, weak opener maps, verb pools.
2. HumanWritingAdapter: Deterministic anti-AI scrub, active Harvard verb rewrite,
   duplicate-verb diversification, grounded summary synthesis, and HARD numerical invariance.
3. WritingQualityEvaluator: Deterministic 0..100 readability & anti-slop scoring engine.
4. HumanWritingSentinel: AbstractSentinel auditor for active tailored_payload.json artifacts.
"""

import re
import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .config import TemplateConfig
from .guardrails import DeterministicGuardrailEvaluator
from .sentinels import AbstractSentinel


# =============================================================================
# LAYER 1: WritingConfigManager
# =============================================================================

class WritingConfigManager:
    """Centralizes dynamic writing thresholds, AI-tell scrub dictionaries, and verb pools."""

    AI_TELL_PHRASES: Tuple[str, ...] = (
        "results-oriented",
        "results-driven",
        "proven track record",
        "passionate about",
        "detail-oriented",
        "self-starter",
        "go-getter",
        "game-changer",
        "game-changing",
        "in today's fast-paced world",
        "in today's fast-paced environment",
        "delve into",
        "delve",
        "synergistic",
        "synergistically",
        "cutting-edge",
        "state-of-the-art",
        "seamlessly",
        "effortlessly",
        "holistically",
        "dramatically",
        "tremendously",
        "leveraged",
        "leveraging",
        "utilized",
        "utilizing",
    )

    FILLER_ADVERBS: Tuple[str, ...] = (
        "seamlessly",
        "effortlessly",
        "synergistically",
        "holistically",
        "dramatically",
        "tremendously",
        "successfully",
        "effectively",
    )

    WEAK_OPENER_PATTERNS: Tuple[Tuple[str, str], ...] = (
        (r"^(?:i|we)\s+", ""),
        (r"^(?:my\s+role\s+was\s+to|our\s+team\s+(?:was\s+)?tasked\s+with)\s+", ""),
        (r"^(?:was\s+)?responsible\s+for\s+building\b", "Engineered"),
        (r"^(?:was\s+)?responsible\s+for\s+developing\b", "Developed"),
        (r"^(?:was\s+)?responsible\s+for\s+managing\b", "Managed"),
        (r"^(?:was\s+)?responsible\s+for\s+creating\b", "Built"),
        (r"^(?:was\s+)?responsible\s+for\s+analyzing\b", "Analyzed"),
        (r"^(?:was\s+)?responsible\s+for\s+maintaining\b", "Maintained"),
        (r"^(?:was\s+)?responsible\s+for\s+", "Executed "),
        (r"^helped\s+(?:to\s+)?build\b", "Built"),
        (r"^helped\s+(?:to\s+)?develop\b", "Developed"),
        (r"^helped\s+(?:to\s+)?automate\b", "Automated"),
        (r"^helped\s+(?:to\s+)?", "Supported "),
        (r"^assisted\s+(?:in|with)\s+developing\b", "Developed"),
        (r"^assisted\s+(?:in|with)\s+building\b", "Built"),
        (r"^assisted\s+(?:in|with)\s+analyzing\b", "Analyzed"),
        (r"^assisted\s+(?:in|with)\s+", "Supported "),
        (r"^worked\s+on\s+", "Engineered "),
        (r"^tasked\s+with\s+", "Delivered "),
        (r"^spearheaded\s+synergistic\b", "Led"),
        (r"^utilized\b", "Applied"),
        (r"^leveraged\b", "Applied"),
    )

    VERB_DIVERSIFICATION_MAP: Dict[str, Tuple[str, ...]] = {
        "engineered": ("Architected", "Built", "Automated", "Implemented"),
        "architected": ("Designed", "Engineered", "Structured", "Built"),
        "built": ("Developed", "Constructed", "Engineered", "Shipped"),
        "developed": ("Engineered", "Constructed", "Delivered", "Implemented"),
        "automated": ("Streamlined", "Scripted", "Orchestrated", "Accelerated"),
        "analyzed": ("Evaluated", "Diagnosed", "Quantified", "Assessed"),
        "designed": ("Formulated", "Structured", "Architected", "Crafted"),
        "optimized": ("Tuned", "Refined", "Accelerated", "Streamlined"),
        "managed": ("Directed", "Coordinated", "Oversaw", "Led"),
        "led": ("Directed", "Guided", "Coordinated", "Chaired"),
        "applied": ("Deployed", "Used", "Implemented", "Integrated"),
        "executed": ("Delivered", "Performed", "Completed", "Ran"),
    }

    DOMAIN_VERB_POOLS: Dict[str, Tuple[str, ...]] = {
        "engineering": ("Engineered", "Architected", "Automated", "Optimized", "Deployed", "Instrumented"),
        "finance": ("Calibrated", "Formulated", "Reconciled", "Modeled", "Quantified", "Structured"),
    }

    def __init__(self, config: Optional[TemplateConfig] = None):
        self.config = config or TemplateConfig()
        self.max_char_per_bullet: int = int(self.config.max_char_per_bullet or 160)
        self.min_optimal_chars: int = 35
        self.compiled_weak_openers: List[Tuple[re.Pattern, str]] = [
            (re.compile(pat, re.IGNORECASE), repl) for pat, repl in self.WEAK_OPENER_PATTERNS
        ]
        self.compiled_ai_tells: List[Tuple[str, re.Pattern]] = [
            (phrase, re.compile(r"(?<![a-zA-Z])" + re.escape(phrase) + r"(?![a-zA-Z])", re.IGNORECASE))
            for phrase in sorted(self.AI_TELL_PHRASES, key=len, reverse=True)
        ]
        self.compiled_first_person = re.compile(r"^(?:i|we|my|our)\b", re.IGNORECASE)


# =============================================================================
# LAYER 2: HumanWritingAdapter
# =============================================================================

class HumanWritingAdapter:
    """Rewrites AI-tell phrasing into direct Harvard prose with strict numerical invariance."""

    def __init__(self, config_mgr: Optional[WritingConfigManager] = None):
        self.config_mgr = config_mgr or WritingConfigManager()

    @staticmethod
    def _normalize_spacing(text: str) -> str:
        # Collapse stacked em-dashes and extra spaces
        out = re.sub(r"\s*—\s*—\s*", " — ", text)
        out = re.sub(r"\s{2,}", " ", out)
        out = re.sub(r"\s+([,.;:])", r"\1", out)
        out = re.sub(r",\s*,+", ",", out)
        out = out.strip(" ,;-")
        return out.strip()

    def _scrub_inline_ai_tells(self, text: str) -> str:
        out = text
        inline_replacements = [
            (r"\bresults-oriented\s+", ""),
            (r"\bresults-driven\s+", ""),
            (r"\bproven track record of\s+", "Experience "),
            (r"\bproven track record in\s+", "Experience in "),
            (r"\bproven track record\b", "verified delivery"),
            (r"\bpassionate about\s+", "focused on "),
            (r"\bdetail-oriented\s+", ""),
            (r"\bself-starter\b", "independent contributor"),
            (r"\bgo-getter\b", "contributor"),
            (r"\bin today's fast-paced (?:world|environment),?\s*", ""),
            (r"\bgame-chang(?:er|ing)\s*", ""),
            (r"\bcutting-edge\s+", ""),
            (r"\bstate-of-the-art\s+", ""),
            (r"\bdelve(?:d|s)? into\s+", "investigated "),
            (r"\bdelve\b", "examine"),
            (r"\bsynergistically\s+", ""),
            (r"\bsynergistic\s+", ""),
            (r"\bseamlessly\s+", ""),
            (r"\beffortlessly\s+", ""),
            (r"\bholistically\s+", ""),
            (r"\bdramatically\s+", ""),
            (r"\btremendously\s+", ""),
            (r"\bleveraged\b", "applied"),
            (r"\bleveraging\b", "applying"),
            (r"\butilized\b", "used"),
            (r"\butilizing\b", "using"),
        ]
        for pat, repl in inline_replacements:
            out = re.sub(pat, repl, out, flags=re.IGNORECASE)
        return self._normalize_spacing(out)

    def _diversify_lead_verb(self, text: str, used_lead_verbs: Optional[Set[str]]) -> str:
        if used_lead_verbs is None or not text:
            return text
        m = re.match(r"^([A-Za-z]+)(\b.*)$", text)
        if not m:
            return text
        lead_word, rest = m.group(1), m.group(2)
        key = lead_word.lower()
        if key in used_lead_verbs:
            alternatives = self.config_mgr.VERB_DIVERSIFICATION_MAP.get(key, ())
            for alt in alternatives:
                if alt.lower() not in used_lead_verbs:
                    used_lead_verbs.add(alt.lower())
                    return f"{alt}{rest}"
        used_lead_verbs.add(key)
        return text

    def polish_bullet(
        self,
        text: str,
        used_lead_verbs: Optional[Set[str]] = None,
        max_chars: Optional[int] = None,
    ) -> str:
        """
        Deterministically polishes a single CV bullet while enforcing:
        - Exact numeric token invariance (Nums(out) == Nums(in)).
        - Zero length overflow relative to max_chars when original fits.
        """
        if not text or not text.strip():
            return text

        limit = int(max_chars if max_chars is not None else self.config_mgr.max_char_per_bullet)
        original = text.strip()
        baseline_nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(original)

        candidate = original
        # 1. Strip weak/passive openers & first-person prefixes
        for _ in range(2):
            changed = False
            for pattern, repl in self.config_mgr.compiled_weak_openers:
                updated = pattern.sub(repl, candidate, count=1)
                if updated != candidate:
                    candidate = updated.lstrip()
                    changed = True
                    break
            if not changed:
                break

        # 2. Scrub AI-tell vocabulary & filler adverbs
        candidate = self._scrub_inline_ai_tells(candidate)

        # 3. Diversify repeated leading verb inside the same entry
        candidate = self._diversify_lead_verb(candidate, used_lead_verbs)

        # 4. Capitalize start and ensure clean terminal punctuation
        if candidate:
            candidate = candidate[0].upper() + candidate[1:]
            if not candidate.endswith((".", "!", "?")):
                if len(candidate) + 1 <= limit:
                    candidate = f"{candidate}."

        # 5. Hard numeric invariance & length safety guard
        new_nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(candidate)
        if new_nums != baseline_nums:
            return original
        if len(original) <= limit and len(candidate) > limit:
            # Drop trailing period if that alone fits; otherwise revert safely
            if candidate.endswith(".") and len(candidate[:-1]) <= limit:
                candidate = candidate[:-1]
            else:
                return original
        return candidate or original

    def compose_grounded_summary(
        self,
        role: str,
        hard_skills: List[str],
        domain_skills: List[str],
        deliverables: List[str],
        verified_highlights: Optional[List[str]] = None,
    ) -> str:
        """Synthesizes a dry, factual, zero-cliche Harvard/IB summary grounded in JD & SSOT."""
        clean_role = (role or "Candidate").replace("_", " ").strip()
        hard_str = ", ".join(hard_skills[:3]) if hard_skills else "Python, SQL"
        domain_str = ", ".join(domain_skills[:2]) if domain_skills else "quantitative analysis"
        deliv_str = ", ".join(d.lower() for d in deliverables[:2]) if deliverables else "automated data workflows"

        if verified_highlights:
            hl_str = verified_highlights[0].rstrip(".")
            summary = (
                f"{clean_role} specializing in {hard_str} and {domain_str}. "
                f"Background in {deliv_str}; verified record: {hl_str}."
            )
        else:
            summary = (
                f"{clean_role} specializing in {hard_str} and {domain_str}. "
                f"Focused on {deliv_str} with auditable data workflows and reproducible quantitative outputs."
            )
        return self._scrub_inline_ai_tells(summary)

    def polish_payload(
        self,
        payload: Dict[str, Any],
        max_chars: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Returns a deep-copied, polished payload with per-entry verb diversification."""
        limit = int(max_chars if max_chars is not None else self.config_mgr.max_char_per_bullet)
        out = copy.deepcopy(payload)

        for sum_key in ("summary", "professional_summary"):
            if isinstance(out.get(sum_key), str) and out[sum_key].strip():
                orig = out[sum_key]
                base_nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(orig)
                scrubbed = self._scrub_inline_ai_tells(orig)
                if scrubbed:
                    scrubbed = scrubbed[0].upper() + scrubbed[1:]
                    if not scrubbed.endswith("."):
                        scrubbed += "."
                if DeterministicGuardrailEvaluator.extract_numeric_tokens(scrubbed) == base_nums:
                    out[sum_key] = scrubbed

        for section in ("experiences", "projects"):
            for entry in out.get(section, []):
                if not isinstance(entry, dict):
                    continue
                used_verbs: Set[str] = set()
                for b in entry.get("bullets", []):
                    if isinstance(b, dict) and isinstance(b.get("text"), str):
                        b["text"] = self.polish_bullet(
                            b["text"], used_lead_verbs=used_verbs, max_chars=limit
                        )

        if isinstance(out.get("tailored_bullets"), list):
            used_verbs_flat: Set[str] = set()
            for b in out["tailored_bullets"]:
                if isinstance(b, dict) and isinstance(b.get("text"), str):
                    b["text"] = self.polish_bullet(
                        b["text"], used_lead_verbs=used_verbs_flat, max_chars=limit
                    )

        return out


# =============================================================================
# LAYER 3: WritingQualityEvaluator
# =============================================================================

class WritingQualityEvaluator:
    """Deterministically scores prose quality, AI-tell density, active voice, and metric grounding."""

    def __init__(self, config_mgr: Optional[WritingConfigManager] = None):
        self.config_mgr = config_mgr or WritingConfigManager()

    def evaluate_text(self, text: str, is_summary: bool = False) -> Dict[str, Any]:
        clean = (text or "").strip()
        ai_tells: List[str] = []
        for phrase, rx in self.config_mgr.compiled_ai_tells:
            if rx.search(clean):
                ai_tells.append(phrase)

        weak_openers: List[str] = []
        for rx, _ in self.config_mgr.compiled_weak_openers:
            m = rx.search(clean)
            if m:
                weak_openers.append(m.group(0).strip())

        first_person = bool(self.config_mgr.compiled_first_person.search(clean))
        nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(clean)
        has_metric = len(nums) > 0
        char_len = len(clean)
        within_budget = True if is_summary else (
            self.config_mgr.min_optimal_chars <= char_len <= self.config_mgr.max_char_per_bullet
        )

        score = 100
        score -= 18 * len(ai_tells)
        score -= 15 * len(weak_openers)
        if first_person:
            score -= 15
        if not is_summary and not has_metric:
            score -= 10
        if not within_budget:
            score -= 12
        score = max(0, min(100, score))

        classification = "KEEP"
        if ai_tells:
            classification = "DROP"
        elif weak_openers or first_person:
            classification = "REPLACE"
        elif not within_budget:
            classification = "CALIBRATE"

        return {
            "score": score,
            "ai_tells_found": ai_tells,
            "weak_openers_found": weak_openers,
            "first_person_found": first_person,
            "has_metric": has_metric,
            "char_length": char_len,
            "within_length_budget": within_budget,
            "classification": classification,
        }

    def evaluate_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        findings: List[Dict[str, Any]] = []
        scores: List[int] = []
        ai_tell_count = 0
        weak_opener_count = 0
        duplicate_verb_count = 0

        for sum_key in ("summary", "professional_summary"):
            if isinstance(payload.get(sum_key), str) and payload[sum_key].strip():
                ev = self.evaluate_text(payload[sum_key], is_summary=True)
                scores.append(ev["score"])
                ai_tell_count += len(ev["ai_tells_found"])
                weak_opener_count += len(ev["weak_openers_found"])
                findings.append({"target": sum_key, **ev})

        def _audit_bullet_group(group_label: str, bullets: List[Any]) -> None:
            nonlocal ai_tell_count, weak_opener_count, duplicate_verb_count
            seen_verbs: Set[str] = set()
            for idx, b in enumerate(bullets, start=1):
                b_text = b.get("text", "") if isinstance(b, dict) else str(b)
                b_id = b.get("id", f"b{idx}") if isinstance(b, dict) else f"b{idx}"
                ev = self.evaluate_text(b_text, is_summary=False)
                m = re.match(r"^([A-Za-z]+)\b", b_text.strip())
                is_dup_verb = False
                if m:
                    lead = m.group(1).lower()
                    if lead in seen_verbs:
                        duplicate_verb_count += 1
                        is_dup_verb = True
                        ev["score"] = max(0, ev["score"] - 8)
                    else:
                        seen_verbs.add(lead)
                ev["duplicate_lead_verb"] = is_dup_verb
                scores.append(ev["score"])
                ai_tell_count += len(ev["ai_tells_found"])
                weak_opener_count += len(ev["weak_openers_found"])
                findings.append({"target": f"{group_label}:{b_id}", **ev})

        for section in ("experiences", "projects"):
            for entry in payload.get(section, []):
                if isinstance(entry, dict):
                    label = str(entry.get("id") or entry.get("company") or entry.get("name") or section)
                    _audit_bullet_group(label, entry.get("bullets", []))

        if isinstance(payload.get("tailored_bullets"), list):
            _audit_bullet_group("tailored_bullets", payload["tailored_bullets"])

        overall_score = round(sum(scores) / len(scores), 1) if scores else 100.0
        return {
            "overall_score": overall_score,
            "items_evaluated": len(scores),
            "ai_tell_count": ai_tell_count,
            "weak_opener_count": weak_opener_count,
            "duplicate_verb_count": duplicate_verb_count,
            "findings": findings,
        }


# =============================================================================
# LAYER 4: HumanWritingSentinel (AbstractSentinel Subclass)
# =============================================================================

class HumanWritingSentinel(AbstractSentinel):
    """Audits active tailored_payload.json files for AI-tell compliance and active voice."""

    def __init__(self, workspace_root: Path, config: Optional[TemplateConfig] = None):
        super().__init__(workspace_root, config=config)
        self.cfg_mgr = WritingConfigManager(self.config)
        self.evaluator = WritingQualityEvaluator(self.cfg_mgr)

    def run_audit(self, json_mode: bool = False) -> bool:
        self.errors.clear()
        self.warnings.clear()
        active_dir = self.workspace_root / "metadata" / "applications" / "active"
        reports: List[Dict[str, Any]] = []

        if active_dir.exists():
            for payload_file in sorted(active_dir.rglob("tailored_payload.json")):
                rel_path = payload_file.relative_to(self.workspace_root).as_posix()
                try:
                    data = json.loads(payload_file.read_text(encoding="utf-8"))
                except Exception as exc:
                    self.errors.append(f"[PARSE ERROR] {rel_path}: {exc}")
                    continue
                report = self.evaluator.evaluate_payload(data)
                report["path"] = rel_path
                reports.append(report)
                if report["ai_tell_count"] > 0:
                    self.warnings.append(
                        f"[AI-TELL WARNING] {rel_path}: {report['ai_tell_count']} AI-tell phrase(s), "
                        f"score={report['overall_score']}/100"
                    )

        passed = len(self.errors) == 0
        if json_mode:
            print(json.dumps({
                "status": "PASS" if passed else "FAIL",
                "reports": reports,
                "warnings": self.warnings,
                "errors": self.errors,
            }, indent=2, ensure_ascii=False))
        return passed
