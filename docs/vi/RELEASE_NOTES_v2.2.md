# 🚀 GHI CHÚ PHÁT HÀNH: Kiến Trúc CareerOS v2.2 (v2.2.0 – v2.2.3)
<!-- Ghi Chú Phát Hành Chính Thức Cho Chuỗi Phiên Bản CareerOS v2.2.x -->

> 🌐 **Ngôn ngữ**: [English](../RELEASE_NOTES_v2.2.md) | **Tiếng Việt**
> **Điều hướng**: [← Trung Tâm Tài Liệu](README.md) • [Cẩm Nang Vận Hành](SYSTEM_GUIDE.md) • [Sổ Tay PDK](PDK_DEVELOPER_GUIDE.md) • [Ghi Chú v2.1](RELEASE_NOTES_v2.1.md) • [Ghi Chú v2.0](RELEASE_NOTES_v2.0.md)

**CareerOS v2.2.x** (mới nhất: **v2.2.3**) gia cố bảo mật tầng lõi, mở rộng khả năng chịu lỗi AI đa nhà cung cấp, bổ sung đọc OCR CV chuẩn Harvard, tích hợp Phân tích Chiến dịch Đa JD (Động cơ Theme Xóm) trên SQLite FTS5 và vá triệt để 16 phát hiện bảo mật Red Team (`RT-01` đến `RT-16`) được kiểm chứng bởi **175 bài kiểm thử tự động**.

---

## 📌 Tóm Tắt Chuỗi Phiên Bản

| Phiên Bản | Trọng Tâm | Điểm Nổi Bật |
| :--- | :--- | :--- |
| **`v2.2.3`** | Gia Cố Bảo Mật Red Team (Đợt 1–4) | Vá toàn bộ 16 lỗi Red Team (`RT-01`–`RT-16`) về SSRF, thoát ký tự LaTeX/URL, cô lập payload/stdout, an toàn YAML, regex PDK, cắt tỉa snapshot và cập nhật xuyên ổ đĩa; mở rộng bộ test lên **175 tests trên 16 module**. |
| **`v2.2.2`** | Ổn Định Widget UI | Bảo toàn khóa widget ổn định của Prompt Bridge cho Streamlit `AppTest` đồng thời cô lập bộ nhớ đệm theo từng hồ sơ ứng tuyển. |
| **`v2.2.1`** | Đa Hồ Sơ & Gia Cố Sentinel | Cô lập khóa widget theo hồ sơ/ứng dụng, đồng bộ đường dẫn workspace đa hồ sơ và siết chặt quy tắc Sentinel kiểm định JD. |
| **`v2.2.0`** | SafeSSL, Dự Phòng OpenAI & CV OCR | Bổ sung `llm_client.py` (SafeSSL với `certifi` + dự phòng tương thích OpenAI), `cv_ocr_parser.py` (OCR CV Harvard & trích xuất cấu trúc) và sửa lỗi đồng bộ trạng thái widget Streamlit. |

---

## 🌟 Các Năng Lực Nổi Bật Trong v2.2.x

### 1. Gia Cố Bảo Mật — Vá 16 Phát Hiện Red Team (`v2.2.3`)
- **Chống SSRF & Cô Lập Mạng**: Siết chặt kiểm tra URL ngoại tuyến và xác thực chứng chỉ TLS qua `certifi`.
- **Thoát Ký Tự LaTeX & URL**: Tăng cường `LaTeXSafeAdapter` chống tiêm mã qua ký tự đặc biệt và URL dị dạng.
- **Cô Lập Stdout & Payload**: Cưỡng chế sạch kênh `stdio` JSON-RPC trong `mcp_server.py` và cô lập đầu ra biên dịch.
- **An Toàn Sao Lưu & Cập Nhật**: Gia cố cắt tỉa bản khôi phục, chống Zip-Slip (`backup_manager.py`) và xử lý staging xuyên ổ đĩa (`updater.py`).
- **Cổng Kiểm Thử Hồi Quy**: Bổ sung `tests/test_red_team_rt01_to_rt16.py` (19 bài test hồi quy bảo mật chuyên biệt).

### 2. Multi-Provider LLM Client & Harvard CV OCR (`v2.2.0`)
- **`scripts/core/llm_client.py`**: Client SafeSSL hợp nhất hỗ trợ Gemini và dự phòng tương thích OpenAI, tự động lấy khóa từ `CompliantSecretVault`.
- **`scripts/core/cv_ocr_parser.py`**: Trích xuất kinh nghiệm, dự án, học vấn và số liệu từ CV chuẩn Harvard sẵn có thành bản nháp Markdown/YAML tương thích SSOT (`tests/test_cv_ocr_parser.py`).

### 3. Động Cơ SQLite FTS5 & Phân Tích Chiến Dịch Đa JD (Theme Xóm)
- **`scripts/core/database.py`**: Cơ sở dữ liệu SQLite WAL + FTS5 BM25 gồm 18 bảng ưu tiên bảo mật, kèm nhật ký kiểm toán nối chuỗi băm và cô lập đa hồ sơ.
- **`scripts/core/campaign_tracker.py`**: Lịch sử nâng cấp hồ sơ (`record_profile_upgrade`), phát hiện CV lỗi thời (`detect_stale_applications`), Cockpit SLA tuần, phễu 4 vòng, ROI từ khóa và xuất/nhập CSV chống formula injection.
- **Tích Hợp PDK CLI**: Xem thống kê chỉ-đọc qua `python3 launcher.py --pdk campaign-stats [--json]` và đo hiệu năng qua `python3 scripts/benchmark_suite.py --longitudinal`.

### 4. Kỹ Năng PDK Mở Rộng & Động Cơ Văn Phong Tự Nhiên
- **6 Kỹ Năng Cốt Lõi** tại `.agents/skills/`: `cv-ssot`, `job-application-architect`, `cv-generator`, `core-planning`, `copywriting`, và `human-writing`.
- **`scripts/core/human_writer.py`**: Loại bỏ văn phong máy móc (AI-tell) nhưng giữ nguyên 100% số liệu định lượng SSOT.
- **Chế Độ Launcher Thứ 5 (`--pdk`)**: Quản lý kỹ năng (`list`, `create-skill`, `validate-skill`, `info`, `export-mcp-config`, `campaign-stats`) trực tiếp từ `launcher.py --pdk`.

---

## 🧪 Chuẩn Kiểm Định (`v2.2.3`)

```bash
# Toàn bộ 175 kiểm thử trên 16 module
python3 -m unittest discover tests/ -v

# Kiểm toán bảo mật & Zero-Leakage
python3 -m unittest tests/test_security_leakage.py -v

# Cổng kiểm thử hồi quy Red Team RT-01..RT-16
python3 -m unittest tests/test_red_team_rt01_to_rt16.py -v

# Kiểm thử khói độc lập
python3 launcher.py --smoke-test
```
