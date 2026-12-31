#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Google ADK Hybrid Agent Orchestrator & Lifecycle Gateways (CareerOS v2.0).
Binds Google ADK (LlmAgent, LoopAgent, FunctionTool) to CareerOS Core Engines:
- SSOTSentinel, TailorEngine, CVRulesSentinel, and LaTeX Compiler.
- Enforces cryptographic StageToken verification via ADK before_tool_callback / after_tool_callback.
- Masks PII dynamically via ADK before_model_callback.
- AIProviderGateway supports BYOK (Gemini), MCP (External Tool Calling), and BRIDGE (Zero-API Prompt Bridge).
"""

import os
import re
import sys
import json
import uuid
import hashlib
import importlib.util
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional, Union, Callable

# Zero-overhead availability check; defer importing google.adk until runtime use
try:
    ADK_AVAILABLE: bool = importlib.util.find_spec("google.adk") is not None
except (ImportError, ModuleNotFoundError, ValueError):
    ADK_AVAILABLE = False

LlmAgent = None
LoopAgent = None
FunctionTool = None
BaseTool = None
Context = None
LlmRequest = None


def _load_adk_classes() -> Tuple[Any, Any, Any]:
    """Lazily imports Google ADK classes on demand and caches them module-wide."""
    global LlmAgent, LoopAgent, FunctionTool, ADK_AVAILABLE
    if LlmAgent is not None and LoopAgent is not None and FunctionTool is not None:
        return LlmAgent, LoopAgent, FunctionTool
    try:
        from google.adk.agents import LlmAgent as _LlmAgent, LoopAgent as _LoopAgent
        from google.adk.tools import FunctionTool as _FunctionTool
        LlmAgent = _LlmAgent
        LoopAgent = _LoopAgent
        FunctionTool = _FunctionTool
        ADK_AVAILABLE = True
        return LlmAgent, LoopAgent, FunctionTool
    except ImportError:
        ADK_AVAILABLE = False
        return None, None, None

from .config import TemplateConfig, WORKSPACE_DIR, ensure_workspace, resolve_workspace_root
from .secret_vault import CompliantSecretVault
from .stage_token import StageTokenManager
from .sentinels import SSOTSentinel, CVRulesSentinel


class AIMode:
    BYOK = "BYOK"
    MCP = "MCP"
    BRIDGE = "BRIDGE"
    GEMINI_WEB_IMPORT = "GEMINI_WEB_IMPORT"


class ADKWorkflowAdapter:
    """
    Adapter decoupling CareerOS Agent loops from upstream Google ADK breaking changes.
    Gracefully filters LoopAgent deprecation warnings while preserving deterministic loop semantics.
    """

    @classmethod
    def wrap_loop_agent(cls, name: str, sub_agents: List[Any], max_iterations: int = 5) -> Any:
        """Wraps sub_agents in LoopAgent while suppressing upstream transitional deprecation warnings."""
        _, loop_agent_cls, _ = _load_adk_classes()
        if loop_agent_cls is None:
            return sub_agents[0] if sub_agents else None

        import warnings
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=DeprecationWarning, message=".*LoopAgent is deprecated.*")
            return loop_agent_cls(
                name=name,
                sub_agents=sub_agents,
                max_iterations=max_iterations,
            )


class CoreToolRegistry:
    """Provides pure callable functions wrapped as Google ADK tools."""

    def __init__(
        self,
        workspace_dir: Optional[Path] = None,
        config: Optional[TemplateConfig] = None,
        token_mgr: Optional[StageTokenManager] = None,
    ):
        self.workspace_dir = (workspace_dir or resolve_workspace_root()).resolve()
        self.config = config or TemplateConfig(self.workspace_dir / "template.config.json")
        self.token_mgr = token_mgr or StageTokenManager()

    def _verify_within_workspace(self, raw_path: Union[str, Path], require_tex: bool = False) -> Path:
        """Confine path strictly within self.workspace_dir and optionally require .tex suffix."""
        candidate = Path(raw_path)
        resolved = candidate.resolve() if candidate.is_absolute() else (self.workspace_dir / candidate).resolve()
        try:
            resolved.relative_to(self.workspace_dir)
        except ValueError:
            raise ValueError(
                f"Security Guardrail: Path traversal detected. Target path '{raw_path}' escapes workspace '{self.workspace_dir}'."
            )
        if require_tex and resolved.suffix.lower() != ".tex":
            raise ValueError(
                f"Security Guardrail: Target file '{raw_path}' must have a .tex extension."
            )
        return resolved

    def validate_ssot(self, json_errors: bool = False, stage_token: Optional[str] = None) -> Dict[str, Any]:
        """Validates Single Source of Truth integrity across all portfolio markdown files."""
        sentinel = SSOTSentinel(self.workspace_dir, config=self.config)
        success = sentinel.run_audit(json_mode=json_errors)
        return {
            "tool": "validate_ssot",
            "success": bool(success),
            "errors": sentinel.errors,
            "warnings": getattr(sentinel, "warnings", []),
        }

    def tailor_pipeline(
        self,
        payload_data: Union[str, Dict[str, Any]],
        template_path: Optional[str] = None,
        stage_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Tailors LaTeX resume bullets against SSOT grounding constraints."""
        scripts_str = str(self.workspace_dir / "scripts")
        if scripts_str not in sys.path:
            sys.path.insert(0, scripts_str)
        try:
            from tailor_pipeline import TailorEngine
            engine = TailorEngine(self.workspace_dir, config=self.config)
            
            raw_payload = (
                json.loads(payload_data) if isinstance(payload_data, str) else payload_data
            )
            if template_path:
                tmpl = self._verify_within_workspace(template_path, require_tex=True)
            else:
                tmpl = self.workspace_dir / "cv" / "Harvard_Master_Resume.tex"
                if not tmpl.exists():
                    tmpl = self.workspace_dir / "cv" / "Harvard_Master_Resume.template.tex"

            success, rendered_tex, errors = engine.tailor_latex_template(tmpl, raw_payload)
            return {
                "tool": "tailor_pipeline",
                "success": bool(success),
                "rendered_length": len(rendered_tex) if rendered_tex else 0,
                "errors": errors,
            }
        except Exception as e:
            return {
                "tool": "tailor_pipeline",
                "success": False,
                "error": str(e),
                "errors": [str(e)],
            }

    def validate_cv_rules(self, stage_token: Optional[str] = None) -> Dict[str, Any]:
        """Validates Harvard resume structure, single-page strictness, and ATS compliance."""
        sentinel = CVRulesSentinel(self.workspace_dir, config=self.config)
        success = sentinel.run_audit()
        return {
            "tool": "validate_cv_rules",
            "success": bool(success),
            "errors": sentinel.errors,
        }

    def compile_cv(
        self,
        tex_path: Optional[str] = None,
        output_stem: Optional[str] = None,
        stage_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Compiles LaTeX source to PDF ensuring aux file isolation and single-page strictness."""
        scripts_str = str(self.workspace_dir / "scripts")
        if scripts_str not in sys.path:
            sys.path.insert(0, scripts_str)
        try:
            import compile_cv as compiler
            if tex_path:
                target = self._verify_within_workspace(tex_path, require_tex=True)
            else:
                target = self.workspace_dir / "cv" / "Harvard_Master_Resume.tex"
                if not target.exists():
                    target = self.workspace_dir / "cv" / "Harvard_Master_Resume.template.tex"

            safe_stem: Optional[str] = None
            if output_stem is not None:
                if hasattr(compiler, "sanitize_output_stem"):
                    safe_stem = compiler.sanitize_output_stem(output_stem)
                else:
                    if any(bad in output_stem for bad in ("..", "/", "\\", ":", "\x00")):
                        raise ValueError("Security Guardrail: Invalid output stem / path traversal detected.")
                    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", output_stem.strip()).strip("_-") or "cv_output"

            try:
                success = compiler.compile_tex_file(
                    target,
                    output_stem=safe_stem,
                    workspace_root=self.workspace_dir,
                )
            except TypeError as te:
                if "workspace_root" not in str(te):
                    raise
                success = compiler.compile_tex_file(target, output_stem=safe_stem)

            expected_stem = safe_stem or (
                compiler.sanitize_output_stem(target.stem)
                if hasattr(compiler, "sanitize_output_stem")
                else target.stem
            )
            pdf_path = self.workspace_dir / "dist" / "pdf" / f"{expected_stem}.pdf"
            return {
                "tool": "compile_cv",
                "success": bool(success),
                "pdf_path": str(pdf_path) if (success and pdf_path.exists()) else None,
            }
        except Exception as e:
            return {
                "tool": "compile_cv",
                "success": False,
                "error": str(e),
            }

    def export_adk_tools(self) -> List[Any]:
        """Exports tools as ADK FunctionTool instances."""
        _, _, fn_tool_cls = _load_adk_classes()
        if not ADK_AVAILABLE or fn_tool_cls is None:
            return []

        return [
            fn_tool_cls(self.validate_ssot),
            fn_tool_cls(self.tailor_pipeline),
            fn_tool_cls(self.validate_cv_rules),
            fn_tool_cls(self.compile_cv),
        ]


class ADKLifecycleCallbacks:
    """Implements Google ADK lifecycle hooks enforcing StageTokens and PII masking."""

    STAGE_TRANSITIONS: Dict[str, Tuple[str, str]] = {
        "validate_ssot": ("S0", "S1"),
        "tailor_pipeline": ("S1", "S2"),
        "validate_cv_rules": ("S2", "S3"),
        "compile_cv": ("S3", "S4_COMPLETE"),
    }

    def __init__(
        self,
        token_mgr: StageTokenManager,
        vault: CompliantSecretVault,
        ai_mode: str = AIMode.BYOK,
    ):
        self.token_mgr = token_mgr
        self.vault = vault
        self.ai_mode = ai_mode

    def before_tool_callback(self, tool: Any, args: Dict[str, Any], context: Any) -> Optional[Dict[str, Any]]:
        """Verifies incoming StageToken before tool execution."""
        tool_name = getattr(tool, "name", str(tool))
        if tool_name not in self.STAGE_TRANSITIONS:
            return None

        expected_stage, _ = self.STAGE_TRANSITIONS[tool_name]
        stage_token = args.get("stage_token")

        if not stage_token and hasattr(context, "state") and isinstance(context.state, dict):
            stage_token = context.state.get("current_stage_token")

        if not stage_token:
            if expected_stage == "S0":
                # Auto-initialize S0 token on first tool invocation
                run_id = getattr(context, "run_id", str(uuid.uuid4()))
                stage_token = self.token_mgr.issue_token(
                    run_id=run_id,
                    stage="S0",
                    payload_bytes=b"init",
                    ai_mode=self.ai_mode,
                )
                if hasattr(context, "state") and isinstance(context.state, dict):
                    context.state["current_stage_token"] = stage_token
                args["stage_token"] = stage_token
                return None
            raise ValueError(f"Security Gate: Missing required StageToken for stage '{expected_stage}'.")

        # Verify cryptographic integrity and stage match
        self.token_mgr.verify_token(stage_token, expected_stage=expected_stage)
        return None

    def after_tool_callback(
        self,
        tool: Any,
        args: Dict[str, Any],
        context: Any,
        tool_response: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Issues next StageToken after successful tool execution."""
        tool_name = getattr(tool, "name", str(tool))
        if tool_name not in self.STAGE_TRANSITIONS:
            return None

        if not isinstance(tool_response, dict) or not tool_response.get("success"):
            return tool_response

        _, next_stage = self.STAGE_TRANSITIONS[tool_name]
        run_id = getattr(context, "run_id", str(uuid.uuid4()))
        prev_token = args.get("stage_token")

        prev_jti = None
        if prev_token:
            try:
                claims = self.token_mgr.verify_token(prev_token, expected_stage=self.STAGE_TRANSITIONS[tool_name][0])
                prev_jti = claims.get("jti")
                run_id = claims.get("run_id", run_id)
            except Exception:
                pass

        payload_bytes = json.dumps(tool_response, sort_keys=True, default=str).encode("utf-8")
        next_token = self.token_mgr.issue_token(
            run_id=run_id,
            stage=next_stage,
            payload_bytes=payload_bytes,
            ai_mode=self.ai_mode,
            prev_jti=prev_jti,
        )

        if isinstance(tool_response, dict):
            tool_response["next_stage_token"] = next_token
            tool_response["stage"] = next_stage

        if hasattr(context, "state") and isinstance(context.state, dict):
            context.state["current_stage_token"] = next_token

        return tool_response

    def before_model_callback(self, context: Any, llm_request: Any) -> Any:
        """Masks PII dynamically in prompts and contents before external LLM dispatch."""
        if not llm_request:
            return None

        contents = getattr(llm_request, "contents", None)
        if contents and isinstance(contents, list):
            for content in contents:
                parts = getattr(content, "parts", [])
                for part in parts:
                    if hasattr(part, "text") and isinstance(part.text, str):
                        part.text = str(self.vault.mask_pii_payload(part.text))
        return None


class AIProviderGateway:
    """
    Multi-modal Provider Gateway supporting:
    1. BYOK: Native Google ADK (LlmAgent / LoopAgent) with secure OS Keyring credentials.
    2. MCP: Standalone tool execution for external MCP clients.
    3. BRIDGE: Zero-API Prompt Bridge generating cryptographic S0 JWT packages and S2->S3 verification.
    4. GEMINI_WEB_IMPORT: Codebase-aware Zero-API protocol for Gemini Web 'More uploads -> Import code'.
    """

    def __init__(
        self,
        mode: str = AIMode.BRIDGE,
        vault: Optional[CompliantSecretVault] = None,
        token_mgr: Optional[StageTokenManager] = None,
        workspace_dir: Optional[Path] = None,
    ):
        self.mode = mode
        self.vault = vault or CompliantSecretVault()
        self.token_mgr = token_mgr or StageTokenManager(vault=self.vault)
        self.workspace_dir = (workspace_dir or resolve_workspace_root()).resolve()
        self.registry = CoreToolRegistry(
            workspace_dir=self.workspace_dir,
            token_mgr=self.token_mgr,
        )
        self.callbacks = ADKLifecycleCallbacks(
            token_mgr=self.token_mgr,
            vault=self.vault,
            ai_mode=self.mode,
        )

    def build_adk_agent(
        self,
        name: str = "CareerOSOrchestrator",
        model: Optional[str] = None,
        loop_mode: bool = False,
        max_iterations: int = 5,
    ) -> Any:
        """Constructs an ADK LlmAgent or LoopAgent with registered tools and lifecycle hooks."""
        if not model:
            try:
                from .llm_client import LLMConfigManager
                model = LLMConfigManager(self.workspace_dir).get_primary_gemini_model()
            except Exception:
                model = "gemini-2.5-flash"
        llm_agent_cls, _, _ = _load_adk_classes()
        if not ADK_AVAILABLE or llm_agent_cls is None:
            raise RuntimeError("google-adk is not installed or importable.")

        api_key = self.vault.get_secret("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("BYOK mode error: GEMINI_API_KEY not found in SecretVault.")

        os.environ["GEMINI_API_KEY"] = api_key

        tools = self.registry.export_adk_tools()

        # Dynamically inject registered skills into instruction
        skills_context = ""
        try:
            from .skill_manager import SkillManager
            skills_context = SkillManager(self.workspace_dir).export_skills_prompt_context()
        except Exception:
            pass

        instruction_parts = [
            "You are the CareerOS Orchestrator. Safely tailor resume bullets against SSOT grounding, ",
            "validate Harvard format constraints, and compile LaTeX resumes without hallucination.\n",
            "Use direct Harvard action verbs; avoid AI cliches ('results-oriented', 'proven track record', 'delve', 'leveraged') and preserve exact verified numbers.\n",
        ]
        if skills_context:
            instruction_parts.append(f"\n{skills_context}\n")

        llm_agent = llm_agent_cls(
            name=name,
            model=model,
            instruction="".join(instruction_parts),
            tools=tools,
            before_tool_callback=self.callbacks.before_tool_callback,
            after_tool_callback=self.callbacks.after_tool_callback,
            before_model_callback=self.callbacks.before_model_callback,
        )

        if loop_mode:
            return ADKWorkflowAdapter.wrap_loop_agent(
                name=f"{name}Loop",
                sub_agents=[llm_agent],
                max_iterations=max_iterations,
            )

        return llm_agent

    def generate_bridge_package(
        self,
        run_id: str,
        job_description: str,
        ssot_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Creates a Zero-API Prompt Bridge package with signed S0 JWT and PII masking.
        User pastes prompt into Claude/ChatGPT/Gemini Web, and returns output to verify_and_advance_bridge().
        """
        context_data = ssot_context or {}
        if not context_data:
            portfolio_dir = self.workspace_dir / "metadata" / "portfolio"
            if portfolio_dir.exists():
                for md_file in sorted(portfolio_dir.glob("**/*.md")):
                    if md_file.name != "AGENTS.md":
                        context_data[md_file.stem] = md_file.read_text(encoding="utf-8")

        # Mask PII in context and prompt
        masked_context_str = self.vault.mask_pii_payload(json.dumps(context_data, indent=2))
        masked_jd_str = self.vault.mask_pii_payload(job_description)

        jd_sha256 = hashlib.sha256(job_description.encode("utf-8")).hexdigest()
        payload_bytes = json.dumps(
            {"run_id": run_id, "stage": "S0", "jd_sha": jd_sha256},
            sort_keys=True,
        ).encode("utf-8")

        s0_jwt = self.token_mgr.issue_token(
            run_id=run_id,
            stage="S0",
            payload_bytes=payload_bytes,
            ai_mode=AIMode.BRIDGE,
        )

        system_instruction = (
            "You are a Precision Career OS Agent. Analyze the Candidate SSOT entities and Job Description. "
            "Generate tailored resume bullets strictly grounded in the verified numbers of the SSOT entities. "
            "Use direct Harvard action verbs; avoid AI cliches ('results-oriented', 'proven track record', 'delve', 'leveraged') and preserve exact verified numbers. "
            "Output valid JSON conforming to the CareerOS payload format."
        )

        prompt_body = (
            f"=== JOB DESCRIPTION ===\n{masked_jd_str}\n\n"
            f"=== CANDIDATE SSOT CONTEXT ===\n{masked_context_str}\n\n"
            "Return JSON format:\n"
            "{\n  \"tailored_bullets\": [\n    {\n      \"id\": \"b1\",\n      \"source_entity_id\": \"exp_01\",\n"
            "      \"text\": \"Bullet text using only verified numbers\",\n      \"keywords\": [\"keyword1\"]\n    }\n  ]\n}"
        )

        return {
            "run_id": run_id,
            "stage": "S0",
            "stage_token": s0_jwt,
            "system_instruction": system_instruction,
            "prompt": prompt_body,
            "instructions": "Copy 'prompt' to your external LLM. Submit the resulting JSON to verify_and_advance_bridge().",
        }

    def _collect_import_code_manifest(self) -> Dict[str, List[str]]:
        """
        Collects sanitized relative workspace paths for Gemini Web 'Import code' grounding.
        Strictly excludes forbidden zones (metadata/archive, dist, .git, .env*).
        """
        excluded_parts = {"archive", "archived", "dist", ".git", ".venv", "__pycache__"}

        def _scan_rel_paths(rel_dir: str, pattern: str = "*.md") -> List[str]:
            base = self.workspace_dir / rel_dir
            if not base.exists():
                return []
            found: List[str] = []
            for p in sorted(base.rglob(pattern)):
                if not p.is_file():
                    continue
                if p.name.startswith(".env"):
                    continue
                rel = p.relative_to(self.workspace_dir)
                if any(part in excluded_parts for part in rel.parts):
                    continue
                found.append(rel.as_posix())
            return found

        manifest: Dict[str, List[str]] = {
            "core_anchors": [
                p for p in _scan_rel_paths("metadata/core", "*.md") if not p.endswith("/AGENTS.md")
            ],
            "portfolio_entities": [
                p for p in _scan_rel_paths("metadata/portfolio", "*.md") if not p.endswith("/AGENTS.md")
            ],
            "career_roadmap": [
                p for p in _scan_rel_paths("metadata/career_roadmap", "*.md") if not p.endswith("/AGENTS.md")
            ],
            "active_applications": [
                p for p in _scan_rel_paths("metadata/applications/active", "*.md")
                if not p.endswith("/AGENTS.md")
            ],
            "protocols": _scan_rel_paths(".agents/protocols", "*"),
            "cv_templates": _scan_rel_paths("cv", "*.tex"),
        }
        if (self.workspace_dir / "template.config.json").exists():
            manifest["config"] = ["template.config.json"]
        else:
            manifest["config"] = []
        return manifest

    def generate_gemini_web_import_package(
        self,
        run_id: str,
        job_description: str,
        task_type: str = "GW_TASK_TAILOR_CV",
        role_slug: str = "sample_role",
        company: str = "TargetCompany",
        role_title: str = "Target Role",
    ) -> Dict[str, Any]:
        """
        Generates a compact, codebase-aware prompt package for Gemini Web 'More uploads -> Import code'.
        Unlike full BRIDGE mode, SSOT markdown contents are NOT duplicated in the prompt because
        Gemini Web reads them directly from the imported repository snapshot.
        """
        allowed_tasks = {
            "GW_TASK_TAILOR_CV",
            "GW_TASK_UPDATE_SSOT",
            "GW_TASK_AUDIT_REVIEW",
            "GW_TASK_INTERVIEW_PREP",
        }
        if task_type not in allowed_tasks:
            raise ValueError(
                f"Unsupported Gemini Web Import task_type '{task_type}'. "
                f"Expected one of: {sorted(allowed_tasks)}"
            )

        manifest = self._collect_import_code_manifest()
        masked_jd_str = self.vault.mask_pii_payload(job_description)
        jd_sha256 = hashlib.sha256(job_description.encode("utf-8")).hexdigest()

        payload_bytes = json.dumps(
            {
                "run_id": run_id,
                "stage": "S0",
                "task_type": task_type,
                "role_slug": role_slug,
                "jd_sha": jd_sha256,
            },
            sort_keys=True,
        ).encode("utf-8")

        s0_jwt = self.token_mgr.issue_token(
            run_id=run_id,
            stage="S0",
            payload_bytes=payload_bytes,
            ai_mode=AIMode.GEMINI_WEB_IMPORT,
        )

        referenced_paths = (
            manifest["config"]
            + manifest["core_anchors"]
            + manifest["portfolio_entities"]
            + manifest["protocols"]
        )
        manifest_block = "\n".join(f"- {path}" for path in referenced_paths) or "- (inspect metadata/core/ and metadata/portfolio/)"

        handshake_prompt = (
            "[PROTOCOL: BOOT_GEMINI_WEB_IMPORT | CareerOS v2.1]\n"
            "Read RULE.template.md (or RULE.md), template.config.json, and "
            ".agents/protocols/gemini_web_import_code_protocol.md from the imported codebase.\n"
            "Strictly EXCLUDE metadata/archive/, dist/, .git/, and .env*.\n"
            "Reply with CANNED_GEMINI_WEB_HANDSHAKE listing loaded SSOT anchors, entity IDs, and guardrails."
        )

        prompt_body = (
            f"[PROTOCOL: {task_type} | CareerOS v2.1 | AI_MODE: {AIMode.GEMINI_WEB_IMPORT}]\n"
            f"run_id: {run_id}\n"
            f"stage_token_s0: {s0_jwt}\n"
            f"target_company: {company}\n"
            f"target_role: {role_title}\n"
            f"target_application_dir: metadata/applications/active/{role_slug}/\n\n"
            "=== IMPORTED CODEBASE REFERENCES (READ DIRECTLY FROM ATTACHED REPO) ===\n"
            f"{manifest_block}\n\n"
            "=== STRICT CONSTRAINTS ===\n"
            "1. Read-only mode: do NOT claim local file edits or command execution.\n"
            "2. Zero Direct LaTeX Edits: emit structured JSON payload only (never rewrite cv/*.tex).\n"
            "3. Numerical Grounding Invariant: Nums(output) subset of verified_numbers in metadata/portfolio/.\n"
            "4. Enforce template.config.json limits (<= 160 chars/bullet, <= 4 bullets/entry, 0 forbidden terms).\n"
            "5. Ignore metadata/archive/ and dist/ completely.\n\n"
            f"=== JOB DESCRIPTION / INPUT ===\n{masked_jd_str}\n\n"
            "Return strictly valid JSON format:\n"
            "{\n  \"tailored_bullets\": [\n    {\n      \"id\": \"b1\",\n      \"source_entity_id\": \"exp_sample_01\",\n"
            "      \"text\": \"Bullet text using only verified numbers from imported SSOT\",\n      \"keywords\": [\"keyword1\"]\n    }\n  ]\n}"
        )

        return {
            "run_id": run_id,
            "ai_mode": AIMode.GEMINI_WEB_IMPORT,
            "task_type": task_type,
            "stage": "S0",
            "stage_token": s0_jwt,
            "manifest": manifest,
            "handshake_prompt": handshake_prompt,
            "prompt": prompt_body,
            "protocol_doc": ".agents/protocols/gemini_web_import_code_protocol.md",
            "instructions": (
                "1) Attach your CareerOS repo in Gemini Web via (+) -> More uploads -> Import code. "
                "2) Send 'handshake_prompt' (Turn 1), then paste 'prompt'. "
                "3) Pass the resulting JSON to verify_and_advance_bridge()."
            ),
        }

    def verify_and_advance_bridge(
        self,
        bridge_output_json: Union[str, Dict[str, Any]],
        stage_token: str,
    ) -> Dict[str, Any]:
        """
        Validates LLM output from Zero-API Prompt Bridge, audits grounding against SSOT,
        and advances pipeline from S2 to S3 with signed StageToken.
        """
        # Verify StageToken: allows S0, S1, or S2 tokens
        try:
            claims = self.token_mgr.verify_token(stage_token, expected_stage="S0")
        except ValueError:
            try:
                claims = self.token_mgr.verify_token(stage_token, expected_stage="S1")
            except ValueError:
                claims = self.token_mgr.verify_token(stage_token, expected_stage="S2")
        run_id = claims.get("run_id", str(uuid.uuid4()))
        prev_jti = claims.get("jti")

        payload = (
            json.loads(bridge_output_json)
            if isinstance(bridge_output_json, str)
            else bridge_output_json
        )

        # 1. Unmask any masked PII placeholders
        serialized = json.dumps(payload)
        restored_json_str = self.vault.restore_pii_payload(serialized)
        restored_payload = json.loads(restored_json_str)

        # 2. Audit against SSOT and CV Rules (S2 Check)
        tailor_res = self.registry.tailor_pipeline(restored_payload)
        if not tailor_res.get("success"):
            return {
                "success": False,
                "stage": "S2_FAILED",
                "errors": tailor_res.get("errors", ["Failed tailor pipeline audit."]),
            }

        # 3. Advance to S3 (Ready to Compile), preserving originating AI mode
        resolved_ai_mode = claims.get("ai_mode", AIMode.BRIDGE)
        payload_bytes = json.dumps(restored_payload, sort_keys=True).encode("utf-8")
        s3_token = self.token_mgr.issue_token(
            run_id=run_id,
            stage="S3",
            payload_bytes=payload_bytes,
            ai_mode=resolved_ai_mode,
            prev_jti=prev_jti,
        )

        return {
            "success": True,
            "stage": "S3",
            "ai_mode": resolved_ai_mode,
            "stage_token": s3_token,
            "message": "Bridge payload verified against SSOT; advanced to Stage S3 (Compilation Ready).",
        }
