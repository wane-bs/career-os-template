#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Single Source of Truth (SSOT) Validation Sentinel (CareerOS Architecture v2.0 - OOP)
Scans repository metadata and CVs to ensure zero-hallucination, syntax integrity,
quantitative metric grounding (DSPy CompleteAndGrounded), and local path leakage prevention.
Uses centralized dynamic configuration from template.config.json.
"""

import sys
import argparse
from pathlib import Path

# Setup Python module search path
WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_ROOT / "scripts"))

from core.sentinels import SSOTSentinel
from core.config import TemplateConfig


def main() -> int:
    parser = argparse.ArgumentParser(description="SSOT Sentinel Integrity Auditor v2.0 (OOP)")
    parser.add_argument("--json-errors", action="store_true", help="Output machine-readable JSON telemetry")
    parser.add_argument("--config", type=Path, help="Path to custom template.config.json")
    args = parser.parse_args()

    config = TemplateConfig(args.config) if args.config else TemplateConfig()
    sentinel = SSOTSentinel(WORKSPACE_ROOT, config=config)
    success = sentinel.run_audit(json_mode=args.json_errors)

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
