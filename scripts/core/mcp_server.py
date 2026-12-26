#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Local MCP (Model Context Protocol) Server for CareerOS (v2.0).
Exposes 4 cryptographic tools over stdio transport:
1. get_ssot_context
2. submit_tailored_payload
3. run_sentinel_audit
4. compile_cv_pdf
Enforces StageToken transitions and strict Anti-Path Traversal security.
Provides generate_desktop_mcp_config for 1-click desktop AI IDE integration.
"""

import sys
import json
import uuid
from pathlib import Path
from typing import Dict, Any, Optional

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        FastMCP = None

from .config import WORKSPACE_DIR, TemplateConfig
from .stage_token import StageTokenManager
from .secret_vault import CompliantSecretVault
from .sentinels import SSOTSentinel, CVRulesSentinel
try:
    from .version import APP_VERSION
except ImportError:
    from scripts.core.version import APP_VERSION


def _verify_path_within_root(target_path: Path, root_dir: Path) -> Path:
    """Verifies that target_path strictly resides within root_dir without directory traversal."""
    resolved_root = root_dir.resolve()
    resolved_path = (root_dir / target_path).resolve() if not target_path.is_absolute() else target_path.resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError:
        raise ValueError(
            f"Security Guardrail: Path traversal detected. Target path '{target_path}' escapes root '{resolved_root}'."
        )
    return resolved_path


def create_mcp_server(
    workspace_dir: Optional[Path] = None,
    token_mgr: Optional[StageTokenManager] = None,
    vault: Optional[CompliantSecretVault] = None,
) -> Any:
    """Factory creating and configuring the CareerOS MCP Server."""
    if FastMCP is None:
        raise RuntimeError("mcp package is not installed or importable.")

    work_dir = (workspace_dir or WORKSPACE_DIR).resolve()
    s_vault = vault or CompliantSecretVault()
    t_mgr = token_mgr or StageTokenManager(vault=s_vault)
    config = TemplateConfig(work_dir / "template.config.json")

    server = FastMCP(
        name="career-os",
        version=APP_VERSION,
        instructions="Precision Career OS Engine: Harvard Resume Tailoring, SSOT Grounding, and LaTeX Compilation.",
    )

    @server.tool()
    def get_ssot_context(stage_token: str = "") -> str:
        """
        Retrieves candidate SSOT grounding entities and issues an initial S0 StageToken.
        """
        metadata_dir = _verify_path_within_root(Path("metadata"), work_dir)
        context_data: Dict[str, str] = {}

        for sub_dir in ["core", "portfolio"]:
            target_sub = metadata_dir / sub_dir
            if target_sub.exists():
                for md_file in sorted(target_sub.glob("**/*.md")):
                    if md_file.name != "AGENTS.md":
                        rel_key = f"{sub_dir}/{md_file.stem}"
                        context_data[rel_key] = md_file.read_text(encoding="utf-8")

        run_id = str(uuid.uuid4())
        if stage_token:
            claims = t_mgr.verify_token(stage_token, expected_stage="S0")
            run_id = claims.get("run_id", run_id)

        payload_bytes = json.dumps(context_data, sort_keys=True).encode("utf-8")
        s0_token = t_mgr.issue_token(
            run_id=run_id,
            stage="S0",
            payload_bytes=payload_bytes,
            ai_mode="MCP",
        )

        return json.dumps(
            {
                "success": True,
                "stage": "S0",
                "stage_token": s0_token,
                "entity_count": len(context_data),
                "context": context_data,
            },
            indent=2,
        )

    @server.tool()
    def submit_tailored_payload(
        stage_token: str,
        tailored_payload: str,
        output_filename: str = "",
    ) -> str:
        """
        Submits tailored resume JSON payload, audits against SSOT grounding, and advances to S2.
        Rejects directory traversal in output_filename and saves rendered LaTeX artifact.
        """
        if not stage_token:
            raise ValueError("stage_token is required to submit tailored payload.")

        try:
            claims = t_mgr.verify_token(stage_token, expected_stage="S0")
        except ValueError:
            claims = t_mgr.verify_token(stage_token, expected_stage="S1")
        run_id = claims.get("run_id", str(uuid.uuid4()))
        prev_jti = claims.get("jti")

        # Anti-traversal check on output_filename
        aux_dir = work_dir / "dist" / "aux"
        aux_dir.mkdir(parents=True, exist_ok=True)
        out_filename = output_filename or "Harvard_Master_Resume_tailored.tex"
        target_out_path = _verify_path_within_root(aux_dir / out_filename, aux_dir)

        raw_payload = (
            json.loads(tailored_payload)
            if isinstance(tailored_payload, str)
            else tailored_payload
        )

        scripts_path_str = str(work_dir / "scripts")
        if scripts_path_str not in sys.path:
            sys.path.insert(0, scripts_path_str)
        from tailor_pipeline import TailorEngine

        engine = TailorEngine(work_dir, config=config)
        tmpl = work_dir / "cv" / "Harvard_Master_Resume.tex"
        if not tmpl.exists():
            tmpl = work_dir / "cv" / "Harvard_Master_Resume.template.tex"

        is_valid, rendered_tex, errors = engine.tailor_latex_template(tmpl, raw_payload)
        if not is_valid:
            return json.dumps(
                {
                    "success": False,
                    "stage": "S1_INVALID",
                    "errors": errors,
                },
                indent=2,
            )

        # Save rendered LaTeX safely to dist/aux
        target_out_path.write_text(rendered_tex, encoding="utf-8")

        # Issue S2 StageToken
        payload_bytes = json.dumps(raw_payload, sort_keys=True).encode("utf-8")
        s2_token = t_mgr.issue_token(
            run_id=run_id,
            stage="S2",
            payload_bytes=payload_bytes,
            ai_mode="MCP",
            prev_jti=prev_jti,
        )

        return json.dumps(
            {
                "success": True,
                "stage": "S2",
                "stage_token": s2_token,
                "rendered_path": str(target_out_path),
                "message": "Payload grounded and verified against SSOT; advanced to Stage S2 (Audit Ready).",
            },
            indent=2,
        )

    @server.tool()
    def run_sentinel_audit(stage_token: str) -> str:
        """
        Executes SSOTSentinel and CVRulesSentinel audits under S2 token validation.
        Advances to S3 upon full pass.
        """
        claims = t_mgr.verify_token(stage_token, expected_stage="S2")
        run_id = claims.get("run_id", str(uuid.uuid4()))
        prev_jti = claims.get("jti")

        ssot_sentinel = SSOTSentinel(work_dir, config=config)
        ssot_pass = ssot_sentinel.run_audit(json_mode=True)

        cv_sentinel = CVRulesSentinel(work_dir, config=config)
        cv_pass = cv_sentinel.run_audit()

        if not (ssot_pass and cv_pass):
            return json.dumps(
                {
                    "success": False,
                    "stage": "S2_AUDIT_FAILED",
                    "ssot_errors": ssot_sentinel.errors,
                    "cv_errors": cv_sentinel.errors,
                },
                indent=2,
            )

        payload_bytes = json.dumps(
            {"ssot_pass": ssot_pass, "cv_pass": cv_pass},
            sort_keys=True,
        ).encode("utf-8")

        s3_token = t_mgr.issue_token(
            run_id=run_id,
            stage="S3",
            payload_bytes=payload_bytes,
            ai_mode="MCP",
            prev_jti=prev_jti,
        )

        return json.dumps(
            {
                "success": True,
                "stage": "S3",
                "stage_token": s3_token,
                "message": "All sentinels passed; advanced to Stage S3 (Compilation Ready).",
            },
            indent=2,
        )

    @server.tool()
    def compile_cv_pdf(stage_token: str, tex_path: str = "") -> str:
        """
        Compiles LaTeX resume to single-page PDF under S3 token validation.
        Rejects directory traversal in tex_path.
        Advances to S4_COMPLETE.
        """
        claims = t_mgr.verify_token(stage_token, expected_stage="S3")
        run_id = claims.get("run_id", str(uuid.uuid4()))
        prev_jti = claims.get("jti")

        tailored_candidate = work_dir / "dist" / "aux" / "Harvard_Master_Resume_tailored.tex"
        if tex_path:
            target_tex = _verify_path_within_root(Path(tex_path), work_dir)
        elif tailored_candidate.exists():
            target_tex = tailored_candidate
        else:
            target_tex = work_dir / "cv" / "Harvard_Master_Resume.tex"
            if not target_tex.exists():
                target_tex = work_dir / "cv" / "Harvard_Master_Resume.template.tex"

        scripts_path_str = str(work_dir / "scripts")
        if scripts_path_str not in sys.path:
            sys.path.insert(0, scripts_path_str)
        import compile_cv as compiler

        success = compiler.compile_tex_file(target_tex)
        pdf_path = work_dir / "dist" / "pdf" / f"{target_tex.stem}.pdf"

        payload_bytes = json.dumps(
            {"pdf_compiled": success, "target": str(target_tex.name)},
            sort_keys=True,
        ).encode("utf-8")

        s4_token = t_mgr.issue_token(
            run_id=run_id,
            stage="S4_COMPLETE",
            payload_bytes=payload_bytes,
            ai_mode="MCP",
            prev_jti=prev_jti,
        )

        return json.dumps(
            {
                "success": bool(success),
                "stage": "S4_COMPLETE",
                "stage_token": s4_token,
                "pdf_path": str(pdf_path) if pdf_path.exists() else None,
            },
            indent=2,
        )

    server.token_mgr = t_mgr
    server.vault = s_vault
    return server


def generate_desktop_mcp_config(
    executable_path: Optional[str] = None,
    client_type: str = "generic",
    workspace_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Generates a 1-click JSON configuration for connecting CareerOS MCP Server
    to Claude Desktop, Cursor, Antigravity, or other desktop MCP clients.
    """
    cmd = executable_path or sys.executable
    if getattr(sys, "frozen", False) and executable_path is None:
        args = ["--mcp"]
    else:
        server_script = Path(__file__).resolve()
        args = [str(server_script)]

    env_dict = {
        "CAREER_OS_HOME": str(workspace_dir.resolve()) if workspace_dir else "${CAREER_OS_HOME}"
    }

    return {
        "mcpServers": {
            "career-os": {
                "command": cmd,
                "args": args,
                "env": env_dict,
            }
        }
    }


# Lazy singleton accessor to avoid eager FastMCP/Keyring initialization on import
_mcp_server_singleton: Any = None


def __getattr__(name: str) -> Any:
    global _mcp_server_singleton
    if name == "mcp_server":
        if _mcp_server_singleton is None and FastMCP is not None:
            _mcp_server_singleton = create_mcp_server()
        return _mcp_server_singleton
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


if __name__ == "__main__":
    srv = create_mcp_server() if FastMCP is not None else None
    if srv is not None:
        srv.run(transport="stdio")
    else:
        print("Error: MCP SDK not installed.", file=sys.stderr)
        sys.exit(1)
