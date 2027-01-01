# 🚀 RELEASE NOTES: CareerOS Architecture v2.2 (v2.2.0 – v2.2.3)
<!-- Official Release Notes for CareerOS v2.2.x Series -->

> 🌐 **Language**: **English** | [Tiếng Việt](vi/RELEASE_NOTES_v2.2.md)
> **Navigation**: [← Docs Hub](README.md) • [System Guide](SYSTEM_GUIDE.md) • [PDK Developer Guide](PDK_DEVELOPER_GUIDE.md) • [v2.1 Notes](RELEASE_NOTES_v2.1.md) • [v2.0 Notes](RELEASE_NOTES_v2.0.md)

**CareerOS v2.2.x** (latest: **v2.2.3**) hardens the core engine, expands multi-provider AI resilience, introduces Harvard CV OCR ingestion, adds Multi-JD Campaign Analytics (Theme Xóm Engine) on SQLite FTS5, and patches all 16 Red Team security findings (`RT-01` through `RT-16`) verified by **175 automated tests**.

---

## 📌 Version Summary

| Release | Focus Area | Key Highlights |
| :--- | :--- | :--- |
| **`v2.2.3`** | Red Team Security Hardening (Waves 1–4) | Patched 16 Red Team findings (`RT-01`–`RT-16`) across SSRF, LaTeX/URL escaping, payload/stdout isolation, YAML safety, PDK regex, snapshot pruning, and cross-drive updates; expanded test suite to **175 tests across 16 modules**. |
| **`v2.2.2`** | UI Widget Stability | Preserved stable Prompt Bridge widget keys for Streamlit `AppTest` while isolating per-application cache state. |
| **`v2.2.1`** | Multi-Profile & Sentinel Hardening | Scoped UI widget keys per profile/application, synchronized multi-profile workspace paths, and hardened Sentinel JD validation rules. |
| **`v2.2.0`** | SafeSSL, OpenAI Fallback & CV OCR | Added `llm_client.py` (SafeSSL with `certifi` + OpenAI-compatible fallback), `cv_ocr_parser.py` (Harvard CV OCR & structured extraction), and fixed Streamlit widget state synchronization. |

---

## 🌟 Key Capabilities Added in v2.2.x

### 1. Security Hardening — 16 Red Team Findings Patched (`v2.2.3`)
- **SSRF & Network Isolation**: Hardened external URL fetching and SafeSSL certificate verification (`certifi`).
- **LaTeX & URL Escaping**: Strengthened `LaTeXSafeAdapter` against injection via special characters and malformed URLs.
- **Stdout & Payload Isolation**: Enforced strict JSON-RPC stdio hygiene in `mcp_server.py` and isolated compiler outputs.
- **Backup & Updater Safety**: Hardened snapshot restore pruning, Zip-Slip defenses (`backup_manager.py`), and cross-drive update staging (`updater.py`).
- **Regression Gate**: Added `tests/test_red_team_rt01_to_rt16.py` (19 dedicated security regression tests).

### 2. Multi-Provider LLM Client & Harvard CV OCR (`v2.2.0`)
- **`scripts/core/llm_client.py`**: Unified SafeSSL client supporting Gemini and OpenAI-compatible fallback endpoints with automatic secret lookup from `CompliantSecretVault`.
- **`scripts/core/cv_ocr_parser.py`**: Extracts structured experience, project, education, and metric blocks from existing Harvard-format CVs into SSOT-compatible Markdown/YAML drafts (`tests/test_cv_ocr_parser.py`).

### 3. SQLite FTS5 Engine & Multi-JD Campaign Analytics (Theme Xóm)
- **`scripts/core/database.py`**: Security-first 18-table SQLite WAL + FTS5 BM25 engine with hash-chained audit logs and multi-profile isolation.
- **`scripts/core/campaign_tracker.py`**: Longitudinal profile revisions (`record_profile_upgrade`), stale CV detection (`detect_stale_applications`), Weekly SLA Cockpit (`get_weekly_tracking_cockpit`), 4-round funnel diagnostics, keyword ROI analytics, and formula-injection-safe CSV round-trip.
- **PDK CLI Integration**: Inspect campaign stats read-only via `python3 launcher.py --pdk campaign-stats [--json]` and benchmark via `python3 scripts/benchmark_suite.py --longitudinal`.

### 4. Pluggable PDK Skills & Human Writing Engine
- **6 Curated Core Skills** in `.agents/skills/`: `cv-ssot`, `job-application-architect`, `cv-generator`, `core-planning`, `copywriting`, and `human-writing`.
- **`scripts/core/human_writer.py`**: Scrubs AI-tell cliches and weak passive phrasing while preserving 100% SSOT numerical invariance.
- **5th Launcher Mode (`--pdk`)**: Manage skills (`list`, `create-skill`, `validate-skill`, `info`, `export-mcp-config`, `campaign-stats`) directly from `launcher.py --pdk`.

---

## 🧪 Verification Baseline (`v2.2.3`)

```bash
# Full 175-test suite across 16 modules
python3 -m unittest discover tests/ -v

# Security & Zero-Leakage audit
python3 -m unittest tests/test_security_leakage.py -v

# Red Team RT-01..RT-16 regression gate
python3 -m unittest tests/test_red_team_rt01_to_rt16.py -v

# Isolated launcher smoke test
python3 launcher.py --smoke-test
```
