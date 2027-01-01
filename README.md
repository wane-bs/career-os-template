<div align="center">

# 🚀 CareerOS: Personal Career Operating System
### *Harvard Single-Page CV Engine & Multi-Mode Career Infrastructure (v2.2.3)*

[![Python Version](https://img.shields.io/badge/python-3.11%2B-blue.svg?logo=python&logoColor=white)](pyproject.toml)
[![TeX Live](https://img.shields.io/badge/TeX_Live-2024-green.svg?logo=latex&logoColor=white)](https://www.tug.org/texlive/)
[![Build & Sentinels](https://img.shields.io/badge/sentinels-passing-brightgreen.svg?logo=github-actions&logoColor=white)](.github/workflows/ci.yml)
[![Architecture](https://img.shields.io/badge/architecture-v2.2.3--Multi--Mode-orange.svg)](docs/README.md)
[![Tests](https://img.shields.io/badge/tests-175%20passed-brightgreen.svg)](tests/)
[![Integrity](https://img.shields.io/badge/SSOT-Zero--Hallucination-purple.svg)](metadata/core/GROUND_TRUTH.template.md)
[![Page Strictness](https://img.shields.io/badge/Harvard_Layout-Strictly_1--Page-red.svg)](cv/Harvard_Master_Resume.template.tex)
[![License](https://img.shields.io/badge/license-MIT-informational.svg)](pyproject.toml)

> 🌐 **Language**: **English** | [Tiếng Việt](README.vi.md)

<p align="center">
  <b>CareerOS</b> is an open-source, zero-hallucination career infrastructure for software engineers, quantitative analysts, and finance professionals.<br/>
  It separates verified career proofs (SSOT) from presentation formats, enforces cryptographic stage gates, and compiles strict single-page Harvard resumes.
</p>

[Core Capabilities](#-core-capabilities) • [Quick Start](#-quick-start) • [AI & Launcher Modes](#-ai-gateways--launcher-modes) • [Documentation Hub](#-documentation-hub) • [Repository Layout](#-repository-layout) • [Verification](#-verification--security-gates)

---

</div>

## ✨ Core Capabilities

$$\text{SSOT Storage (YAML/MD)} \xrightarrow{\text{Stage JWT (S0–S4)}} \text{Reasoning Engine (JSON Payload)} \xrightarrow{\text{Sentinels \& Assertions}} \text{LaTeXSafeAdapter (1-Page PDF)}$$

| Capability | Summary | Detailed Documentation |
| :--- | :--- | :--- |
| **SSOT & Zero-Hallucination** | 4-tier data authority (`GROUND_TRUTH` $\gg$ `core` $\gg$ `portfolio` $\gg$ `applications`) enforcing $\text{Nums}(\text{Payload}) \subseteq \text{Nums}(\text{SSOT})$. | [Data Authority (`docs/README.md`)](docs/README.md#2-4-tier-data-authority-hierarchy) • [Master Rules (`RULE.template.md`)](RULE.template.md) |
| **Harvard 1-Page Compiler** | Zero direct `.tex` edits; `LaTeXSafeAdapter` escapes special characters, compiles via `pdflatex`, and enforces `Pages == 1` with `pdfinfo`. | [Overflow & Geometry (`docs/SYSTEM_GUIDE.md`)](docs/SYSTEM_GUIDE.md#3-harvard-1-page-resume-geometry--overflow-guide) • [CV Workflow](.agents/workflows/cv_tailor_workflow.md) |
| **Streamlit Interactive UI** | 3 isolated workspaces: **SSOT Manager** (`ssot_`), **Auto CV Compiler** (`cv_`), and **Interview Prep** (`iv_`) with live telemetry & Secret Vault. | [UI Overview (`docs/RELEASE_NOTES_v2.1.md`)](docs/RELEASE_NOTES_v2.1.md#6--production-streamlit-ui-layer-ui_apppy--scriptsui) • [UI Rules (`scripts/AGENTS.md`)](scripts/AGENTS.md#3-operating-rules-for-scriptsui-streamlit-ui-layer) |
| **ReAct Engine & CV OCR** | 4-step DSPy ReAct update loop with 8 standardized canned responses, plus Harvard CV OCR ingestion (`cv_ocr_parser.py`). | [ReAct Guide (`docs/SYSTEM_GUIDE.md`)](docs/SYSTEM_GUIDE.md#4-dspy-react-interaction--canned-responses-guide-architecture-v20) • [ReAct Workflow](.agents/workflows/information_update_react_workflow.md) |
| **Multi-JD Campaign Analytics** | Theme Xóm Engine on 18-table SQLite WAL + FTS5: profile revisions, stale CV detection, Weekly SLA Cockpit, 4-round funnel, and keyword ROI. | [Theme Xóm Guide (`docs/SYSTEM_GUIDE.md`)](docs/SYSTEM_GUIDE.md#12-multi-jd-campaign-analytics--longitudinal-profile-revisions-theme-xóm-engine) • [Schema](.agents/protocols/campaign_tracker_xom_schema.json) |
| **Pluggable PDK & Secret Vault** | 6 curated core skills + custom skill CLI (`--pdk`), OS Keyring with RAM fallback, Right to Erasure, and reversible PII masking. | [PDK Manual (`docs/PDK_DEVELOPER_GUIDE.md`)](docs/PDK_DEVELOPER_GUIDE.md) • [Secret Vault (`docs/SYSTEM_GUIDE.md`)](docs/SYSTEM_GUIDE.md#10-compliant-secret-vault--keyring-troubleshooting) |

---

## ⚡ Quick Start

### Option A: Standalone Desktop App (No Python Setup Required)
Download the pre-built release for your OS from **GitHub Releases** (`CareerOS-Setup.exe`, `CareerOS-Windows-Portable.zip`, `CareerOS-Linux-x64.tar.gz`, `CareerOS-macOS.zip`) and verify with `SHA256SUMS.txt`. User data is isolated in `~/CareerOS_Workspace` (`CAREER_OS_HOME`) and preserved across upgrades/uninstalls.

> 📖 **Detailed installation, SmartScreen/Gatekeeper handling, and LaTeX/Overleaf fallback**: see [PUBLISH_GUIDE.md — End-User Setup](PUBLISH_GUIDE.md#-end-user-setup--daily-usage-guide) and [docs/SYSTEM_GUIDE.md §7](docs/SYSTEM_GUIDE.md#7-standalone-binary-execution--workspace-management).

### Option B: Run from Source (Python 3.11+)
```bash
# 1. Install dependencies (plus TeX Live and Poppler for local PDF compilation)
pip install -r requirements.txt

# 2. Bootstrap personal SSOT & Master CV templates in one command
python3 scripts/bootstrap.py \
  --name "Jane Doe" --email "jane.doe@example.com" --phone "+1 (555) 019-2834" \
  --role "Quantitative Analyst" --university "Columbia University" --gpa "3.85 / 4.0"

# 3. Launch Daily Driver UI (auto-detects free port from 8501)
python3 launcher.py

# 4. Or tailor & compile a 1-page CV directly from a Job URL / HTML file
python3 scripts/one_click_tailor.py --url "https://careers.company.com/job/12345" --company "Citadel" --role "Quantitative_Analyst"
```

> 📖 **Detailed bootstrap options, `one_click_tailor.py` flags, and payload compilation**: see [PUBLISH_GUIDE.md](PUBLISH_GUIDE.md#step-2-one-click-bootstrapping-scriptsbootstrappy) and [docs/SYSTEM_GUIDE.md §5](docs/SYSTEM_GUIDE.md#5-one-click-web-jd-extraction--automated-compilation-pipeline-one_click_tailorpy).

---

## 🤖 AI Gateways & Launcher Modes

### 5 Unified Launcher Modes (`launcher.py` / `./CareerOS`)
| Mode | Command | Purpose | Reference |
| :--- | :--- | :--- | :--- |
| **Interactive UI** | `./CareerOS` | Launch Streamlit Daily Driver (3 tabs + Vault) | [SYSTEM_GUIDE.md §6](docs/SYSTEM_GUIDE.md#6-unified-launcher-operational-modes--commands-launcherpy) |
| **FastMCP Server** | `./CareerOS --mcp` | Headless `stdio` MCP server (4 cryptographic tools) | [SYSTEM_GUIDE.md §8](docs/SYSTEM_GUIDE.md#8-fastmcp-server-operational-guide--desktop-client-config) |
| **In-Process CLI** | `./CareerOS --cli <script>` | Run sentinels/compiler safely without fork-bombs | [SYSTEM_GUIDE.md §6.2](docs/SYSTEM_GUIDE.md#62-detailed-mode-operations) |
| **PDK CLI** | `./CareerOS --pdk <cmd>` | Manage skills (`list`, `create-skill`, `validate-skill`, `campaign-stats`) | [PDK_DEVELOPER_GUIDE.md §3](docs/PDK_DEVELOPER_GUIDE.md#3-pdk-command-line-interface-career-os---pdk) |
| **Smoke Test** | `./CareerOS --smoke-test` | Isolated TempDir verification (`CAREER_OS_SMOKE_TEST_OK`) | [SYSTEM_GUIDE.md §6.2](docs/SYSTEM_GUIDE.md#62-detailed-mode-operations) |

### 4 AI Execution Modes
1. **Zero-API Prompt Bridge** (`AIMode.BRIDGE`): Free, PII-masked prompt + signed `S0` JWT for any Web AI $\to$ [SYSTEM_GUIDE.md §9](docs/SYSTEM_GUIDE.md#9-zero-api-prompt-bridge-workflow--stage-token-transitions).
2. **Gemini Web `Import code`** (`AIMode.GEMINI_WEB_IMPORT`): Codebase-aware read-only workflow via `<> Import code` $\to$ [gemini_web_import_code_protocol.md](.agents/protocols/gemini_web_import_code_protocol.md).
3. **Direct API / BYOK** (`AIMode.BYOK`): Google ADK + SafeSSL Gemini & OpenAI-compatible fallback via OS Keyring $\to$ [tool_routing_matrix.md](.agents/protocols/tool_routing_matrix.md#3-protocol-for-ai-provider-modes--stage-token-lifecycle).
4. **Local FastMCP** (`AIMode.MCP`): 1-click integration for Claude Desktop & Cursor $\to$ [SYSTEM_GUIDE.md §8.3](docs/SYSTEM_GUIDE.md#83-claude-desktop--cursor-client-configuration).

---

## 📚 Documentation Hub

| Audience / Need | English (Canonical) | Tiếng Việt (Vietnamese Mirror) |
| :--- | :--- | :--- |
| **Architecture & Docs Index** | [`docs/README.md`](docs/README.md) | [`docs/vi/README.md`](docs/vi/README.md) |
| **Operations & Troubleshooting** | [`docs/SYSTEM_GUIDE.md`](docs/SYSTEM_GUIDE.md) | [`docs/vi/SYSTEM_GUIDE.md`](docs/vi/SYSTEM_GUIDE.md) |
| **Developers & Custom Skills (PDK)** | [`docs/PDK_DEVELOPER_GUIDE.md`](docs/PDK_DEVELOPER_GUIDE.md) | [`docs/vi/PDK_DEVELOPER_GUIDE.md`](docs/vi/PDK_DEVELOPER_GUIDE.md) |
| **Fork, Release & End-User Setup** | [`PUBLISH_GUIDE.md`](PUBLISH_GUIDE.md) | [`docs/vi/PUBLISH_GUIDE.md`](docs/vi/PUBLISH_GUIDE.md) |
| **Governance & Project Spec** | [`RULE.template.md`](RULE.template.md) • [`PROJECT.md`](PROJECT.md) | [`docs/vi/RULE.md`](docs/vi/RULE.md) • [`docs/vi/PROJECT.md`](docs/vi/PROJECT.md) |
| **Release History** | [`v2.2`](docs/RELEASE_NOTES_v2.2.md) • [`v2.1`](docs/RELEASE_NOTES_v2.1.md) • [`v2.0`](docs/RELEASE_NOTES_v2.0.md) | [`v2.2 (VI)`](docs/vi/RELEASE_NOTES_v2.2.md) • [`v2.1 (VI)`](docs/vi/RELEASE_NOTES_v2.1.md) • [`v2.0 (VI)`](docs/vi/RELEASE_NOTES_v2.0.md) |
| **AI Agents & Protocols** | [`scripts/AGENTS.md`](scripts/AGENTS.md) • [`SKILLS_REGISTRY.md`](.agents/skills/SKILLS_REGISTRY.md) • [`tool_routing_matrix.md`](.agents/protocols/tool_routing_matrix.md) | *(Agent system specs — kept in canonical format)* |

---

## 📂 Repository Layout

| Path | Role | Detailed Reference |
| :--- | :--- | :--- |
| `metadata/` | SSOT storage: `core/` (Tier 1), `career_roadmap/` (Tier 1.5), `portfolio/` (Tier 2), `applications/` (`active/` & `archived/`). | [metadata/core/AGENTS.md](metadata/core/AGENTS.md) • [metadata/portfolio/AGENTS.md](metadata/portfolio/AGENTS.md) • [metadata/applications/README.md](metadata/applications/README.md) ([VI](metadata/applications/README.vi.md)) |
| `cv/` | Harvard 1-page LaTeX templates with Block Markers (strictly zero direct AI edits). | [cv/AGENTS.md](cv/AGENTS.md) |
| `scripts/core/` | 19 OOP core modules: Stage JWT, Secret Vault, ADK, FastMCP, SafeSSL LLM, CV OCR, SQLite FTS5, Theme Xóm, PDK, Backup, Updater. | [scripts/AGENTS.md](scripts/AGENTS.md) • [PROJECT.md](PROJECT.md) |
| `scripts/ui/` | Modular Streamlit UI (`shared.py`, `tab_ssot.py`, `tab_cv_compiler.py`, `tab_interview.py`) + root `ui_app.py`. | [scripts/AGENTS.md §3](scripts/AGENTS.md#3-operating-rules-for-scriptsui-streamlit-ui-layer) |
| `.agents/` | 6 curated PDK skills, O(1) application filter hook, protocols, and 3 workflows. | [SKILLS_REGISTRY.md](.agents/skills/SKILLS_REGISTRY.md) • [tool_routing_matrix.md](.agents/protocols/tool_routing_matrix.md) |
| `packaging/` & `.github/` | PyInstaller `--onedir`, Inno Setup Windows installer, local security audit, and CI/CD release matrix. | [PUBLISH_GUIDE.md Step 6](PUBLISH_GUIDE.md#step-6-automated-cross-platform-release-pipeline-v223) |
| `tests/` | **175 automated tests across 16 modules** (Core, Integration, UI Smoke/AppTest, Red Team `RT-01`–`RT-16`, Zero-Leakage). | [docs/SYSTEM_GUIDE.md §11](docs/SYSTEM_GUIDE.md#11-unit-test-suite--pre-release-verification) |

> 📖 **Full file-by-file directory tree**: [RULE.template.md §2 — Canonical Directory Structure](RULE.template.md#2-canonical-directory-structure).

---

## 🧪 Verification & Security Gates

```bash
python3 scripts/validate_ssot.py && python3 scripts/validate_cv_rules.py  # SSOT & CV rules sentinels
python3 -m unittest discover tests/ -v                                    # Full 175-test suite (16 modules)
python3 -m unittest tests/test_security_leakage.py -v                     # Zero-Leakage (PII/path/secret) gate
python3 launcher.py --smoke-test                                          # Isolated standalone smoke test
```

> 📖 **Full 16-module test breakdown & packaging security audit**: [docs/SYSTEM_GUIDE.md §11](docs/SYSTEM_GUIDE.md#11-unit-test-suite--pre-release-verification).

---

## 🙏 Acknowledgments & License

- **Acknowledgments**: Sincere thanks to **CLO-Sơn** and the **Xóm Data** community for designing and sharing the open **"theme cho xóm"** (CV & Interview Tracker) template — the analytical foundation for CareerOS's **Multi-JD Campaign Analytics** module. This repository inherits only the analytical schema and vocabulary; it contains no personal data, sample CVs, or private links from the original author.
- **License**: Released under the **MIT License** (declared in [`pyproject.toml`](pyproject.toml)). Contributions and issue reports are welcome via GitHub Issues and Pull Requests.
