# Project: CareerOS Architecture v2.2.3 — System Specification & Documentation Index

> 🌐 **Language**: **English** | [Tiếng Việt](docs/vi/PROJECT.md)
> **Navigation**: [← README](README.md) • [Docs Hub](docs/README.md) • [System Guide](docs/SYSTEM_GUIDE.md) • [PDK Guide](docs/PDK_DEVELOPER_GUIDE.md) • [Publish Guide](PUBLISH_GUIDE.md) • [Rules](RULE.template.md) • [v2.2 Release Notes](docs/RELEASE_NOTES_v2.2.md)

## Architecture (`v2.2.3`)
- **Unified Multi-Entrypoint Launcher (`launcher.py`)** — 5 operational modes:
  - Default: Streamlit UI on dynamically allocated port (`NetworkPortHelper.find_free_port(8501)`).
  - `--mcp`: FastMCP stdio server (`create_mcp_server(workspace_dir)`) with logging isolated to `career_os.log` and `stderr`.
  - `--cli <script> [args]`: In-process CLI execution via `SafeProcessAdapter(force_in_process=True)` and `runpy.run_path`, preventing PyInstaller fork-bombs.
  - `--pdk <command> [args]`: PDK Developer CLI (`list`, `create-skill`, `validate-skill`, `info`, `export-mcp-config`, `campaign-stats`).
  - `--smoke-test`: Isolated runtime smoke test asserting core imports, keyring fallback, StageToken JWT issuance, and desktop MCP config generation (`CAREER_OS_SMOKE_TEST_OK`).
- **Standalone Packaging (`packaging/`) & CI/CD (`.github/workflows/release.yml`)**:
  - `packaging/career_os.spec`: PyInstaller `--onedir` bundle collecting Streamlit, Google ADK, Google GenAI, FastMCP, Keyring, Certifi, and application trees while excluding `.env*`, tests, and build artifacts.
  - `packaging/build_local.py`: Local build sentinel auditing `dist/CareerOS/` for `.env*` leaks, local paths, and concrete PII, followed by `--smoke-test`.
  - `packaging/windows_installer.iss`: Inno Setup 6.x compiling `dist/CareerOS/` into `CareerOS-Setup.exe`, preserving `%USERPROFILE%\CareerOS_Workspace`.
  - `.github/workflows/release.yml`: Cross-platform matrix (`windows-latest`, `ubuntu-latest`, `macos-latest`), `SHA256SUMS.txt` consolidation, and automated GitHub Release publishing.
- **Core OOP Subsystem (`scripts/core/` — 19 Modules)**:
  - *Cryptographic State & Vault*: `stage_token.py` (RFC 7519 HS256 JWT `S0`–`S4`), `secret_vault.py` (OS Keyring + RAM fallback + Right to Erasure + reversible PII masking).
  - *AI Gateways & MCP*: `adk_orchestrator.py` (4 AI modes: `BYOK`, `MCP`, `BRIDGE`, `GEMINI_WEB_IMPORT`), `mcp_server.py` (4 cryptographic stdio tools), `llm_client.py` (SafeSSL Gemini + OpenAI-compatible fallback).
  - *SSOT, Tailoring & Writing*: `config.py`, `latex_adapter.py`, `guardrails.py`, `sentinels.py`, `ssot_normalizer.py`, `cv_ocr_parser.py`, `human_writer.py`.
  - *Data, Analytics & Operations*: `database.py` (18-table SQLite WAL + FTS5 BM25 + hash-chained audit), `campaign_tracker.py` (Theme Xóm Multi-JD analytics & profile revisions), `backup_manager.py` (snapshot backup & Zip-Slip defense), `skill_manager.py` & `pdk_cli.py` (pluggable PDK skills), `updater.py` (SHA-256 verified updater), `version.py` (`APP_VERSION = "2.2.3"`).
- **Pluggable Skills & Protocols (`.agents/`)**:
  - 6 curated core skills in `.agents/skills/`: `cv-ssot`, `job-application-architect`, `cv-generator`, `core-planning`, `copywriting`, `human-writing` (indexed in [`.agents/skills/SKILLS_REGISTRY.md`](.agents/skills/SKILLS_REGISTRY.md)).
  - Protocols: `tool_routing_matrix.md`, `canned_responses.md`/`.json`, `gemini_web_import_code_protocol.md`, `campaign_tracker_xom_schema.json`.
- **Streamlit UI Application Layer (`ui_app.py` & `scripts/ui/`)**:
  - `ui_app.py`: Wide-layout `CareerOSApp` with sidebar telemetry, Secret Vault settings, and 3 tabs.
  - `scripts/ui/shared.py`: `SafeProcessAdapter`, `SafeStorageAdapter`, `EnvironmentTelemetrySentinel`, and `render_stage_token_chain`.
  - `scripts/ui/tab_ssot.py` (`ssot_` prefix), `scripts/ui/tab_cv_compiler.py` (`cv_` prefix), `scripts/ui/tab_interview.py` (`iv_` prefix).
- **Comprehensive Test Suite (175 Tests across 16 modules in `tests/`)**:
  - `test_backup_manager.py` (10), `test_bootstrap_dynamics.py` (3), `test_campaign_tracker_xom.py` (9), `test_core_architecture.py` (26), `test_cv_ocr_parser.py` (11), `test_database_engine.py` (11), `test_human_writing_and_coordination.py` (6), `test_integration_pipeline.py` (8), `test_pdk_skill_manager.py` (9), `test_red_team_rt01_to_rt16.py` (19), `test_security_leakage.py` (5), `test_ssot_autofill.py` (11), `test_system_optimization.py` (6), `test_ui_apptest.py` (7), `test_ui_smoke.py` (12), `test_updater.py` (22).

## Release Milestones
| Version | Scope | Status | Reference |
| :--- | :--- | :---: | :--- |
| **v2.0.0** | DSPy Program-Centric SSOT, `LaTeXSafeAdapter`, ReAct engine, Harvard 1-page strict compiler | DONE | [`docs/RELEASE_NOTES_v2.0.md`](docs/RELEASE_NOTES_v2.0.md) |
| **v2.1.x** | Unified Launcher, PyInstaller/Inno Setup packaging, Stage JWT, Secret Vault, FastMCP, Streamlit UI, PDK | DONE | [`docs/RELEASE_NOTES_v2.1.md`](docs/RELEASE_NOTES_v2.1.md) |
| **v2.2.0–v2.2.3** | SafeSSL/OpenAI fallback, Harvard CV OCR, SQLite FTS5 & Theme Xóm Campaign Analytics, 16 Red Team patches (`RT-01`–`RT-16`) | DONE | [`docs/RELEASE_NOTES_v2.2.md`](docs/RELEASE_NOTES_v2.2.md) |

## Core Interface Contracts
### Launcher Interface (`launcher.py`)
- `LauncherConfig.get_workspace_dir() -> Path` (defaults to `CAREER_OS_HOME` or `~/CareerOS_Workspace`)
- `NetworkPortHelper.find_free_port(preferred: int = 8501) -> int`
- `SmokeTestSentinel.execute() -> None` (emits `CAREER_OS_SMOKE_TEST_OK`)
- `LauncherModeDispatcher`: `launch_ui()`, `launch_mcp()`, `launch_cli(script_name, args)`, plus `--pdk` routing via `PDKCommandLineInterface`

### Cryptographic Core & Vault (`scripts/core/stage_token.py`, `secret_vault.py`)
- `StageTokenManager`: `issue_token(...) -> str`, `verify_token(...) -> TokenClaims` (`S0_INIT` $\to$ `S4_COMPLETE`)
- `CompliantSecretVault`: `set_secret`, `get_secret`, `delete_secret`, `wipe_all_secrets`, `mask_pii_payload`, `restore_pii_payload`

### Google ADK, LLM Client & FastMCP (`adk_orchestrator.py`, `llm_client.py`, `mcp_server.py`)
- `AIProviderGateway`: `generate_bridge_package(...)`, `generate_gemini_web_import_package(...)`, `verify_and_advance_bridge(...)`
- `create_mcp_server(workspace_dir: Path) -> FastMCP` exposing `get_ssot_context`, `submit_tailored_payload`, `run_sentinel_audit`, `compile_cv_pdf`
