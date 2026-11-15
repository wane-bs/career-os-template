#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Guardrails & Groundedness Evaluator (DSPy CompleteAndGrounded Pattern).
Verifies SSOT entity mapping, numerical veracity, and strict bullet length thresholds.
Filters out noisy digits from raw Markdown text while strictly anchoring YAML frontmatter metrics.
"""

import re
from typing import Dict, List, Set, Tuple, Any
from .config import TemplateConfig


class DeterministicGuardrailEvaluator:
    """
    Evaluates grounding, numerical accuracy, and structural constraints.
    Equivalent to dspy.Evaluate & CompleteAndGrounded.
    """

    def __init__(self, config: TemplateConfig):
        self.config = config

    @staticmethod
    def extract_numeric_tokens(text: str) -> Set[str]:
        """Extract all numeric tokens, percentages, and multipliers."""
        clean_text = re.sub(r"\[.*?\]", "", text)
        tokens = set(re.findall(r"\b\d+(?:[.,]\d+)?(?:%|\+|x)?(?!\w)", clean_text))
        return {t.strip() for t in tokens if t.strip()}

    @classmethod
    def extract_clean_metrics_from_content(cls, raw_text: str) -> Set[str]:
        """
        Extract numeric metrics from raw content, filtering out
        structural list numbers (e.g. '1.', '2.') and calendar years ('2023', '2024').
        """
        metrics: Set[str] = set()
        for line in raw_text.splitlines():
            trimmed = line.strip()
            # Only consider genuine bullet or descriptive lines
            if trimmed.startswith(("-", "*", "•")):
                # Strip leading list index if any
                body = re.sub(r"^[-*•]\s*(?:\d+\.\s*)?", "", trimmed)
                found = cls.extract_numeric_tokens(body)
                for f in found:
                    # Ignore standalone 4-digit calendar years
                    if re.fullmatch(r"(?:19|20)\d\d", f):
                        continue
                    metrics.add(f)
        return metrics

    def verify_groundedness(
        self,
        bullets: List[Any],
        ssot_registry: Dict[str, Dict[str, Any]],
    ) -> Tuple[bool, List[str]]:
        """
        Verify that each bullet maps to an SSOT entity, contains no hallucinated
        numbers, and satisfies bullet count/length limits.
        """
        errors: List[str] = []
        max_char = self.config.max_char_per_bullet
        max_bullets = self.config.max_bullets_per_entry

        for idx, bullet in enumerate(bullets, start=1):
            entity_id = bullet.source_entity_id if hasattr(bullet, "source_entity_id") else bullet.get("source_entity_id", "")
            raw_text = bullet.raw_text if hasattr(bullet, "raw_text") else bullet.get("text", "")

            if entity_id not in ssot_registry:
                errors.append(
                    f"[ERR_SSOT_MISSING_ENTITY - Bullet #{idx}] Entity ID '{entity_id}' "
                    f"not found in metadata/portfolio registry."
                )
                continue

            entity_data = ssot_registry[entity_id]
            # 1. Frontmatter verified numbers are supreme
            verified_numbers = set(entity_data.get("verified_numbers", []))
            # 2. Add filtered metrics from body content
            raw_content = entity_data.get("raw_content", "")
            verified_numbers.update(self.extract_clean_metrics_from_content(raw_content))

            gen_numbers = self.extract_numeric_tokens(raw_text)
            gen_metrics = {n for n in gen_numbers if not n.startswith("[")}
            verified_clean = {n for n in verified_numbers if not n.startswith("[")}

            hallucinated_nums = gen_metrics - verified_clean
            if hallucinated_nums:
                errors.append(
                    f"[ERR_HALLUCINATED_NUMERIC - Bullet #{idx}] Detected unverified numbers "
                    f"{hallucinated_nums} not grounded in entity '{entity_id}'."
                )

            if len(raw_text) > max_char:
                errors.append(
                    f"[ERR_RULE_OVERLENGTH - Bullet #{idx}] Length ({len(raw_text)} chars) "
                    f"exceeds maximum threshold ({max_char} chars)."
                )

        if len(bullets) > max_bullets:
            errors.append(
                f"[ERR_RULE_BULLET_COUNT] Total bullets ({len(bullets)}) exceeds limit of {max_bullets}."
            )

        return (len(errors) == 0, errors)
