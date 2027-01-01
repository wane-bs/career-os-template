# MASTER RULES & SINGLE SOURCE OF TRUTH (SSOT) ARCHITECTURE (v2.2.3)
<!-- Template for Personal Career Operating System & Harvard CV Engine -->

> 🌐 **Language**: **English** (Canonical Template) | [Tiếng Việt (Read-Only Reference)](docs/vi/RULE.md)
> **Navigation**: [← README](README.md) • [Docs Hub](docs/README.md) • [System Guide](docs/SYSTEM_GUIDE.md) • [PDK Guide](docs/PDK_DEVELOPER_GUIDE.md) • [Scripts Rules](scripts/AGENTS.md) • [Skills Registry](.agents/skills/SKILLS_REGISTRY.md)

## 1. VISION & DESIGN PHILOSOPHY

* **Core Abstraction**: An integrated personal career operating system separating empirical records (`metadata/`) from presentation formats (`cv/` for LaTeX and web portfolios).
* **Design Principles**:
  * **Single Source of Truth (SSOT)**: All canonical states and personal metadata exist exclusively in `metadata/core/profile.md` and `metadata/core/`. All CV templates (`cv/*.tex`) and external presentations are derived consumers.
  * **Hierarchical Data Authority**:
    $$\text{metadata/core/GROUND\_TRUTH.md} \gg \text{metadata/core/} \gg \text{metadata/career\_roadmap/} \gg \text{metadata/portfolio/} \gg \text{metadata/applications/} \gg \text{cv/*.tex} \gg \text{metadata/archive/ (FORBIDDEN)}$$
  * **Strict Boundary Isolation**: AI assistants and automated tools must respect repository boundaries:
    - Never hardcode secrets, access tokens, or private credentials into commit history.
    - Public gateway (`README.md`) must be kept clean; technical documentation belongs in `docs/`.
    - No unsanctioned deletion of source directories (`metadata/`, `cv/`, `scripts/`, `docs/`, `.agents/`).

---

## 2. CANONICAL DIRECTORY STRUCTURE

```
career-os/
├── .agentignore                       # Context Boundary Rules for AI Agents
├── .env.example                       # Environment variables template for MCP & API keys
├── .gitignore                         # Git exclusion rules (venv, cache, secrets, dist aux)
├── .pre-commit-config.yaml            # Pre-commit hook preventing invalid commits
├── launcher.py                        # Unified Multi-Entrypoint Launcher (UI, MCP, CLI, PDK, Smoke)
├── PROJECT.md                         # Architecture specifications & milestone tracking (v2.2.3)
├── PUBLISH_GUIDE.md                   # Fork & GitHub publishing guide
├── pyproject.toml                     # Python package metadata, career-os entrypoint & dependencies (>=3.11)
├── README.md                          # Public architecture overview, doc map & quick start (English)
├── README.vi.md                       # Public architecture overview, doc map & quick start (Vietnamese)
├── requirements.txt                   # Dependency manifest (Streamlit, FastMCP, ADK, Keyring, Certifi)
├── RULE.template.md                   # Master system rules & SSOT architecture template
├── template.config.json               # Dynamic parameters, tokens & security guardrails
├── ui_app.py                          # Streamlit Daily Driver central interface
├── .agents/                           # Autonomous Agent Protocols, Skills & Hooks
│   ├── hooks/
│   │   └── applications_filter.json   # O(1) active/archive application filter hook
│   ├── protocols/                     # Standardized Protocols & Schemas
│   │   ├── campaign_tracker_xom_schema.json # Theme Xom vocabulary, weights & SLA schema
│   │   ├── canned_responses.json      # Machine-readable schema registry
│   │   ├── canned_responses.md        # 8 standardized response templates & confirmations
│   │   ├── gemini_web_import_code_protocol.md # Gemini Web 'Import code' codebase-aware protocol
│   │   └── tool_routing_matrix.md     # DSPy Intent to Skills, FastMCP & 4 AI Modes routing matrix
│   ├── skills/                        # 6 Curated Core Skills (PDK Pluggable Framework)
│   │   ├── SKILLS_REGISTRY.md         # Installed skills catalog & PDK creation workflow
│   │   ├── copywriting/SKILL.md       # Outcome-driven career copy with strict claim discipline
│   │   ├── core-planning/SKILL.md     # Atomic, test-driven task decomposition
│   │   ├── cv-generator/SKILL.md      # 1-page Harvard LaTeX CV generator (Google XYZ)
│   │   ├── cv-ssot/SKILL.md           # SSOT authority hierarchy & compliance enforcement
│   │   ├── human-writing/SKILL.md     # AI-tell scrubber with 100% SSOT numerical fidelity
│   │   └── job-application-architect/SKILL.md # 4-part JD matrix & application scaffolding
│   └── workflows/
│       ├── career_tracking_workflow.md        # LIA framework & immutable Git tagging
│       ├── cv_tailor_workflow.md              # 4-part JD decoding & CV tailoring workflow
│       └── information_update_react_workflow.md # 4-step ReAct update loop
├── .github/workflows/
│   ├── ci.yml                         # GitHub Actions CI automated sentinel validation
│   └── release.yml                    # Cross-Platform Release Pipeline (Win/Linux/macOS)
├── cv/                                # LaTeX CV Publishing Layer
│   ├── AGENTS.md                      # Agent operating rules for LaTeX publishing
│   ├── Harvard_Master_Resume.template.tex # Master Harvard 1-page template with Block Markers
│   └── Harvard_Master_Resume.tex      # Master Harvard resume (instantiated upon running bootstrap.py)
├── dist/                              # Isolated Build & Artifact Outputs
│   ├── aux/                           # Isolated LaTeX intermediate auxiliary files
│   └── pdf/                           # Certified Harvard 1-page compiled PDF resumes
├── docs/                              # Core Documentation Hub (English + Vietnamese Mirror)
│   ├── PDK_DEVELOPER_GUIDE.md         # PDK CLI, Custom Skills & Agent Core developer manual
│   ├── README.md                      # System architecture & operational reference hub (v2.2.3)
│   ├── RELEASE_NOTES_v2.0.md          # Version 2.0 release notes (Historical record)
│   ├── RELEASE_NOTES_v2.1.md          # Version 2.1 release notes (Historical record)
│   ├── RELEASE_NOTES_v2.2.md          # Version 2.2.0 – 2.2.3 release notes (Current)
│   ├── SYSTEM_GUIDE.md                # Operating manual, troubleshooting, geometry & Theme Xom guide
│   └── vi/                            # Complete Vietnamese documentation mirror (README, SYSTEM_GUIDE, PDK, PUBLISH, PROJECT, RULE, RELEASE_NOTES)
├── metadata/                          # Single Source of Truth (SSOT) Storage
│   ├── applications/                  # Employer-specific application dossiers
│   │   ├── active/                    # Active application pipelines
│   │   │   └── sample_role/           # Sample role (context.template.md, tailored_payload.json; jd.md created when applying)
│   │   ├── archived/                  # Closed or archived applications (cold storage)
│   │   │   ├── README.md              # Archived applications guide (English)
│   │   │   └── README.vi.md           # Archived applications guide (Vietnamese)
│   │   ├── AGENTS.md                  # Operating rules for applications tier
│   │   ├── README.md                  # Application registry index (English)
│   │   └── README.vi.md               # Application registry index (Vietnamese)
│   ├── career_roadmap/                # Multi-year Blueprint & Competency Matrices
│   │   ├── AGENTS.md                  # Operating rules for career roadmap tier
│   │   ├── five_stages_blueprint.template.md # 5-stage career milestones template
│   │   ├── gap_analysis_and_action_plan.template.md # Quarterly goals and action plan template
│   │   ├── README.template.md         # Roadmap overview template
│   │   └── skills_development_matrix.template.md # 5-axis capability matrix template
│   ├── core/                          # Tier 1 Supreme SSOT Anchors
│   │   ├── AGENTS.md                  # Operating rules for core SSOT tier
│   │   ├── career_philosophy.template.md # Career thesis & professional framework template
│   │   ├── GROUND_TRUTH.template.md   # Canonical Identity Anchor template
│   │   ├── profile.template.md        # Verified contact, education, GPA template
│   │   └── skills.template.md         # Categorized skill taxonomy template
│   └── portfolio/                     # Tier 2 Empirical Proof Records
│       ├── credentials/               # Verified certifications & academic honors
│       │   └── cred_sample.template.md
│       ├── experiences/               # STAR-formatted work experiences
│       │   └── exp_sample.template.md
│       ├── projects/                  # Deep-dive technical project proofs
│       │   └── proj_sample.template.md
│       └── AGENTS.md                  # Portfolio tier declarative signatures
├── packaging/                         # Multi-Platform Standalone Packaging
│   ├── build_local.py                 # Local packaging sentinel & artifact security audit
│   ├── career_os.spec                 # PyInstaller --onedir packaging specification
│   └── windows_installer.iss          # Inno Setup 6.x Windows installer configuration
├── scripts/                           # Deterministic Scripts & Core Engines
│   ├── core/                          # OOP Architecture Central Library (19 Modules)
│   │   ├── __init__.py                # Package exports
│   │   ├── adk_orchestrator.py        # Google ADK hybrid agent orchestrator & 4 AI gateways
│   │   ├── backup_manager.py          # Snapshot backup, restore pruning & Zip-Slip defense
│   │   ├── campaign_tracker.py        # Multi-JD Campaign Analytics (Theme Xom Engine)
│   │   ├── config.py                  # TemplateConfig, workspace initialization, tokens
│   │   ├── cv_ocr_parser.py           # Harvard CV OCR & structured entity extractor
│   │   ├── database.py                # 18-table SQLite WAL + FTS5 BM25 & hash-chained audit
│   │   ├── guardrails.py              # DeterministicGuardrailEvaluator (CompleteAndGrounded)
│   │   ├── human_writer.py            # Anti-AI-tell scrubber & Harvard action-verb polish
│   │   ├── latex_adapter.py           # LaTeXSafeAdapter (special character & URL escaping)
│   │   ├── llm_client.py              # Unified SafeSSL Gemini & OpenAI-compatible client
│   │   ├── mcp_server.py              # FastMCP stdio server (4 cryptographic tools)
│   │   ├── pdk_cli.py                 # PDK CLI router (skills, MCP config, campaign-stats)
│   │   ├── secret_vault.py            # CompliantSecretVault (OS Keyring, Right to Erasure, PII)
│   │   ├── sentinels.py               # AbstractSentinel, SSOTSentinel, CVRulesSentinel
│   │   ├── skill_manager.py           # PDK skill discovery, scaffolding & security validator
│   │   ├── ssot_normalizer.py         # Natural-language SSOT autofill & YAML normalizer
│   │   ├── stage_token.py             # RFC 7519 StageTokenManager (HS256 S0->S4)
│   │   ├── updater.py                 # Cross-platform SHA-256 verified auto-updater
│   │   └── version.py                 # Single Source of Truth for APP_VERSION (2.2.3)
│   ├── ui/                            # Streamlit UI Layer
│   │   ├── __init__.py                # UI package exports
│   │   ├── shared.py                  # Scaffolding, SafeProcessAdapter, telemetry, token chain
│   │   ├── tab_cv_compiler.py         # Auto CV Compiler tab (3-step pipeline, Bridge)
│   │   ├── tab_interview.py           # Interview Prep tab (STAR drills, notes persistence)
│   │   └── tab_ssot.py                # SSOT Manager tab (editor, sentinel validation, ReAct)
│   ├── AGENTS.md                      # Rules for scripts, sentinels, core & ui
│   ├── benchmark_suite.py             # Longitudinal & SQLite FTS5 performance benchmarks
│   ├── bootstrap.py                   # One-click repository initializer
│   ├── compile_cv.py                  # Multi-pass pdflatex compiler & Page Count Sentinel
│   ├── one_click_tailor.py            # Web JD extraction, matrix decoding & auto compilation
│   ├── react_update_engine.py         # DSPy ReAct interaction engine & canned responses
│   ├── tailor_pipeline.py             # Deterministic tailoring & LaTeX block replacement
│   ├── validate_cv_rules.py           # Structural CV rules & ATS keyword coverage validator
│   └── validate_ssot.py               # Continuous SSOT integrity & numerical veracity auditor
└── tests/                             # Comprehensive Test Suite (175 Tests across 16 Modules)
    ├── __init__.py
    ├── test_backup_manager.py         # Snapshot backup, restore pruning & Zip-Slip tests (10 tests)
    ├── test_bootstrap_dynamics.py     # Dynamic parameter replacement & escaping tests (3 tests)
    ├── test_campaign_tracker_xom.py   # Campaign tracker & longitudinal analytics tests (9 tests)
    ├── test_core_architecture.py      # Core JWT, SecretVault, ADK & MCP tests (26 tests)
    ├── test_cv_ocr_parser.py          # CV OCR & parser tests (11 tests)
    ├── test_database_engine.py        # SQLite engine, FTS5 & multi-profile tests (11 tests)
    ├── test_human_writing_and_coordination.py # HumanWritingSentinel & workflow coordination tests (6 tests)
    ├── test_integration_pipeline.py   # Complete cryptographic pipeline chain tests (8 tests)
    ├── test_pdk_skill_manager.py      # PDK skill validator & scaffolding tests (9 tests)
    ├── test_red_team_rt01_to_rt16.py  # Red Team RT-01..RT-16 security regression tests (19 tests)
    ├── test_security_leakage.py       # Zero-leakage, PII, path, secret guardrail tests (5 tests)
    ├── test_ssot_autofill.py          # SSOT normalizer & autofill tests (11 tests)
    ├── test_system_optimization.py    # Lazy imports, CRLF resilience & updater tests (6 tests)
    ├── test_ui_apptest.py             # Streamlit AppTest simulation & resilience tests (7 tests)
    ├── test_ui_smoke.py               # UI import, mock lifecycle & widget key isolation (12 tests)
    └── test_updater.py                # Cross-platform auto-updater verification tests (22 tests)
```

---

## 3. IMMUTABLE DATA ANCHORS (CANONICAL CONSTANTS)

Every candidate must establish their immutable baseline in `metadata/core/GROUND_TRUTH.md`:
- **Canonical Name**: `[CANDIDATE_NAME]`
- **Primary Email**: `[CONTACT_EMAIL]`
- **Phone Number**: `[PHONE_NUMBER]`
- **Degree Status**: `[GRADUATION_STATUS]` at `[UNIVERSITY_NAME]`
- **Official GPA**: `[GPA]`
- **Target Track**: `[TARGET_ROLE]`

---

## 4. LOCAL VERIFICATION PROTOCOL

Before committing or submitting changes:
```bash
# 1. Audit SSOT integrity & numerical veracity
python3 scripts/validate_ssot.py

# 2. Check rule constraints, links & ATS keyword coverage
python3 scripts/validate_cv_rules.py

# 3. Compile Master Resume with Page Count Sentinel (1 page strict)
python3 scripts/compile_cv.py Harvard_Master_Resume.template.tex
# (Or post-bootstrap: python3 scripts/compile_cv.py Harvard_Master_Resume.tex)

# 4. Run full unit test suite (175 tests) & Zero-Leakage audit
python3 -m unittest discover tests/ -v
python3 -m unittest tests/test_security_leakage.py -v

# 5. Verify unified launcher smoke test
python3 launcher.py --smoke-test
```

---

## 5. DSPY REACT INTERACTION, CRYPTOGRAPHIC STATE & AGENT PROTOCOLS

When updating candidate records, processing natural language input, or orchestrating CV compilation:
1. **ReAct Ingestion Cycle**: Agents must execute the 4-step loop defined in `.agents/workflows/information_update_react_workflow.md`:
   $$\text{Thought} \longrightarrow \text{Action} \longrightarrow \text{Observation} \longrightarrow \text{Final Answer}$$
2. **Empirical Number Anchoring**: Every numeric metric mentioned in user input must be formally anchored in the entity's `verified_numbers` YAML Frontmatter list.
3. **Standardized Output**: All interactive confirmations returned to the candidate must strictly conform to `.agents/protocols/canned_responses.md` (`CANNED_EXP_CONFIRMATION`, `CANNED_PROJ_CONFIRMATION`, `CANNED_CRED_CONFIRMATION`, `CANNED_CORE_CONFIRMATION`, `CANNED_ROADMAP_LIA_CONFIRMATION`).
4. **Zero Direct LaTeX Edits**: Customizations are emitted exclusively to `tailored_payload.json` and compiled via `scripts/compile_cv.py --payload`.
5. **Stage Token Cryptographic Transitions (RFC 7519 HS256 JWT)**:
   - All state transitions across agents and tools are governed by `StageTokenManager` (`scripts/core/stage_token.py`):
     $$\text{S0 (Grounding)} \xrightarrow{\text{prev\_jti}} \text{S1 (Tailoring)} \xrightarrow{\text{prev\_jti}} \text{S2 (Audit)} \xrightarrow{\text{prev\_jti}} \text{S3 (Compile Ready)} \xrightarrow{\text{prev\_jti}} \text{S4 (Complete)}$$
   - Every token embeds `payload_sha256` ensuring tamper-resistance. Any compilation attempt without a verified `S3` token is strictly rejected.
6. **Compliant Secret Vault & Keyring Governance**:
   - All credentials (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `STAGE_SIGNING_KEY`) are managed exclusively via `CompliantSecretVault` (`scripts/core/secret_vault.py`) interfacing with the OS Keyring (`service_name="career-os-vault"`).
   - In headless environments (CI/CD, remote servers, Docker), the vault automatically falls back to in-memory RAM (`_ephemeral_store`). Plaintext secrets must **NEVER** be written to disk, code, or `.env`.
   - **Right to Erasure**: `vault.wipe_all_secrets()` purges all credentials from Keyring, RAM, and `os.environ`.
   - **Reversible PII Masking**: External model transmissions (Direct API or Zero-API Prompt Bridge) must replace emails and phone numbers via `mask_pii_payload()`, which are safely restored before PDF compilation via `restore_pii_payload()`.
7. **FastMCP Server Operating Rules**:
   - FastMCP stdio server (`scripts/core/mcp_server.py`) exposes 4 cryptographic tools (`get_ssot_context`, `submit_tailored_payload`, `run_sentinel_audit`, `compile_cv_pdf`).
   - Standard I/O discipline: stdout is strictly reserved for JSON-RPC messages; all logging must be directed to `career_os.log` and stderr.
   - Path Traversal Guardrail: All input file paths must be validated with `_verify_path_within_root(path, workspace_dir)` to prevent directory traversal.
8. **Gemini Web `Import code` Communication Protocol (`AIMode.GEMINI_WEB_IMPORT`)**:
   - When referencing the repository in Gemini Web via **`+` -> `More uploads` -> `<> Import code`**, agents and users MUST follow `.agents/protocols/gemini_web_import_code_protocol.md`.
   - Enforce read-only honesty (never claim local file edits or command execution), start with `BOOT_GEMINI_WEB_IMPORT` (`CANNED_GEMINI_WEB_HANDSHAKE`), use the 4 task contracts (`GW_TASK_TAILOR_CV`, `GW_TASK_UPDATE_SSOT`, `GW_TASK_AUDIT_REVIEW`, `GW_TASK_INTERVIEW_PREP`), and keep `metadata/archive/`, `dist/`, `.git/`, and `.env*` strictly excluded.
   - All emitted JSON payloads MUST be validated locally via `AIProviderGateway.verify_and_advance_bridge()` or `scripts/validate_ssot.py` + `scripts/compile_cv.py` before PDF delivery.
