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

[Quick Start](#-quick-start) • [Interactive UI](#-streamlit-interactive-ui-daily-driver) • [Standalone Releases](#-standalone-desktop-app--cross-platform-releases-v21) • [System Architecture](#-system-architecture) • [DSPy ReAct Engine](#-dspy-react-interactive-engine) • [Key Features](#-key-features) • [Directory Tree](#-canonical-directory-tree) • [Publish Guide](PUBLISH_GUIDE.md)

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
        PORT["metadata/portfolio/<br/><i>STAR Experiences and Projects</i>"]
    end

    subgraph Tier2["Tầng 2: DSPy ReAct Engine and Reasoning"]
        USER["User Update / JD Matrix"] --> REACT["ReAct Engine (scripts/react_update_engine.py)<br/>Thought &rarr; Action &rarr; Observation"]
        PORT -.-> REACT
        GT -.-> REACT
        PROF -.-> REACT
        REACT --> PAYLOAD["tailored_payload.json<br/><i>Zero Direct LaTeX Edit</i>"]
    end

    subgraph Tier3["Tầng 3: Deterministic Sentinels and Assertions"]
        SSOT_AUDIT["validate_ssot.py<br/><i>394+ Assertions Verified</i>"]
        RULE_AUDIT["validate_cv_rules.py<br/><i>YAML Schema and Links</i>"]
        ATS_AUDIT["Poppler pdftotext<br/><i>ATS Keyword Match (100%)</i>"]
    end

    subgraph Tier4["Tầng 4: Presentation and LaTeX Compiler"]
        ADAPTER["LaTeXSafeAdapter<br/><i>Auto-Escape LaTeX Special Characters</i>"]
        TEX["cv/Harvard_Master_Resume.template.tex<br/><i>Block Markers Layout</i>"]
        COMPILER["scripts/compile_cv.py<br/><i>Multi-pass pdflatex + pdfinfo</i>"]
        PDF["dist/pdf/*.pdf<br/><i>Harvard 1-Page Certified</i>"]
    end

    PAYLOAD --> ADAPTER
    ADAPTER --> TEX
    TEX --> COMPILER
    COMPILER --> PDF
    PDF --> ATS_AUDIT
    PDF --> SSOT_AUDIT
    PDF --> RULE_AUDIT
```

---

## 🤖 DSPy ReAct Interactive Engine

Khi người dùng cập nhật kinh nghiệm, dự án, chứng chỉ hoặc điểm GPA mới, CareerOS kích hoạt chu trình **ReAct (Reasoning + Action)** 4 bước khép kín:

```mermaid
sequenceDiagram
    autonumber
    actor Candidate as "Candidate"
    participant Engine as "ReAct Engine (DSPy)"
    participant Sentinel as "Automated Sentinels"
    participant Protocol as "Canned Response Protocol"

    Candidate->>Engine: "Yêu cầu cập nhật dự án: tối ưu hóa danh mục bằng Python, giảm 35% độ trễ, xử lý 200,000 dòng"
    Note over Engine: Step 1 (THOUGHT): Phân loại INTENT_UPDATE_PROJECT<br/>Trích xuất verified_numbers: 35%, 200,000
    Engine->>Sentinel: Step 2 (ACTION): Kiểm tra tính hợp lệ liên kết và schema YAML
    Sentinel-->>Engine: Step 3 (OBSERVATION): Exit code 0 (0 vi phạm SSOT)
    Note over Engine: Step 4 (REFINE/VERIFY): Xác nhận Nums(Input) tập con Nums(SSOT)
    Engine->>Protocol: Áp dụng CANNED_PROJ_CONFIRMATION
    Protocol-->>Candidate: Phản hồi chuẩn hóa với số liệu đã neo, kiến trúc STAR và link tệp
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
  --email "jane.doe@example.com" \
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

## 🖥️ Streamlit Interactive UI (Daily Driver)

CareerOS cung cấp giao diện web trực quan, chuyên nghiệp xây dựng bằng Streamlit (`ui_app.py`) phục vụ vận hành hàng ngày (Production / Daily Driver). Giao diện tích hợp toàn bộ quy trình từ quản trị SSOT, biên dịch CV tùy biến đến chuẩn bị phỏng vấn trong 3 không gian làm việc chuyên biệt:

### 1. Khởi chạy Giao diện
```bash
# Cài đặt thư viện phụ thuộc
pip install -r requirements.txt

# Khởi chạy giao diện điều khiển trung tâm
streamlit run ui_app.py
```

### 2. Tổng quan 3 Tab Nghiệp vụ & Luồng Vận Hành (Workflow):

#### 💼 Tab 1: SSOT Manager (`scripts/ui/tab_ssot.py`)
- **Trình soạn thảo Markdown trực tiếp**: Duyệt và chỉnh sửa an toàn các tệp hồ sơ gốc trong `metadata/core/` (Ground Truth, Profile, Skills, Career Philosophy) và `metadata/portfolio/` (Experiences, Projects, Credentials) với cơ chế bảo vệ chống path-traversal (`safe_read_text`, `safe_write_text`).
- **Kiểm định SSOT tức thì**: Nút bấm "Validate SSOT" kích hoạt `scripts/validate_ssot.py` qua tiến trình an toàn, hiển thị thẻ chỉ số và nhật ký kiểm tra mở rộng (363+ assertions).
- **Cập nhật thông minh (ReAct Update Engine)**: Tiếp nhận thành tựu/dự án/kinh nghiệm mới bằng ngôn ngữ tự nhiên, phân loại intent và tự động neo số liệu vào SSOT qua `scripts/react_update_engine.py` (hoạt động ngoại tuyến tất định hoặc kết nối Gemini AI khi có API key).

#### 📄 Tab 2: Auto CV Compiler (`scripts/ui/tab_cv_compiler.py`)
- **Quản lý Hồ sơ Ứng tuyển**: Lựa chọn đợt ứng tuyển đang hoạt động từ `metadata/applications/active/` hoặc tạo mới với chuẩn hóa slug tự động (`company_role`).
- **Nhập liệu Job Description (JD)**: Trình soạn thảo dán và lưu JD trực tiếp vào ngữ cảnh đợt tuyển dụng.
- **Pipeline Biên dịch 3 Bước (1-Click Pipeline hoặc từng bước)**:
  - *Bước 1 (Tailor)*: Gọi `scripts/one_click_tailor.py` phân tích ma trận 4 phần, trích xuất từ khóa ATS và chọn lọc bullet points tối ưu.
  - *Bước 2 (Validate)*: Gọi `scripts/validate_cv_rules.py` kiểm định liên kết repo và schema YAML frontmatter.
  - *Bước 3 (Compile PDF)*: Tự động kiểm tra trình biên dịch LaTeX (`pdflatex` / `xelatex`), biên dịch qua `scripts/compile_cv.py` với rào chắn trang đơn nghiêm ngặt (Harvard 1-Page Certified).
- **Tải tệp PDF Xuất phẩm**: Nút tải trực tiếp file PDF hoàn thiện ngay khi biên dịch thành công.

#### 🎯 Tab 3: Interview Prep (`scripts/ui/tab_interview.py`)
- **Phân tích Ngữ cảnh Vị trí**: Tự động đọc và hiển thị tóm tắt `context.md` cùng các điểm nhấn kỹ năng, dự án và số liệu định lượng trích xuất từ `tailored_payload.json`.
- **Bộ Sinh Khung Câu hỏi Phỏng vấn Chiến lược**:
  - *STAR Behavioral Questions*: Câu hỏi hành vi chuyên sâu dựa trên số liệu thực tế trong CV và tình huống giải quyết xung đột/đánh đổi.
  - *Technical Drills*: Thử thách kiến trúc kỹ thuật chuyên sâu theo tech stack (Python GIL/Memory, SQL Window Functions & Composite Indexing, Quant/Finance Monte Carlo & Variance Analysis, System Architecture DLQ & Idempotency).
  - *Role Deliverables*: Kế hoạch hành động 60 ngày đầu tiên và quản trị nợ kỹ thuật.
  - *Tùy chọn mở rộng Gemini AI*: Tự động mở rộng câu hỏi khi có cấu hình `GEMINI_API_KEY`.
- **Không gian Luyện tập & Ghi chú Bền vững**: Hỗ trợ mẫu trả lời STAR chuẩn hóa với nút chèn nhanh, lưu trữ tự động vào `interview_notes.md` trong chính thư mục đợt ứng tuyển.

### 3. Bảng Điều khiển Môi trường Sidebar (Runtime Telemetry)
- Giám sát phiên bản Python hiện hành.
- Trạng thái trình biên dịch LaTeX: `pdflatex`, `xelatex`, `pdfinfo` (Đã nạp / Chưa phát hiện).
- Trạng thái cấu hình API Key: `GEMINI_API_KEY`, `OPENAI_API_KEY`, `STITCH_API_KEY` (Đã nạp / Chưa cấu hình).
- **STRICT ZERO-LEAKAGE**: Tuyệt đối không hiển thị giá trị khóa bí mật hay đường dẫn cục bộ trên hệ thống.

---

## 📦 Standalone Desktop App & Cross-Platform Releases (v2.1)

CareerOS v2.1 hỗ trợ đóng gói ứng dụng độc lập không cần cài đặt môi trường Python phức tạp, phân phối tự động đa nền tảng (Windows, Linux, macOS) qua PyInstaller (`--onedir`) và GitHub Actions Release Pipeline.

### 1. Tải Bộ Cài Đặt Theo Hệ Điều Hành (GitHub Releases)

| Hệ Điều Hành | Gói Phát Hành | Định Dạng & Cách Sử Dụng |
| :--- | :--- | :--- |
| **Windows** | `CareerOS-Setup.exe` | Bộ cài Inno Setup (tự tạo Shortcut Start Menu / Desktop) |
| **Windows** | `CareerOS-Windows-Portable.zip` | Bản portable chạy ngay không cần cài đặt |
| **Linux (x64)** | `CareerOS-Linux-x64.tar.gz` | Giải nén và thực thi trực tiếp `./CareerOS/CareerOS` |
| **macOS** | `CareerOS-macOS.zip` | Giải nén và thực thi trực tiếp `./CareerOS/CareerOS` |
| **Mọi nền tảng** | `SHA256SUMS.txt` | Bảng mã băm đối soát tính toàn vẹn gói phát hành |

### 2. Multi-Entrypoint Launcher (`launcher.py` / `CareerOS`)
Cùng một tệp thực thi duy nhất hỗ trợ 4 chế độ vận hành:
```bash
# 1. Chế độ Mặc định: Giao diện Web Streamlit End-User
./CareerOS

# 2. Chế độ MCP Server: FastMCP stdio cho Claude Desktop / Cursor (Không log stdout)
./CareerOS --mcp

# 3. Chế độ CLI: Chạy in-process các script cốt lõi
./CareerOS --cli validate_ssot
./CareerOS --cli tailor_pipeline --self-test
./CareerOS --cli bootstrap --name "Jane Doe" --email "jane.doe@example.com"

# 4. Chế độ Smoke Test: Kiểm định toàn diện trong thư mục tạm
./CareerOS --smoke-test
```

### 3. Cấu Trúc Không Gian Dữ Liệu Cá Nhân (`CareerOS_Workspace`)
Để bảo vệ toàn vẹn dữ liệu cá nhân của người dùng, ứng dụng cô lập hoàn toàn giữa mã thực thi và dữ liệu người dùng:
- **Đường dẫn mặc định**: `~/CareerOS_Workspace` (Linux/macOS) hoặc `%USERPROFILE%\CareerOS_Workspace` (Windows).
- **Đường dẫn tùy biến**: Chỉ định qua biến môi trường `CAREER_OS_HOME`.
- **An toàn khi nâng cấp & gỡ cài đặt**: Khi cài đặt bản mới hoặc gỡ cài đặt app qua Control Panel, thư mục `CareerOS_Workspace` chứa toàn bộ hồ sơ SSOT (`metadata/`) và CV cá nhân **tuyệt đối không bị xóa**.

### 4. Cấu Hình 3 AI Mode Trong Ứng Dụng
1. **Zero-API Prompt Bridge (Stage Token)**: Hoàn toàn miễn phí, không cần API key. Ứng dụng phát hành mã Stage JWT (S0) kèm prompt có cấu trúc để dán vào bất kỳ Web AI nào (ChatGPT, Claude, Gemini, DeepSeek). Dán JSON trả về để xác thực và chuyển tiếp sang S3.
2. **Direct Gemini / OpenAI API (BYOK)**: Sử dụng API key cá nhân, lưu trữ an toàn trong OS Credential Manager (keyring) với RAM fallback. Tuyệt đối không ghi key ra file hay `.env`.
3. **Local FastMCP Server**: Kết nối 1-click với Claude Desktop hoặc Cursor qua giao thức FastMCP `stdio`.

### 5. Kết Nối MCP Server 1-Click (Claude Desktop / Cursor)
Thêm cấu hình sau vào `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "career-os": {
      "command": "CareerOS",
      "args": ["--mcp"],
      "env": {
        "CAREER_OS_HOME": "${CAREER_OS_HOME}"
      }
    }
  }
}
```

### 6. Cài Đặt Trình Biên Dịch LaTeX Khi Xuất PDF
- **Windows**: Cài đặt [MiKTeX](https://miktex.org/) hoặc TeX Live cho Windows.
- **Linux (Ubuntu/Debian)**: `sudo apt-get install -y texlive-latex-base texlive-latex-extra texlive-fonts-recommended poppler-utils`.
- **macOS**: `brew install --cask mactex-no-gui && brew install poppler`.
- **Chiến Lược B (Overleaf Fallback)**: Nếu máy trạm chưa cài LaTeX, người dùng chỉ cần nhấn nút "Copy LaTeX Code" tại Tab 2 (Auto CV Compiler) và dán trực tiếp vào [Overleaf](https://www.overleaf.com/) để xuất PDF.

---

## 📂 Canonical Directory Tree

```
career-os/
├── README.md                          # Trưng bày kiến trúc & hướng dẫn GitHub
├── PUBLISH_GUIDE.md                   # Hướng dẫn fork, phát hành & end-user guide
├── RULE.template.md                   # Quy chuẩn kiến trúc & rào chắn SSOT
├── template.config.json               # Cấu hình tham số động & rào chắn bảo mật
├── launcher.py                        # Bộ khởi chạy đa chế độ hợp nhất (UI, MCP, CLI, Smoke)
├── ui_app.py                          # Giao diện Streamlit trung tâm (Daily Driver)
├── requirements.txt                   # Danh mục thư viện phụ thuộc (Streamlit, FastMCP, ADK)
├── .env.example                       # Biến môi trường mẫu cho MCP/API keys
├── .pre-commit-config.yaml            # Pre-commit hook ngăn ngừa commit lỗi
├── .github/workflows/
│   ├── ci.yml                         # GitHub Actions CI kiểm thử tự động
│   └── release.yml                    # Cross-Platform Release Pipeline (Win/Linux/macOS)
├── packaging/                         # Hệ thống đóng gói ứng dụng độc lập
│   ├── career_os.spec                 # Cấu hình PyInstaller (--onedir standalone)
│   ├── build_local.py                 # Script build & audit bảo mật cục bộ
│   └── windows_installer.iss          # Inno Setup script cho Windows Installer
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
├── tests/                             # Bộ Kiểm Thử An Toàn & Không Rò Rỉ
│   ├── test_core_architecture.py      # Kiểm thử kiến trúc Stage JWT, Vault & MCP
│   ├── test_security_leakage.py       # Kiểm toán không rò rỉ PII/Secret/Local path
│   ├── test_bootstrap_dynamics.py     # Kiểm thử thay thế tham số & escaping
│   ├── test_integration_pipeline.py   # Kiểm thử tích hợp chu trình hoàn chỉnh
│   └── test_ui_smoke.py               # Kiểm thử khói & cô lập key giao diện Streamlit
└── scripts/                           # Bộ Công Cụ Tất Định (Zero-Dependency)
    ├── bootstrap.py                   # One-Click repository initializer
    ├── react_update_engine.py         # DSPy ReAct interaction engine
    ├── one_click_tailor.py            # Quy trình trích xuất JD & biên dịch tự động
    ├── tailor_pipeline.py             # LaTeXSafeAdapter & Guardrail Evaluator
    ├── compile_cv.py                  # Compiler với Page Count Sentinel
    ├── validate_ssot.py               # SSOT & Numerical Veracity Auditor
    ├── validate_cv_rules.py           # Resume Rules & ATS Keyword Matcher
    ├── core/                          # Thư viện OOP trung tâm (Config, Guardrails, Sentinels)
    └── ui/                            # Gói giao diện người dùng Streamlit (Architecture v2.0)
        ├── shared.py                  # Scaffolding dùng chung, chống path-traversal, telemetry
        ├── tab_ssot.py                # Không gian quản trị & biên tập SSOT
        ├── tab_cv_compiler.py         # Không gian biên dịch CV 3 bước tự động
        └── tab_interview.py           # Không gian chuẩn bị & luyện tập phỏng vấn
```

---

## 📄 License & Contributing

Phát hành dưới giấy phép [MIT License](LICENSE). Đóng góp mã nguồn và báo lỗi vui lòng mở Issue hoặc Pull Request trên GitHub repository của bạn.
