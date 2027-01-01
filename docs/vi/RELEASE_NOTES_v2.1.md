# 🚀 GHI CHÚ PHÁT HÀNH: Kiến Trúc CareerOS v2.1.0
<!-- Ghi Chú Phát Hành Chính Thức Cho CareerOS v2.1.0 -->

> 🌐 **Ngôn ngữ**: [English](../RELEASE_NOTES_v2.1.md) | **Tiếng Việt**
> **Điều hướng**: [← Trung Tâm Tài Liệu](README.md) • [Ghi Chú v2.2](RELEASE_NOTES_v2.2.md) • [Ghi Chú v2.0](RELEASE_NOTES_v2.0.md) • [Cẩm Nang Vận Hành](SYSTEM_GUIDE.md)

**CareerOS Kiến Trúc v2.1.0** giới thiệu gói đóng gói ứng dụng desktop độc lập, bộ khởi chạy đa chế độ hợp nhất, máy trạng thái mật mã Zero-Trust, tích hợp máy chủ FastMCP cho ứng dụng desktop và giao diện web Streamlit đạt chuẩn vận hành hàng ngày.

---

## 🌟 Điểm Mới Trong v2.1.0

### 1. 🎯 Bộ Khởi Chạy Đa Chế Độ Hợp Nhất (`launcher.py`)
- **4 Chế Độ Vận Hành Chuyên Biệt** (về sau mở rộng thêm chế độ thứ 5 `--pdk`):
  - **Giao Diện Web (Mặc định)**: Tự dò cổng mở (`NetworkPortHelper.find_free_port(8501)`) và mở ứng dụng Streamlit (`ui_app.py`).
  - **Máy Chủ FastMCP (`--mcp`)**: Chạy FastMCP `stdio` với log chuyển hướng hoàn toàn sang `career_os.log` và `sys.stderr`.
  - **CLI Nội Tiến Trình (`--cli <script>`)**: Thực thi script nội tiến trình bằng `SafeProcessAdapter(force_in_process=True)` và `runpy.run_path`, tránh fork-bomb PyInstaller.
  - **Kiểm Thử Khói (`--smoke-test`)**: Kiểm tra toàn diện trong `tempfile.TemporaryDirectory`, xuất marker `CAREER_OS_SMOKE_TEST_OK`.
- **Phân Giải Workspace Động (`CareerOS_Workspace`)**: Tách biệt mã nhị phân khỏi dữ liệu nghề nghiệp qua `CAREER_OS_HOME` hoặc `~/CareerOS_Workspace`, khởi tạo không ghi đè bằng `ensure_workspace()`.

### 2. 📦 Đóng Gói Độc Lập Đa Nền Tảng & Release CI/CD
- **PyInstaller `--onedir` (`packaging/career_os.spec`)**: Đóng gói trọn bộ Streamlit, FastMCP, Google ADK, Keyring và sentinel thành tệp thực thi độc lập, loại trừ `.env*`, `.git/`, `tests/`, `dist/`.
- **Bộ Cài Windows Inno Setup 6.x (`packaging/windows_installer.iss`)**: Xuất `CareerOS-Setup.exe` kèm phím tắt và cam kết bảo toàn `%USERPROFILE%\CareerOS_Workspace` khi gỡ cài đặt.
- **Pipeline Phát Hành Tự Động (`.github/workflows/release.yml`)**: Build song song Windows, Linux, macOS, tạo `SHA256SUMS.txt` và phát hành GitHub Release.

### 3. 🔐 Động Cơ Trạng Thái Mật Mã & RFC 7519 Stage Tokens
- **`StageTokenManager` (`scripts/core/stage_token.py`)**: Triển khai RFC 7519 HS256 JWT không phụ thuộc ngoài, cưỡng chế chuỗi trạng thái `S0_INIT` $\to$ `S1_TAILOR` $\to$ `S2_AUDIT` $\to$ `S3_COMPILE` $\to$ `S4_COMPLETE` với `payload_sha256` và chuỗi `prev_jti`.

### 4. 🛡️ Kho Bí Mật Tuân Thủ (`CompliantSecretVault`) & Kiến Trúc Zero-Leakage
- Lưu khóa trong OS Keyring (`career-os-vault`), tự dự phòng RAM ở môi trường headless, hỗ trợ **Quyền Được Lãng Quên (`wipe_all_secrets()`)** và **ẩn danh PII đảo ngược (`mask_pii_payload` / `restore_pii_payload`)**.

### 5. 🤖 Điều Phối Agent Lai (Google ADK & Máy Chủ FastMCP)
- **`AIProviderGateway`**: Hỗ trợ Direct API (BYOK), FastMCP 4 công cụ mật mã (`get_ssot_context`, `submit_tailored_payload`, `run_sentinel_audit`, `compile_cv_pdf`) và Zero-API Prompt Bridge kèm trình xuất cấu hình MCP 1 chạm (`generate_desktop_mcp_config`).

### 6. 🖥️ Tầng Giao Diện Streamlit Production (`ui_app.py` & `scripts/ui/`)
- **`CareerOSApp`**: Gồm thanh bên telemetry/Secret Vault và 3 tab độc lập:
  - **Tab 1: SSOT Manager (`tab_ssot.py`, tiền tố `ssot_`)**: Duyệt/sửa Markdown, kiểm định SSOT tức thì và động cơ ReAct.
  - **Tab 2: Auto CV Compiler (`tab_cv_compiler.py`, tiền tố `cv_`)**: Chọn hồ sơ ứng tuyển, sửa JD, luồng Prompt Bridge, biên dịch 3 bước và xuất PDF Harvard 1 trang.
  - **Tab 3: Interview Prep (`tab_interview.py`, tiền tố `iv_`)**: Sinh câu hỏi hành vi STAR, luyện kỹ thuật, kế hoạch 60 ngày và lưu ghi chú phỏng vấn.
- **Theo Dõi Chuỗi Token (`render_stage_token_chain`)**: Hiển thị trực quan trạng thái xác thực mật mã S0–S3.

### 7. 🧪 Bộ Kiểm Thử Toàn Diện (139 Tests Tại Thời Điểm v2.1.0)
- Mở rộng lên 139 bài kiểm thử trên 14 module kiểm thử (về sau tăng lên 175 tests trên 16 module ở v2.2.3), bao phủ backup, bootstrap, campaign tracker, core architecture, SQLite FTS5, human writing, integration pipeline, PDK skill manager, Zero-Leakage, SSOT autofill, system optimization, UI smoke/AppTest và updater.
