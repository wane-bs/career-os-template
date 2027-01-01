# CAREEROS PRODUCT DEVELOPMENT KIT (PDK) & AGENT CORE MANUAL (v2.2.3)
<!-- Developer Reference for Custom Skills, FastMCP, ADK Gateways & StageToken Engine -->

> 🌐 **Language**: **English** | [Tiếng Việt](vi/PDK_DEVELOPER_GUIDE.md)
> **Navigation**: [← Docs Hub](README.md) • [Project README](../README.md) • [System Guide](SYSTEM_GUIDE.md) • [v2.2 Release Notes](RELEASE_NOTES_v2.2.md) • [Skills Registry](../.agents/skills/SKILLS_REGISTRY.md)

Welcome to the **CareerOS Product Development Kit (PDK)**. This guide provides technical architecture documentation and practical instructions for extending CareerOS, building custom Agent skills, implementing FastMCP tools, and integrating external AI models.

---

## 1. System Architecture Overview

```mermaid
flowchart TD
    subgraph Clients["1. Clients & Invocation Interfaces"]
        CLI["CLI Launcher (launcher.py / career-os)"]
        UI["Interactive Streamlit UI (ui_app.py)"]
        MCP_CLI["External Desktop Clients (Cursor, Claude Desktop, Antigravity)"]
    end

    subgraph PDK_Core["2. PDK & Agent Core Gateway"]
        PDK_CLI["PDK CLI Router (scripts/core/pdk_cli.py)"]
        SKILL_MGR["SkillManager & Validator (scripts/core/skill_manager.py)"]
        ADK_GW["AIProviderGateway (scripts/core/adk_orchestrator.py)"]
        FAST_MCP["FastMCP stdio Server (scripts/core/mcp_server.py)"]
    end

    subgraph Security_State["3. State Machine & Security Layer"]
        TOKEN_MGR["StageTokenManager (RFC 7519 HS256 JWT S0 -> S4)"]
        VAULT["CompliantSecretVault (OS Keyring + RAM + Reversible PII Masking)"]
        GUARDRAILS["DeterministicGuardrailEvaluator (Nums(Payload) ⊆ Nums(SSOT))"]
        SENTINELS["AbstractSentinel (SSOTSentinel + CVRulesSentinel)"]
    end

    subgraph Workspace["4. Canonical Data Workspace"]
        SKILLS_DIR[".agents/skills/ (Core + Custom User Skills)"]
        METADATA["metadata/ (core, portfolio, applications)"]
        CV_TEMPLATES["cv/ (Harvard LaTeX Templates)"]
        BACKUPS[".backups/ (5-Snapshot Retention)"]
    end

    CLI --> PDK_CLI
    CLI --> ADK_GW
    UI --> ADK_GW
    MCP_CLI --> FAST_MCP

    PDK_CLI --> SKILL_MGR
    SKILL_MGR --> SKILLS_DIR
    ADK_GW --> TOKEN_MGR
    ADK_GW --> VAULT
    FAST_MCP --> TOKEN_MGR
    FAST_MCP --> GUARDRAILS

    TOKEN_MGR --> SENTINELS
    SENTINELS --> METADATA
    SENTINELS --> CV_TEMPLATES
```

---

## 2. Pluggable Skill Framework

CareerOS is built with an **Open Pluggable Architecture**. You can use the curated core skills or create your own custom skills without vendor lock-in.

### 2.1 The 6 Curated Core Skills
| Skill | Directory | Purpose |
| :--- | :--- | :--- |
| **`cv-ssot`** | `.agents/skills/cv-ssot/` | Enforces Single Source of Truth authority hierarchy, zero-hallucination rules, and verified numerical assertions. |
| **`job-application-architect`** | `.agents/skills/job-application-architect/` | Decodes target Job Descriptions (JDs) into a 4-part analytical matrix and scaffolds dedicated application tracking directories. |
| **`cv-generator`** | `.agents/skills/cv-generator/` | Formats and tailors single-page Harvard LaTeX resumes using Google XYZ action-verbs without direct LaTeX edits. |
| **`core-planning`** | `.agents/skills/core-planning/` | Decomposes complex career operations and system tasks into atomic, verifiable steps following test-driven execution. |
| **`copywriting`** | `.agents/skills/copywriting/` | Produces clear, credible, outcome-driven career copy with strict claim discipline and zero fabricated metrics. |
| **`human-writing`** | `.agents/skills/human-writing/` | Scrubs AI-tell cliches, weak passive openers, and corporate fluff while enforcing 100% SSOT numerical invariance. |

### 2.2 Skill Directory Standard
Every skill resides in `.agents/skills/<skill-name>/` and must contain a `SKILL.md` file:
```
.agents/skills/my-custom-skill/
└── SKILL.md
```

### 2.3 YAML Frontmatter Schema
`SKILL.md` begins with a strictly validated YAML frontmatter block:
```yaml
---
name: my-custom-skill
description: Brief summary explaining what this skill does and its trigger conditions.
version: 1.0.0
author: Your Name / Entity
tags: [custom, domain]
---

# Skill Title Protocol

> Brief overview.

## 1. Overview & Objectives
...
```

### 2.4 Safety & Privacy Guardrails for Skills
The `PDKSkillValidator` enforces 4 mandatory rules before a skill is registered:
1. **Name Matching**: The `name` declared in the frontmatter must match the directory name (`^[a-z0-9][a-z0-9_-]{1,63}$`).
2. **Zero-PII Policy**: No concrete personal emails or real phone numbers may be hardcoded. Use `[CONTACT_EMAIL]` or `[PHONE_NUMBER]` placeholders.
3. **Zero Local Path Policy**: No operating system absolute paths (`/var/home/...`, `C:\AppData\...`). Use paths relative to workspace root.
4. **Zero Dangerous Calls**: Skills must not contain dangerous executions like `eval()`, `exec()`, or raw system commands.

---

## 3. PDK Command-Line Interface (`career-os --pdk`)

The PDK CLI provides instant commands for managing and developing skills:

```bash
# 1. View all installed skills and their audit status
career-os --pdk list
# or: python launcher.py --pdk list

# 2. Scaffold a new custom skill boilerplate
career-os --pdk create-skill interview-negotiator --desc "Executive salary negotiation tactics"

# 3. Audit a skill for safety and schema compliance
career-os --pdk validate-skill interview-negotiator

# 4. Display PDK telemetry and framework readiness
career-os --pdk info

# 5. Export desktop MCP configuration for IDEs (Cursor, Claude Desktop, Antigravity)
career-os --pdk export-mcp-config --client cursor

# 6. Inspect Multi-JD Campaign Analytics (read-only, Theme Xóm Engine)
career-os --pdk campaign-stats
career-os --pdk campaign-stats --json
```

---

## 4. Agent Core Developer APIs

### 4.1 Programmatic Skill Management (`SkillManager`)
```python
from scripts.core.skill_manager import SkillManager

# Initialize manager
mgr = SkillManager()

# List all valid skills
skills = mgr.list_installed_skills()
for skill in skills:
    print(f"[{skill['name']}] v{skill['version']} - Valid: {skill['is_valid']}")

# Scaffold a new custom skill
new_dir = mgr.scaffold_custom_skill(
    name="tech-interview-prep",
    description="Algorithmic and system design interview coach",
    author="Candidate",
    category="interview",
)

# Export skills context bundle for LLM system prompt
prompt_context = mgr.export_skills_prompt_context()
```

### 4.2 Cryptographic Stage Tokens (`StageTokenManager`)
CareerOS uses RFC 7519 HS256 JSON Web Tokens (JWT) to enforce deterministic state transitions:
```math
\text{S0-INIT} \longrightarrow \text{S1-TAILOR} \longrightarrow \text{S2-AUDIT} \longrightarrow \text{S3-COMPILE} \longrightarrow \text{S4-COMPLETE}
```

```python
from scripts.core.stage_token import StageTokenManager

token_mgr = StageTokenManager()

# Issue an S0 token
token_s0 = token_mgr.issue_token(
    run_id="run-1234",
    stage="S0",
    payload_bytes=b"raw_input",
    ai_mode="BYOK",
)

# Verify token at next stage
claims = token_mgr.verify_token(token_s0, expected_stage="S0")

# Issue next chained token (S1) referencing prev_jti
token_s1 = token_mgr.issue_token(
    run_id="run-1234",
    stage="S1",
    payload_bytes=b"tailored_data",
    ai_mode="BYOK",
    prev_jti=claims["jti"],
)
```

### 4.3 Compliant Secret Vault (`CompliantSecretVault`)
Zero plaintext credentials. All secrets are stored in the OS Keyring with automatic ephemeral RAM fallback in headless/CI environments:
```python
from scripts.core.secret_vault import CompliantSecretVault

vault = CompliantSecretVault()

# Securely store and retrieve secrets
vault.set_secret("GEMINI_API_KEY", "your-key")
api_key = vault.get_secret("GEMINI_API_KEY")

# Reversible PII Masking
masked_text = vault.mask_pii_payload("Send offer to target recipient or call contact number")
print(masked_text)

restored_text = vault.restore_pii_payload(masked_text)

# Right to Erasure
vault.wipe_all_secrets()
```

### 4.4 Google ADK Orchestrator & Workflow Adapter
```python
from scripts.core.adk_orchestrator import AIProviderGateway, AIMode

gateway = AIProviderGateway(mode=AIMode.BYOK)

# Constructs an LlmAgent with registered tools and lifecycle hooks
# Suppresses transitional LoopAgent deprecation warnings via ADKWorkflowAdapter
agent = gateway.build_adk_agent(
    name="PrecisionTailor",
    model="gemini-2.0-flash",
    loop_mode=True,
    max_iterations=3,
)
```

---

## 5. Verification Protocol

Before contributing new skills, tools, or PDK modules:
```bash
# 1. Run all unit tests
python3 -m unittest discover -s tests -p "test_*.py" -v

# 2. Run security and zero-leakage audit
python3 -m unittest tests/test_security_leakage.py -v

# 3. Run smoke test suite
python3 launcher.py --smoke-test

# 4. Verify SSOT and resume rules sentinels
python3 scripts/validate_ssot.py
python3 scripts/validate_cv_rules.py
```
