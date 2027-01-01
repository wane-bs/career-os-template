# 🚀 RELEASE NOTES: CareerOS Architecture v2.1.0
<!-- Official Release Notes for CareerOS v2.1.0 -->

> 🌐 **Language**: **English** | [Tiếng Việt](vi/RELEASE_NOTES_v2.1.md)
> **Navigation**: [← Docs Hub](README.md) • [v2.2 Notes](RELEASE_NOTES_v2.2.md) • [v2.0 Notes](RELEASE_NOTES_v2.0.md) • [System Guide](SYSTEM_GUIDE.md)

We are thrilled to announce the official release of **CareerOS Architecture v2.1.0**, delivering standalone desktop packaging, multi-mode unified execution, zero-trust cryptographic state management, FastMCP desktop integration, and a production-grade Streamlit user interface.

---

## 🌟 What's New in v2.1.0

### 1. 🎯 Multi-Entrypoint Unified Launcher (`launcher.py`)
- **4 Dedicated Operational Modes**:
  - **Interactive UI (Default)**: Automatically allocates a free network port (`NetworkPortHelper.find_free_port(8501)`) and launches the Streamlit production application (`ui_app.py`).
  - **FastMCP Server Mode (`--mcp`)**: Runs a FastMCP stdio server with strict standard I/O isolation, redirecting runtime logs to `career_os.log` and `sys.stderr` to guarantee zero stdout pollution.
  - **In-Process CLI Mode (`--cli <script> [args...]`)**: Executes deterministic internal scripts (`bootstrap`, `validate_ssot`, `validate_cv_rules`, `tailor_pipeline`, `compile_cv`) in-process via `SafeProcessAdapter(force_in_process=True)` and `runpy.run_path`, preventing recursive PyInstaller fork-bombs.
  - **Smoke Test Mode (`--smoke-test`)**: Runs comprehensive subsystem verification in an isolated `tempfile.TemporaryDirectory`, asserting module imports, OS Keyring and RAM fallback, StageToken JWT issuance, and desktop MCP config generation, emitting `CAREER_OS_SMOKE_TEST_OK`.
- **Dynamic Workspace Resolution (`CareerOS_Workspace`)**: Decouples application binaries from candidate career records. Resolves workspace path via `CAREER_OS_HOME` or defaults to `~/CareerOS_Workspace` (`%USERPROFILE%\CareerOS_Workspace` on Windows). `ensure_workspace()` non-destructively initializes templates on first boot.

### 2. 📦 Cross-Platform Standalone Packaging & Release CI/CD
- **PyInstaller `--onedir` Specification (`packaging/career_os.spec`)**:
  - Bundles Streamlit UI, FastMCP server, Google ADK orchestrator, Keyring backends, LaTeX adapters, and all sentinels into an independent executable (`CareerOS` on Linux/macOS, `CareerOS.exe` on Windows).
  - Enforces strict security exclusions: excludes `.env*` files, `.git/`, `tests/`, `dist/`, `build/`, `__pycache__/`, `*.pdf`, `*.aux`.
- **Inno Setup 6.x Windows Installer (`packaging/windows_installer.iss`)**:
  - Compiles into `CareerOS-Setup.exe` with Desktop and Start Menu shortcuts for both Interactive UI and FastMCP server modes.
  - Guarantees data persistence: uninstaller deletes `{app}` program files but strictly preserves `%USERPROFILE%\CareerOS_Workspace`.
- **Automated Multi-Platform Release Pipeline (`.github/workflows/release.yml`)**:
  - Triggered on tag push matching `v*` and `workflow_dispatch`.
  - Matrix builds across `windows-latest` (`CareerOS-Setup.exe` & `CareerOS-Windows-Portable.zip`), `ubuntu-latest` (`CareerOS-Linux-x64.tar.gz`), and `macos-latest` (`CareerOS-macOS.zip`).
  - Automated `SHA256SUMS.txt` cryptographic checksum consolidation and GitHub Release publishing.

### 3. 🔐 Cryptographic State Engine & RFC 7519 Stage Tokens
- **`StageTokenManager` (`scripts/core/stage_token.py`)**:
  - Zero-dependency RFC 7519 HS256 JWT implementation using Python standard library (`hmac`, `hashlib`, `json`, `uuid`, `base64`, `secrets`).
  - Enforces deterministic pipeline lifecycle stages: `S0_INIT` $\to$ `S1_TAILOR` $\to$ `S2_AUDIT` $\to$ `S3_COMPILE` $\to$ `S4_COMPLETE`.
  - Claims schema: `jti` (UUID4), `iat`, `exp` (1800s TTL), `run_id`, `stage`, `payload_sha256`, `ai_mode`, and `prev_jti` forming an immutable cryptographic hash chain.
  - Invariant enforcement: rejects tampered signatures, altered payloads, expired tokens, or out-of-order stage transitions.

### 4. 🛡️ Compliant Secret Vault & Zero-Leakage Architecture
- **`CompliantSecretVault` (`scripts/core/secret_vault.py`)**:
  - Interfaces with OS Credential Locker / Keyring (`service_name="career-os-vault"`).
  - Automatic fallback to in-memory RAM `_ephemeral_store` / `_shared_ephemeral_store` in headless environments (Linux servers, Docker, CI/CD).
  - Zero plaintext secrets written to disk or `.env`.
  - **Right to Erasure (`wipe_all_secrets()`)**: One-click purge of all secrets from OS Keyring, RAM, and `os.environ`.
  - **Reversible PII Masking (`mask_pii_payload` / `restore_pii_payload`)**: Replaces candidate emails and phone numbers with collision-free placeholders (`[MASKED_EMAIL_1]`, `[MASKED_PHONE_1]`) before transmission to LLMs, restoring canonical values upon PDF compilation.

### 5. 🤖 Hybrid Agent Orchestration (Google ADK & FastMCP Server)
- **`AIProviderGateway` (`scripts/core/adk_orchestrator.py`)**:
  - 3 Operational AI Modes:
    1. **Direct API (BYOK)**: Native Google ADK `LlmAgent` and `LoopAgent` with tool callbacks and dynamic PII prompt masking.
    2. **Local FastMCP Server**: 4 cryptographic tools exposed over stdio (`get_ssot_context`, `submit_tailored_payload`, `run_sentinel_audit`, `compile_cv_pdf`) with anti-path-traversal protection (`_verify_path_within_root`).
    3. **Zero-API Prompt Bridge**: 100% free mode generating signed S0 JWT prompt bundles for clipboard copy to Web LLMs (Claude/ChatGPT/Gemini Web) and advancing to S3 upon pasting structured response.
  - 1-Click Desktop MCP Config (`generate_desktop_mcp_config`): Generates JSON schema for Claude Desktop and Cursor.

### 6. 🖥️ Production Streamlit UI Layer (`ui_app.py` & `scripts/ui/`)
- **`CareerOSApp`**: Wide-layout daily driver with sidebar runtime telemetry, Secret Vault management, and 3 tab workspaces:
  - **Tab 1: SSOT Manager (`tab_ssot.py`)**: Markdown file browser and editor, live SSOT validation, and ReAct natural language update engine (`ssot_` key prefix isolation).
  - **Tab 2: Auto CV Compiler (`tab_cv_compiler.py`)**: Application dossier selector, JD editor, Zero-API Prompt Bridge workflow, 3-step compilation pipeline, and 1-click Harvard 1-page PDF export (`cv_` key prefix isolation).
  - **Tab 3: Interview Prep (`tab_interview.py`)**: STAR Behavioral question generator, technical architecture drills, 60-day roadmaps, Gemini AI question expansion, and persistent interview notes (`iv_` key prefix isolation).
- **Visual Stage Token Chain Tracker (`render_stage_token_chain`)**: 4-column visual indicator displaying cryptographic verification badges for S0, S1, S2, and S3.

### 7. 🧪 Comprehensive 139-Test Suite & Security Guardrails
- **139 Verified Unit Tests** across 14 test modules in `tests/`:
  - `test_backup_manager.py` (10 tests): Snapshot backups and safe restore.
  - `test_bootstrap_dynamics.py` (3 tests): Dynamic parameter replacement, LaTeX URL escaping, metric extraction.
  - `test_campaign_tracker_xom.py` (9 tests): Longitudinal profile revisions, priority scoring, HR SLA, 4-round funnel, keyword ROI, CSV safety.
  - `test_core_architecture.py` (26 tests): Stage JWT, SecretVault, ADK, FastMCP, PII masking/restoration.
  - `test_database_engine.py` (11 tests): SQLite WAL + FTS5 BM25 engine, hash-chained audit log, path/secret guardrails.
  - `test_human_writing_and_coordination.py` (6 tests): Anti-AI-tell scrub, Harvard verb polish, numeric invariance.
  - `test_integration_pipeline.py` (8 tests): Complete cryptographic pipeline chain, prompt bridge, process/storage adapters.
  - `test_pdk_skill_manager.py` (9 tests): PDK skill scaffolding, auditing, and registry management.
  - `test_security_leakage.py` (5 tests): Zero-Leakage guardrails (zero local paths, zero personal PII, zero secrets).
  - `test_ssot_autofill.py` (5 tests): Natural language SSOT autofill parsing and normalization.
  - `test_system_optimization.py` (6 tests): Lazy loading, cross-platform path hardening, performance guards.
  - `test_ui_apptest.py` (7 tests): Streamlit AppTest simulation and resilience checks.
  - `test_ui_smoke.py` (12 tests): UI module exports, mock lifecycle, anti-path traversal, widget key isolation.
  - `test_updater.py` (22 tests): Semantic version checks, SHA-256 verification, and safe update flows.
- Strict Zero-Leakage: Zero concrete PII, zero local absolute paths, zero hardcoded API keys.

---

## 📋 Full Changelog

- `feat(launcher)`: Add `launcher.py` with 4 operational modes (UI, FastMCP, CLI, Smoke Test) and dynamic workspace management.
- `feat(packaging)`: Add PyInstaller specification `packaging/career_os.spec`, local build sentinel `packaging/build_local.py`, and Inno Setup configuration `packaging/windows_installer.iss`.
- `feat(ci)`: Add multi-platform release workflow `.github/workflows/release.yml` with automated checksum generation and GitHub Release publishing.
- `feat(core)`: Implement RFC 7519 Stage JWT state machine `scripts/core/stage_token.py` (S0 $\to$ S1 $\to$ S2 $\to$ S3 $\to$ S4_COMPLETE).
- `feat(core)`: Implement `scripts/core/secret_vault.py` with OS Keyring integration, RAM fallback, Right to Erasure (`wipe_all_secrets`), and reversible PII masking.
- `feat(core)`: Implement Google ADK orchestrator `scripts/core/adk_orchestrator.py` supporting BYOK, FastMCP, and Prompt Bridge modes.
- `feat(core)`: Implement FastMCP stdio server `scripts/core/mcp_server.py` with 4 cryptographic tools and anti-path traversal guardrails.
- `feat(ui)`: Implement Streamlit production UI `ui_app.py` and modular tabs in `scripts/ui/` (`tab_ssot.py`, `tab_cv_compiler.py`, `tab_interview.py`, `shared.py`).
- `test(suite)`: Expand test suite to 139 tests across 14 modules covering dynamics, core architecture, SQLite FTS5, campaign analytics, human writing, integration pipeline, security leakage, updater, and UI smoke/AppTest.
- `docs(v2.1)`: Comprehensive documentation overhaul across `README.md`, `PUBLISH_GUIDE.md`, `docs/README.md`, `docs/SYSTEM_GUIDE.md`, `RULE.template.md`, and agent protocols.

---

## 📦 Getting Started with v2.1.0

### Option A: Download Standalone Binary (Recommended for End-Users)
1. Download the release archive or installer for your OS from GitHub Releases (`CareerOS-Setup.exe`, `CareerOS-Linux-x64.tar.gz`, or `CareerOS-macOS.zip`).
2. Run the application to open the Streamlit interface on your local machine.

### Option B: Run from Source (For Developers)
```bash
git clone https://github.com/YOUR_ACCOUNT/career-os.git
cd career-os
pip install -r requirements.txt

# Run the 139-test suite
python3 -m unittest discover tests/ -v

# Run the launcher smoke test
python3 launcher.py --smoke-test

# Launch interactive UI
python3 launcher.py
```
