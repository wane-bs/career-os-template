"""
Core OOP Modules for CareerOS Template Engine (v2.0)
Provides centralized configuration, LaTeX formatting, guardrails evaluation,
sentinels, secret vault, stage token verification, ADK orchestration, and MCP server.
"""

from .config import (
    TemplateConfig,
    BUNDLE_DIR,
    WORKSPACE_DIR,
    IS_FROZEN,
    ensure_workspace,
)
from .latex_adapter import LaTeXSafeAdapter
from .guardrails import DeterministicGuardrailEvaluator
from .sentinels import SSOTSentinel, CVRulesSentinel
from .secret_vault import CompliantSecretVault
from .stage_token import StageTokenManager
from .adk_orchestrator import AIProviderGateway, AIMode, CoreToolRegistry
from .mcp_server import mcp_server, create_mcp_server, generate_desktop_mcp_config
from .backup_manager import WorkspaceBackupManager
from .version import APP_VERSION, GITHUB_REPO
from .updater import (
    AutoUpdaterService,
    UpdateInfo,
    UpdateVerificationError,
    parse_semver,
)
from .ssot_normalizer import SSOTNormalizer
from .skill_manager import SkillManager, PDKSkillValidator

__all__ = [
    "TemplateConfig",
    "BUNDLE_DIR",
    "WORKSPACE_DIR",
    "IS_FROZEN",
    "ensure_workspace",
    "LaTeXSafeAdapter",
    "DeterministicGuardrailEvaluator",
    "SSOTSentinel",
    "CVRulesSentinel",
    "CompliantSecretVault",
    "StageTokenManager",
    "AIProviderGateway",
    "AIMode",
    "CoreToolRegistry",
    "mcp_server",
    "create_mcp_server",
    "generate_desktop_mcp_config",
    "WorkspaceBackupManager",
    "APP_VERSION",
    "GITHUB_REPO",
    "AutoUpdaterService",
    "UpdateInfo",
    "UpdateVerificationError",
    "parse_semver",
    "SSOTNormalizer",
    "SkillManager",
    "PDKSkillValidator",
]
