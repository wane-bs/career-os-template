# OPERATING MANUAL & TROUBLESHOOTING GUIDE
<!-- Detailed Operational Workflows & Page Overflow Guide -->

## 1. Career Tracking & Roadmap Evaluation Loop (LIA Framework)

1. **Input Ingestion**: Record academic grades, newly awarded certifications, or completed internships in `metadata/portfolio/`.
2. **Gap Analysis**: Compare verified skills with the 5-axis benchmark in `metadata/career_roadmap/skills_development_matrix.md`.
3. **Roadmap Recalculation**: Adjust 5-stage milestones in `five_stages_blueprint.md` and set OKRs in `gap_analysis_and_action_plan.md`.
4. **Downstream Sync**: Update `profile.md` and `skills.md`. Run `python3 scripts/validate_ssot.py`.

---

## 2. JD Decoding & CV Tailoring Loop (4-Part Matrix)

1. **JD Breakdown**: Deconstruct the target Job Description into Hard Skills, Functional Domain, Soft Skills/Leadership, and Target Deliverables.
2. **Evidence Selection**: Map JD requirements to verified experiences and projects in `metadata/portfolio/` using Harvard action-verbs.
3. **LaTeX CV Customization**: Scaffold a dedicated `.tex` file in `cv/`, apply the high-density geometry, and craft a 3–4 line summary.
4. **Sentinel Verification**: Compile using `python3 scripts/compile_cv.py` and ensure `Pages == 1`.

---

## 3. Harvard 1-Page Resume Geometry & Overflow Guide

### Harvard High-Density Geometry
```latex
\addtolength{\oddsidemargin}{-0.65in}
\addtolength{\evensidemargin}{-0.65in}
\addtolength{\textwidth}{1.3in}
\addtolength{\topmargin}{-.85in}
\addtolength{\textheight}{1.75in}
\setlength{\footskip}{4pt}
\linespread{0.96}\selectfont
```

### 7-Step Overflow Escalation Protocol
When content spills onto Page 2:
1. **Margins**: Confirm topmargin is `-.85in` and textheight is `1.75in`.
2. **List Spacing**: Set `itemsep=-2pt` or `-3pt`, `topsep=0pt`, `parsep=0pt`.
3. **Heading Spacing**: Add `\vspace{-8pt}` after `\end{center}`.
4. **Section Spacing**: Adjust `\titleformat{\section}` with `\vspace{-7pt}` and `\vspace{-4pt}`.
5. **Font Scope**: Wrap bullet point blocks in `\small{...}`.
6. **Orphan Lines**: Rephrase trailing 1–3 word lines to pull them onto the preceding line.
7. **Dynamic Tables**: Replace fixed `p{5in}` widths with `\begin{tabularx}{\linewidth}{@{}L{0.75\linewidth} R{0.25\linewidth}@{}}`.

---

## 4. DSPy ReAct Interaction & Canned Responses Guide (Architecture v2.0)

### 4.1 Bảng Tra Cứu Nhanh Mã Phản Hồi Tự Động (Canned Responses)
Khi cập nhật thông tin qua ReAct Engine (`scripts/react_update_engine.py`), các mẫu phản hồi được phát ra theo bảng mã sau:

| Mã Giao Thức (Code) | Loại Dữ Liệu | Thư Mục Đích | Sentinel Kiểm Định |
| :--- | :--- | :--- | :--- |
| **`CANNED_EXP_CONFIRMATION`** | Kinh nghiệm làm việc mới | `metadata/portfolio/experiences/` | `scripts/validate_ssot.py` |
| **`CANNED_PROJ_CONFIRMATION`** | Dự án kỹ thuật / mã nguồn | `metadata/portfolio/projects/` | `scripts/validate_cv_rules.py` |
| **`CANNED_CRED_CONFIRMATION`** | Chứng chỉ / bằng cấp | `metadata/portfolio/credentials/` | `scripts/validate_ssot.py` |
| **`CANNED_CORE_CONFIRMATION`** | Điểm GPA / Học vị / Liên hệ | `metadata/core/` | `scripts/validate_ssot.py` (2-way sync) |
| **`CANNED_ROADMAP_LIA_CONFIRMATION`** | Benchmark 5 trục LIA & OKRs | `metadata/career_roadmap/` | Git Tagging Sentinel |

### 4.2 Xử Lý Các Mã Lỗi Thường Gặp Của ReAct Evaluator
- **`ERR_HALLUCINATED_NUMERIC`**: Xuất hiện khi một bullet point trong `tailored_payload.json` chứa con số chưa được khai báo trong `verified_numbers` của tệp YAML gốc.
  - *Cách khắc phục*: Bổ sung con số đó vào danh sách `verified_numbers` trong YAML Frontmatter của entity tương ứng, hoặc sửa lại bullet point để khớp với dữ liệu đã chứng thực.
- **`ERR_RULE_OVERLENGTH`**: Một bullet point vượt quá ngưỡng 160 ký tự.
  - *Cách khắc phục*: Rút gọn bớt từ đệm, giữ cấu trúc `[Động từ hành động mạnh] + [Nhiệm vụ] + [Kết quả định lượng]`.
- **`ERR_SSOT_MISSING_ENTITY`**: ID thực thể được chọn không tồn tại trong `metadata/portfolio/`.
  - *Cách khắc phục*: Kiểm tra lại mã `id` trong Frontmatter của tệp markdown trong `metadata/portfolio/`.

---

## 5. One-Click Web JD Extraction & Automated Compilation Pipeline (`one_click_tailor.py`)

### 5.1 Kiến Trúc Luồng Bóc Tách Tự Động
Lấy cảm hứng từ cơ chế của [`markdownload`](https://github.com/deathau/markdownload), CareerOS cung cấp công cụ tự hành tất định kết nối toàn bộ 4 giai đoạn ứng tuyển trong **1 thao tác duy nhất**:

```
Job URL / HTML  ──>  WebToMarkdownExtractor  ──>  jd.md (Clean Markdown)
                             │
                             ▼
                     JDMatrixDecoder         ──>  context.md (4-Part Matrix)
                             │
                             ▼
                     PortfolioRanker         ──>  tailored_payload.json
                             │
                             ▼
                     compile_cv.py           ──>  dist/pdf/*.pdf (1-Page Certified)
```

### 5.2 Bảng Tra Cứu Tham Số Dòng Lệnh (CLI Options)

| Tham Số | Kiểu Dữ Liệu | Mặc Định | Mô Tả Chức Năng |
| :--- | :--- | :--- | :--- |
| `--url` | Chuỗi (URL) | `None` | Đường dẫn trang web tuyển dụng (LinkedIn, Greenhouse, Lever, VietnamWorks...) |
| `--file` | Đường dẫn | `None` | Đường dẫn tới tệp HTML hoặc văn bản thô cục bộ chứa JD |
| `--company` | Chuỗi | `"TargetCompany"` | Tên công ty ứng tuyển |
| `--role` | Chuỗi | `"Quantitative_Analyst"` | Tên vị trí ứng tuyển mục tiêu |
| `--skip-compile` | Cờ (Flag) | `False` | Bỏ qua bước biên dịch LaTeX PDF (chỉ trích xuất Markdown và tạo payload) |
| `--self-test` | Cờ (Flag) | `False` | Chạy bộ kiểm thử đơn vị nội bộ cho bộ trích xuất DOM |
| `--mock-e2e` | Cờ (Flag) | `False` | Chạy kịch bản mô phỏng toàn trình E2E trên dữ liệu mẫu |

### 5.3 Ví Dụ Lệnh Thực Thi Mẫu
```bash
# 1. Trích xuất trực tiếp từ URL tuyển dụng
python3 scripts/one_click_tailor.py \
  --url "https://careers.company.com/job/12345" \
  --company "Citadel" \
  --role "Quantitative_Analyst"

# 2. Hoặc nạp từ tệp HTML đã lưu
python3 scripts/one_click_tailor.py \
  --file "dist/job_posting.html" \
  --company "Point72" \
  --role "Senior_Quantitative_Analyst"
```
