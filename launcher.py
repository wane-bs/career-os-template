#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CareerOS Multi-Entrypoint Unified Launcher (Architecture v2.1).
Supports 4 runtime operational modes from a single standalone binary or script:
1. Default: Interactive Streamlit UI (End-User mode).
2. --mcp: Headless FastMCP Server via stdio (Zero stdout logging).
3. --cli <script_name> [args...]: In-process execution of core CLI scripts.
4. --smoke-test: Temporary workspace initialization and deep subsystem audit.
"""

import os
import sys
import time
import socket
import logging
from logging.handlers import RotatingFileHandler
import tempfile
import traceback
from pathlib import Path
from typing import List, Optional

# Determine bundle directory (frozen PyInstaller vs source tree)
IS_FROZEN: bool = getattr(sys, "frozen", False)
if IS_FROZEN:
    BUNDLE_DIR: Path = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)).resolve()
else:
    BUNDLE_DIR = Path(__file__).resolve().parent

if str(BUNDLE_DIR) not in sys.path:
    sys.path.insert(0, str(BUNDLE_DIR))
scripts_dir = BUNDLE_DIR / "scripts"
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))


class LauncherConfig:
    """Manages workspace resolution and configuration loading."""

    @staticmethod
    def get_workspace_dir() -> Path:
        """Resolves target workspace directory from CAREER_OS_HOME or defaults to home folder."""
        env_home = os.environ.get("CAREER_OS_HOME")
        if env_home:
            w_dir = Path(env_home).resolve()
        else:
            w_dir = (Path.home() / "CareerOS_Workspace").resolve()
        return w_dir

    @staticmethod
    def init_workspace(workspace_dir: Path) -> Path:
        """Initializes workspace from BUNDLE_DIR if not already populated."""
        from scripts.core.config import ensure_workspace
        return ensure_workspace(bundle_dir=BUNDLE_DIR, workspace_dir=workspace_dir)


class NetworkPortHelper:
    """Helper to detect and allocate available TCP ports."""

    @staticmethod
    def find_free_port(preferred: int = 8501, host: str = "127.0.0.1") -> int:
        """Finds a free TCP port, attempting preferred port first."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host, preferred))
                return preferred
            except OSError:
                pass
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind((host, 0))
            return s.getsockname()[1]


class SmokeTestSentinel:
    """Performs deep pre-flight / post-packaging verification in an isolated temporary directory."""

    @classmethod
    def execute(cls) -> None:
        """
        Executes smoke test protocol:
        1. Initializes temporary workspace.
        2. Validates core imports.
        3. Issues and verifies test Stage JWT.
        4. Validates OS Keyring / fallback.
        5. Emits CAREER_OS_SMOKE_TEST_OK and exits with code 0.
        """
        with tempfile.TemporaryDirectory(prefix="career_os_smoke_") as tmp_dir:
            tmp_path = Path(tmp_dir).resolve()
            os.environ["CAREER_OS_HOME"] = str(tmp_path)

            from scripts.core.config import ensure_workspace
            ensure_workspace(bundle_dir=BUNDLE_DIR, workspace_dir=tmp_path)

            # 1. Test subsystem imports
            import ui_app
            from scripts.core.stage_token import StageTokenManager
            from scripts.core.secret_vault import CompliantSecretVault
            from scripts.core.adk_orchestrator import AIProviderGateway, AIMode
            from scripts.core.mcp_server import generate_desktop_mcp_config, create_mcp_server

            # 2. Keyring backend readiness / fallback verification
            import keyring
            vault = CompliantSecretVault(isolated=True)
            assert hasattr(vault, "_use_ephemeral_only"), "Keyring fallback contract missing"
            backend = keyring.get_keyring() if keyring else None
            assert vault._use_ephemeral_only or backend is not None, "Keyring backend unresolvable"
            vault.set_secret("SMOKE_TEST_SECRET", "verified_token_value")
            retrieved = vault.get_secret("SMOKE_TEST_SECRET")
            assert retrieved == "verified_token_value", "Vault secret round-trip verification failed"

            # 3. Issue and verify Stage JWT
            token_mgr = StageTokenManager(vault=vault)
            test_payload = b'{"smoke_test": true, "timestamp": 1234567890}'
            token = token_mgr.issue_token(
                run_id="smoke-test-run-001",
                stage="S0",
                payload_bytes=test_payload,
                ai_mode="BRIDGE",
            )
            claims = token_mgr.verify_token(token, expected_stage="S0", payload_bytes=test_payload)
            assert claims.get("run_id") == "smoke-test-run-001", "Token run_id claim mismatch"
            assert claims.get("stage") == "S0", "Token stage claim mismatch"
            assert claims.get("ai_mode") == "BRIDGE", "Token ai_mode claim mismatch"

            # 4. Verify Desktop MCP Config generation
            mcp_cfg = generate_desktop_mcp_config()
            assert "mcpServers" in mcp_cfg, "MCP desktop config generation failed"

            # 5. Verify PDK SkillManager and Core Skills
            from scripts.core.skill_manager import SkillManager
            from scripts.core.pdk_cli import PDKCommandLineInterface
            sm = SkillManager(workspace_dir=tmp_path)
            skills = sm.list_installed_skills()
            assert len(skills) >= 4, f"Expected at least 4 core skills, found {len(skills)}"
            for s in skills:
                assert s["is_valid"], f"Skill '{s['name']}' failed validation: {s['errors']}"

            # 6. Verify Security-First SQLite Engine in isolated temp workspace
            from scripts.core.database import CareerOSDatabase, DatabaseIntegritySentinel
            db = CareerOSDatabase(workspace_dir=tmp_path)
            db.initialize()
            db.sync_ssot_index()
            _ = db.query_ssot_chunks("Python")
            created_app = db.create_application("SmokeCorp", "Quant Analyst", "Python SQL")
            assert created_app["storage_zone"] == "active"
            archived_app = db.transition_application("smokecorp_quant_analyst", "archived")
            assert archived_app["storage_zone"] == "archived"
            db_sentinel = DatabaseIntegritySentinel(workspace_root=tmp_path)
            assert db_sentinel.run_audit(json_mode=False), f"SQLite audit failed: {db_sentinel.errors}"

            # 7. Success assertion
            print("CAREER_OS_SMOKE_TEST_OK")
            sys.exit(0)


class LauncherModeDispatcher:
    """Dispatches execution to UI, MCP, CLI, or Smoke Test modes."""

    def __init__(self, workspace_dir: Path):
        self.workspace_dir = workspace_dir

    def launch_ui(self) -> None:
        """Launches Streamlit Web Application."""
        port = NetworkPortHelper.find_free_port(8501)
        ui_script = BUNDLE_DIR / "ui_app.py"
        if not ui_script.exists():
            ui_script = self.workspace_dir / "ui_app.py"
        if not ui_script.exists():
            raise FileNotFoundError(f"ui_app.py not found in {BUNDLE_DIR} or {self.workspace_dir}")

        sys.argv = [
            "streamlit",
            "run",
            str(ui_script),
            "--global.developmentMode=false",
            "--browser.gatherUsageStats=false",
            "--server.headless=false",
            f"--server.port={port}",
        ]

        try:
            import streamlit.web.cli as stcli
            sys.exit(stcli.main())
        except ImportError as exc:
            msg = (
                f"[ERROR] Streamlit is required for UI mode: {exc}\n"
                "Please run with '--mcp' or '--cli <script_name>' or install dependencies via requirements.txt."
            )
            sys.stderr.write(msg + "\n")
            sys.exit(1)

    def launch_mcp(self) -> None:
        """Launches FastMCP Server over stdio without polluting stdout."""
        import warnings
        warnings.filterwarnings("ignore")

        log_file = self.workspace_dir / "career_os.log"
        logging.basicConfig(
            level=logging.INFO,
            handlers=[
                RotatingFileHandler(
                    str(log_file),
                    maxBytes=2 * 1024 * 1024,
                    backupCount=2,
                    encoding="utf-8",
                ),
                logging.StreamHandler(sys.stderr),
            ],
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            force=True,
        )

        try:
            from scripts.core.mcp_server import create_mcp_server
            server = create_mcp_server(workspace_dir=self.workspace_dir)
        except Exception as exc:
            sys.stderr.write(f"Error initializing MCP Server: {exc}\n")
            sys.exit(1)

        if server is not None:
            server.run(transport="stdio")
        else:
            sys.stderr.write("Error: FastMCP instance could not be created or MCP SDK not installed.\n")
            sys.exit(1)

    def launch_cli(self, script_name: str, args: List[str]) -> None:
        """Executes core scripts via SafeProcessAdapter in-process."""
        from scripts.ui.shared import SafeProcessAdapter

        normalized = script_name if script_name.endswith(".py") else f"{script_name}.py"
        candidate_paths = [
            self.workspace_dir / "scripts" / normalized,
            BUNDLE_DIR / "scripts" / normalized,
            self.workspace_dir / normalized,
            BUNDLE_DIR / normalized,
        ]

        target_script = None
        for p in candidate_paths:
            if p.exists():
                target_script = p.resolve()
                break

        if not target_script:
            sys.stderr.write(
                f"[ERROR] Unknown or missing script '{script_name}'.\n"
                f"Supported scripts include: bootstrap, validate_ssot, validate_cv_rules, tailor_pipeline, compile_cv\n"
            )
            sys.exit(1)

        adapter = SafeProcessAdapter(project_root=self.workspace_dir)
        success, stdout_str, stderr_str = adapter.run_script(
            script_path=target_script,
            args=args,
            cwd=self.workspace_dir,
            force_in_process=True,
        )

        if stdout_str:
            sys.stdout.write(stdout_str)
            sys.stdout.flush()
        if stderr_str:
            sys.stderr.write(stderr_str)
            sys.stderr.flush()

        sys.exit(0 if success else 1)


def main() -> None:
    """Main CLI and entrypoint router."""
    if "--smoke-test" in sys.argv:
        SmokeTestSentinel.execute()
        return

    if "--help" in sys.argv or "-h" in sys.argv:
        print("CareerOS Multi-Entrypoint Launcher (v2.1)")
        print("\nUsage:")
        print("  launcher.py                       Launch interactive Streamlit UI")
        print("  launcher.py --mcp                 Launch FastMCP Server (stdio)")
        print("  launcher.py --cli <script> [...]  Execute core script in-process")
        print("  launcher.py --pdk <command> [...] PDK Developer CLI (list, create-skill, validate-skill, info)")
        print("  launcher.py --smoke-test          Run isolated smoke test suite")
        sys.exit(0)

    workspace_dir = LauncherConfig.get_workspace_dir()
    os.environ["CAREER_OS_HOME"] = str(workspace_dir)
    LauncherConfig.init_workspace(workspace_dir)

    dispatcher = LauncherModeDispatcher(workspace_dir)

    if "--pdk" in sys.argv:
        pdk_idx = sys.argv.index("--pdk")
        sub_args = sys.argv[pdk_idx + 1 :]
        from scripts.core.pdk_cli import PDKCommandLineInterface
        pdk_cli = PDKCommandLineInterface(workspace_dir)
        sys.exit(pdk_cli.run(sub_args))
    elif "--mcp" in sys.argv:
        dispatcher.launch_mcp()
    elif "--cli" in sys.argv:
        cli_idx = sys.argv.index("--cli")
        sub_args = sys.argv[cli_idx + 1 :]
        if not sub_args:
            sys.stderr.write("Usage: launcher.py --cli <script_name> [args...]\n")
            sys.exit(1)
        script_name = sub_args[0]
        script_args = sub_args[1:]
        dispatcher.launch_cli(script_name, script_args)
    else:
        dispatcher.launch_ui()


if __name__ == "__main__":
    try:
        main()
    except SystemExit as se:
        sys.exit(se.code)
    except Exception as exc:
        tb = traceback.format_exc()
        try:
            ws = LauncherConfig.get_workspace_dir()
            ws.mkdir(parents=True, exist_ok=True)
            log_path = ws / "career_os.log"
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"\n[UNEXPECTED LAUNCHER ERROR {time.strftime('%Y-%m-%d %H:%M:%S')}]\n{tb}\n")
        except Exception:
            pass
        sys.stderr.write(f"Unexpected launcher error: {exc}\nCheck career_os.log for details.\n")
        sys.exit(1)
