# Dự Án: Kiến Trúc CareerOS v2.2.3 — Đặc Tả Hệ Thống & Chỉ Mục Tài Liệu

> 🌐 **Ngôn ngữ**: [English](../../PROJECT.md) | **Tiếng Việt**
> **Điều hướng**: [← README (VI)](../../README.vi.md) • [Trung Tâm Tài Liệu](README.md) • [Cẩm Nang Vận Hành](SYSTEM_GUIDE.md) • [Sổ Tay PDK](PDK_DEVELOPER_GUIDE.md) • [Hướng Dẫn Phát Hành](PUBLISH_GUIDE.md) • [Quy Tắc Hệ Thống](RULE.md) • [Ghi Chú v2.2](RELEASE_NOTES_v2.2.md)

## Kiến Trúc Tổng Thể (`v2.2.3`)
- **Bộ Khởi Chạy Đa Chế Độ Hợp Nhất (`launcher.py`)** — 5 chế độ vận hành:
  - Mặc định: Giao diện web Streamlit trên cổng cấp phát động (`NetworkPortHelper.find_free_port(8501)`).
  - `--mcp`: Máy chủ FastMCP `stdio` (`create_mcp_server(workspace_dir)`) với nhật ký cô lập ra `career_os.log` và `stderr`.
  - `--cli <script> [args]`: Thực thi CLI nội tiến trình qua `SafeProcessAdapter(force_in_process=True)` và `runpy.run_path`, ngăn ngừa fork-bomb khi đóng gói PyInstaller.
  - `--pdk <command> [args]`: PDK Developer CLI (`list`, `create-skill`, `validate-skill`, `info`, `export-mcp-config`, `campaign-stats`).
  - `--smoke-test`: Kiểm thử khói trong thư mục tạm cô lập xác minh nạp module lõi, dự phòng Keyring, cấp phát StageToken JWT và xuất cấu hình MCP desktop (`CAREER_OS_SMOKE_TEST_OK`).
- **Đóng Gói Độc Lập (`packaging/`) & CI/CD (`.github/workflows/release.yml`)**:
  - `packaging/career_os.spec`: Gói PyInstaller `--onedir` đóng gói Streamlit, Google ADK, Google GenAI, FastMCP, Keyring, Certifi và mã nguồn ứng dụng, đồng thời loại trừ tuyệt đối `.env*`, thư mục kiểm thử và build artifact.
  - `packaging/build_local.py`: Sentinel build cục bộ kiểm toán `dist/CareerOS/` chống rò rỉ `.env*`, đường dẫn cục bộ và PII cụ thể, sau đó tự động chạy `--smoke-test`.
  - `packaging/windows_installer.iss`: Kịch bản Inno Setup 6.x biên dịch `dist/CareerOS/` thành `CareerOS-Setup.exe`, bảo toàn nguyên vẹn `%USERPROFILE%\CareerOS_Workspace`.
  - `.github/workflows/release.yml`: Ma trận phát hành đa nền tảng (`windows-latest`, `ubuntu-latest`, `macos-latest`), hợp nhất mã băm `SHA256SUMS.txt` và tự động xuất bản GitHub Release.
- **Phân Hệ Lõi Hướng Đối Tượng (`scripts/core/` — 19 Module)**:
  - *Trạng Thái Mật Mã & Kho Bí Mật*: `stage_token.py` (RFC 7519 HS256 JWT `S0`–`S4`), `secret_vault.py` (OS Keyring + dự phòng RAM + Quyền Được Lãng Quên + ẩn danh PII đảo ngược).
  - *Cổng AI & MCP*: `adk_orchestrator.py` (4 chế độ AI: `BYOK`, `MCP`, `BRIDGE`, `GEMINI_WEB_IMPORT`), `mcp_server.py` (4 công cụ stdio mật mã), `llm_client.py` (SafeSSL Gemini + dự phòng tương thích OpenAI).
  - *SSOT, Tùy Biến & Văn Phong*: `config.py`, `latex_adapter.py`, `guardrails.py`, `sentinels.py`, `ssot_normalizer.py`, `cv_ocr_parser.py`, `human_writer.py`.
  - *Dữ Liệu, Phân Tích & Vận Hành*: `database.py` (SQLite WAL + FTS5 BM25 18 bảng & nhật ký kiểm toán nối chuỗi băm), `campaign_tracker.py` (Phân tích đa JD Theme Xóm & lịch sử nâng cấp hồ sơ), `backup_manager.py` (sao lưu snapshot & chống Zip-Slip), `skill_manager.py` & `pdk_cli.py` (kỹ năng PDK mở rộng), `updater.py` (cập nhật xác thực SHA-256), `version.py` (`APP_VERSION = "2.2.3"`).
- **Kỹ Năng Mở Rộng & Giao Thức (`.agents/`)**:
  - 6 kỹ năng cốt lõi trong `.agents/skills/`: `cv-ssot`, `job-application-architect`, `cv-generator`, `core-planning`, `copywriting`, `human-writing` (xem [`.agents/skills/SKILLS_REGISTRY.md`](../../.agents/skills/SKILLS_REGISTRY.md)).
  - Giao thức: `tool_routing_matrix.md`, `canned_responses.md`/`.json`, `gemini_web_import_code_protocol.md`, `campaign_tracker_xom_schema.json`.
- **Tầng Giao Diện Streamlit (`ui_app.py` & `scripts/ui/`)**:
  - `ui_app.py`: Ứng dụng `CareerOSApp` bố cục rộng kèm telemetry thanh bên, quản trị Secret Vault và 3 tab nghiệp vụ.
  - `scripts/ui/shared.py`: `SafeProcessAdapter`, `SafeStorageAdapter`, `EnvironmentTelemetrySentinel` và `render_stage_token_chain`.
  - `scripts/ui/tab_ssot.py` (tiền tố `ssot_`), `scripts/ui/tab_cv_compiler.py` (tiền tố `cv_`), `scripts/ui/tab_interview.py` (tiền tố `iv_`).
- **Bộ Kiểm Thử Toàn Diện (175 Kiểm Thử Trên 16 Module Tại `tests/`)**:
  - `test_backup_manager.py` (10), `test_bootstrap_dynamics.py` (3), `test_campaign_tracker_xom.py` (9), `test_core_architecture.py` (26), `test_cv_ocr_parser.py` (11), `test_database_engine.py` (11), `test_human_writing_and_coordination.py` (6), `test_integration_pipeline.py` (8), `test_pdk_skill_manager.py` (9), `test_red_team_rt01_to_rt16.py` (19), `test_security_leakage.py` (5), `test_ssot_autofill.py` (11), `test_system_optimization.py` (6), `test_ui_apptest.py` (7), `test_ui_smoke.py` (12), `test_updater.py` (22).

## Các Mốc Phát Hành
| Phiên Bản | Phạm Vi | Trạng Thái | Tham Chiếu |
| :--- | :--- | :---: | :--- |
| **v2.0.0** | SSOT theo hướng DSPy Program-Centric, `LaTeXSafeAdapter`, động cơ ReAct, biên dịch Harvard 1 trang nghiêm ngặt | HOÀN TẤT | [`docs/vi/RELEASE_NOTES_v2.0.md`](RELEASE_NOTES_v2.0.md) |
| **v2.1.x** | Bộ khởi chạy hợp nhất, đóng gói PyInstaller/Inno Setup, Stage JWT, Secret Vault, FastMCP, Streamlit UI, PDK | HOÀN TẤT | [`docs/vi/RELEASE_NOTES_v2.1.md`](RELEASE_NOTES_v2.1.md) |
| **v2.2.0–v2.2.3** | SafeSSL/dự phòng OpenAI, Harvard CV OCR, SQLite FTS5 & Phân tích chiến dịch Theme Xóm, 16 bản vá Red Team (`RT-01`–`RT-16`) | HOÀN TẤT | [`docs/vi/RELEASE_NOTES_v2.2.md`](RELEASE_NOTES_v2.2.md) |

## Khế Ước Giao Diện Lõi (Interface Contracts)
### Giao Diện Bộ Khởi Chạy (`launcher.py`)
- `LauncherConfig.get_workspace_dir() -> Path` (mặc định `CAREER_OS_HOME` hoặc `~/CareerOS_Workspace`)
- `NetworkPortHelper.find_free_port(preferred: int = 8501) -> int`
- `SmokeTestSentinel.execute() -> None` (xuất marker `CAREER_OS_SMOKE_TEST_OK`)
- `LauncherModeDispatcher`: `launch_ui()`, `launch_mcp()`, `launch_cli(script_name, args)`, kèm điều phối `--pdk` qua `PDKCommandLineInterface`

### Lõi Mật Mã & Kho Bí Mật (`scripts/core/stage_token.py`, `secret_vault.py`)
- `StageTokenManager`: `issue_token(...) -> str`, `verify_token(...) -> TokenClaims` (`S0_INIT` $\to$ `S4_COMPLETE`)
- `CompliantSecretVault`: `set_secret`, `get_secret`, `delete_secret`, `wipe_all_secrets`, `mask_pii_payload`, `restore_pii_payload`

### Google ADK, LLM Client & FastMCP (`adk_orchestrator.py`, `llm_client.py`, `mcp_server.py`)
- `AIProviderGateway`: `generate_bridge_package(...)`, `generate_gemini_web_import_package(...)`, `verify_and_advance_bridge(...)`
- `create_mcp_server(workspace_dir: Path) -> FastMCP` cung cấp 4 công cụ: `get_ssot_context`, `submit_tailored_payload`, `run_sentinel_audit`, `compile_cv_pdf`
