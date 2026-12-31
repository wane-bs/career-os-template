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
3. **LaTeX CV Customization**: Scaffold a dedicated `.tex` file in `cv/` (in a fresh clone, `cv/Harvard_Master_Resume.template.tex` serves as the base template; `cv/Harvard_Master_Resume.tex` is instantiated upon running `python3 scripts/bootstrap.py`), apply the high-density geometry, and craft a 3–4 line summary.
4. **Sentinel Verification**: Compile using `python3 scripts/compile_cv.py Harvard_Master_Resume.template.tex` (or `python3 scripts/compile_cv.py`) and ensure `Pages == 1`.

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

---

## 6. Unified Launcher Operational Modes & Commands (`launcher.py`)

CareerOS v2.1 cung cấp tệp khởi chạy hợp nhất đa chế độ (`launcher.py` trong mã nguồn, hoặc tệp thực thi độc lập `CareerOS` / `CareerOS.exe` sau khi đóng gói). Bộ điều phối `LauncherModeDispatcher` tự động chuyển đổi giữa 4 chế độ vận hành chuyên biệt:

### 6.1 Bảng Tra Cứu 4 Chế Độ Khởi Chạy

| Chế Độ | Cú Pháp Dòng Lệnh | Lớp Xử Lý Chính | Mục Đích Sử Dụng |
| :--- | :--- | :--- | :--- |
| **Interactive UI (Mặc định)** | `python3 launcher.py` hoặc `./CareerOS` | `LauncherModeDispatcher.launch_ui()` | Khởi chạy giao diện web Streamlit trên cổng khả dụng (ưu tiên 8501). |
| **FastMCP Server Mode** | `python3 launcher.py --mcp` hoặc `./CareerOS --mcp` | `LauncherModeDispatcher.launch_mcp()` | Khởi chạy máy chủ FastMCP qua stdio cho Claude Desktop / Cursor. |
| **In-Process CLI Mode** | `python3 launcher.py --cli <script> [args]` | `LauncherModeDispatcher.launch_cli()` | Chạy các script tất định nội bộ mà không tạo fork-bomb trong môi trường đóng gói. |
| **Smoke Test Mode** | `python3 launcher.py --smoke-test` | `SmokeTestSentinel.execute()` | Kiểm định toàn diện subsystem trong thư mục tạm cô lập trước khi vận hành. |

### 6.2 Chi Tiết Vận Hành Từng Chế Độ

#### 1. Chế Độ Giao Diện Web Streamlit (Default UI Mode)
- **Cơ chế cấp phát cổng mạng**: Sử dụng `NetworkPortHelper.find_free_port(8501)` để kiểm tra cổng 8501; nếu cổng đang bận, helper sẽ tự động dò tìm cổng TCP mở kế tiếp trong dải mạng cục bộ.
- **Khởi chạy không xâm lấn**: Tự động xác định vị trí `ui_app.py` trong `BUNDLE_DIR` hoặc `workspace_dir` và truyền tham số trực tiếp vào `streamlit.web.cli.main()`:
  ```python
  ["streamlit", "run", str(ui_script), "--global.developmentMode=false", "--browser.gatherUsageStats=false", "--server.headless=false", f"--server.port={port}"]
  ```

#### 2. Chế Độ FastMCP Server (`--mcp`)
- **Cách ly Standard I/O (Zero Stdout Pollution)**: Giao thức MCP JSON-RPC hoạt động nghiêm ngặt trên `sys.stdin` và `sys.stdout`. Bất kỳ dòng log in ra stdout sẽ làm hỏng khung giao thức. `LauncherModeDispatcher.launch_mcp()` tái cấu hình toàn bộ logging của Python:
  - FileHandler: Ghi chi tiết vào `career_os.log` trong thư mục workspace.
  - StreamHandler: Chuyển hướng duy nhất ra `sys.stderr`.
  - Bộ lọc cảnh báo: `warnings.filterwarnings("ignore")` triệt tiêu mọi thông điệp DeprecationWarning.
- **Khởi tạo máy chủ**: Gọi `create_mcp_server(workspace_dir)` từ `scripts/core/mcp_server.py` và bắt đầu lắng nghe với `server.run(transport="stdio")`.

#### 3. Chế Độ In-Process CLI (`--cli`)
- **Phòng chống PyInstaller Fork-Bombs**: Trong ứng dụng PyInstaller đóng gói (`--onedir`), việc dùng `subprocess.Popen([sys.executable, ...])` sẽ vô tình kích hoạt lại toàn bộ bộ cài đặt chính dẫn đến tràn bộ nhớ (fork-bomb).
- **Cơ chế SafeProcessAdapter**: `LauncherModeDispatcher.launch_cli()` gọi `SafeProcessAdapter(force_in_process=True).run_script(target_script, args)` thực thi script trực tiếp qua `runpy.run_path`, bắt giữ mã thoát và truyền tải an toàn đầu ra stdout/stderr.
- **Các script mục tiêu hỗ trợ**: `bootstrap`, `validate_ssot`, `validate_cv_rules`, `tailor_pipeline`, `compile_cv`.
  ```bash
  # Ví dụ kiểm toán SSOT qua launcher
  ./CareerOS --cli validate_ssot
  
  # Ví dụ kiểm tra CV rules qua launcher
  ./CareerOS --cli validate_cv_rules
  
  # Ví dụ chạy self-test của bộ tùy biến CV
  ./CareerOS --cli tailor_pipeline --self-test
  ```

#### 4. Chế Độ Kiểm Thử Khói (`--smoke-test`)
- **Môi trường cách ly tạm thời**: `SmokeTestSentinel` khởi tạo một thư mục tạm độc lập (`tempfile.TemporaryDirectory(prefix="career_os_smoke_")`) và gán biến môi trường `CAREER_OS_HOME`.
- **4 Bước kiểm định tích hợp**:
  1. Kiểm tra nạp thành công các module lõi: `ui_app`, `scripts.core.stage_token`, `scripts.core.secret_vault`, `scripts.core.adk_orchestrator`, `scripts.core.mcp_server`.
  2. Khởi tạo `CompliantSecretVault(isolated=True)` và kiểm tra set/get/delete secret trong RAM fallback.
  3. Khởi tạo `StageTokenManager` và cấp phát, xác thực token kiểm thử `S0_INIT`.
  4. Tạo cấu hình desktop MCP qua `generate_desktop_mcp_config` và xác nhận khóa `"mcpServers"`.
- **Marker thành công**: In ra chính xác chuỗi `CAREER_OS_SMOKE_TEST_OK` và thoát với mã `exit(0)`.

---

## 7. Standalone Binary Execution & Workspace Management

Nhằm tách biệt tuyệt đối giữa mã nhị phân ứng dụng và dữ liệu hồ sơ nghề nghiệp của ứng viên, CareerOS v2.1 thiết lập kiến trúc lưu trữ dữ liệu bền vững:

### 7.1 Phân Giải Thư Mục Bundle và Workspace
- **`BUNDLE_DIR`**: Thư mục chứa mã nguồn hoặc tài nguyên đóng gói sẵn:
  - Khi chạy đóng gói (`sys.frozen == True`): Trỏ tới `sys._MEIPASS` hoặc thư mục chứa tệp nhị phân thực thi.
  - Khi chạy dạng script Python: Trỏ tới thư mục gốc của repository (`Path(__file__).resolve().parent`).
- **`workspace_dir`**: Thư mục làm việc chứa dữ liệu người dùng (`CareerOS_Workspace`):
  - Ưu tiên 1: Đọc từ biến môi trường `CAREER_OS_HOME`.
  - Mặc định: `Path.home() / "CareerOS_Workspace"` (`~/CareerOS_Workspace` trên Linux/macOS, `%USERPROFILE%\CareerOS_Workspace` trên Windows).

### 7.2 Cơ Chế Tự Động Khởi Tạo Workspace (`ensure_workspace`)
Khi ứng dụng khởi chạy lần đầu hoặc khi thiếu tệp cấu hình, `scripts.core.config.ensure_workspace(bundle_dir, workspace_dir)` sẽ sao chép cấu trúc tệp mẫu từ `BUNDLE_DIR` vào `workspace_dir`:
- Các thư mục sao chép: `metadata/`, `cv/` (bao gồm `Harvard_Master_Resume.template.tex`; `Harvard_Master_Resume.tex` được khởi tạo sau khi chạy `python3 scripts/bootstrap.py`), `scripts/`, `.agents/`.
- Các tệp gốc sao chép: `template.config.json`, `.env.example`.
- **Quy tắc an toàn (Non-Destructive Copy)**: Nếu tệp tại workspace đã tồn tại, hàm sẽ giữ nguyên vẹn tệp đó, tuyệt đối không ghi đè dữ liệu cá nhân của người dùng.

### 7.3 Bảo Vệ Dữ Liệu Khi Nâng Cấp Hoặc Gỡ Cài Đặt (Persistence Invariant)
- **Cập nhật phiên bản mới**: Người dùng cài đè bản cập nhật mới (ví dụ từ v2.1.0 lên v2.1.1) vào thư mục cài đặt ứng dụng. Thư mục `CareerOS_Workspace` nằm tại hồ sơ người dùng (`USERPROFILE`) vẫn được bảo toàn nguyên vẹn 100%.
- **Gỡ cài đặt (Inno Setup Uninstaller)**: Trong tệp cấu hình cài đặt `packaging/windows_installer.iss`, mục `UninstallDelete` chỉ xóa các tệp nhị phân trong thư mục cài đặt `{app}`, hoàn toàn không can thiệp vào `%USERPROFILE%\CareerOS_Workspace`.

---

## 8. FastMCP Server Operational Guide & Desktop Client Config

CareerOS v2.1 tích hợp máy chủ FastMCP tiêu chuẩn (`scripts/core/mcp_server.py`) cho phép các ứng dụng Desktop AI (Claude Desktop, Cursor, Antigravity IDE) kết nối và điều khiển quy trình tạo CV thông qua 4 công cụ mật mã chuyên dụng:

### 8.1 Danh Mục 4 Công Cụ FastMCP

```mermaid
flowchart LR
    CLIENT["Desktop AI Client<br/>(Claude Desktop / Cursor)"] <==> |JSON-RPC over stdio| SERVER["FastMCP Server<br/>(career-os)"]
    
    SERVER --> T1["1. get_ssot_context()<br/>&bull; Input: stage_token<br/>&bull; Output: S0 JWT + SSOT Context"]
    SERVER --> T2["2. submit_tailored_payload()<br/>&bull; Input: S0/S1 JWT, payload_json<br/>&bull; Output: S2 JWT + LaTeX in dist/aux/"]
    SERVER --> T3["3. run_sentinel_audit()<br/>&bull; Input: S2 JWT<br/>&bull; Output: S3 JWT + Audit Results"]
    SERVER --> T4["4. compile_cv_pdf()<br/>&bull; Input: S3 JWT<br/>&bull; Output: S4 JWT + 1-Page PDF in dist/pdf/"]
```

1. **`get_ssot_context(stage_token: str = "") -> dict`**:
   - Trích xuất toàn bộ dữ liệu hồ sơ gốc từ `metadata/core/` (Ground Truth, Profile, Skills) và `metadata/portfolio/` (Experiences, Projects, Credentials).
   - Khởi tạo và phát hành mã `StageToken` giai đoạn `S0_INIT`.
2. **`submit_tailored_payload(stage_token: str, tailored_payload: str, output_filename: str = "") -> dict`**:
   - Xác thực token `stage_token` (chấp nhận giai đoạn `S0` hoặc `S1`).
   - Kiểm tra rào chắn chống duyệt đường dẫn (`_verify_path_within_root`) đối với `output_filename`.
   - Nạp payload JSON qua `TailorEngine`, kiểm tra số liệu định lượng ($\text{Nums}(y) \subseteq \text{Nums}(\text{SSOT})$), tự động escape ký tự đặc biệt LaTeX và lưu tệp `.tex` vào `dist/aux/`.
   - Phát hành `StageToken` giai đoạn `S2_AUDIT` liên kết `prev_jti`.
3. **`run_sentinel_audit(stage_token: str) -> dict`**:
   - Xác thực token giai đoạn `S2`.
   - Thực thi song song `SSOTSentinel` (rà soát rò rỉ dữ liệu, xung đột số liệu) và `CVRulesSentinel` (kiểm tra liên kết dự án và cấu trúc block Harvard).
   - Phát hành `StageToken` giai đoạn `S3_COMPILE`.
4. **`compile_cv_pdf(stage_token: str, tex_path: str = "") -> dict`**:
   - Xác thực token giai đoạn `S3`.
   - Kiểm tra an toàn đường dẫn `tex_path`, thực thi biên dịch đa pass qua `scripts/compile_cv.py`.
   - Kiểm tra rào chắn 1 trang nghiêm ngặt (`Pages == 1` qua Poppler `pdfinfo`).
   - Phát hành `StageToken` giai đoạn `S4_COMPLETE` và trả về đường dẫn tệp PDF trong `dist/pdf/`.

### 8.2 Rào Chắn Bảo Mật Chống Path-Traversal
Mọi công cụ MCP tiếp nhận đường dẫn tệp từ phía client đều bắt buộc đi qua hàm kiểm tra an ninh:
```python
def _verify_path_within_root(target_path: Path, root_dir: Path) -> Path:
    resolved_target = target_path.resolve()
    resolved_root = root_dir.resolve()
    try:
        resolved_target.relative_to(resolved_root)
    except ValueError:
        raise ValueError(f"Bảo mật: Đường dẫn '{target_path}' nằm ngoài phạm vi thư mục cho phép!")
    return resolved_target
```

### 8.3 Cấu Hình Kết Nối Claude Desktop & Cursor

Thêm khối cấu hình sau vào tệp cấu hình của Claude Desktop (`claude_desktop_config.json`):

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

*Ghi chú*: Nếu đang chạy trong môi trường mã nguồn Python chưa đóng gói:
```json
{
  "mcpServers": {
    "career-os": {
      "command": "python3",
      "args": ["launcher.py", "--mcp"],
      "env": {
        "CAREER_OS_HOME": "${CAREER_OS_HOME}"
      }
    }
  }
}
```

---

## 9. Zero-API Prompt Bridge Workflow & Stage Token Transitions

Đối với ứng viên muốn sử dụng các mô hình LLM cao cấp trên nền tảng Web (Claude 3.5 Sonnet, ChatGPT Plus, Gemini Advanced, DeepSeek V3) hoàn toàn miễn phí mà không cần trả phí API token, CareerOS v2.1 cung cấp kiến trúc **Zero-API Prompt Bridge**:

```mermaid
sequenceDiagram
    autonumber
    actor User as "Ứng Viên (Candidate)"
    participant UI as "CareerOS UI (Tab 2: CV Compiler)"
    participant Vault as "CompliantSecretVault"
    participant Token as "StageTokenManager"
    participant WebAI as "Web LLM (Claude/ChatGPT/Gemini Web)"

    User->>UI: Nhập Job Description (JD) & nhấn "Generate Bridge Prompt"
    UI->>Vault: mask_pii_payload(candidate_context)
    Vault-->>UI: MaskedText (Email & Phone thay bằng [MASKED_EMAIL_1], [MASKED_PHONE_1])
    UI->>Token: issue_token(stage=S0, ai_mode=BRIDGE, payload=prompt)
    Token-->>UI: Signed S0 Stage JWT
    UI-->>User: Gói Prompt có cấu trúc kèm mã S0 Token được sao chép vào Clipboard
    User->>WebAI: Dán Prompt vào khung chat Web AI
    WebAI-->>User: Phản hồi cấu trúc JSON (tailored_payload)
    User->>UI: Dán JSON phản hồi vào CareerOS & nhấn "Advance Bridge to S3"
    UI->>Token: verify_token(token, expected_stage=S0)
    UI->>Vault: restore_pii_payload(payload_json, mapping)
    UI->>Token: issue_token(stage=S3, prev_jti=S0_jti)
    Token-->>UI: Signed S3 Stage JWT
    UI->>UI: Tự động kích hoạt Compile PDF đạt chuẩn Harvard 1 trang
    UI-->>User: Tải về tệp PDF hoàn thiện (dist/pdf/*.pdf)
```

### 9.1 Cấu Trúc Khối Claims Của Stage Token (RFC 7519 JWT)
Mã Stage Token là một JSON Web Token (JWT) được ký mật mã bằng thuật toán `HS256` sử dụng khóa bí mật 256-bit tạo ngẫu nhiên trong Secret Vault (`STAGE_SIGNING_KEY`):

```json
{
  "jti": "d3b07384-d113-4a11-b016-1f9f257d0001",
  "iat": 1700000000,
  "exp": 1700001800,
  "run_id": "run_20261124_citadel_quant",
  "stage": "S0_INIT",
  "payload_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "ai_mode": "BRIDGE",
  "prev_jti": null
}
```

- **Tính toàn vẹn nội dung (`payload_sha256`)**: Mọi thay đổi dù chỉ 1 ký tự trong payload giữa các bước sẽ làm lệch giá trị băm SHA-256 và bị hàm `verify_token` từ chối ngay lập tức.
- **Chuỗi xích mật mã (`prev_jti`)**: Mỗi token ở giai đoạn sau (S1, S2, S3, S4) bắt buộc phải mang định danh `jti` của token giai đoạn liền trước, ngăn chặn việc bỏ qua các bước kiểm định bắt buộc.

### 9.2 Giao Thức Gemini Web `Import code` (Codebase-Aware Zero-API Mode)

Khi ứng viên đính kèm trực tiếp kho mã nguồn CareerOS vào **Gemini Web** qua **`+` $\to$ `More uploads` $\to$ `<> Import code`** (chọn repository GitHub hoặc thư mục mã nguồn cục bộ), hệ thống áp dụng chế độ **`AIMode.GEMINI_WEB_IMPORT`** với đặc tả đầy đủ tại [`.agents/protocols/gemini_web_import_code_protocol.md`](../.agents/protocols/gemini_web_import_code_protocol.md):

1. **Vệ sinh trước khi import (Pre-Import Hygiene)**: Bảo đảm không đính kèm `.env`, secret key, `dist/`, `.git/`, và cô lập tuyệt đối `metadata/archive/`.
2. **Bắt tay khởi tạo phiên (`BOOT_GEMINI_WEB_IMPORT`)**: Gửi prompt khởi tạo yêu cầu Gemini Web đọc `RULE.template.md`, `template.config.json`, `metadata/core/`, `metadata/portfolio/` và xác nhận bằng `CANNED_GEMINI_WEB_HANDSHAKE`.
3. **4 Hợp đồng tác vụ chuẩn hóa**:
   - `GW_TASK_TAILOR_CV`: Tham chiếu trực tiếp SSOT từ code đã import (không cần dán toàn bộ markdown vào chat), xuất `tailored_payload.json` kèm kiểm tra $\text{Nums}(y) \subseteq \text{Nums}(\text{SSOT})$.
   - `GW_TASK_UPDATE_SSOT`: Thực thi vòng ReAct 4 bước, xuất file Markdown YAML frontmatter đầy đủ + mẫu `CANNED_*_CONFIRMATION`.
   - `GW_TASK_AUDIT_REVIEW`: Rà soát tĩnh tính nhất quán SSOT, ATS gap và rủi ro tràn trang.
   - `GW_TASK_INTERVIEW_PREP`: Sinh bộ câu hỏi STAR & Technical Drills neo chặt theo số liệu đã xác thực.
4. **Kiểm định mật mã cục bộ & Đồng bộ Snapshot**:
   - Dùng `AIProviderGateway.generate_gemini_web_import_package()` để tạo gói prompt gọn nhẹ kèm token `S0` (`ai_mode="GEMINI_WEB_IMPORT"`) và danh mục file tương đối (`manifest`).
   - Dán JSON phản hồi từ Gemini Web vào `verify_and_advance_bridge()` để thẩm định S2 và chuyển sang S3 biên dịch PDF 1 trang.
   - Khi thay đổi 1–2 file cục bộ, gửi khối `DELTA_SYNC` trong cùng phiên chat; khi thay đổi lớn ($\ge 3$ file), import lại qua `<> Import code`.

---

## 10. Compliant Secret Vault & Keyring Troubleshooting

Để tuân thủ triệt để nguyên tắc **Zero-Trust** và **Zero-Leakage**, CareerOS tích hợp hệ thống quản trị khóa bí mật `CompliantSecretVault` (`scripts/core/secret_vault.py`):

### 10.1 Kiến Trúc Khóa Bí Mật & Cơ Chế Dự Phòng (RAM Fallback)
1. **OS Keyring Integration**:
   - Tên định danh dịch vụ: `service_name="career-os-vault"`.
   - Các khóa quản lý chính: `GEMINI_API_KEY`, `OPENAI_API_KEY`, `STAGE_SIGNING_KEY`.
   - Kết nối trực tiếp vào kho lưu trữ chứng chỉ an toàn của hệ điều hành: Windows Credential Locker, macOS Keychain, hoặc Linux Secret Service API (Freedesktop SecretService/KWallet).
2. **Headless & In-Memory RAM Fallback**:
   - Khi chạy trên máy chủ headless (Linux Server không có GUI/D-Bus, GitHub Actions runner, container Docker), thư viện `keyring` sẽ trả về `fail.Keyring` hoặc không thể truy cập.
   - `CompliantSecretVault` tự động phát hiện và chuyển sang kho lưu trữ bộ nhớ RAM tạm thời (`_ephemeral_store` và `_shared_ephemeral_store`).
   - Khóa ký mật mã `STAGE_SIGNING_KEY` được chia sẻ an toàn giữa các tiến trình con trong cùng phiên chạy, đảm bảo token phát hành bởi launcher có thể được xác thực chính xác bởi server hay UI mà **tuyệt đối không ghi bất kỳ byte khóa nào xuống ổ đĩa**.

### 10.2 Quyền Được Lãng Quên (Right to Erasure / `wipe_all_secrets()`)
Để đảm bảo quyền riêng tư của ứng viên khi chia sẻ máy trạm hoặc kết thúc phiên làm việc, ứng dụng cung cấp cơ chế xóa sạch toàn bộ thông tin nhạy cảm qua nút bấm "Xóa toàn bộ Keys (Right to Erasure)" trên thanh sidebar hoặc gọi phương thức:
```python
vault = CompliantSecretVault()
vault.wipe_all_secrets()
```
Thao tác này đồng thời:
1. Xóa toàn bộ các khóa bí mật đã lưu trong OS Keyring (`delete_password`).
2. Xóa sạch các biến môi trường nhạy cảm trong tiến trình hiện hành (`os.environ.pop(...)`).
3. Xóa trắng kho RAM tạm thời (`_ephemeral_store.clear()`).
4. Hủy toàn bộ bảng ánh xạ PII hai chiều (`_pii_vault.clear()` và `_reverse_pii_vault.clear()`).

### 10.3 Khắc Phục Sự Cố Keyring Trên Linux
Nếu khởi chạy giao diện trên môi trường Linux Desktop và gặp thông báo cảnh báo về keyring:
```bash
# Cài đặt backend SecretService cho hệ thống Debian/Ubuntu
sudo apt-get install -y gnome-keyring libsecret-1-0

# Hoặc kích hoạt RAM Fallback tự động (mặc định đã được CareerOS hỗ trợ mà không làm gián đoạn ứng dụng)
```

---

## 11. Unit Test Suite & Pre-Release Verification

CareerOS sở hữu bộ kiểm thử tự động toàn diện gồm **175 tests** phân bổ trên **16 modules** kiểm thử trong thư mục `tests/`:

```
tests/
├── __init__.py
├── test_backup_manager.py                # 10 tests: Snapshot backup, restore pruning & Zip-Slip
├── test_bootstrap_dynamics.py            # 3 tests: Dynamic token replacement & escaping
├── test_campaign_tracker_xom.py          # 9 tests: Longitudinal Campaign Tracker & Xóm analytics
├── test_core_architecture.py             # 26 tests: Stage JWT, SecretVault, ADK, FastMCP
├── test_cv_ocr_parser.py                 # 11 tests: CV OCR & structured parser
├── test_database_engine.py               # 11 tests: SQLite engine, FTS5 & multi-profile isolation
├── test_human_writing_and_coordination.py # 6 tests: HumanWritingSentinel & workflow coordination
├── test_integration_pipeline.py          # 8 tests: End-to-end cryptographic pipeline & adapters
├── test_pdk_skill_manager.py             # 9 tests: PDK skill validation & scaffolding
├── test_red_team_rt01_to_rt16.py         # 19 tests: Red Team RT-01..RT-16 regression gates
├── test_security_leakage.py              # 5 tests: Zero-Leakage PII, path, & secret guardrails
├── test_ssot_autofill.py                 # 11 tests: SSOT normalizer & autofill
├── test_system_optimization.py           # 6 tests: Lazy imports, CRLF resilience & updater safety
├── test_ui_apptest.py                    # 7 tests: Streamlit AppTest simulation & resilience
├── test_ui_smoke.py                      # 12 tests: UI module exports & widget key isolation
└── test_updater.py                       # 22 tests: Cross-platform auto-updater verification
```

### 11.1 Các Lệnh Kiểm Thử Tiêu Chuẩn

```bash
# 1. Thực thi toàn bộ 175 tests trong kho lưu trữ
python3 -m unittest discover tests/ -v

# 2. Thực thi kiểm định an ninh và Zero-Leakage
python3 -m unittest tests/test_security_leakage.py -v

# 3. Thực thi kiểm định khói hệ thống khởi chạy
python3 launcher.py --smoke-test

# 4. Thực thi kiểm thử từng tầng riêng biệt
python3 -m unittest tests/test_core_architecture.py -v
python3 -m unittest tests/test_integration_pipeline.py -v
python3 -m unittest tests/test_ui_smoke.py -v
python3 -m unittest tests/test_bootstrap_dynamics.py -v
```

### 11.2 Quy Trình Đóng Gói Cục Bộ & Kiểm Toán Artifact (`packaging/build_local.py`)
Trước khi phát hành gói nhị phân cho người dùng cuối, script `packaging/build_local.py` thực hiện chuỗi kiểm định khép kín:
1. **Kiểm tra công cụ đóng gói**: Xác nhận sự hiện diện của `pyinstaller`.
2. **Biên dịch Standalone Bundle**: Gọi `pyinstaller packaging/career_os.spec --noconfirm --clean`.
3. **Audit An Ninh Artifact (`ArtifactSecurityGuardrail`)**:
   - Quét toàn bộ thư mục `dist/CareerOS/` đảm bảo không có tệp `.env`, `.env.local`, `.env.production` nào bị đóng gói nhầm.
   - Quét đệ quy toàn bộ tệp văn bản (`.json`, `.md`, `.txt`, `.tex`, `.yaml`) ngoài thư mục `_internal` nhằm đảm bảo không rò rỉ bất kỳ đường dẫn máy phát triển nào (đường dẫn tuyệt đối hệ điều hành), số điện thoại cụ thể, hay địa chỉ email nằm ngoài tên miền chuẩn RFC 2606.
4. **Smoke Test Tệp Nhị Phân**: Tự động thực thi `./dist/CareerOS/CareerOS --smoke-test` và xác nhận kết quả `CAREER_OS_SMOKE_TEST_OK` trong vòng 60 giây.

---

## 12. Multi-JD Campaign Analytics & Longitudinal Profile Revisions (Theme Xóm Engine)

> **Tri ân**: Module này được chuyển thể từ theme Google Sheets **"theme cho xóm"** (CV & Interview Tracker) do **CLO-Sơn** và cộng đồng **Xóm Data** thiết kế và chia sẻ miễn phí cho cộng đồng. CareerOS chỉ kế thừa cấu trúc phân tích và bộ từ vựng; repository không chứa dữ liệu cá nhân, CV mẫu hay đường dẫn tài liệu gốc của tác giả.

### 12.1 Ánh Xạ Theme Gốc Sang SQLite

| Sheet trong theme | Thành phần CareerOS | Bảng / Hàm |
| :--- | :--- | :--- |
| `Application_Tracker` + `Data_Dictionary` | Hồ sơ ứng tuyển mở rộng | `application_tracker_meta` (1:1 với `applications`) |
| Cột vòng phỏng vấn R1..R4 | Chuẩn hóa thành dòng | `interview_rounds` (`UNIQUE(application_id, round_number)`) |
| `FollowUp_Log` | Nhật ký tương tác | `followup_logs` |
| `Lists_Config` | Từ vựng, trọng số, ngưỡng SLA | `.agents/protocols/campaign_tracker_xom_schema.json` |
| `Tracking` | Cockpit tuần | `get_weekly_tracking_cockpit()` |
| `Tổng quan & Dashboard` | Phễu & nút thắt | `get_funnel_and_bottleneck_diagnostics()` |
| `Phân tích Keywords & Nhu cầu` | Nhu cầu thị trường & ROI từ khóa | `get_keyword_and_demand_analytics()` |
| *(mới)* | Lịch sử nâng cấp hồ sơ | `profile_revisions` + `detect_stale_applications()` |

### 12.2 Quy Trình 1 Hồ Sơ x Nhiều JD

1. Cập nhật SSOT trong `metadata/` → gọi `record_profile_upgrade()` (hoặc nút **Snapshot Nâng cấp Hồ sơ** trong tab Auto CV Compiler) để tạo revision mới.
2. `detect_stale_applications()` liệt kê các JD đang mở có `compiled_ssot_revision` nhỏ hơn revision hiện tại, sắp xếp theo điểm ưu tiên.
3. Tailor lại các JD cần thiết; `one_click_tailor.py` tự gắn revision mới nhất nếu database đã được khởi tạo.
4. Theo dõi cockpit tuần qua `python3 launcher.py --pdk campaign-stats`.

### 12.3 Ngưỡng Vận Hành Mặc Định

| Tham số | Giá trị | Ý nghĩa |
| :--- | :---: | :--- |
| `due_soon_days` | 2 | Cảnh báo `due_soon` |
| `hr_followup_days` | 7 | Trạng thái `follow_up_hr_7d_plus` |
| `hr_ghosted_days` | 14 | Trạng thái `ghosted_14d_plus` |
| `top_priority_queue_limit` | 16 | Số dòng hàng đợi ưu tiên |
| `optimize_every_n_revisions` | 25 | Chu kỳ nén `FTS5` + `WAL` |
