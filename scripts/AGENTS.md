# AGENT OPERATING RULES: SCRIPTS, SENTINELS & ARCHITECTURE (v2.2.3)

> **Navigation**: [← Master Rules](../RULE.template.md) • [Docs Hub](../docs/README.md) • [System Guide](../docs/SYSTEM_GUIDE.md) • [PDK Guide](../docs/PDK_DEVELOPER_GUIDE.md) • [Tool Routing Matrix](../.agents/protocols/tool_routing_matrix.md)

---

## 1. Core Operating Invariants

1. **Standalone Execution**: All scripts in `scripts/` are standalone and execute relative to the repository root or resolved workspace directory (`CAREER_OS_HOME`).
2. **Sentinel Invariant**: `validate_ssot.py`, `validate_cv_rules.py`, and `compile_cv.py` must always return `exit code 0`.
3. **No Unsanctioned Modifications**: Do not alter sentinel check criteria without candidate consent.
4. **Zero Direct LaTeX Edits**: Tailored CV content must be emitted to `tailored_payload.json` and compiled via `scripts/compile_cv.py --payload`. Direct modification of `.tex` templates is strictly prohibited.

---

## 2. Operating Rules for `scripts/core/` (Central OOP Library)

### 2.1 Cryptographic Stage Token Immutability (`stage_token.py`)
- **Token Generation & Validation**: All pipeline state transitions must be authorized by an RFC 7519 HS256 JWT generated via `StageTokenManager.issue_token()`.
- **Claims Schema Integrity**: Claims (`jti`, `iat`, `exp`, `run_id`, `stage`, `payload_sha256`, `ai_mode`, `prev_jti`) are signed with `STAGE_SIGNING_KEY` (256-bit secret stored in vault).
- **Sequential Hash Chaining**: Every transition (`S0_INIT` $\to$ `S1_TAILOR` $\to$ `S2_AUDIT` $\to$ `S3_COMPILE` $\to$ `S4_COMPLETE`) must chain the previous token's `jti` in `prev_jti`. Agents must NEVER forge, skip, or alter tokens in-flight.
- **Fail-Closed Verification**: Any token verification failure (expired TTL > 1800s, signature mismatch, tampered payload digest, or unexpected stage) must immediately abort execution.

### 2.2 Compliant Secret Vault & Keyring Access (`secret_vault.py`)
- **Zero Plaintext Secrets**: Credentials (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `STAGE_SIGNING_KEY`) must NEVER be written to source code, markdown documentation, or `.env` files.
- **OS Keyring Integration**: All secrets must be stored and accessed through `CompliantSecretVault` interfacing with `keyring` (`service_name="career-os-vault"`).
- **Headless RAM Fallback**: In environments where OS Keyring is unavailable (headless Linux servers, Docker containers, CI/CD runners), the vault automatically falls back to ephemeral RAM storage (`_ephemeral_store`).
- **Right to Erasure**: Calling `vault.wipe_all_secrets()` must purge all secrets from Keyring, RAM, and `os.environ`, and flush PII mapping registries.
- **Reversible PII Masking**: Before transmitting candidate data to external AI models (Direct API or Prompt Bridge), agents must invoke `mask_pii_payload()` to replace emails with `[MASKED_EMAIL_1]` and phones with `[MASKED_PHONE_1]`. Canonical values must be restored via `restore_pii_payload()` upon local compilation.

### 2.3 FastMCP Server & Anti-Path Traversal (`mcp_server.py`)
- **Stdio Transport Isolation**: The FastMCP server communicates with desktop clients over `sys.stdin` and `sys.stdout`. Agents must NEVER print debugging logs to stdout. All logging must be routed to `career_os.log` and `sys.stderr`.
- **Exposed Cryptographic Tools**:
  1. `get_ssot_context(stage_token)`: Issues S0 token with SSOT data.
  2. `submit_tailored_payload(stage_token, tailored_payload, output_filename)`: Validates S0/S1, emits rendered LaTeX to `dist/aux/`, issues S2 token.
  3. `run_sentinel_audit(stage_token)`: Validates S2, executes `SSOTSentinel` and `CVRulesSentinel`, issues S3 token.
  4. `compile_cv_pdf(stage_token, tex_path)`: Validates S3, compiles single-page PDF, issues S4_COMPLETE token.
- **Anti-Path Traversal Enforcement**: All file paths passed to MCP tools must be checked via `_verify_path_within_root(path, workspace_dir)` to guarantee no path escapes the workspace root.

### 2.4 LaTeX Escaping & Numerical Veracity (`latex_adapter.py`, `guardrails.py`, `sentinels.py`)
- **Special Character Escaping**: All candidate text inserted into LaTeX must be processed through `LaTeXSafeAdapter` to escape reserved characters (`%`, `&`, `$`, `#`, `_`, `{`, `}`, `~`, `^`) and sanitize URLs (`#` and `%`).
- **Numerical Veracity**: Assertions must satisfy $\text{Nums}(\text{Payload}) \subseteq \text{Nums}(\text{SSOT})$.
- **Length & Bullet Limits**: Bullet points must not exceed 160 characters, with a maximum of 4 bullets per role/project.

### 2.5 Pluggable Skill Framework & PDK (`skill_manager.py`, `pdk_cli.py`)
- **Open Pluggable Skills**: All 6 curated core skills and custom skills reside in `.agents/skills/<name>/` with valid `SKILL.md` YAML frontmatter.
- **PDK Skill Validator**: Enforces zero PII, zero absolute local paths, and anti-path traversal.
- **Dynamic Context Injection**: Registered skills are dynamically bundled into `AIProviderGateway` prompts and FastMCP context.

### 2.6 Data, Analytics, LLM Resilience & Operations (`v2.2.x` Core Modules)
- **SQLite & Campaign Analytics (`database.py`, `campaign_tracker.py`)**: 18-table SQLite WAL + FTS5 BM25 storage with hash-chained audit logs, profile revisions, stale CV detection, Weekly SLA Cockpit, and formula-injection-safe CSV export/import.
- **SafeSSL LLM Client & CV OCR (`llm_client.py`, `cv_ocr_parser.py`)**: Enforces `certifi` TLS verification, supports OpenAI-compatible fallback, and parses Harvard CVs into structured SSOT drafts.
- **Human Writing & SSOT Normalization (`human_writer.py`, `ssot_normalizer.py`)**: Removes AI-tell phrasing while preserving 100% SSOT numerical invariance.
- **Backup & Auto-Updater (`backup_manager.py`, `updater.py`, `version.py`)**: Enforces Zip-Slip defenses, snapshot retention pruning, cross-drive staging, and SHA-256 verification against `APP_VERSION` (`2.2.3`).

---

## 3. Operating Rules for `scripts/ui/` (Streamlit UI Layer)

### 3.1 Widget Key Prefix Isolation
Streamlit session state keys across the 3 tab workspaces must be strictly isolated using mandatory prefixes:
- **Tab 1: SSOT Manager (`tab_ssot.py`)**: All widget keys must begin with `ssot_` (e.g., `ssot_entity_select`, `ssot_save_btn`).
- **Tab 2: Auto CV Compiler (`tab_cv_compiler.py`)**: All widget keys must begin with `cv_` (e.g., `cv_app_select`, `cv_compile_btn`).
- **Tab 3: Interview Prep (`tab_interview.py`)**: All widget keys must begin with `iv_` (e.g., `iv_generate_btn`, `iv_notes_area`).

### 3.2 Safe Process Execution (`SafeProcessAdapter`)
- In packaged PyInstaller environments (`sys.frozen == True`), invoking `subprocess.Popen([sys.executable, ...])` spawns recursive application instances (fork-bombs).
- UI tabs must invoke external scripts via `SafeProcessAdapter.run_script(..., force_in_process=True)` executing scripts in-process via `runpy.run_path`.

### 3.3 Safe File Storage (`SafeStorageAdapter`)
- All file reads and writes in UI tabs must use `safe_read_text()` and `safe_write_text()`, enforcing strict root boundary checks against directory traversal.

---

## 4. Verification Protocol for Script Changes

Before committing modifications to any script or module:
1. `python3 -m unittest discover tests/ -v`: Confirm all 175 tests pass.
2. `python3 -m unittest tests/test_security_leakage.py -v`: Confirm zero PII, zero local paths, and zero secret leakage.
3. `python3 launcher.py --smoke-test`: Confirm `CAREER_OS_SMOKE_TEST_OK` exit code 0.
4. `python3 scripts/validate_ssot.py`: Confirm SSOT integrity and numerical veracity.
5. `python3 scripts/validate_cv_rules.py`: Confirm CV structural rules and ATS coverage.
