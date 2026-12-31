# Project: CareerOS Architecture v2.1 Documentation & System Synchronization

## Architecture
- **Unified Multi-Entrypoint Launcher (`launcher.py`, v2.1)**:
  - Default: Streamlit UI on dynamically allocated port (`NetworkPortHelper.find_free_port(8501)`).
  - `--mcp`: FastMCP stdio server (`create_mcp_server(workspace_dir)`) with logging isolated to `career_os.log` and stderr.
  - `--cli <script> [args]`: In-process CLI execution via `SafeProcessAdapter(force_in_process=True)` and `runpy.run_path`, preventing fork-bombs.
  - `--smoke-test`: Isolated runtime smoke test asserting core imports, keyring fallback, StageToken JWT issuance, and desktop MCP config generation.
- **Standalone Packaging (`packaging/`) & CI/CD (`.github/workflows/release.yml`)**:
  - `packaging/career_os.spec`: PyInstaller `--onedir` bundle collecting Streamlit, Google ADK, Google GenAI, FastMCP, Keyring, and application trees while strictly excluding `.env*`, tests, and build artifacts.
  - `packaging/build_local.py`: Local build sentinel auditing `dist/CareerOS/` for `.env*` leaks, local paths, concrete phones/emails, followed by `--smoke-test`.
  - `packaging/windows_installer.iss`: Inno Setup 6.x compiling `dist/CareerOS/` into `CareerOS-Setup.exe` with shortcuts, preserving `%USERPROFILE%\CareerOS_Workspace`.
  - `.github/workflows/release.yml`: Cross-platform matrix (`windows-latest`, `ubuntu-latest`, `macos-latest`), SHA256 checksum consolidation into `SHA256SUMS.txt`, and automated GitHub Release publishing.
- **Cryptographic Core Subsystem (`scripts/core/`)**:
  - `stage_token.py`: RFC 7519 HS256 JWT manager (`StageTokenManager`) enforcing cryptographic stage transitions `S0` -> `S1` -> `S2` -> `S3` -> `S4_COMPLETE` with payload SHA-256 integrity and `prev_jti` hash chaining.
  - `secret_vault.py`: `CompliantSecretVault` interfacing with OS Keyring (`career-os-vault`) and automatic in-memory RAM fallback, Right to Erasure (`wipe_all_secrets()`), and reversible PII masking (`mask_pii_payload` / `restore_pii_payload`).
  - `adk_orchestrator.py`: Google ADK integration supporting 3 modes (`BYOK`, `MCP`, `BRIDGE`) with lifecycle callbacks.
  - `mcp_server.py`: FastMCP stdio server exposing 4 cryptographic tools (`get_ssot_context`, `submit_tailored_payload`, `run_sentinel_audit`, `compile_cv_pdf`) with anti-path-traversal protection.
- **Streamlit UI Application Layer (`ui_app.py` & `scripts/ui/`)**:
  - `ui_app.py`: Wide-layout `CareerOSApp` with sidebar telemetry, Secret Vault settings, and 3 main tabs.
  - `scripts/ui/shared.py`: `SafeProcessAdapter`, `SafeStorageAdapter`, `EnvironmentTelemetrySentinel`, and `render_stage_token_chain`.
  - `scripts/ui/tab_ssot.py`: SSOT Manager tab (`render_ssot_tab()`, key prefix `ssot_`).
  - `scripts/ui/tab_cv_compiler.py`: Auto CV Compiler tab (`render_cv_compiler_tab()`, key prefix `cv_`).
  - `scripts/ui/tab_interview.py`: Interview Prep tab (`render_interview_tab()`, key prefix `iv_`).
- **Comprehensive Test Suite (175 Tests across 16 modules in `tests/`)**:
  - `test_backup_manager.py` (10), `test_bootstrap_dynamics.py` (3), `test_campaign_tracker_xom.py` (9), `test_core_architecture.py` (26), `test_cv_ocr_parser.py` (11), `test_database_engine.py` (11), `test_human_writing_and_coordination.py` (6), `test_integration_pipeline.py` (8), `test_pdk_skill_manager.py` (9), `test_red_team_rt01_to_rt16.py` (19), `test_security_leakage.py` (5), `test_ssot_autofill.py` (11), `test_system_optimization.py` (6), `test_ui_apptest.py` (7), `test_ui_smoke.py` (12), `test_updater.py` (22).

## Feature Inventory
| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| 1 | Launcher 4-Mode Documentation | Document UI, FastMCP stdio, In-process CLI, and Smoke Test operational modes | M1 | Survey (explorer_1, explorer_2) |
| 2 | Packaging & Release Guide | Document PyInstaller `--onedir`, local build audit, Inno Setup, and GitHub Release CI/CD | M1 | Survey (explorer_1, explorer_2) |
| 3 | Core Cryptographic & Vault Architecture | Document RFC 7519 Stage Tokens (S0-S4), Compliant Secret Vault (Keyring + RAM fallback + Right to Erasure + PII masking), ADK 3-mode, FastMCP 4 tools | M1 | Survey (explorer_1, explorer_2) |
| 4 | Release Notes & System Guide Expansion | Keep `RELEASE_NOTES_v2.0.md` intact, create `RELEASE_NOTES_v2.1.md`, add Sections 6-11 to `docs/SYSTEM_GUIDE.md` | M1 | Survey (explorer_1, explorer_2) |
| 5 | Rules & Agent Documentation Sync | Synchronize `RULE.template.md`, `scripts/AGENTS.md`, `.agents/protocols/tool_routing_matrix.md`, `.agents/protocols/canned_responses.md` | M2 | Survey (explorer_1, explorer_2) |
| 6 | Architecture Diagrams, ASCII Tree & Zero-Leakage Audit | Synchronize 100% verified ASCII tree and Mermaid diagrams across all docs, run 175 tests and Zero-Leakage verification | M3 | Survey (explorer_1, explorer_2) |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| 1 | General Docs & Release Guides (R1) | `README.md`, `PUBLISH_GUIDE.md`, `docs/README.md`, `docs/SYSTEM_GUIDE.md`, `docs/RELEASE_NOTES_v2.1.md` | Survey | DONE |
| 2 | Rules & Agent Docs (R2) | `RULE.template.md`, `scripts/AGENTS.md`, `.agents/protocols/tool_routing_matrix.md`, `.agents/protocols/canned_responses.md` | M1 | DONE |
| 3 | Sychronization, Diagrams & Zero-Leakage Audit (R3) | ASCII trees & Mermaid diagrams across all docs, 175-test suite & `test_security_leakage.py` verification | M1, M2 | DONE |

## Code Layout & Write Ownership
- **Exclusive Worker Ownership (Documentation Files ONLY)**:
  - Target files to update:
    - Root: `README.md`, `PUBLISH_GUIDE.md`, `RULE.template.md`
    - `docs/`: `docs/README.md`, `docs/SYSTEM_GUIDE.md`, `docs/RELEASE_NOTES_v2.1.md` (new)
    - `scripts/`: `scripts/AGENTS.md`
    - `.agents/`: `.agents/protocols/tool_routing_matrix.md`, `.agents/protocols/canned_responses.md`
- **Strictly READ-ONLY (DO NOT MODIFY)**:
  - Source code files (`launcher.py`, `ui_app.py`, `scripts/**/*.py`, `packaging/*`, `.github/workflows/*`)
  - Test files (`tests/**/*.py`)
  - Config & Data files (`template.config.json`, `requirements.txt`, `metadata/**/*`, `cv/**/*`)
- **Verifiers (Reviewer, Challenger, Auditor)**:
  - Read-only analysis. Any ad-hoc scratch probes must be staged in isolated temp directory (`mktemp -d`) and deleted before reporting.

## Interface Contracts
### Launcher Interface (`launcher.py`)
- `LauncherConfig.get_workspace_dir() -> Path` (defaults to `CAREER_OS_HOME` or `~/CareerOS_Workspace`)
- `NetworkPortHelper.find_free_port(start_port: int = 8501) -> int`
- `SmokeTestSentinel.execute(bundle_dir: Path, workspace_dir: Path) -> None` (emits `CAREER_OS_SMOKE_TEST_OK`)
- `LauncherModeDispatcher.launch_ui()`, `launch_mcp()`, `launch_cli(script_name, args)`, `execute_smoke_test()`

### Cryptographic Core Interface (`scripts/core/stage_token.py`)
- `StageTokenManager.issue_token(run_id, stage, payload, ai_mode, prev_jti) -> str`
- `StageTokenManager.verify_token(token, expected_stage, payload) -> TokenClaims`
- Stages: `S0_INIT`, `S1_TAILOR`, `S2_AUDIT`, `S3_COMPILE`, `S4_COMPLETE`

### Compliant Secret Vault Interface (`scripts/core/secret_vault.py`)
- `CompliantSecretVault.set_secret(key, value)`, `get_secret(key) -> str | None`, `delete_secret(key)`
- `CompliantSecretVault.wipe_all_secrets()` (Right to Erasure across Keyring, memory, and `os.environ`)
- `mask_pii_payload(text: str) -> MaskedText`
- `restore_pii_payload(text: str, mapping: dict[str, str]) -> str`

### Google ADK & MCP Server Interface (`scripts/core/adk_orchestrator.py` & `mcp_server.py`)
- `AIProviderGateway.generate_bridge_package(run_id, job_description, ssot_context) -> BridgePackage`
- `AIProviderGateway.verify_and_advance_bridge(bridge_output_json, stage_token) -> str`
- `create_mcp_server(workspace_dir: Path) -> FastMCP`
- 4 Tools: `get_ssot_context`, `submit_tailored_payload`, `run_sentinel_audit`, `compile_cv_pdf`
