<div align="center">

# 🚀 CareerOS: Personal Career Operating System
### *Harvard Single-Page CV Engine & DSPy Program-Centric Career Ingestion Framework*

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![TeX Live](https://img.shields.io/badge/TeX_Live-2024-green.svg?logo=latex&logoColor=white)](https://www.tug.org/texlive/)
[![Build & Sentinels](https://img.shields.io/badge/sentinels-passing-brightgreen.svg?logo=github-actions&logoColor=white)](.github/workflows/ci.yml)
[![Architecture](https://img.shields.io/badge/architecture-DSPy_v2.0-orange.svg)](https://github.com/stanfordnlp/dspy)
[![Integrity](https://img.shields.io/badge/SSOT-Zero--Hallucination-purple.svg)](metadata/core/GROUND_TRUTH.template.md)
[![Page Strictness](https://img.shields.io/badge/Harvard_Layout-Strictly_1--Page-red.svg)](cv/Harvard_Master_Resume.template.tex)
[![License](https://img.shields.io/badge/license-MIT-informational.svg)](LICENSE)

<p align="center">
  <b>CareerOS</b> is an open-source, production-grade career infrastructure for ambitious software engineers, quantitative analysts, and finance professionals.<br/>
  It decouples empirical career proofs from presentation channels, enforces automated mathematical sentinels, and transforms unstructured career achievements into Harvard-standard resumes.
</p>

[Quick Start](#-quick-start) • [System Architecture](#-system-architecture) • [DSPy ReAct Engine](#-dspy-react-interactive-engine) • [Key Features](#-key-features) • [Directory Tree](#-canonical-directory-tree) • [Publish Guide](PUBLISH_GUIDE.md)

---

</div>

## 🌟 Architectural Paradigm: Prompt-Centric vs. DSPy Program-Centric

CareerOS v2.0 eliminates prompt drift and LaTeX syntax corruption by implementing a **4-Layer Decoupled Architecture**:

$$\text{SSOT Storage (YAML/MD)} \xrightarrow{\text{Declarative Signatures}} \text{Reasoning Engine (JSON Payload)} \xrightarrow{\text{Assertions and Sentinels}} \text{Deterministic Adapter (LaTeX/PDF)}$$

| Tầng Kiến Trúc | Hiện Trạng Prompt-Centric (v1.0) | Đột Phá DSPy Program-Centric (v2.0) | Lợi Ích Cốt Lõi |
| :--- | :--- | :--- | :--- |
| **Data Contract** | Văn bản Markdown tự do, thiếu trường dữ liệu | **YAML Frontmatter** với `id`, `verified_numbers`, `bullet_pool` | Dữ liệu có cấu trúc, chống ảo giác 100% |
| **Serialization** | AI chỉnh sửa trực tiếp mã nguồn `.tex` | **`LaTeXSafeAdapter`** & `tailored_payload.json` | 0% lỗi biên dịch ký tự đặc biệt (`%`, `&`, `_`) |
| **Verification** | Chạy kiểm tra tĩnh ở bước cuối | **Closed-Loop Assertions** ($\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$) | Tự động báo mã lỗi có cấu trúc để AI refine |
| **Interactive UX** | Trả lời tự do không đồng nhất | **Khung ReAct** + 5 Bộ **Canned Response Protocols** | Phản hồi chuyên nghiệp, luôn trích dẫn số liệu |

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph Tier1["Tầng 1: SSOT Data Layer (YAML Frontmatter)"]
        GT["GROUND_TRUTH.template.md<br/><i>Canonical Constants</i>"]
        PROF["profile.template.md<br/><i>GPA, Degree, Email</i>"]
        PORT["metadata/portfolio/<br/><i>STAR Experiences & Projects</i>"]
    end

    subgraph Tier2["Tầng 2: DSPy ReAct Engine & Reasoning"]
        USER["User Update / JD Matrix"] --> REACT["ReAct Engine (scripts/react_update_engine.py)<br/>Thought ➔ Action ➔ Observation"]
        PORT & GT & PROF -.-> REACT
        REACT --> PAYLOAD["tailored_payload.json<br/><i>Zero Direct LaTeX Edit</i>"]
    end

    subgraph Tier3["Tầng 3: Deterministic Sentinels & Assertions"]
        SSOT_AUDIT["validate_ssot.py<br/><i>394+ Assertions Verified</i>"]
        RULE_AUDIT["validate_cv_rules.py<br/><i>YAML Schema & Links</i>"]
        ATS_AUDIT["Poppler pdftotext<br/><i>ATS Keyword Match (100%)</i>"]
    end

    subgraph Tier4["Tầng 4: Presentation & LaTeX Compiler"]
        ADAPTER["LaTeXSafeAdapter<br/><i>Auto-Escape % & $ # _</i>"]
        TEX["cv/Harvard_Master_Resume.template.tex<br/><i>Block Markers Layout</i>"]
        COMPILER["scripts/compile_cv.py<br/><i>Multi-pass pdflatex + pdfinfo</i>"]
        PDF["dist/pdf/*.pdf<br/><i>Harvard 1-Page Certified</i>"]
    end

    PAYLOAD --> ADAPTER
    ADAPTER --> TEX --> COMPILER --> PDF
    PDF --> ATS_AUDIT
    PDF --> SSOT_AUDIT & RULE_AUDIT
```

---

## 🤖 DSPy ReAct Interactive Engine

Khi người dùng cập nhật kinh nghiệm, dự án, chứng chỉ hoặc điểm GPA mới, CareerOS kích hoạt chu trình **ReAct (Reasoning + Action)** 4 bước khép kín:

```mermaid
sequenceDiagram
    autonumber
    actor Candidate as Candidate
    participant Engine as ReAct Engine (DSPy)
    participant Sentinel as Automated Sentinels
    participant Protocol as Canned Response Protocol

    Candidate->>Engine: "Tôi vừa hoàn thành dự án tối ưu hóa danh mục bằng Python, giảm 35% độ trễ và xử lý 200,000 dòng dữ liệu."
    Note over Engine: [Step 1: THOUGHT]<br/>Phân loại INTENT_UPDATE_PROJECT<br/>Trích xuất verified_numbers: ['35%', '200,000']
    Engine->>Sentinel: [Step 2: ACTION]<br/>Kiểm tra tính hợp lệ liên kết & schema YAML
    Sentinel-->>Engine: [Step 3: OBSERVATION]<br/>Exit code 0 | 0 vi phạm SSOT
    Note over Engine: [Step 4: REFINE / VERIFY]<br/>Xác nhận Nums(Input) ⊆ Nums(SSOT)
    Engine->>Protocol: Áp dụng CANNED_PROJ_CONFIRMATION
    Protocol-->>Candidate: Phản hồi chuẩn hóa với số liệu đã neo, kiến trúc STAR & link tệp
```

### 5 Bộ Mẫu Trả Lời Tự Động Chuẩn Hóa (`canned_responses`):
1. **`CANNED_EXP_CONFIRMATION`**: Xác nhận kinh nghiệm làm việc, số liệu định lượng, gạch đầu dòng Harvard XYZ.
2. **`CANNED_PROJ_CONFIRMATION`**: Xác nhận dự án kỹ thuật, repo URL, tech stack, và sơ đồ luồng dữ liệu.
3. **`CANNED_CRED_CONFIRMATION`**: Xác nhận chứng chỉ, URL kiểm định, cam kết không vi phạm danh mục chứng chỉ cấm.
4. **`CANNED_CORE_CONFIRMATION`**: Bảng đối soát đồng bộ 2 chiều giữa `profile.md` và `GROUND_TRUTH.md`.
5. **`CANNED_ROADMAP_LIA_CONFIRMATION`**: Báo cáo phân tích 5 trục năng lực LIA, OKRs quý và gắn thẻ Git bất biến `applied/...`.

---

## ⚡ Quick Start

### 1. Cài đặt Môi trường
- **Python**: Version 3.10 trở lên.
- **TeX Live & Poppler**:
  ```bash
  # Ubuntu / Debian
  sudo apt-get update && sudo apt-get install -y texlive-latex-base texlive-latex-extra poppler-utils
  
  # macOS
  brew install --cask mactex-no-gui && brew install poppler
  ```

### 2. Khởi Tạo Repository Trong 1 Câu Lệnh (`bootstrap.py`)
Khởi tạo và cá nhân hóa toàn bộ kho lưu trữ từ các tệp template:
```bash
python3 scripts/bootstrap.py \
  --name "Jane Doe" \
  --email "jane.doe@alumni.edu" \
  --phone "+1 (555) 019-2834" \
  --role "Quantitative Analyst" \
  --university "Columbia University" \
  --gpa "3.85 / 4.0"
```

### 3. Kiểm Định Hệ Thống & Biên Dịch Master CV
```bash
# 1. Chạy bộ kiểm định SSOT và rà soát số liệu
python3 scripts/validate_ssot.py

# 2. Kiểm định liên kết dự án và đo độ phủ từ khóa ATS
python3 scripts/validate_cv_rules.py

# 3. Biên dịch CV Harvard nghiêm ngặt 1 trang
python3 scripts/compile_cv.py Harvard_Master_Resume.tex
```

### 4. Tùy Biến CV Cho Từng Vị Trí Tuyển Dụng (One-Pass Payload Compilation)
```bash
python3 scripts/compile_cv.py \
  --payload metadata/applications/active/sample_role/tailored_payload.json \
  --output-name Jane_Doe_TargetRole
```

### 5. Tự Động Hóa Toàn Bộ Luồng Từ URL Tuyển Dụng ➔ CV 1 Trang (`one_click_tailor.py`)
Lấy cảm hứng từ cơ chế bóc tách DOM sạch của [`markdownload`](https://github.com/deathau/markdownload), CareerOS hỗ trợ trích xuất JD trực tiếp từ liên kết web hoặc tệp HTML, tự động lập Ma trận 4 phần, tối ưu bullet points từ kho SSOT và xuất bản PDF đạt chuẩn Harvard trong **1 câu lệnh duy nhất**:
```bash
# Trích xuất trực tiếp từ URL tuyển dụng (LinkedIn, Greenhouse, Lever, VietnamWorks...)
python3 scripts/one_click_tailor.py \
  --url "https://careers.company.com/job/12345" \
  --company "Citadel" \
  --role "Quantitative_Analyst"

# Hoặc từ tệp HTML / văn bản JD đã lưu sẵn
python3 scripts/one_click_tailor.py \
  --file "dist/raw_jd.html" \
  --company "Point72" \
  --role "Senior_Quantitative_Analyst"
```

---

## 📂 Canonical Directory Tree

```
career-os/
├── README.md                          # Trưng bày kiến trúc & hướng dẫn GitHub
├── PUBLISH_GUIDE.md                   # Hướng dẫn fork & phát hành kho độc lập
├── RULE.template.md                   # Quy chuẩn kiến trúc & rào chắn SSOT
├── .pre-commit-config.yaml            # Pre-commit hook ngăn ngừa commit lỗi
├── .github/workflows/ci.yml           # GitHub Actions CI kiểm thử tự động
├── .agents/                           # Giao thức dành cho AI Agent
│   ├── hooks/applications_filter.json # Bộ lọc O(1) bỏ qua hồ sơ không active
│   ├── protocols/                     # Thư viện giao thức chuẩn hóa
│   │   ├── canned_responses.md        # 5 Mẫu trả lời tự động chuẩn hóa
│   │   ├── canned_responses.json      # Schema nạp động cho script Python
│   │   └── tool_routing_matrix.md     # Ma trận điều phối kỹ năng & MCP
│   └── workflows/
│       ├── career_tracking_workflow.md        # Lộ trình LIA & Git Tagging
│       ├── cv_tailor_workflow.md              # Quy trình tùy biến CV qua payload
│       └── information_update_react_workflow.md # Chu trình ReAct DSPy 4 bước
├── metadata/                          # Tầng Lưu Trữ SSOT
│   ├── core/                          # Tầng 1: Ground Truth, Profile, Skills
│   ├── career_roadmap/                # Tầng 1.5: 5-Stage Blueprint & OKRs
│   ├── portfolio/                     # Tầng 2: STAR Experiences, Projects, Credentials
│   └── applications/                  # Tầng 3: active/ và archived/
├── cv/                                # Tầng Xuất Bản LaTeX
│   ├── Harvard_Master_Resume.template.tex # Harvard 1-page template kèm Block Markers
│   └── AGENTS.md                      # Rào chắn cấm AI sửa trực tiếp .tex
├── docs/                              # Trung Tâm Tài Liệu
│   ├── README.md                      # Sổ tay kiến trúc & luồng vận hành
│   ├── SYSTEM_GUIDE.md                # Cẩm nang xử lý tràn trang & mã lỗi
│   └── RELEASE_NOTES_v2.0.md          # Bản ghi chú phát hành phiên bản 2.0
└── scripts/                           # Bộ Công Cụ Tất Định (Zero-Dependency)
    ├── bootstrap.py                   # One-Click repository initializer
    ├── react_update_engine.py         # DSPy ReAct interaction engine
    ├── tailor_pipeline.py             # LaTeXSafeAdapter & Guardrail Evaluator
    ├── compile_cv.py                  # Compiler với Page Count Sentinel
    ├── validate_ssot.py               # SSOT & Numerical Veracity Auditor
    └── validate_cv_rules.py           # Resume Rules & ATS Keyword Matcher
```

---

## 📄 License & Contributing

Phát hành dưới giấy phép [MIT License](LICENSE). Đóng góp mã nguồn và báo lỗi vui lòng mở Issue hoặc Pull Request trên GitHub repository của bạn.
