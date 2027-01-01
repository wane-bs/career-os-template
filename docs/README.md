# SYSTEM ARCHITECTURE & OPERATIONS MANUAL (ARCHITECTURE v2.2.3)
<!-- Technical Reference Manual & Documentation Hub for CareerOS -->

> 🌐 **Language**: **English** | [Tiếng Việt](vi/README.md)
> **Navigation**: [← Project README](../README.md) • [System Guide](SYSTEM_GUIDE.md) • [PDK Developer Guide](PDK_DEVELOPER_GUIDE.md) • [v2.2 Release Notes](RELEASE_NOTES_v2.2.md) • [Publish Guide](../PUBLISH_GUIDE.md) • [Master Rules](../RULE.template.md)

Welcome to the **CareerOS Documentation Hub & System Architecture Manual**. Use the index below to jump directly to the guide matching your role (in English or Vietnamese), or continue reading for the full 5-tier architecture, data authority hierarchy, and sentinel matrix.

## 🧭 Documentation Hub Index

| Role / Goal | English (Canonical) | Tiếng Việt (Mirror) | Key Topics |
| :--- | :--- | :--- | :--- |
| **Quick Start & Overview** | [`README.md`](../README.md) | [`README.vi.md`](../README.vi.md) | Quick start, Streamlit UI tour, standalone downloads, layout |
| **Operations & Runbooks** | [`SYSTEM_GUIDE.md`](SYSTEM_GUIDE.md) | [`vi/SYSTEM_GUIDE.md`](vi/SYSTEM_GUIDE.md) | LIA loop, 1-page overflow, 5 launcher modes, FastMCP, Prompt Bridge, Secret Vault, Theme Xóm |
| **Plugin & Agent Developers** | [`PDK_DEVELOPER_GUIDE.md`](PDK_DEVELOPER_GUIDE.md) | [`vi/PDK_DEVELOPER_GUIDE.md`](vi/PDK_DEVELOPER_GUIDE.md) | 6 curated skills, custom skill creation (`--pdk`), `StageTokenManager`, `CompliantSecretVault`, ADK APIs |
| **Release & End-User Setup** | [`PUBLISH_GUIDE.md`](../PUBLISH_GUIDE.md) | [`vi/PUBLISH_GUIDE.md`](vi/PUBLISH_GUIDE.md) | Forking, `bootstrap.py`, pre-flight audit, GitHub Actions cross-platform releases |
| **Governance & Project Spec** | [`RULE.template.md`](../RULE.template.md) • [`PROJECT.md`](../PROJECT.md) | [`vi/RULE.md`](vi/RULE.md) • [`vi/PROJECT.md`](vi/PROJECT.md) | SSOT authority rules, canonical tree, v2.2.3 module & interface inventory |
| **Applications Registry** | [`metadata/applications/README.md`](../metadata/applications/README.md) • [`archived/README.md`](../metadata/applications/archived/README.md) | [`metadata/applications/README.vi.md`](../metadata/applications/README.vi.md) • [`archived/README.vi.md`](../metadata/applications/archived/README.vi.md) | Active vs. archived cold-storage application lifecycle |
| **AI Agents & Protocols** | [`scripts/AGENTS.md`](../scripts/AGENTS.md) • [`SKILLS_REGISTRY.md`](../.agents/skills/SKILLS_REGISTRY.md) | *(Canonical agent system specs)* | Agent operating rules, widget key isolation, tool routing matrix, canned responses |
| **Release Changelogs** | [`v2.2`](RELEASE_NOTES_v2.2.md) • [`v2.1`](RELEASE_NOTES_v2.1.md) • [`v2.0`](RELEASE_NOTES_v2.0.md) | [`v2.2 (VI)`](vi/RELEASE_NOTES_v2.2.md) • [`v2.1 (VI)`](vi/RELEASE_NOTES_v2.1.md) • [`v2.0 (VI)`](vi/RELEASE_NOTES_v2.0.md) | Version history from v2.0.0 through v2.2.3 (16 Red Team patches `RT-01`–`RT-16`) |

---

## 1. Decoupled Multi-Mode Architecture (Architecture v2.2.3)

CareerOS separates empirical evidence from output presentations using deterministic Python adapters, cryptographic stage tokens, and unified launchers, preventing prompt drift and compilation failures across interactive web, CLI, PDK, and MCP environments.

```mermaid
flowchart TD
    subgraph Layer0["0. Unified Launcher Entrypoint (launcher.py)"]
        LAUNCHER["launcher.py<br/><i>LauncherModeDispatcher</i>"]
        LAUNCHER -->|Default| UI["Streamlit UI (ui_app.py & scripts/ui/)<br/>Port 8501 Auto-Detect"]
        LAUNCHER -->|--mcp| MCP["FastMCP stdio Server (scripts/core/mcp_server.py)<br/>Zero-Stdout Logging"]
        LAUNCHER -->|--cli| CLI["In-Process CLI (SafeProcessAdapter)<br/>Anti-Fork-Bomb"]
        LAUNCHER -->|--pdk| PDK["PDK Developer CLI (scripts/core/pdk_cli.py)<br/>Skills, MCP Config & Campaign Stats"]
        LAUNCHER -->|--smoke-test| SMOKE["SmokeTestSentinel<br/>Isolated TemporaryDirectory"]
    end

    subgraph Layer1["1. SSOT Data and Contract Layer"]
        GT["GROUND_TRUTH.template.md<br/><i>Canonical Identity Anchor</i>"]
        PROF["profile.template.md<br/><i>Verified Contact and Education</i>"]
        PORT["metadata/portfolio/<br/><i>YAML Frontmatter STAR Records</i>"]
        ROADMAP["metadata/career_roadmap/<br/><i>5-Stage Blueprint & LIA Matrices</i>"]
        APPS["metadata/applications/<br/><i>active/ Application Dossiers</i>"]
    end

    subgraph Layer2["2. Agent Orchestration, AI Gateways & Secret Vault"]
        VAULT["CompliantSecretVault (scripts/core/secret_vault.py)<br/>• OS Keyring & RAM Fallback<br/>• Right to Erasure (wipe_all_secrets)<br/>• Reversible PII Masking/Restoration"]
        GATEWAY["AIProviderGateway (scripts/core/adk_orchestrator.py)<br/>• BYOK (Google ADK + SafeSSL OpenAI Fallback)<br/>• FastMCP 4 Tools (stdio)<br/>• Zero-API Prompt Bridge (S0 JWT)<br/>• Gemini Web Import Code (Read-Only Snapshot)"]
        REACT["ReAct Engine (scripts/react_update_engine.py)<br/>Thought &rarr; Action &rarr; Observation"]
        VAULT <--> GATEWAY
        PORT --> REACT
        GT -.-> REACT
        PROF -.-> REACT
    end

    subgraph Layer3["3. Cryptographic State Engine (RFC 7519 JWT)"]
        TOKEN_MGR["StageTokenManager (scripts/core/stage_token.py)<br/>HS256 JWT Signed via STAGE_SIGNING_KEY"]
        S0["Stage S0: SSOT Grounding"] -->|prev_jti| S1["Stage S1: Tailoring"]
        S1 -->|prev_jti| S2["Stage S2: Sentinel Audit"]
        S2 -->|prev_jti| S3["Stage S3: Compilation Ready"]
        S3 -->|prev_jti| S4["Stage S4: Complete Delivery"]
        TOKEN_MGR -.-> S0
    end

    subgraph Layer4["4. Automated Sentinels & Test Suite (175 Tests)"]
        SSOT_S["validate_ssot.py<br/><i>Nums(Payload) &sube; Nums(SSOT)</i>"]
        RULE_S["validate_cv_rules.py<br/><i>YAML Schema & Project Links</i>"]
        ATS_S["pdftotext ATS Scanner<br/><i>Lexical Keyword Match (&ge; 80%)</i>"]
        TEST_S["175 Unit Tests (tests/)<br/><i>Dynamics, Core, Integration, UI Smoke, AppTest, Leakage</i>"]
        SMOKE_S["launcher.py --smoke-test<br/><i>CAREER_OS_SMOKE_TEST_OK</i>"]
    end

    subgraph Layer5["5. Presentation, UI Tabs & Deterministic LaTeX Adapter"]
        UI_TABS["ui_app.py (Streamlit)<br/>Tab 1: SSOT | Tab 2: CV Compiler | Tab 3: Interview"]
        ADAPTER["LaTeXSafeAdapter (scripts/core/latex_adapter.py)<br/><i>Escapes LaTeX Special Characters</i>"]
        TEX["cv/Harvard_Master_Resume.template.tex<br/><i>Block Markers Harvard Layout</i>"]
        COMPILER["scripts/compile_cv.py<br/><i>Multi-pass pdflatex + pdfinfo (1 Page Strict)</i>"]
        PDF["dist/pdf/*.pdf<br/><i>Harvard 1-Page Certified</i>"]
    end

    UI --> UI_TABS
    GATEWAY <==> TOKEN_MGR
    TOKEN_MGR <==> Layer4
    Layer4 --> ADAPTER
    ADAPTER --> TEX
    TEX --> COMPILER
    COMPILER --> PDF
    PDF --> ATS_S
    PDF --> SSOT_S
    PDF --> RULE_S
```

---

## 2. 4-Tier Data Authority Hierarchy

Data authority is strictly enforced according to the hierarchical mathematical relation:

```text
metadata/core/GROUND_TRUTH.md >> metadata/core/ >> metadata/career_roadmap/ >> metadata/portfolio/ >> metadata/applications/ >> cv/*.tex >> metadata/archive/ (FORBIDDEN)
```

- **Tier 1 (Core)**: Canonical constants (`GROUND_TRUTH.md`), verified contact info (`profile.md`), skill catalog, and philosophy.
- **Tier 1.5 (Roadmap)**: Multi-year career blueprint, 5-axis capability matrix, and quarterly action plans.
- **Tier 2 (Portfolio)**: Verified STAR experiences, technical project write-ups, and official credentials with structured YAML Frontmatter.
- **Tier 3 (Applications)**: Employer-specific application dossiers (`active/`) and tailored payloads.
- **Tier 4 (Archive)**: Inactive historical applications (`archived/`) bypassed automatically by `.agents/hooks/applications_filter.json`.

---

## 3. Application Lifecycle State Machine

Applications transition through 5 deterministic states to maintain $O(1)$ scan performance on active files:

```mermaid
stateDiagram-v2
    [*] --> draft: Create folder under active/[role]/
    draft --> validated: Complete context.md and tailored_payload.json (Pass SSOT)
    validated --> compiled: compile_cv.py --payload (Pass 1-Page Strictness)
    compiled --> applied: Submit CV and create git tag applied/[role]-[YYYYMMDD]
    applied --> archived: Cycle completed: Move to applications/archived/
    archived --> [*]
```

---

## 4. Deterministic Sentinels & Verification Suite

CareerOS ships with an automated sentinel suite and a 175-test verification engine:

| Tool / Sentinel Script | Technical Role | Pass Criteria |
| :--- | :--- | :--- |
| **`scripts/validate_ssot.py`** | Audits SSOT integrity, blocks disallowed emails/identities, and enforces numerical veracity ($\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$). | Exit code 0, 470+ assertions passed. |
| **`scripts/validate_cv_rules.py`** | Validates YAML Frontmatter schemas, verifies GitHub repository links, and computes ATS keyword overlap from compiled PDFs via `pdftotext`. | Exit code 0, ATS Keyword Match $\ge 80\%$. |
| **`scripts/tailor_pipeline.py`** | Escapes LaTeX special characters (`LaTeXSafeAdapter`), enforces 160-char bullet limits, and injects tailored JSON into template blocks. | Exit code 0, self-tests passed. |
| **`scripts/react_update_engine.py`** | DSPy ReAct interaction engine classifying 5 update intents and emitting standardized canned responses. | Exit code 0, 100% intent accuracy. |
| **`scripts/compile_cv.py`** | Multi-pass `pdflatex` compilation, isolates `.aux` files into `dist/aux/`, and verifies `Pages == 1` via `pdfinfo`. | Exit code 0, PDF generated strictly on 1 page. |
| **`tests/` (175 Unit Tests)** | Tests bootstrap dynamics, cryptographic core (Stage Token, Secret Vault, ADK, FastMCP), SQLite FTS5, campaign analytics, OCR, UI smoke/AppTest, Red Team `RT-01`–`RT-16`, and Zero-Leakage. | Exit code 0, 175 tests OK. |
| **`launcher.py --smoke-test`** | Isolated TempDir smoke test verifying subsystem imports, vault round-trip, S0 StageToken issuance, and desktop MCP config generation. | Exit code 0, prints `CAREER_OS_SMOKE_TEST_OK`. |
| **`packaging/build_local.py`** | Post-packaging security audit (`ArtifactSecurityGuardrail`) blocking `.env*`, concrete PII, and local machine paths in `dist/CareerOS/`. | Exit code 0, full bundle audit passed. |

---

## 5. System Guides & Release Documentation

- **Operational Runbook & Troubleshooting**: [SYSTEM_GUIDE.md](SYSTEM_GUIDE.md) (launcher modes, FastMCP, Prompt Bridge, Secret Vault, page overflow, Theme Xóm analytics).
- **Developer & Pluggable Skills Manual**: [PDK_DEVELOPER_GUIDE.md](PDK_DEVELOPER_GUIDE.md) (6 curated skills, `--pdk` CLI, Core Python APIs).
- **Version Release Notes & Changelog History**:
  - [RELEASE_NOTES_v2.2.md](RELEASE_NOTES_v2.2.md): CareerOS Architecture v2.2.0 – v2.2.3 (SafeSSL/OpenAI Fallback, Harvard CV OCR, SQLite FTS5 Campaign Analytics & 16 Red Team Patches).
  - [RELEASE_NOTES_v2.1.md](RELEASE_NOTES_v2.1.md): CareerOS Architecture v2.1.0 (Unified Launcher, Multi-Platform Packaging, Stage Tokens & FastMCP).
  - [RELEASE_NOTES_v2.0.md](RELEASE_NOTES_v2.0.md): CareerOS Architecture v2.0.0 (DSPy Program-Centric Foundation).
