<div align="center">

# 🚀 CareerOS: Hệ Điều Hành Sự Nghiệp Cá Nhân
### *Động Cơ CV Chuẩn Harvard 1 Trang & Hạ Tầng Sự Nghiệp Đa Chế Độ (v2.2.3)*

[![Python Version](https://img.shields.io/badge/python-3.11%2B-blue.svg?logo=python&logoColor=white)](pyproject.toml)
[![TeX Live](https://img.shields.io/badge/TeX_Live-2024-green.svg?logo=latex&logoColor=white)](https://www.tug.org/texlive/)
[![Build & Sentinels](https://img.shields.io/badge/sentinels-passing-brightgreen.svg?logo=github-actions&logoColor=white)](.github/workflows/ci.yml)
[![Architecture](https://img.shields.io/badge/architecture-v2.2.3--Multi--Mode-orange.svg)](docs/vi/README.md)
[![Tests](https://img.shields.io/badge/tests-175%20passed-brightgreen.svg)](tests/)
[![Integrity](https://img.shields.io/badge/SSOT-Zero--Hallucination-purple.svg)](metadata/core/GROUND_TRUTH.template.md)
[![Page Strictness](https://img.shields.io/badge/Harvard_Layout-Strictly_1--Page-red.svg)](cv/Harvard_Master_Resume.template.tex)
[![License](https://img.shields.io/badge/license-MIT-informational.svg)](pyproject.toml)

> 🌐 **Ngôn ngữ**: [English](README.md) | **Tiếng Việt**

<p align="center">
  <b>CareerOS</b> là hạ tầng sự nghiệp mã nguồn mở, chống ảo giác số liệu dành cho kỹ sư phần mềm, chuyên gia định lượng và nhân sự tài chính.<br/>
  Hệ thống tách biệt hoàn toàn bằng chứng nghề nghiệp xác thực (SSOT) khỏi tầng trình bày, áp dụng chốt chặn mật mã theo giai đoạn và biên dịch CV chuẩn Harvard đúng 1 trang.
</p>

[Năng Lực Cốt Lõi](#-năng-lực-cốt-lõi) • [Bắt Đầu Nhanh](#-bắt-đầu-nhanh) • [Cổng AI & Chế Độ Khởi Chạy](#-cổng-ai--chế-độ-khởi-chạy) • [Trung Tâm Tài Liệu](#-trung-tâm-tài-liệu) • [Cấu Trúc Kho Mã Nguồn](#-cấu-trúc-kho-mã-nguồn) • [Kiểm Định & Bảo Mật](#-kiểm-định--rào-chắn-bảo-mật)

---

</div>

## ✨ Năng Lực Cốt Lõi

$$\text{Kho SSOT (YAML/MD)} \xrightarrow{\text{Stage JWT (S0–S4)}} \text{Động Cơ Suy Luận (JSON Payload)} \xrightarrow{\text{Sentinels \& Assertions}} \text{LaTeXSafeAdapter (PDF 1 Trang)}$$

| Năng Lực | Tóm Tắt | Tài Liệu Chi Tiết |
| :--- | :--- | :--- |
| **SSOT & Chống Ảo Giác** | Phân cấp quyền lực 4 tầng (`GROUND_TRUTH` $\gg$ `core` $\gg$ `portfolio` $\gg$ `applications`), cưỡng chế $\text{Nums}(\text{Payload}) \subseteq \text{Nums}(\text{SSOT})$. | [Phân Cấp Dữ Liệu (`docs/vi/README.md`)](docs/vi/README.md#2-phân-cấp-quyền-lực-dữ-liệu-4-tầng) • [Quy Tắc Hệ Thống (`docs/vi/RULE.md`)](docs/vi/RULE.md) |
| **Biên Dịch Harvard 1 Trang** | Cấm AI sửa trực tiếp `.tex`; `LaTeXSafeAdapter` thoát ký tự đặc biệt, biên dịch `pdflatex` và kiểm định `Pages == 1` qua `pdfinfo`. | [Xử Lý Tràn Trang (`docs/vi/SYSTEM_GUIDE.md`)](docs/vi/SYSTEM_GUIDE.md#3-hình-học-cv-harvard-1-trang--hướng-dẫn-xử-lý-tràn-trang) • [CV Workflow](.agents/workflows/cv_tailor_workflow.md) |
| **Giao Diện Streamlit UI** | 3 không gian làm việc cô lập: **SSOT Manager** (`ssot_`), **Auto CV Compiler** (`cv_`), và **Interview Prep** (`iv_`) kèm telemetry & Secret Vault. | [Tổng Quan UI (`docs/vi/RELEASE_NOTES_v2.1.md`)](docs/vi/RELEASE_NOTES_v2.1.md#6--tầng-giao-diện-streamlit-production-ui_apppy--scriptsui) • [Quy Tắc UI (`scripts/AGENTS.md`)](scripts/AGENTS.md#3-operating-rules-for-scriptsui-streamlit-ui-layer) |
| **Động Cơ ReAct & CV OCR** | Vòng lặp DSPy ReAct 4 bước kèm 8 mẫu phản hồi chuẩn hóa, tích hợp bộ đọc OCR CV chuẩn Harvard (`cv_ocr_parser.py`). | [Hướng Dẫn ReAct (`docs/vi/SYSTEM_GUIDE.md`)](docs/vi/SYSTEM_GUIDE.md#4-tương-tác-dspy-react--mẫu-phản-hồi-chuẩn-hóa-kiến-trúc-v20) • [ReAct Workflow](.agents/workflows/information_update_react_workflow.md) |
| **Phân Tích Chiến Dịch Đa JD** | Động cơ **Theme Xóm** trên SQLite WAL + FTS5 (18 bảng): lịch sử nâng cấp hồ sơ, phát hiện CV cũ, Cockpit SLA tuần, phễu 4 vòng, ROI từ khóa. | [Hướng Dẫn Theme Xóm (`docs/vi/SYSTEM_GUIDE.md`)](docs/vi/SYSTEM_GUIDE.md#12-phân-tích-chiến-dịch-đa-jd--lịch-sử-nâng-cấp-hồ-sơ-động-cơ-theme-xóm) • [Schema](.agents/protocols/campaign_tracker_xom_schema.json) |
| **PDK Mở Rộng & Secret Vault** | 6 kỹ năng cốt lõi + CLI tạo skill tùy biến (`--pdk`), kho khóa OS Keyring dự phòng RAM, Quyền Được Lãng Quên và ẩn danh PII đảo ngược. | [Sổ Tay PDK (`docs/vi/PDK_DEVELOPER_GUIDE.md`)](docs/vi/PDK_DEVELOPER_GUIDE.md) • [Secret Vault (`docs/vi/SYSTEM_GUIDE.md`)](docs/vi/SYSTEM_GUIDE.md#10-kho-bí-mật-compliant-secret-vault--khắc-phục-sự-cố-keyring) |

---

## ⚡ Bắt Đầu Nhanh

### Lựa Chọn A: Ứng Dụng Độc Lập (Không Cần Cài Python)
Tải gói phát hành sẵn cho hệ điều hành của bạn từ **GitHub Releases** (`CareerOS-Setup.exe`, `CareerOS-Windows-Portable.zip`, `CareerOS-Linux-x64.tar.gz`, `CareerOS-macOS.zip`) và đối chiếu mã băm bằng `SHA256SUMS.txt`. Dữ liệu cá nhân được cô lập tại `~/CareerOS_Workspace` (`CAREER_OS_HOME`) và luôn được bảo toàn khi nâng cấp hoặc gỡ cài đặt.

> 📖 **Chi tiết cài đặt, xử lý cảnh báo SmartScreen/Gatekeeper và dùng Overleaf thay thế LaTeX**: xem [docs/vi/PUBLISH_GUIDE.md — Hướng Dẫn Người Dùng Cuối](docs/vi/PUBLISH_GUIDE.md#-hướng-dẫn-cài-đặt--vận-hành-cho-người-dùng-cuối) và [docs/vi/SYSTEM_GUIDE.md §7](docs/vi/SYSTEM_GUIDE.md#7-thực-thi-nhị-phân-độc-lập--quản-trị-workspace).

### Lựa Chọn B: Chạy Từ Mã Nguồn (Python 3.11+)
```bash
# 1. Cài đặt thư viện phụ thuộc (cùng TeX Live và Poppler để xuất PDF cục bộ)
pip install -r requirements.txt

# 2. Khởi tạo toàn bộ SSOT và Master CV cá nhân trong 1 câu lệnh
python3 scripts/bootstrap.py \
  --name "Jane Doe" --email "jane.doe@example.com" --phone "+1 (555) 019-2834" \
  --role "Quantitative Analyst" --university "Columbia University" --gpa "3.85 / 4.0"

# 3. Khởi chạy giao diện web Streamlit (tự động dò cổng trống từ 8501)
python3 launcher.py

# 4. Hoặc trích xuất JD từ URL / tệp HTML và biên dịch CV 1 trang tự động
python3 scripts/one_click_tailor.py --url "https://careers.company.com/job/12345" --company "Citadel" --role "Quantitative_Analyst"
```

> 📖 **Chi tiết bootstrap, tham số `one_click_tailor.py` và biên dịch payload**: xem [docs/vi/PUBLISH_GUIDE.md](docs/vi/PUBLISH_GUIDE.md#bước-2-khởi-tạo-một-chạm-scriptsbootstrappy) và [docs/vi/SYSTEM_GUIDE.md §5](docs/vi/SYSTEM_GUIDE.md#5-quy-trình-trích-xuất-jd-web--biên-dịch-tự-động-one_click_tailorpy).

---

## 🤖 Cổng AI & Chế Độ Khởi Chạy

### 5 Chế Độ Khởi Chạy Hợp Nhất (`launcher.py` / `./CareerOS`)
| Chế Độ | Lệnh Thực Thi | Mục Đích | Tài Liệu |
| :--- | :--- | :--- | :--- |
| **Giao Diện Web UI** | `./CareerOS` | Khởi chạy Streamlit Daily Driver (3 tab + Vault) | [SYSTEM_GUIDE.md §6](docs/vi/SYSTEM_GUIDE.md#6-các-chế-độ-vận-hành-của-bộ-khởi-chạy-hợp-nhất-launcherpy) |
| **Máy Chủ FastMCP** | `./CareerOS --mcp` | Máy chủ MCP `stdio` không giao diện (4 công cụ mật mã) | [SYSTEM_GUIDE.md §8](docs/vi/SYSTEM_GUIDE.md#8-hướng-dẫn-vận-hành-máy-chủ-fastmcp--cấu-hình-desktop-client) |
| **CLI Nội Tiến Trình** | `./CareerOS --cli <script>` | Chạy sentinel/biên dịch an toàn, chống fork-bomb | [SYSTEM_GUIDE.md §6.2](docs/vi/SYSTEM_GUIDE.md#62-chi-tiết-vận-hành-từng-chế-độ) |
| **PDK CLI** | `./CareerOS --pdk <cmd>` | Quản lý skill (`list`, `create-skill`, `validate-skill`, `campaign-stats`) | [PDK_DEVELOPER_GUIDE.md §3](docs/vi/PDK_DEVELOPER_GUIDE.md#3-giao-diện-dòng-lệnh-pdk-career-os---pdk) |
| **Kiểm Thử Khói** | `./CareerOS --smoke-test` | Kiểm định trong thư mục tạm cô lập (`CAREER_OS_SMOKE_TEST_OK`) | [SYSTEM_GUIDE.md §6.2](docs/vi/SYSTEM_GUIDE.md#62-chi-tiết-vận-hành-từng-chế-độ) |

### 4 Chế Độ Tích Hợp AI
1. **Zero-API Prompt Bridge** (`AIMode.BRIDGE`): Miễn phí 100%, ẩn danh PII + gắn chữ ký JWT `S0` cho mọi Web AI $\to$ [SYSTEM_GUIDE.md §9](docs/vi/SYSTEM_GUIDE.md#9-luồng-zero-api-prompt-bridge--chuyển-trạng-thái-stage-token).
2. **Gemini Web `Import code`** (`AIMode.GEMINI_WEB_IMPORT`): Đọc trực tiếp toàn bộ kho mã nguồn ở chế độ chỉ-đọc qua `<> Import code` $\to$ [gemini_web_import_code_protocol.md](.agents/protocols/gemini_web_import_code_protocol.md).
3. **Direct API / BYOK** (`AIMode.BYOK`): Google ADK + SafeSSL Gemini & dự phòng tương thích OpenAI qua OS Keyring $\to$ [tool_routing_matrix.md](.agents/protocols/tool_routing_matrix.md#3-protocol-for-ai-provider-modes--stage-token-lifecycle).
4. **Local FastMCP** (`AIMode.MCP`): Kết nối 1 chạm với Claude Desktop & Cursor $\to$ [SYSTEM_GUIDE.md §8.3](docs/vi/SYSTEM_GUIDE.md#83-cấu-hình-kết-nối-claude-desktop--cursor).

---

## 📚 Trung Tâm Tài Liệu

| Đối Tượng / Nhu Cầu | Bản Tiếng Việt | Bản Tiếng Anh (Chuẩn Gốc) |
| :--- | :--- | :--- |
| **Kiến Trúc & Chỉ Mục Tài Liệu** | [`docs/vi/README.md`](docs/vi/README.md) | [`docs/README.md`](docs/README.md) |
| **Vận Hành & Xử Lý Sự Cố** | [`docs/vi/SYSTEM_GUIDE.md`](docs/vi/SYSTEM_GUIDE.md) | [`docs/SYSTEM_GUIDE.md`](docs/SYSTEM_GUIDE.md) |
| **Lập Trình Viên & Kỹ Năng PDK** | [`docs/vi/PDK_DEVELOPER_GUIDE.md`](docs/vi/PDK_DEVELOPER_GUIDE.md) | [`docs/PDK_DEVELOPER_GUIDE.md`](docs/PDK_DEVELOPER_GUIDE.md) |
| **Fork, Phát Hành & Cài Đặt** | [`docs/vi/PUBLISH_GUIDE.md`](docs/vi/PUBLISH_GUIDE.md) | [`PUBLISH_GUIDE.md`](PUBLISH_GUIDE.md) |
| **Quy Tắc Quản Trị & Đặc Tả Dự Án** | [`docs/vi/RULE.md`](docs/vi/RULE.md) • [`docs/vi/PROJECT.md`](docs/vi/PROJECT.md) | [`RULE.template.md`](RULE.template.md) • [`PROJECT.md`](PROJECT.md) |
| **Lịch Sử Phát Hành** | [`v2.2`](docs/vi/RELEASE_NOTES_v2.2.md) • [`v2.1`](docs/vi/RELEASE_NOTES_v2.1.md) • [`v2.0`](docs/vi/RELEASE_NOTES_v2.0.md) | [`v2.2 (EN)`](docs/RELEASE_NOTES_v2.2.md) • [`v2.1 (EN)`](docs/RELEASE_NOTES_v2.1.md) • [`v2.0 (EN)`](docs/RELEASE_NOTES_v2.0.md) |
| **Quy Tắc & Giao Thức AI Agent** | *(Tài liệu hệ thống cho Agent — giữ chuẩn gốc)* | [`scripts/AGENTS.md`](scripts/AGENTS.md) • [`SKILLS_REGISTRY.md`](.agents/skills/SKILLS_REGISTRY.md) • [`tool_routing_matrix.md`](.agents/protocols/tool_routing_matrix.md) |

---

## 📂 Cấu Trúc Kho Mã Nguồn

| Đường Dẫn | Vai Trò | Tài Liệu Chi Tiết |
| :--- | :--- | :--- |
| `metadata/` | Kho lưu trữ SSOT: `core/` (Tầng 1), `career_roadmap/` (Tầng 1.5), `portfolio/` (Tầng 2), `applications/` (`active/` & `archived/`). | [metadata/core/AGENTS.md](metadata/core/AGENTS.md) • [metadata/portfolio/AGENTS.md](metadata/portfolio/AGENTS.md) • [metadata/applications/README.vi.md](metadata/applications/README.vi.md) ([EN](metadata/applications/README.md)) |
| `cv/` | Mẫu LaTeX chuẩn Harvard 1 trang có Block Markers (cấm AI chỉnh sửa trực tiếp). | [cv/AGENTS.md](cv/AGENTS.md) |
| `scripts/core/` | 19 module OOP lõi: Stage JWT, Secret Vault, ADK, FastMCP, SafeSSL LLM, CV OCR, SQLite FTS5, Theme Xóm, PDK, Backup, Updater. | [scripts/AGENTS.md](scripts/AGENTS.md) • [docs/vi/PROJECT.md](docs/vi/PROJECT.md) |
| `scripts/ui/` | Giao diện Streamlit phân tách module (`shared.py`, `tab_ssot.py`, `tab_cv_compiler.py`, `tab_interview.py`) + `ui_app.py`. | [scripts/AGENTS.md §3](scripts/AGENTS.md#3-operating-rules-for-scriptsui-streamlit-ui-layer) |
| `.agents/` | 6 kỹ năng PDK cốt lõi, bộ lọc O(1) hồ sơ ứng tuyển, giao thức và 3 quy trình làm việc. | [SKILLS_REGISTRY.md](.agents/skills/SKILLS_REGISTRY.md) • [tool_routing_matrix.md](.agents/protocols/tool_routing_matrix.md) |
| `packaging/` & `.github/` | Đóng gói PyInstaller `--onedir`, bộ cài Windows Inno Setup, kiểm toán an ninh cục bộ và CI/CD phát hành đa nền tảng. | [docs/vi/PUBLISH_GUIDE.md Bước 6](docs/vi/PUBLISH_GUIDE.md#bước-6-pipeline-phát-hành-đa-nền-tảng-tự-động-v223) |
| `tests/` | **175 bài kiểm thử tự động trên 16 module** (Core, Integration, UI Smoke/AppTest, Red Team `RT-01`–`RT-16`, Zero-Leakage). | [docs/vi/SYSTEM_GUIDE.md §11](docs/vi/SYSTEM_GUIDE.md#11-bộ-kiểm-thử-đơn-vị--xác-minh-trước-phát-hành) |

> 📖 **Xem cây thư mục chi tiết đầy đủ từng tệp**: [docs/vi/RULE.md §2 — Cấu Trúc Thư Mục Chuẩn](docs/vi/RULE.md#2-cấu-trúc-thư-mục-chuẩn) ([EN](RULE.template.md#2-canonical-directory-structure)).

---

## 🧪 Kiểm Định & Rào Chắn Bảo Mật

```bash
python3 scripts/validate_ssot.py && python3 scripts/validate_cv_rules.py  # Kiểm định SSOT & quy tắc CV
python3 -m unittest discover tests/ -v                                    # Toàn bộ 175 kiểm thử (16 module)
python3 -m unittest tests/test_security_leakage.py -v                     # Rào chắn Zero-Leakage (PII/path/secret)
python3 launcher.py --smoke-test                                          # Kiểm thử khói độc lập
```

> 📖 **Chi tiết 16 module kiểm thử & quy trình kiểm toán gói đóng gói**: [docs/vi/SYSTEM_GUIDE.md §11](docs/vi/SYSTEM_GUIDE.md#11-bộ-kiểm-thử-đơn-vị--xác-minh-trước-phát-hành).

---

## 🙏 Tri Ân & Giấy Phép

- **Tri ân**: Chân thành cảm ơn **CLO-Sơn** cùng cộng đồng **Xóm Data** đã thiết kế và chia sẻ miễn phí mẫu **"theme cho xóm"** (CV & Interview Tracker) — nền tảng phân tích trực tiếp cho module **Multi-JD Campaign Analytics** trong CareerOS (kho mã nguồn chỉ kế thừa cấu trúc phân tích và bộ từ vựng, không chứa dữ liệu cá nhân hay CV mẫu của tác giả).
- **Giấy phép**: Phát hành dưới giấy phép **MIT License** (khai báo tại [`pyproject.toml`](pyproject.toml)). Đóng góp mã nguồn và báo lỗi vui lòng mở Issue hoặc Pull Request trên GitHub.
