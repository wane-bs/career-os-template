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

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from core.sentinels import CVRulesSentinel
from core.config import TemplateConfig, resolve_workspace_root, resolve_active_profile_root

WORKSPACE_ROOT = resolve_workspace_root(SCRIPT_DIR.parent)


def main() -> int:
    parser = argparse.ArgumentParser(description="CV & Portfolio Rules Sentinel v2.0 (OOP)")
    parser.add_argument("--config", type=Path, help="Path to custom template.config.json")
    args = parser.parse_args()

    ws = resolve_workspace_root(SCRIPT_DIR.parent)
    active = resolve_active_profile_root(ws)
    config = TemplateConfig(args.config) if args.config else TemplateConfig(ws / "template.config.json")
    sentinel = CVRulesSentinel(active, config=config)
    success = sentinel.run_audit()

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
