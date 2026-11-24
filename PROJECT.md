# Project: Career OS Streamlit UI (Production / Daily Driver)

## Architecture
- **Framework**: Streamlit (wide layout, responsive card design, key isolation).
- **Package Hierarchy**:
  - `scripts/ui/__init__.py`: Package entry and re-exports.
  - `scripts/ui/shared.py`: Centralized dynamic root resolution (`PROJECT_ROOT`), safe subprocess execution (`run_script_safe`), anti-path-traversal file I/O (`safe_read_text`, `safe_write_text`), application directory scanning (`list_active_applications`), role slug sanitization (`sanitize_slug`), and zero-leakage environment telemetry (`get_environment_telemetry`).
  - `scripts/ui/tab_ssot.py`: SSOT Manager tab (`render_ssot_tab()`, key prefix `ssot_`).
  - `scripts/ui/tab_cv_compiler.py`: Auto CV Compiler tab (`render_cv_compiler_tab()`, key prefix `cv_`).
  - `scripts/ui/tab_interview.py`: Interview Prep tab (`render_interview_tab()`, key prefix `iv_`).
  - `ui_app.py`: Top-level application coordinator integrating the 3 tabs and sidebar telemetry.
- **Security & Integrity**: Zero-Leakage (no hardcoded API keys, tokens, or local path strings), Zero Logic Duplication, Defensive Programming, and strict single-file ownership per worker.

## Feature Inventory
| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| 1 | Shared Scaffolding | `PROJECT_ROOT`, `run_script_safe`, `list_active_applications`, `safe_read_text`, `safe_write_text`, `sanitize_slug`, `get_environment_telemetry` | M1 | ORIGINAL_REQUEST §R1 |
| 2 | SSOT Manager Tab | View/edit Markdown files in `metadata/core/` and `metadata/portfolio/`, execute `validate_ssot.py` with expandable log, ReAct update form | M2 | ORIGINAL_REQUEST §R2 |
| 3 | Auto CV Compiler Tab | Select/create active application, paste JD, 3-step compilation pipeline (tailor -> validate -> compile), LaTeX check, download PDF | M3 | ORIGINAL_REQUEST §R3 |
| 4 | Interview Prep Tab | Select application, parse context/payload safely, smart offline STAR behavioral & technical questions, optional LLM, persistent `interview_notes.md` | M4 | ORIGINAL_REQUEST §R4 |
| 5 | Main App Integration & Docs | Wide layout `ui_app.py`, 3 tabs, sidebar telemetry, `requirements.txt` with `streamlit`, updated `README.md` | M5 | ORIGINAL_REQUEST §R5 |
| 6 | Verification & Forensics Gate | Static analysis (`py_compile`), import smoke tests, existing sentinels regression tests, UI smoke test, auditor integrity check | M6 | ORIGINAL_REQUEST §Acceptance Criteria |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Scaffolding & Shared Utilities | `scripts/ui/__init__.py`, `scripts/ui/shared.py`, patch Python 3.13 regex in `scripts/tailor_pipeline.py` | None | DONE |
| M2 | SSOT Manager Tab | `scripts/ui/tab_ssot.py` (`render_ssot_tab`, prefix `ssot_`) | M1 | DONE |
| M3 | Auto CV Compiler Tab | `scripts/ui/tab_cv_compiler.py` (`render_cv_compiler_tab`, prefix `cv_`) | M1 | DONE |
| M4 | Interview Prep Tab | `scripts/ui/tab_interview.py` (`render_interview_tab`, prefix `iv_`) | M1 | DONE |
| M5 | Main Orchestrator UI & Docs | `ui_app.py`, `requirements.txt`, `README.md` | M2, M3, M4 | DONE |
| M6 | Testing, Verification & Forensic Audit | UI Smoke tests, static verification, sentinel regression, audit | M5 | DONE |

## Code Layout
- Exclusive File Ownership:
  - Worker 1 (Scaffolding): `scripts/ui/__init__.py`, `scripts/ui/shared.py`, `scripts/tailor_pipeline.py`
  - Worker 2 (SSOT Tab): `scripts/ui/tab_ssot.py`
  - Worker 3 (CV Compiler Tab): `scripts/ui/tab_cv_compiler.py`
  - Worker 4 (Interview Tab): `scripts/ui/tab_interview.py`
  - Worker 5 (Main App & Docs): `ui_app.py`, `requirements.txt`, `README.md`
  - Verifiers (Reviewer, Challenger, Auditor): Read-only, run checks, stage probes in `/tmp/teamwork_probe.*`

## Interface Contracts
### `scripts/ui/shared.py`
- `PROJECT_ROOT: Path`
- `run_script_safe(script_path: Path, args: list[str] | None = None, timeout: int = 120, cwd: Path | None = None) -> tuple[bool, str, str]`
- `list_active_applications() -> list[Path]`
- `safe_read_text(path: Path) -> str`
- `safe_write_text(path: Path, content: str) -> bool`
- `sanitize_slug(name: str) -> str`
- `get_environment_telemetry() -> dict[str, Any]`

### `scripts/ui/tab_ssot.py`
- `render_ssot_tab() -> None` (All Streamlit widget keys prefixed with `ssot_`)

### `scripts/ui/tab_cv_compiler.py`
- `render_cv_compiler_tab() -> None` (All Streamlit widget keys prefixed with `cv_`)

### `scripts/ui/tab_interview.py`
- `render_interview_tab() -> None` (All Streamlit widget keys prefixed with `iv_`)

### `ui_app.py`
- Main entry point invoking `render_ssot_tab()`, `render_cv_compiler_tab()`, and `render_interview_tab()`.
