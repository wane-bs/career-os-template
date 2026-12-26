"""
Core OOP Modules for CareerOS Template Engine (v2.1).
Uses PEP 562 lazy submodule exports so lightweight CLI tools avoid eagerly
loading heavy optional stacks (Google ADK, FastMCP, PyArrow, Pydantic).
"""

import importlib
from typing import Dict, Tuple, Any, List

_LAZY_EXPORTS: Dict[str, Tuple[str, str]] = {
    "TemplateConfig": (".config", "TemplateConfig"),
    "BUNDLE_DIR": (".config", "BUNDLE_DIR"),
    "WORKSPACE_DIR": (".config", "WORKSPACE_DIR"),
    "IS_FROZEN": (".config", "IS_FROZEN"),
    "ensure_workspace": (".config", "ensure_workspace"),
    "resolve_workspace_root": (".config", "resolve_workspace_root"),
    "resolve_toolchain_binary": (".config", "resolve_toolchain_binary"),
    "LaTeXSafeAdapter": (".latex_adapter", "LaTeXSafeAdapter"),
    "DeterministicGuardrailEvaluator": (".guardrails", "DeterministicGuardrailEvaluator"),
    "SSOTSentinel": (".sentinels", "SSOTSentinel"),
    "CVRulesSentinel": (".sentinels", "CVRulesSentinel"),
    "CompliantSecretVault": (".secret_vault", "CompliantSecretVault"),
    "StageTokenManager": (".stage_token", "StageTokenManager"),
    "AIProviderGateway": (".adk_orchestrator", "AIProviderGateway"),
    "AIMode": (".adk_orchestrator", "AIMode"),
    "CoreToolRegistry": (".adk_orchestrator", "CoreToolRegistry"),
    "mcp_server": (".mcp_server", "mcp_server"),
    "create_mcp_server": (".mcp_server", "create_mcp_server"),
    "generate_desktop_mcp_config": (".mcp_server", "generate_desktop_mcp_config"),
    "WorkspaceBackupManager": (".backup_manager", "WorkspaceBackupManager"),
    "APP_VERSION": (".version", "APP_VERSION"),
    "GITHUB_REPO": (".version", "GITHUB_REPO"),
    "AutoUpdaterService": (".updater", "AutoUpdaterService"),
    "UpdateInfo": (".updater", "UpdateInfo"),
    "UpdateVerificationError": (".updater", "UpdateVerificationError"),
    "parse_semver": (".updater", "parse_semver"),
    "SSOTNormalizer": (".ssot_normalizer", "SSOTNormalizer"),
    "SkillManager": (".skill_manager", "SkillManager"),
    "PDKSkillValidator": (".skill_manager", "PDKSkillValidator"),
    "CareerOSDatabase": (".database", "CareerOSDatabase"),
    "DatabaseConfigManager": (".database", "DatabaseConfigManager"),
    "SafeSQLiteAdapter": (".database", "SafeSQLiteAdapter"),
    "DatabaseGuardrailEvaluator": (".database", "DatabaseGuardrailEvaluator"),
    "DatabaseIntegritySentinel": (".database", "DatabaseIntegritySentinel"),
    "WritingConfigManager": (".human_writer", "WritingConfigManager"),
    "HumanWritingAdapter": (".human_writer", "HumanWritingAdapter"),
    "WritingQualityEvaluator": (".human_writer", "WritingQualityEvaluator"),
    "HumanWritingSentinel": (".human_writer", "HumanWritingSentinel"),
    "CampaignConfigManager": (".campaign_tracker", "CampaignConfigManager"),
    "CampaignGuardrailEvaluator": (".campaign_tracker", "CampaignGuardrailEvaluator"),
    "CampaignSQLiteAdapter": (".campaign_tracker", "CampaignSQLiteAdapter"),
    "CampaignTrackerEngine": (".campaign_tracker", "CampaignTrackerEngine"),
    "CampaignAnalyticsSentinel": (".campaign_tracker", "CampaignAnalyticsSentinel"),
}

__all__ = list(_LAZY_EXPORTS.keys())


def __getattr__(name: str) -> Any:
    if name in _LAZY_EXPORTS:
        rel_module, attr_name = _LAZY_EXPORTS[name]
        module = importlib.import_module(rel_module, __name__)
        value = getattr(module, attr_name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> List[str]:
    return sorted(set(globals().keys()) | set(__all__))
