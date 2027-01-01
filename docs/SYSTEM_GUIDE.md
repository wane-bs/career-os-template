# OPERATING MANUAL & TROUBLESHOOTING GUIDE (v2.2.3)
<!-- Detailed Operational Workflows & Page Overflow Guide -->

> 🌐 **Language**: **English** | [Tiếng Việt](vi/SYSTEM_GUIDE.md)
> **Navigation**: [← Docs Hub](README.md) • [Project README](../README.md) • [PDK Developer Guide](PDK_DEVELOPER_GUIDE.md) • [v2.2 Release Notes](RELEASE_NOTES_v2.2.md) • [Master Rules](../RULE.template.md)

## 📑 Table of Contents
1. [Career Tracking & Roadmap Evaluation Loop (LIA Framework)](#1-career-tracking--roadmap-evaluation-loop-lia-framework)
2. [JD Decoding & CV Tailoring Loop (4-Part Matrix)](#2-jd-decoding--cv-tailoring-loop-4-part-matrix)
3. [Harvard 1-Page Resume Geometry & Overflow Guide](#3-harvard-1-page-resume-geometry--overflow-guide)
4. [DSPy ReAct Interaction & Canned Responses Guide](#4-dspy-react-interaction--canned-responses-guide-architecture-v20)
5. [One-Click Web JD Extraction & Automated Compilation Pipeline](#5-one-click-web-jd-extraction--automated-compilation-pipeline-one_click_tailorpy)
6. [Unified Launcher Operational Modes & Commands (5 Modes)](#6-unified-launcher-operational-modes--commands-launcherpy)
7. [Standalone Binary Execution & Workspace Management](#7-standalone-binary-execution--workspace-management)
8. [FastMCP Server Operational Guide & Desktop Client Config](#8-fastmcp-server-operational-guide--desktop-client-config)
9. [Zero-API Prompt Bridge & Gemini Web Import Code Protocol](#9-zero-api-prompt-bridge-workflow--stage-token-transitions)
10. [Compliant Secret Vault & Keyring Troubleshooting](#10-compliant-secret-vault--keyring-troubleshooting)
11. [Unit Test Suite & Pre-Release Verification (175 Tests)](#11-unit-test-suite--pre-release-verification)
12. [Multi-JD Campaign Analytics (Theme Xóm Engine)](#12-multi-jd-campaign-analytics--longitudinal-profile-revisions-theme-xóm-engine)

---

## 1. Career Tracking & Roadmap Evaluation Loop (LIA Framework)

1. **Input Ingestion**: Record academic grades, newly awarded certifications, or completed internships in `metadata/portfolio/`.
2. **Gap Analysis**: Compare verified skills with the 5-axis benchmark in `metadata/career_roadmap/skills_development_matrix.md`.
3. **Roadmap Recalculation**: Adjust 5-stage milestones in `five_stages_blueprint.md` and set OKRs in `gap_analysis_and_action_plan.md`.
4. **Downstream Sync**: Update `profile.md` and `skills.md`. Run `python3 scripts/validate_ssot.py`.

---

## 2. JD Decoding & CV Tailoring Loop (4-Part Matrix)

1. **JD Breakdown**: Deconstruct the target Job Description into Hard Skills, Functional Domain, Soft Skills/Leadership, and Target Deliverables.
2. **Evidence Selection**: Map JD requirements to verified experiences and projects in `metadata/portfolio/` using Harvard action-verbs.
3. **LaTeX CV Customization**: Scaffold a dedicated `.tex` file in `cv/` (in a fresh clone, `cv/Harvard_Master_Resume.template.tex` serves as the base template; `cv/Harvard_Master_Resume.tex` is instantiated upon running `python3 scripts/bootstrap.py`), apply the high-density geometry, and craft a 3–4 line summary.
4. **Sentinel Verification**: Compile using `python3 scripts/compile_cv.py Harvard_Master_Resume.template.tex` (or `python3 scripts/compile_cv.py`) and ensure `Pages == 1`.

---

## 3. Harvard 1-Page Resume Geometry & Overflow Guide

### Harvard High-Density Geometry
```latex
\addtolength{\oddsidemargin}{-0.65in}
\addtolength{\evensidemargin}{-0.65in}
\addtolength{\textwidth}{1.3in}
\addtolength{\topmargin}{-.85in}
\addtolength{\textheight}{1.75in}
\setlength{\footskip}{4pt}
\linespread{0.96}\selectfont
```

### 7-Step Overflow Escalation Protocol
When content spills onto Page 2:
1. **Margins**: Confirm topmargin is `-.85in` and textheight is `1.75in`.
2. **List Spacing**: Set `itemsep=-2pt` or `-3pt`, `topsep=0pt`, `parsep=0pt`.
3. **Heading Spacing**: Add `\vspace{-8pt}` after `\end{center}`.
4. **Section Spacing**: Adjust `\titleformat{\section}` with `\vspace{-7pt}` and `\vspace{-4pt}`.
5. **Font Scope**: Wrap bullet point blocks in `\small{...}`.
6. **Orphan Lines**: Rephrase trailing 1–3 word lines to pull them onto the preceding line.
7. **Dynamic Tables**: Replace fixed `p{5in}` widths with `\begin{tabularx}{\linewidth}{@{}L{0.75\linewidth} R{0.25\linewidth}@{}}`.

---

## 4. DSPy ReAct Interaction & Canned Responses Guide (Architecture v2.0)

### 4.1 Quick Lookup for Standardized Canned Responses
When updating candidate records through the ReAct Engine (`scripts/react_update_engine.py`), confirmations are emitted using these protocol codes:

| Protocol Code | Data Category | Target Directory | Verification Sentinel |
| :--- | :--- | :--- | :--- |
| **`CANNED_EXP_CONFIRMATION`** | New work experience | `metadata/portfolio/experiences/` | `scripts/validate_ssot.py` |
| **`CANNED_PROJ_CONFIRMATION`** | Technical / code project | `metadata/portfolio/projects/` | `scripts/validate_cv_rules.py` |
| **`CANNED_CRED_CONFIRMATION`** | Certification / degree | `metadata/portfolio/credentials/` | `scripts/validate_ssot.py` |
| **`CANNED_CORE_CONFIRMATION`** | GPA / Degree / Contact info | `metadata/core/` | `scripts/validate_ssot.py` (2-way sync) |
| **`CANNED_ROADMAP_LIA_CONFIRMATION`** | 5-axis LIA benchmark & OKRs | `metadata/career_roadmap/` | Git Tagging Sentinel |

### 4.2 Resolving Common ReAct Evaluator Error Codes
- **`ERR_HALLUCINATED_NUMERIC`**: Raised when a bullet in `tailored_payload.json` contains a number not registered in the entity's YAML `verified_numbers`.
  - *Remediation*: Add the verified number to `verified_numbers` in the entity's YAML Frontmatter, or revise the bullet to match verified evidence.
- **`ERR_RULE_OVERLENGTH`**: Raised when a bullet exceeds the 160-character limit.
  - *Remediation*: Remove filler words and keep the `[Strong Action Verb] + [Task] + [Quantified Result]` structure.
- **`ERR_SSOT_MISSING_ENTITY`**: Raised when a referenced entity ID does not exist under `metadata/portfolio/`.
  - *Remediation*: Verify the `id` field in the corresponding portfolio Markdown frontmatter.

---

## 5. One-Click Web JD Extraction & Automated Compilation Pipeline (`one_click_tailor.py`)

### 5.1 Automated Extraction Pipeline
Inspired by [`markdownload`](https://github.com/deathau/markdownload)'s clean DOM extraction, CareerOS connects all four application stages in a **single deterministic command**:

```text
Job URL / HTML  ──>  WebToMarkdownExtractor  ──>  jd.md (Clean Markdown)
                             │
                             ▼
                     JDMatrixDecoder         ──>  context.md (4-Part Matrix)
                             │
                             ▼
                     PortfolioRanker         ──>  tailored_payload.json
                             │
                             ▼
                     compile_cv.py           ──>  dist/pdf/*.pdf (1-Page Certified)
```

### 5.2 CLI Options Reference

| Flag | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `--url` | `str` (URL) | `None` | Target job posting URL (LinkedIn, Greenhouse, Lever, VietnamWorks, etc.) |
| `--file` | `Path` | `None` | Local path to saved HTML or plain-text JD file |
| `--company` | `str` | `"TargetCompany"` | Target employer name |
| `--role` | `str` | `"Quantitative_Analyst"` | Target role title |
| `--skip-compile` | `bool` | `False` | Skip LaTeX PDF compilation (extract Markdown and build payload only) |
| `--self-test` | `bool` | `False` | Run built-in unit self-tests for the DOM extractor |
| `--mock-e2e` | `bool` | `False` | Run end-to-end mock pipeline on sample data |

### 5.3 Example Commands
```bash
# 1. Extract directly from a live job URL
python3 scripts/one_click_tailor.py \
  --url "https://careers.company.com/job/12345" \
  --company "Citadel" \
  --role "Quantitative_Analyst"

# 2. Load from a locally saved HTML posting
python3 scripts/one_click_tailor.py \
  --file "dist/job_posting.html" \
  --company "Point72" \
  --role "Senior_Quantitative_Analyst"
```

---

## 6. Unified Launcher Operational Modes & Commands (`launcher.py`)

CareerOS v2.2.3 provides a unified multi-mode entrypoint (`launcher.py` from source, or standalone binary `CareerOS` / `CareerOS.exe`). `LauncherModeDispatcher` and `PDKCommandLineInterface` dispatch across **5 operational modes**:

### 6.1 5-Mode Launcher Reference

| Mode | Command Syntax | Primary Handler | Purpose |
| :--- | :--- | :--- | :--- |
| **Interactive UI (Default)** | `python3 launcher.py` or `./CareerOS` | `LauncherModeDispatcher.launch_ui()` | Launch Streamlit UI on the first free port starting at 8501. |
| **FastMCP Server Mode** | `python3 launcher.py --mcp` or `./CareerOS --mcp` | `LauncherModeDispatcher.launch_mcp()` | Launch FastMCP `stdio` server for Claude Desktop / Cursor. |
| **In-Process CLI Mode** | `python3 launcher.py --cli <script> [args]` | `LauncherModeDispatcher.launch_cli()` | Execute core scripts in-process without PyInstaller fork-bombs. |
| **PDK Developer CLI Mode** | `python3 launcher.py --pdk <cmd> [args]` | `PDKCommandLineInterface.run()` | Manage skills (`list`, `create-skill`, `validate-skill`), export MCP config, and inspect `campaign-stats`. |
| **Smoke Test Mode** | `python3 launcher.py --smoke-test` | `SmokeTestSentinel.execute()` | Audit subsystems in an isolated temporary directory. |

### 6.2 Detailed Mode Operations

#### 1. Interactive Streamlit UI (Default)
- **Dynamic Port Allocation**: `NetworkPortHelper.find_free_port(8501)` checks port 8501 and falls back to the next available local TCP port if occupied.
- **Non-Intrusive Startup**: Locates `ui_app.py` inside `BUNDLE_DIR` or `workspace_dir` and invokes `streamlit.web.cli.main()` with usage telemetry disabled.

#### 2. FastMCP Server (`--mcp`)
- **Zero Stdout Pollution**: MCP JSON-RPC uses `sys.stdin` and `sys.stdout` exclusively. `launch_mcp()` redirects all Python logging to `career_os.log` and `sys.stderr`, suppressing deprecation warnings.
- **Server Boot**: Instantiates `create_mcp_server(workspace_dir)` from `scripts/core/mcp_server.py` and runs `server.run(transport="stdio")`.

#### 3. In-Process CLI (`--cli`)
- **Anti-Fork-Bomb Protection**: In frozen PyInstaller bundles (`sys.frozen == True`), spawning `sys.executable` recursively causes fork-bombs. `SafeProcessAdapter(force_in_process=True)` runs scripts in-process via `runpy.run_path`.
- **Supported Core Scripts**: `bootstrap`, `validate_ssot`, `validate_cv_rules`, `tailor_pipeline`, `compile_cv`.
  ```bash
  ./CareerOS --cli validate_ssot
  ./CareerOS --cli validate_cv_rules
  ./CareerOS --cli tailor_pipeline --self-test
  ```

#### 4. PDK Developer CLI (`--pdk`)
- Routes subcommands directly to `PDKCommandLineInterface`: `list`, `create-skill`, `validate-skill`, `info`, `export-mcp-config`, and `campaign-stats` (see [PDK_DEVELOPER_GUIDE.md §3](PDK_DEVELOPER_GUIDE.md#3-pdk-command-line-interface-career-os---pdk)).

#### 5. Smoke Test (`--smoke-test`)
- Creates an isolated `tempfile.TemporaryDirectory(prefix="career_os_smoke_")`, sets `CAREER_OS_HOME`, verifies core imports, tests `CompliantSecretVault(isolated=True)` round-trip, issues/verifies an `S0` Stage JWT, generates desktop MCP config, and emits `CAREER_OS_SMOKE_TEST_OK` with exit code `0`.

---

## 7. Standalone Binary Execution & Workspace Management

CareerOS strictly separates application binaries from candidate career records:

### 7.1 Bundle vs. Workspace Resolution
- **`BUNDLE_DIR`**: Packaged resources (`sys._MEIPASS` when frozen, or repository root when running from source).
- **`workspace_dir` (`CareerOS_Workspace`)**:
  - Priority 1: `CAREER_OS_HOME` environment variable.
  - Default: `~/CareerOS_Workspace` (Linux/macOS) or `%USERPROFILE%\CareerOS_Workspace` (Windows).

### 7.2 Non-Destructive Initialization (`ensure_workspace`)
On first boot, `scripts.core.config.ensure_workspace(bundle_dir, workspace_dir)` copies missing templates (`metadata/`, `cv/`, `scripts/`, `.agents/`, `docs/`, `template.config.json`, `.env.example`) without overwriting existing user files.

### 7.3 Upgrade & Uninstall Persistence Invariant
Installing a newer version or running the Inno Setup uninstaller (`packaging/windows_installer.iss`) only touches `{app}` binaries and **never deletes** `%USERPROFILE%\CareerOS_Workspace`.

---

## 8. FastMCP Server Operational Guide & Desktop Client Config

CareerOS embeds a standard FastMCP server (`scripts/core/mcp_server.py`) exposing 4 cryptographic tools to Desktop AI clients (Claude Desktop, Cursor, Antigravity IDE):

### 8.1 The 4 FastMCP Tools

```mermaid
flowchart LR
    CLIENT["Desktop AI Client<br/>(Claude Desktop / Cursor)"] <==> |JSON-RPC over stdio| SERVER["FastMCP Server<br/>(career-os)"]
    
    SERVER --> T1["1. get_ssot_context()<br/>&bull; Input: stage_token<br/>&bull; Output: S0 JWT + SSOT Context"]
    SERVER --> T2["2. submit_tailored_payload()<br/>&bull; Input: S0/S1 JWT, payload_json<br/>&bull; Output: S2 JWT + LaTeX in dist/aux/"]
    SERVER --> T3["3. run_sentinel_audit()<br/>&bull; Input: S2 JWT<br/>&bull; Output: S3 JWT + Audit Results"]
    SERVER --> T4["4. compile_cv_pdf()<br/>&bull; Input: S3 JWT<br/>&bull; Output: S4 JWT + 1-Page PDF in dist/pdf/"]
```

1. **`get_ssot_context(stage_token: str = "") -> dict`**: Loads `metadata/core/` and `metadata/portfolio/` and issues an `S0_INIT` Stage Token.
2. **`submit_tailored_payload(stage_token: str, tailored_payload: str, output_filename: str = "") -> dict`**: Verifies `S0`/`S1`, checks `_verify_path_within_root`, enforces $\text{Nums}(y) \subseteq \text{Nums}(\text{SSOT})$, escapes LaTeX, writes `.tex` to `dist/aux/`, and issues `S2_AUDIT` chained via `prev_jti`.
3. **`run_sentinel_audit(stage_token: str) -> dict`**: Verifies `S2`, runs `SSOTSentinel` and `CVRulesSentinel`, and issues `S3_COMPILE`.
4. **`compile_cv_pdf(stage_token: str, tex_path: str = "") -> dict`**: Verifies `S3`, validates path safety, compiles via `scripts/compile_cv.py`, enforces `Pages == 1` via `pdfinfo`, and issues `S4_COMPLETE`.

### 8.2 Anti-Path-Traversal Guardrail
Every file path accepted by MCP tools is strictly confined to the workspace root:
```python
def _verify_path_within_root(target_path: Path, root_dir: Path) -> Path:
    resolved_target = target_path.resolve()
    resolved_root = root_dir.resolve()
    try:
        resolved_target.relative_to(resolved_root)
    except ValueError:
        raise ValueError(f"Security violation: Path '{target_path}' escapes workspace root!")
    return resolved_target
```

### 8.3 Claude Desktop & Cursor Client Configuration

Add the following block to `claude_desktop_config.json` (standalone binary):
```json
{
  "mcpServers": {
    "career-os": {
      "command": "CareerOS",
      "args": ["--mcp"],
      "env": {
        "CAREER_OS_HOME": "${CAREER_OS_HOME}"
      }
    }
  }
}
```

When running from Python source:
```json
{
  "mcpServers": {
    "career-os": {
      "command": "python3",
      "args": ["launcher.py", "--mcp"],
      "env": {
        "CAREER_OS_HOME": "${CAREER_OS_HOME}"
      }
    }
  }
}
```

---

## 9. Zero-API Prompt Bridge Workflow & Stage Token Transitions

For candidates using Web LLMs (Claude, ChatGPT, Gemini, DeepSeek) with zero API cost, CareerOS provides the **Zero-API Prompt Bridge**:

```mermaid
sequenceDiagram
    autonumber
    actor User as "Candidate"
    participant UI as "CareerOS UI (Tab 2: CV Compiler)"
    participant Vault as "CompliantSecretVault"
    participant Token as "StageTokenManager"
    participant WebAI as "Web LLM (Claude/ChatGPT/Gemini Web)"

    User->>UI: Paste Job Description (JD) & click "Generate Bridge Prompt"
    UI->>Vault: mask_pii_payload(candidate_context)
    Vault-->>UI: MaskedText (Emails/Phones replaced with [MASKED_EMAIL_1], [MASKED_PHONE_1])
    UI->>Token: issue_token(stage=S0, ai_mode=BRIDGE, payload=prompt)
    Token-->>UI: Signed S0 Stage JWT
    UI-->>User: Structured Prompt + S0 Token copied to Clipboard
    User->>WebAI: Paste Prompt into Web AI chat
    WebAI-->>User: Structured JSON response (tailored_payload)
    User->>UI: Paste JSON response & click "Advance Bridge to S3"
    UI->>Token: verify_token(token, expected_stage=S0)
    UI->>Vault: restore_pii_payload(payload_json, mapping)
    UI->>Token: issue_token(stage=S3, prev_jti=S0_jti)
    Token-->>UI: Signed S3 Stage JWT
    UI->>UI: Trigger Harvard 1-Page PDF compilation
    UI-->>User: Download certified PDF (dist/pdf/*.pdf)
```

### 9.1 Stage Token Claims Structure (RFC 7519 HS256 JWT)
Signed with a 256-bit `STAGE_SIGNING_KEY` from `CompliantSecretVault`:
```json
{
  "jti": "d3b07384-d113-4a11-b016-1f9f257d0001",
  "iat": 1700000000,
  "exp": 1700001800,
  "run_id": "run_20261124_citadel_quant",
  "stage": "S0_INIT",
  "payload_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "ai_mode": "BRIDGE",
  "prev_jti": null
}
```
- **`payload_sha256`**: Rejects any single-character modification between stages.
- **`prev_jti`**: Cryptographically chains `S0` $\to$ `S1` $\to$ `S2` $\to$ `S3` $\to$ `S4`, preventing skipped audits.

### 9.2 Gemini Web `Import code` Protocol (Codebase-Aware Zero-API Mode)
When attaching the repository in Gemini Web via **`+` $\to$ `More uploads` $\to$ `<> Import code`**, CareerOS uses `AIMode.GEMINI_WEB_IMPORT` (full specification in [`.agents/protocols/gemini_web_import_code_protocol.md`](../.agents/protocols/gemini_web_import_code_protocol.md)):
1. **Pre-Import Hygiene**: Exclude `.env*`, secrets, `dist/`, `.git/`, and `metadata/archive/`.
2. **Session Handshake (`BOOT_GEMINI_WEB_IMPORT`)**: Confirm loaded SSOT anchors and guardrails via `CANNED_GEMINI_WEB_HANDSHAKE`.
3. **4 Task Contracts**: `GW_TASK_TAILOR_CV`, `GW_TASK_UPDATE_SSOT`, `GW_TASK_AUDIT_REVIEW`, and `GW_TASK_INTERVIEW_PREP`.
4. **Local Verification & Sync**: Generate a lightweight prompt + `S0` token via `AIProviderGateway.generate_gemini_web_import_package()`, validate returned JSON via `verify_and_advance_bridge()`, and send `DELTA_SYNC` blocks for small local edits (re-import when $\ge 3$ files change).

---

## 10. Compliant Secret Vault & Keyring Troubleshooting

`CompliantSecretVault` (`scripts/core/secret_vault.py`) enforces Zero-Trust and Zero-Leakage credential handling:

### 10.1 OS Keyring & Headless RAM Fallback
1. **OS Keyring (`service_name="career-os-vault"`)**: Stores `GEMINI_API_KEY`, `OPENAI_API_KEY`, and `STAGE_SIGNING_KEY` in Windows Credential Locker, macOS Keychain, or Linux Secret Service.
2. **Headless RAM Fallback**: On headless Linux servers, Docker containers, or CI runners where OS Keyring is unavailable, the vault transparently falls back to ephemeral RAM (`_ephemeral_store` / `_shared_ephemeral_store`) with zero bytes written to disk.

### 10.2 Right to Erasure (`wipe_all_secrets()`)
Clicking **"Wipe All Keys (Right to Erasure)"** in the sidebar or calling `vault.wipe_all_secrets()` simultaneously purges OS Keyring entries, removes sensitive `os.environ` keys, clears RAM stores, and flushes bidirectional PII maps.

### 10.3 Linux Keyring Troubleshooting
```bash
# Install SecretService backend on Debian/Ubuntu desktops
sudo apt-get install -y gnome-keyring libsecret-1-0
# (Headless environments automatically use RAM fallback without interruption)
```

---

## 11. Unit Test Suite & Pre-Release Verification

CareerOS ships with **175 automated tests across 16 modules** in `tests/`:

```text
tests/
├── __init__.py
├── test_backup_manager.py                 # 10 tests: Snapshot backup, restore pruning & Zip-Slip
├── test_bootstrap_dynamics.py             # 3 tests: Dynamic token replacement & escaping
├── test_campaign_tracker_xom.py           # 9 tests: Longitudinal Campaign Tracker & Theme Xóm analytics
├── test_core_architecture.py              # 26 tests: Stage JWT, SecretVault, ADK, FastMCP
├── test_cv_ocr_parser.py                  # 11 tests: Harvard CV OCR & structured parser
├── test_database_engine.py                # 11 tests: SQLite WAL/FTS5 engine & multi-profile isolation
├── test_human_writing_and_coordination.py # 6 tests: HumanWritingSentinel & workflow coordination
├── test_integration_pipeline.py           # 8 tests: End-to-end cryptographic pipeline & adapters
├── test_pdk_skill_manager.py              # 9 tests: PDK skill validation & scaffolding
├── test_red_team_rt01_to_rt16.py          # 19 tests: Red Team RT-01..RT-16 regression gates
├── test_security_leakage.py               # 5 tests: Zero-Leakage PII, path & secret guardrails
├── test_ssot_autofill.py                  # 11 tests: SSOT normalizer & autofill
├── test_system_optimization.py            # 6 tests: Lazy imports, CRLF resilience & updater safety
├── test_ui_apptest.py                     # 7 tests: Streamlit AppTest simulation & resilience
├── test_ui_smoke.py                       # 12 tests: UI module exports & widget key isolation
└── test_updater.py                        # 22 tests: Cross-platform auto-updater verification
```

### 11.1 Standard Verification Commands
```bash
# 1. Full 175-test suite
python3 -m unittest discover tests/ -v

# 2. Security & Zero-Leakage gate
python3 -m unittest tests/test_security_leakage.py -v

# 3. Launcher smoke test
python3 launcher.py --smoke-test
```

### 11.2 Local Packaging & Artifact Audit (`packaging/build_local.py`)
1. Confirms `pyinstaller` availability and builds `pyinstaller packaging/career_os.spec --noconfirm --clean`.
2. Runs `ArtifactSecurityGuardrail` over `dist/CareerOS/` to ensure zero `.env*` files, zero local developer paths, and zero non-RFC-2606 emails or concrete phone numbers.
3. Executes `./dist/CareerOS/CareerOS --smoke-test` and asserts `CAREER_OS_SMOKE_TEST_OK` within 60 seconds.

---

## 12. Multi-JD Campaign Analytics & Longitudinal Profile Revisions (Theme Xóm Engine)

> **Acknowledgment**: Adapted from the open Google Sheets template **"theme cho xóm"** (CV & Interview Tracker) created by **CLO-Sơn** and the **Xóm Data** community. CareerOS inherits only the analytical model and vocabulary; this repository contains no personal data, sample CVs, or private links from the original author.

### 12.1 Original Template to SQLite Mapping

| Original Sheet | CareerOS Component | SQLite Table / Function |
| :--- | :--- | :--- |
| `Application_Tracker` + `Data_Dictionary` | Extended application metadata | `application_tracker_meta` (1:1 with `applications`) |
| Interview round columns `R1..R4` | Normalized round rows | `interview_rounds` (`UNIQUE(application_id, round_number)`) |
| `FollowUp_Log` | Recruiter interaction log | `followup_logs` |
| `Lists_Config` | Vocabulary, weights & SLA thresholds | `.agents/protocols/campaign_tracker_xom_schema.json` |
| `Tracking` | Weekly priority cockpit | `get_weekly_tracking_cockpit()` |
| `Overview & Dashboard` | Funnel & bottleneck diagnostics | `get_funnel_and_bottleneck_diagnostics()` |
| `Keywords & Demand Analysis` | Market demand & keyword ROI | `get_keyword_and_demand_analytics()` |
| *(New)* | Profile upgrade history | `profile_revisions` + `detect_stale_applications()` |

### 12.2 Single-Profile × Multi-JD Workflow
1. Update SSOT under `metadata/` $\to$ call `record_profile_upgrade()` (or click **Snapshot Profile Upgrade** in the Auto CV Compiler tab) to record a new revision.
2. Call `detect_stale_applications()` to list open JDs whose `compiled_ssot_revision` lags behind the latest profile revision, ranked by priority score.
3. Re-tailor stale JDs; `one_click_tailor.py` automatically tags the latest revision when the database is initialized.
4. Inspect the weekly cockpit read-only via `python3 launcher.py --pdk campaign-stats`.

### 12.3 Default SLA & Optimization Thresholds

| Parameter | Value | Meaning |
| :--- | :---: | :--- |
| `due_soon_days` | 2 | Triggers `due_soon` alert |
| `hr_followup_days` | 7 | Marks `follow_up_hr_7d_plus` |
| `hr_ghosted_days` | 14 | Marks `ghosted_14d_plus` |
| `top_priority_queue_limit` | 16 | Maximum items in priority queue |
| `optimize_every_n_revisions` | 25 | Auto-compaction cycle for `FTS5` + `WAL` |
