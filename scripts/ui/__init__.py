#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Career OS Streamlit UI Scaffolding Package.
Exports core shared utilities, security guardrails, safe process execution,
and application discovery primitives.
"""

from .shared import (
    PROJECT_ROOT,
    UIConfigManager,
    SecurityGuardrailEvaluator,
    SafeProcessAdapter,
    SafeStorageAdapter,
    EnvironmentTelemetrySentinel,
    run_script_safe,
    list_active_applications,
    safe_read_text,
    safe_write_text,
    sanitize_slug,
    get_environment_telemetry,
    render_stage_token_chain,
    _verify_within_root,
)

__all__ = [
    "PROJECT_ROOT",
    "UIConfigManager",
    "SecurityGuardrailEvaluator",
    "SafeProcessAdapter",
    "SafeStorageAdapter",
    "EnvironmentTelemetrySentinel",
    "run_script_safe",
    "list_active_applications",
    "safe_read_text",
    "safe_write_text",
    "sanitize_slug",
    "get_environment_telemetry",
    "render_stage_token_chain",
    "_verify_within_root",
]
