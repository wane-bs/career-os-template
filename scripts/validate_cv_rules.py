#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Resume & Portfolio Rule Sentinel (CareerOS Architecture v2.0 - OOP)
Validates structural integrity, YAML Frontmatter schema, project links,
master resume presence, and automated ATS Lexical Keyword Overlap.
Uses centralized OOP sentinels architecture.
"""

import sys
import argparse
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_ROOT / "scripts"))

from core.sentinels import CVRulesSentinel
from core.config import TemplateConfig


def main() -> int:
    parser = argparse.ArgumentParser(description="CV & Portfolio Rules Sentinel v2.0 (OOP)")
    parser.add_argument("--config", type=Path, help="Path to custom template.config.json")
    args = parser.parse_args()

    config = TemplateConfig(args.config) if args.config else TemplateConfig()
    sentinel = CVRulesSentinel(WORKSPACE_ROOT, config=config)
    success = sentinel.run_audit()

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
