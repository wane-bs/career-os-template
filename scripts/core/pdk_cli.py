#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CareerOS Product Development Kit (PDK) Command-Line Interface.
Provides developer tooling for:
- Listing registered workspace skills (`pdk list`).
- Scaffolding new custom skills (`pdk create-skill <name>`).
- Validating skills for safety, schema, and zero PII (`pdk validate-skill <name>`).
- Exporting desktop MCP configuration (`pdk export-mcp-config`).
- Displaying PDK environment telemetry (`pdk info`).
"""

import sys
import json
import argparse
from pathlib import Path
from typing import List, Optional

from .config import WORKSPACE_DIR
from .skill_manager import SkillManager
from .version import APP_VERSION
from .mcp_server import generate_desktop_mcp_config
from .secret_vault import CompliantSecretVault


class PDKCommandLineInterface:
    """Dispatches and executes PDK developer subcommands."""

    def __init__(self, workspace_dir: Optional[Path] = None):
        self.workspace_dir = (workspace_dir or WORKSPACE_DIR).resolve()
        self.skill_mgr = SkillManager(workspace_dir=self.workspace_dir)

    def cmd_list(self, args: argparse.Namespace) -> int:
        """Lists all installed skills and their validation status."""
        skills = self.skill_mgr.list_installed_skills()
        if not skills:
            print(f"[PDK] No skills found in '{self.skill_mgr.skills_dir}'.")
            return 0

        print(f"\n=== CAREEROS PDK SKILL REGISTRY (Total: {len(skills)}) ===")
        print(f"{'STATUS':<8} {'TYPE':<8} {'SKILL NAME':<28} {'VERSION':<10} {'DESCRIPTION'}")
        print("-" * 85)

        for s in skills:
            status = "VALID" if s["is_valid"] else "INVALID"
            s_type = "CORE" if s["is_core"] else "CUSTOM"
            name = s["name"]
            ver = s["version"]
            desc = s["description"]
            if len(desc) > 38:
                desc = desc[:35] + "..."
            print(f"{status:<8} {s_type:<8} {name:<28} {ver:<10} {desc}")
            if not s["is_valid"] and s["errors"]:
                for err in s["errors"]:
                    print(f"         └── [ERROR]: {err}")

        print("")
        return 0

    def cmd_create_skill(self, args: argparse.Namespace) -> int:
        """Scaffolds a new user-defined custom skill."""
        name = args.name
        desc = args.desc or ""
        author = args.author or "User"
        category = args.category or "custom"

        try:
            skill_dir = self.skill_mgr.scaffold_custom_skill(
                name=name,
                description=desc,
                author=author,
                category=category,
            )
            rel_path = skill_dir.relative_to(self.workspace_dir)
            print(f"\n[SUCCESS] Scaffolded new custom skill in: {rel_path}")
            print(f"Edit '{rel_path}/SKILL.md' to customize your skill protocol.")
            print(f"Verify anytime via: python launcher.py --pdk validate-skill {name}\n")
            return 0
        except Exception as e:
            sys.stderr.write(f"\n[ERROR] Failed to scaffold custom skill '{name}': {e}\n\n")
            return 1

    def cmd_validate_skill(self, args: argparse.Namespace) -> int:
        """Validates a skill directory for schema, zero-leakage, and security invariants."""
        target = args.name_or_path
        is_valid, errors = self.skill_mgr.validate_skill(target)

        print(f"\n=== PDK SKILL AUDIT: '{target}' ===")
        if is_valid:
            print("Status: PASSED (100% compliant with CareerOS PDK standards)")
            print("- YAML Frontmatter: Valid schema")
            print("- Privacy Guardrail: Zero concrete PII strings")
            print("- Security Boundary: Zero absolute local paths")
            print("- Safe Execution: Zero forbidden dynamic calls\n")
            return 0
        else:
            print("Status: FAILED")
            for idx, err in enumerate(errors, start=1):
                print(f"  {idx}. [VIOLATION] {err}")
            print("")
            return 1

    def cmd_export_mcp_config(self, args: argparse.Namespace) -> int:
        """Exports desktop MCP configuration JSON."""
        client = getattr(args, "client", "generic")
        cfg = generate_desktop_mcp_config(
            client_type=client,
            workspace_dir=self.workspace_dir,
        )
        print(json.dumps(cfg, indent=2))
        return 0

    def cmd_db_status(self, args: argparse.Namespace) -> int:
        """Displays SQLite storage telemetry, memory ceilings, and active profile."""
        from .database import CareerOSDatabase

        db = CareerOSDatabase(self.workspace_dir)
        telem = db.get_device_storage_telemetry()
        print("\n=== CAREEROS SQLITE ENGINE TELEMETRY ===")
        print(f"  • Initialized:       {telem['initialized']}")
        print(f"  • DB Path (rel):     {db.config_mgr.rel_db_path}")
        print(f"  • Journal Mode:      {telem['journal_mode']}")
        print(f"  • Cache Ceiling:     {telem['cache_ceiling_kb']} KB")
        print(f"  • MMap Ceiling:      {telem['mmap_ceiling_mb']} MB")
        print(f"  • DB Size / WAL:     {telem['db_size_kb']} KB / {telem['wal_size_kb']} KB")
        print(f"  • Audit Chain Valid: {telem['audit_chain_valid']}")
        if telem["initialized"]:
            active = db.get_active_profile()
            print(f"  • Active Profile:    {active['slug']} ({active['display_name']})")
            print(f"  • Table Counts:      {json.dumps(telem['table_counts'])}")
        print("========================================\n")
        return 0

    def cmd_db_sync(self, args: argparse.Namespace) -> int:
        """Initializes SQLite schema and incrementally indexes SSOT documents and applications."""
        from .database import CareerOSDatabase

        db = CareerOSDatabase(self.workspace_dir)
        db.initialize()
        ssot_stats = db.sync_ssot_index()
        apps_imported = db.sync_filesystem_applications()
        print("\n=== CAREEROS SQLITE SYNC COMPLETE ===")
        print(f"  • SSOT Indexed Docs:  {ssot_stats['indexed_docs']}")
        print(f"  • Skipped Unchanged:  {ssot_stats['skipped_unchanged']}")
        print(f"  • Pruned Docs:        {ssot_stats['pruned_docs']}")
        print(f"  • Indexed Chunks:     {ssot_stats['indexed_chunks']}")
        print(f"  • Indexed Templates:  {ssot_stats['indexed_templates']}")
        print(f"  • Apps Registered:    {apps_imported}")
        print("=====================================\n")
        return 0

    def cmd_db_audit(self, args: argparse.Namespace) -> int:
        """Runs SQLite integrity, FK, hash-chain, zero-secret, and path security audit."""
        from .database import DatabaseIntegritySentinel

        sentinel = DatabaseIntegritySentinel(self.workspace_dir)
        passed = sentinel.run_audit(json_mode=getattr(args, "json_errors", False))
        return 0 if passed else 1

    def cmd_campaign_stats(self, args: argparse.Namespace) -> int:
        """Displays read-only longitudinal profile & 'theme cho xóm' campaign analytics."""
        from .database import CareerOSDatabase
        from .campaign_tracker import CampaignTrackerEngine

        db = CareerOSDatabase(self.workspace_dir)
        as_json = bool(getattr(args, "json", False))
        if not db.is_initialized():
            payload = {"initialized": False, "message": "SQLite database not initialized yet."}
            if as_json:
                print(json.dumps(payload, indent=2, ensure_ascii=False))
            else:
                print("[CAMPAIGN STATS] SQLite database is not initialized yet (read-only safe).")
            return 0

        engine = CampaignTrackerEngine(workspace_dir=self.workspace_dir, db=db)
        if not engine.is_ready():
            payload = {"initialized": True, "campaign_ready": False, "message": "No campaign tracker records yet."}
            if as_json:
                print(json.dumps(payload, indent=2, ensure_ascii=False))
            else:
                print("[CAMPAIGN STATS] Database initialized, but campaign tracker schema has no records yet.")
            return 0

        cockpit = engine.get_weekly_tracking_cockpit()
        funnel = engine.get_funnel_and_bottleneck_diagnostics()
        demand = engine.get_keyword_and_demand_analytics(top_k=5)
        payload = {
            "initialized": True,
            "campaign_ready": True,
            "weekly_cockpit": cockpit,
            "funnel_diagnostics": funnel,
            "top_demand": demand,
        }
        if as_json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            return 0

        bottleneck = funnel["diagnostics"].get("main_bottleneck_stage") or {}
        print("\n=== CAREEROS CAMPAIGN ANALYTICS (THEME XÓM ENGINE) ===")
        print(f"  • Active Profile Rev:  v{cockpit['latest_profile_revision']}")
        print(f"  • Open / Closed JDs:   {cockpit['open_applications']} open / {cockpit['closed_applications']} closed")
        print(f"  • Stale CVs (lag Rev): {cockpit['stale_cv_count']}")
        print(
            f"  • SLA Alerts:          overdue={cockpit['overdue_count']} | "
            f"HR>=7d={cockpit['hr_followup_7d_count']} | ghosted>=14d={cockpit['hr_ghosted_14d_count']}"
        )
        print(
            f"  • Main Bottleneck:     {bottleneck.get('transition', 'n/a')} "
            f"(drop-off {bottleneck.get('drop_off_pct', 0.0)}%)"
        )
        top_kws = ", ".join(
            f"{k['keyword']} ({k['jd_count']} JDs, iv {k['interview_rate_pct']}%)"
            for k in demand["top_keywords"]
        )
        print(f"  • Top Keywords:        {top_kws or 'none'}")
        print("======================================================\n")
        return 0

    def cmd_info(self, args: argparse.Namespace) -> int:
        """Prints PDK environment telemetry and framework readiness."""
        vault = CompliantSecretVault()
        backend_name = vault.get_active_backend_name()

        try:
            import google.adk
            adk_status = f"AVAILABLE (v{getattr(google.adk, '__version__', '2.x')})"
        except ImportError:
            adk_status = "NOT INSTALLED"

        try:
            import mcp
            mcp_status = f"AVAILABLE (v{getattr(mcp, '__version__', '2.x')})"
        except ImportError:
            mcp_status = "NOT INSTALLED"

        skills = self.skill_mgr.list_installed_skills()
        core_count = sum(1 for s in skills if s["is_core"])
        custom_count = len(skills) - core_count

        print("\n=== CAREEROS PRODUCT DEVELOPMENT KIT (PDK) TELEMETRY ===")
        print(f"  • PDK Engine Version:     v{APP_VERSION}")
        print(f"  • Workspace Root:         {self.workspace_dir}")
        print(f"  • Secret Vault Backend:   {backend_name}")
        print(f"  • Google ADK Gateway:     {adk_status}")
        print(f"  • FastMCP Protocol:       {mcp_status}")
        print(f"  • Skills Registered:      {len(skills)} total ({core_count} core, {custom_count} custom)")
        print("=========================================================\n")
        return 0

    def run(self, argv: List[str]) -> int:
        """Parses and executes PDK subcommands."""
        parser = argparse.ArgumentParser(
            prog="launcher.py --pdk",
            description="CareerOS Product Development Kit (PDK) CLI",
        )
        subparsers = parser.add_subparsers(dest="subcommand", help="PDK Subcommand")

        # pdk list
        subparsers.add_parser("list", help="List all installed workspace skills")

        # pdk create-skill <name>
        create_p = subparsers.add_parser("create-skill", help="Scaffold a new custom skill")
        create_p.add_argument("name", help="Alphanumeric skill name (e.g., 'financial-analyst')")
        create_p.add_argument("--desc", help="Short description of the skill", default="")
        create_p.add_argument("--author", help="Author name or entity", default="User")
        create_p.add_argument("--category", help="Category tag", default="custom")

        # pdk validate-skill <name_or_path>
        val_p = subparsers.add_parser("validate-skill", help="Audit skill for safety and schema")
        val_p.add_argument("name_or_path", help="Skill name or path")

        # pdk export-mcp-config
        exp_p = subparsers.add_parser("export-mcp-config", help="Export desktop MCP config JSON")
        exp_p.add_argument("--client", choices=["cursor", "claude", "antigravity", "generic"], default="generic")

        # pdk info
        subparsers.add_parser("info", help="Display PDK environment and framework telemetry")

        # pdk db-status / db-sync / db-audit / campaign-stats
        subparsers.add_parser("db-status", help="Display SQLite engine memory ceilings and telemetry")
        subparsers.add_parser("db-sync", help="Initialize SQLite and incrementally sync SSOT & applications")
        audit_p = subparsers.add_parser("db-audit", help="Audit SQLite integrity, audit hash chain, and security")
        audit_p.add_argument("--json-errors", action="store_true", help="Output JSON telemetry")
        camp_p = subparsers.add_parser("campaign-stats", help="Show longitudinal profile & campaign analytics (read-only)")
        camp_p.add_argument("--json", action="store_true", help="Emit JSON output")

        parsed = parser.parse_args(argv)
        if not parsed.subcommand:
            parser.print_help()
            return 0

        handler_map = {
            "list": self.cmd_list,
            "create-skill": self.cmd_create_skill,
            "validate-skill": self.cmd_validate_skill,
            "export-mcp-config": self.cmd_export_mcp_config,
            "info": self.cmd_info,
            "db-status": self.cmd_db_status,
            "db-sync": self.cmd_db_sync,
            "db-audit": self.cmd_db_audit,
            "campaign-stats": self.cmd_campaign_stats,
        }

        handler = handler_map.get(parsed.subcommand)
        if handler:
            return handler(parsed)

        parser.print_help()
        return 1


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point for PDK CLI."""
    cli = PDKCommandLineInterface()
    return cli.run(argv if argv is not None else sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
