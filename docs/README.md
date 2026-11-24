# SYSTEM ARCHITECTURE & OPERATIONS MANUAL (ARCHITECTURE v2.1)
<!-- Technical Reference Manual for CareerOS Core Architecture -->

Welcome to the **CareerOS System Architecture & Operations Manual**. This document details the decoupled 5-tier multi-mode design, cryptographic state machine, data storage hierarchies, automated sentinel suites, and packaging lifecycles powering CareerOS.

---

## 1. Decoupled Multi-Mode Architecture (Architecture v2.1)

CareerOS separates empirical evidence from output presentations using deterministic Python adapters, cryptographic stage tokens, and unified launchers, preventing prompt drift and compilation failures across interactive web, CLI, and MCP environments.

```mermaid
flowchart TD
    subgraph Layer0["0. Unified Launcher Entrypoint (launcher.py)"]
        LAUNCHER["launcher.py<br/><i>LauncherModeDispatcher</i>"]
        LAUNCHER -->|Default| UI["Streamlit UI (ui_app.py & scripts/ui/)<br/>Port 8501 Auto-Detect"]
        LAUNCHER -->|--mcp| MCP["FastMCP stdio Server (scripts/core/mcp_server.py)<br/>Zero-Stdout Logging"]
        LAUNCHER -->|--cli| CLI["In-Process CLI (SafeProcessAdapter)<br/>Anti-Fork-Bomb"]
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
        GATEWAY["AIProviderGateway (scripts/core/adk_orchestrator.py)<br/>• BYOK (Google ADK LlmAgent / LoopAgent)<br/>• FastMCP 4 Tools (stdio)<br/>• Zero-API Prompt Bridge (S0 JWT)"]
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

    subgraph Layer4["4. Automated Sentinels & Test Suite (59 Tests)"]
        SSOT_S["validate_ssot.py<br/><i>Nums(Payload) &sube; Nums(SSOT)</i>"]
        RULE_S["validate_cv_rules.py<br/><i>YAML Schema & Project Links</i>"]
        ATS_S["pdftotext ATS Scanner<br/><i>Lexical Keyword Match (&ge; 80%)</i>"]
        TEST_S["59 Unit Tests (tests/)<br/><i>Dynamics, Core, Integration, UI Smoke, AppTest, Leakage</i>"]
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

$$\text{metadata/core/GROUND\_TRUTH.md} \gg \text{metadata/core/} \gg \text{metadata/career\_roadmap/} \gg \text{metadata/portfolio/} \gg \text{metadata/applications/} \gg \text{cv/*.tex} \gg \text{metadata/archive/ (FORBIDDEN)}$$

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

CareerOS ships with an automated sentinel suite and a 59-test verification engine:

| Công Cụ / Sentinel Script | Vai Trò Kỹ Thuật | Tiêu Chuẩn Đạt (Pass Criteria) |
| :--- | :--- | :--- |
| **`scripts/validate_ssot.py`** | Kiểm toán toàn vẹn dữ liệu, chống rò rỉ email/danh tính cấm, đối soát số liệu định lượng ($\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$). | Exit code 0, 363+ assertions passed. |
| **`scripts/validate_cv_rules.py`** | Kiểm tra cú pháp YAML Frontmatter, tính hợp lệ của liên kết GitHub, và đo độ phủ từ khóa ATS từ PDF thành phẩm qua `pdftotext`. | Exit code 0, ATS Keyword Match $\ge 80\%$. |
| **`scripts/tailor_pipeline.py`** | Mã hóa ký tự đặc biệt LaTeX (`LaTeXSafeAdapter`), kiểm tra giới hạn 160 ký tự/bullet, bơm dữ liệu vào template. | Exit code 0, unit tests passed. |
| **`scripts/react_update_engine.py`** | Động cơ tương tác DSPy ReAct, phân loại 5 ý định cập nhật và sinh mẫu phản hồi chuẩn hóa. | Exit code 0, 100% intent accuracy. |
| **`scripts/compile_cv.py`** | Biên dịch đa pass `pdflatex`, cô lập tệp `.aux` vào `dist/aux/`, kiểm tra `Pages == 1` bằng `pdfinfo`. | Exit code 0, PDF generated strictly on 1 page. |
| **`tests/` (59 Unit Tests)** | Kiểm thử động thái bootstrap, tầng lõi mật mã (Stage Token, Secret Vault, ADK, FastMCP), tích hợp toàn trình, UI smoke, AppTest và Zero-Leakage. | Exit code 0, 59 tests OK (skipped=7 khi thiếu Streamlit). |
| **`launcher.py --smoke-test`** | Kiểm thử khói độc lập trong thư mục tạm, nạp subsystem, set/get vault secret, cấp phát StageToken S0 và sinh MCP config. | Exit code 0, in ra marker `CAREER_OS_SMOKE_TEST_OK`. |
| **`packaging/build_local.py`** | Rà soát artifact bảo mật sau khi đóng gói PyInstaller (`ArtifactSecurityGuardrail`), cấm rò rỉ file `.env*`, PII và đường dẫn máy cục bộ. | Exit code 0, audit thành công toàn bộ `dist/CareerOS/`. |

---

## 5. System Guides & Release Documentation

- For operational troubleshooting, launcher modes, FastMCP configuration, prompt bridge workflow, and page overflow instructions, see [SYSTEM_GUIDE.md](SYSTEM_GUIDE.md).
- For version release notes and changelog history:
  - [RELEASE_NOTES_v2.0.md](RELEASE_NOTES_v2.0.md): CareerOS Architecture v2.0.0 (DSPy Program-Centric Foundation).
  - [RELEASE_NOTES_v2.1.md](RELEASE_NOTES_v2.1.md): CareerOS Architecture v2.1.0 (Unified Launcher, Multi-Platform Packaging, Stage Tokens & FastMCP).
