# 🚀 GHI CHÚ PHÁT HÀNH: Kiến Trúc CareerOS v2.0.0
<!-- Ghi Chú Phát Hành Chính Thức Cho CareerOS v2.0.0 -->

> 🌐 **Ngôn ngữ**: [English](../RELEASE_NOTES_v2.0.md) | **Tiếng Việt**
> **Điều hướng**: [← Trung Tâm Tài Liệu](README.md) • [Ghi Chú v2.2](RELEASE_NOTES_v2.2.md) • [Ghi Chú v2.1](RELEASE_NOTES_v2.1.md) • [Cẩm Nang Vận Hành](SYSTEM_GUIDE.md)

**CareerOS Kiến Trúc v2.0.0** đánh dấu bước chuyển căn bản từ tương tác LLM hướng-prompt tự do sang hệ điều hành sự nghiệp **DSPy Program-Centric** tách rời và được kiểm chứng toán học.

---

## 🌟 Điểm Mới Trong v2.0.0

### 1. 🤖 Động Cơ Tương Tác DSPy ReAct & 5 Mẫu Phản Hồi Chuẩn Hóa
- **Vòng Lặp ReAct (`scripts/react_update_engine.py`)**: Tiếp nhận thành tựu mới qua chuỗi suy luận `Thought` $\to$ `Action` $\to$ `Observation` $\to$ `Final Answer`.
- **5 Mẫu Phản Hồi Chuẩn Hóa (`canned_responses`)**:
  - `CANNED_EXP_CONFIRMATION`: Kinh nghiệm STAR với số liệu đã neo.
  - `CANNED_PROJ_CONFIRMATION`: Dự án kỹ thuật kèm xác thực URL kho mã nguồn.
  - `CANNED_CRED_CONFIRMATION`: Chứng chỉ với cổng chống ảo giác.
  - `CANNED_CORE_CONFIRMATION`: Đồng bộ 2 chiều giữa `profile.md` và `GROUND_TRUTH.md`.
  - `CANNED_ROADMAP_LIA_CONFIRMATION`: Đánh giá 5 trục năng lực LIA và OKRs quý.

### 2. 🛡️ Bộ Chuyển Đổi LaTeX Tất Định & Cấm Sửa Trực Tiếp `.tex`
- **`LaTeXSafeAdapter` (`scripts/tailor_pipeline.py`)**: Tự động thoát ký tự đặc biệt LaTeX (`%`, `&`, `$`, `#`, `_`, `{`, `}`) mà vẫn giữ nguyên định dạng in đậm có chủ đích.
- **Tùy Biến Qua Payload**: AI chỉ xuất `tailored_payload.json`, loại bỏ 100% lỗi biên dịch cú pháp LaTeX.

### 3. 🎯 Bộ Sentinel Tự Động & Đo Độ Phủ Từ Khóa ATS
- **`validate_ssot.py`**: Quét toàn bộ tệp dự án, kiểm định $\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$ và xuất mã lỗi JSON có cấu trúc (`--json-errors`).
- **`validate_cv_rules.py`**: Kiểm tra YAML Frontmatter và trích xuất văn bản từ PDF bằng Poppler `pdftotext` để đo tỷ lệ khớp từ khóa ATS.

### 4. ⚡ Khởi Tạo Một Chạm & GitHub Actions CI
- **`bootstrap.py`**: Khởi tạo toàn bộ kho lưu trữ từ 14 tệp template trong 1 lệnh (`python3 scripts/bootstrap.py --dry-run`).
- **GitHub Actions CI (`.github/workflows/ci.yml`)** & **Pre-commit Guardrails (`.pre-commit-config.yaml`)**.

### 5. 🌐 Công Cụ Trích Xuất JD Web 1 Chạm (`one_click_tailor.py`)
- Lấy cảm hứng từ `markdownload`: tự động lọc DOM sạch (`WebToMarkdownExtractor`), giải mã Ma trận 4 phần, chọn lọc bullet từ portfolio và biên dịch PDF Harvard 1 trang chỉ bằng thư viện chuẩn Python.
