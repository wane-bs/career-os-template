"""
Core OOP Modules for CareerOS Template Engine (v2.0)
Provides centralized configuration, LaTeX formatting, guardrails evaluation, and sentinels.
"""

from .config import TemplateConfig
from .latex_adapter import LaTeXSafeAdapter
from .guardrails import DeterministicGuardrailEvaluator
from .sentinels import SSOTSentinel, CVRulesSentinel

__all__ = [
    "TemplateConfig",
    "LaTeXSafeAdapter",
    "DeterministicGuardrailEvaluator",
    "SSOTSentinel",
    "CVRulesSentinel",
]
