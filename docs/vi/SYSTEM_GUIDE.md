# CẨM NANG VẬN HÀNH & XỬ LÝ SỰ CỐ (v2.2.3)
<!-- Hướng Dẫn Quy Trình Vận Hành Chi Tiết & Xử Lý Tràn Trang -->

> 🌐 **Ngôn ngữ**: [English](../SYSTEM_GUIDE.md) | **Tiếng Việt**
> **Điều hướng**: [← Trung Tâm Tài Liệu](README.md) • [README (VI)](../../README.vi.md) • [Sổ Tay PDK](PDK_DEVELOPER_GUIDE.md) • [Ghi Chú v2.2](RELEASE_NOTES_v2.2.md) • [Quy Tắc Hệ Thống](RULE.md)

## 📑 Mục Lục
1. [Vòng Lặp Theo Dõi Sự Nghiệp & Đánh Giá Lộ Trình (Khung LIA)](#1-vòng-lặp-theo-dõi-sự-nghiệp--đánh-giá-lộ-trình-khung-lia)
2. [Vòng Lặp Giải Mã JD & Tùy Biến CV (Ma Trận 4 Phần)](#2-vòng-lặp-giải-mã-jd--tùy-biến-cv-ma-trận-4-phần)
3. [Hình Học CV Harvard 1 Trang & Hướng Dẫn Xử Lý Tràn Trang](#3-hình-học-cv-harvard-1-trang--hướng-dẫn-xử-lý-tràn-trang)
4. [Tương Tác DSPy ReAct & Mẫu Phản Hồi Chuẩn Hóa](#4-tương-tác-dspy-react--mẫu-phản-hồi-chuẩn-hóa-kiến-trúc-v20)
5. [Quy Trình Trích Xuất JD Web & Biên Dịch Tự Động](#5-quy-trình-trích-xuất-jd-web--biên-dịch-tự-động-one_click_tailorpy)
6. [Các Chế Độ Vận Hành Của Bộ Khởi Chạy Hợp Nhất (5 Chế Độ)](#6-các-chế-độ-vận-hành-của-bộ-khởi-chạy-hợp-nhất-launcherpy)
7. [Thực Thi Nhị Phân Độc Lập & Quản Trị Workspace](#7-thực-thi-nhị-phân-độc-lập--quản-trị-workspace)
8. [Hướng Dẫn Vận Hành Máy Chủ FastMCP & Cấu Hình Desktop Client](#8-hướng-dẫn-vận-hành-máy-chủ-fastmcp--cấu-hình-desktop-client)
9. [Luồng Zero-API Prompt Bridge & Gemini Web Import Code](#9-luồng-zero-api-prompt-bridge--chuyển-trạng-thái-stage-token)
10. [Kho Bí Mật Compliant Secret Vault & Khắc Phục Sự Cố Keyring](#10-kho-bí-mật-compliant-secret-vault--khắc-phục-sự-cố-keyring)
11. [Bộ Kiểm Thử Đơn Vị & Xác Minh Trước Phát Hành (175 Tests)](#11-bộ-kiểm-thử-đơn-vị--xác-minh-trước-phát-hành)
12. [Phân Tích Chiến Dịch Đa JD (Động Cơ Theme Xóm)](#12-phân-tích-chiến-dịch-đa-jd--lịch-sử-nâng-cấp-hồ-sơ-động-cơ-theme-xóm)

---

## 1. Vòng Lặp Theo Dõi Sự Nghiệp & Đánh Giá Lộ Trình (Khung LIA)

1. **Nạp Đầu Vào**: Ghi nhận điểm số học thuật, chứng chỉ mới đạt được hoặc kỳ thực tập hoàn thành vào `metadata/portfolio/`.
2. **Phân Tích Khoảng Trống (Gap Analysis)**: Đối chiếu năng lực đã chứng thực với chuẩn 5 trục trong `metadata/career_roadmap/skills_development_matrix.md`.
3. **Tính Toán Lại Lộ Trình**: Cập nhật các mốc 5 giai đoạn trong `five_stages_blueprint.md` và đặt OKRs quý trong `gap_analysis_and_action_plan.md`.
4. **Đồng Bộ Hạ Nguồn**: Cập nhật `profile.md` và `skills.md`, sau đó chạy `python3 scripts/validate_ssot.py`.

---

## 2. Vòng Lặp Giải Mã JD & Tùy Biến CV (Ma Trận 4 Phần)

1. **Phân Tách JD**: Giải mã bản mô tả công việc mục tiêu thành 4 trụ cột: Kỹ năng cứng (Hard Skills), Chuyên môn nghiệp vụ (Functional Domain), Kỹ năng mềm/Lãnh đạo và Kết quả đầu ra (Target Deliverables).
2. **Chọn Lọc Bằng Chứng**: Ánh xạ yêu cầu JD với kinh nghiệm và dự án đã xác thực trong `metadata/portfolio/` bằng động từ hành động chuẩn Harvard.
3. **Tùy Biến CV LaTeX**: Khởi tạo tệp `.tex` từ mẫu chuẩn trong `cv/` (`cv/Harvard_Master_Resume.template.tex` được sinh thành `cv/Harvard_Master_Resume.tex` khi chạy `python3 scripts/bootstrap.py`), áp dụng hình học mật độ cao và viết phần tóm tắt 3–4 dòng.
4. **Kiểm Định Sentinel**: Biên dịch qua `python3 scripts/compile_cv.py Harvard_Master_Resume.template.tex` (hoặc `python3 scripts/compile_cv.py`) và bảo đảm `Pages == 1`.

---

## 3. Hình Học CV Harvard 1 Trang & Hướng Dẫn Xử Lý Tràn Trang

### Hình Học Mật Độ Cao Chuẩn Harvard
```latex
\addtolength{\oddsidemargin}{-0.65in}
\addtolength{\evensidemargin}{-0.65in}
\addtolength{\textwidth}{1.3in}
\addtolength{\topmargin}{-.85in}
\addtolength{\textheight}{1.75in}
\setlength{\footskip}{4pt}
\linespread{0.96}\selectfont
```

### Giao Thức Xử Lý Tràn Trang 7 Bước
Khi nội dung tràn sang Trang 2:
1. **Canh Lề (Margins)**: Xác nhận `topmargin` là `-.85in` và `textheight` là `1.75in`.
2. **Giãn Cách Danh Sách**: Đặt `itemsep=-2pt` hoặc `-3pt`, `topsep=0pt`, `parsep=0pt`.
3. **Khoảng Cách Tiêu Đề**: Thêm `\vspace{-8pt}` ngay sau `\end{center}`.
4. **Khoảng Cách Mục**: Điều chỉnh `\titleformat{\section}` với `\vspace{-7pt}` và `\vspace{-4pt}`.
5. **Cỡ Chữ Nội Dung**: Bọc các khối bullet point trong `\small{...}`.
6. **Xử Lý Dòng Mồ Côi (Orphan Lines)**: Rút gọn các dòng cuối chỉ dư 1–3 từ để kéo lên dòng trên.
7. **Bảng Động (Dynamic Tables)**: Thay chiều rộng cố định `p{5in}` bằng `\begin{tabularx}{\linewidth}{@{}L{0.75\linewidth} R{0.25\linewidth}@{}}`.

---

## 4. Tương Tác DSPy ReAct & Mẫu Phản Hồi Chuẩn Hóa (Kiến Trúc v2.0)

### 4.1 Bảng Tra Cứu Nhanh Mã Phản Hồi Chuẩn Hóa
Khi cập nhật thông tin qua ReAct Engine (`scripts/react_update_engine.py`), các mẫu phản hồi được phát ra theo bảng mã sau:

| Mã Giao Thức | Loại Dữ Liệu | Thư Mục Đích | Sentinel Kiểm Định |
| :--- | :--- | :--- | :--- |
| **`CANNED_EXP_CONFIRMATION`** | Kinh nghiệm làm việc mới | `metadata/portfolio/experiences/` | `scripts/validate_ssot.py` |
| **`CANNED_PROJ_CONFIRMATION`** | Dự án kỹ thuật / mã nguồn | `metadata/portfolio/projects/` | `scripts/validate_cv_rules.py` |
| **`CANNED_CRED_CONFIRMATION`** | Chứng chỉ / bằng cấp | `metadata/portfolio/credentials/` | `scripts/validate_ssot.py` |
| **`CANNED_CORE_CONFIRMATION`** | Điểm GPA / Học vị / Liên hệ | `metadata/core/` | `scripts/validate_ssot.py` (đối soát 2 chiều) |
| **`CANNED_ROADMAP_LIA_CONFIRMATION`** | Benchmark 5 trục LIA & OKRs | `metadata/career_roadmap/` | Git Tagging Sentinel |

### 4.2 Xử Lý Các Mã Lỗi Thường Gặp Của ReAct Evaluator
- **`ERR_HALLUCINATED_NUMERIC`**: Xuất hiện khi một bullet trong `tailored_payload.json` chứa con số chưa khai báo trong `verified_numbers` của tệp YAML gốc.
  - *Cách khắc phục*: Bổ sung số liệu đã xác thực vào `verified_numbers` trong YAML Frontmatter hoặc sửa bullet cho khớp dữ liệu gốc.
- **`ERR_RULE_OVERLENGTH`**: Bullet vượt quá giới hạn 160 ký tự.
  - *Cách khắc phục*: Rút gọn từ đệm, giữ đúng cấu trúc `[Động từ hành động mạnh] + [Nhiệm vụ] + [Kết quả định lượng]`.
- **`ERR_SSOT_MISSING_ENTITY`**: ID thực thể không tồn tại trong `metadata/portfolio/`.
  - *Cách khắc phục*: Kiểm tra lại trường `id` trong YAML Frontmatter của tệp Markdown tương ứng.

---

## 5. Quy Trình Trích Xuất JD Web & Biên Dịch Tự Động (`one_click_tailor.py`)

### 5.1 Kiến Trúc Luồng Bóc Tách Tự Động
Lấy cảm hứng từ cơ chế bóc tách DOM sạch của [`markdownload`](https://github.com/deathau/markdownload), CareerOS kết nối trọn vẹn 4 giai đoạn ứng tuyển trong **1 câu lệnh duy nhất**:

```text
Job URL / HTML  ──>  WebToMarkdownExtractor  ──>  jd.md (Markdown Sạch)
                             │
                             ▼
                     JDMatrixDecoder         ──>  context.md (Ma Trận 4 Phần)
                             │
                             ▼
                     PortfolioRanker         ──>  tailored_payload.json
                             │
                             ▼
                     compile_cv.py           ──>  dist/pdf/*.pdf (Chuẩn 1 Trang)
```

### 5.2 Bảng Tra Cứu Tham Số Dòng Lệnh

| Tham Số | Kiểu | Mặc Định | Mô Tả |
| :--- | :--- | :--- | :--- |
| `--url` | `str` (URL) | `None` | Đường dẫn trang tuyển dụng (LinkedIn, Greenhouse, Lever, VietnamWorks...) |
| `--file` | `Path` | `None` | Đường dẫn tệp HTML hoặc văn bản JD cục bộ |
| `--company` | `str` | `"TargetCompany"` | Tên công ty ứng tuyển |
| `--role` | `str` | `"Quantitative_Analyst"` | Tên vị trí ứng tuyển mục tiêu |
| `--skip-compile` | `bool` | `False` | Bỏ qua biên dịch LaTeX PDF (chỉ trích xuất Markdown và tạo payload) |
| `--self-test` | `bool` | `False` | Chạy kiểm thử đơn vị nội bộ cho bộ trích xuất DOM |
| `--mock-e2e` | `bool` | `False` | Chạy mô phỏng toàn trình E2E trên dữ liệu mẫu |

### 5.3 Ví Dụ Lệnh Thực Thi
```bash
# 1. Trích xuất trực tiếp từ URL tuyển dụng
python3 scripts/one_click_tailor.py \
  --url "https://careers.company.com/job/12345" \
  --company "Citadel" \
  --role "Quantitative_Analyst"

# 2. Nạp từ tệp HTML đã lưu cục bộ
python3 scripts/one_click_tailor.py \
  --file "dist/job_posting.html" \
  --company "Point72" \
  --role "Senior_Quantitative_Analyst"
```

---

## 6. Các Chế Độ Vận Hành Của Bộ Khởi Chạy Hợp Nhất (`launcher.py`)

CareerOS v2.2.3 cung cấp tệp khởi chạy đa chế độ hợp nhất (`launcher.py` hoặc tệp nhị phân độc lập `CareerOS` / `CareerOS.exe`). `LauncherModeDispatcher` cùng `PDKCommandLineInterface` điều phối **5 chế độ vận hành**:

### 6.1 Bảng Tra Cứu 5 Chế Độ Khởi Chạy

| Chế Độ | Cú Pháp Dòng Lệnh | Lớp Xử Lý Chính | Mục Đích |
| :--- | :--- | :--- | :--- |
| **Giao Diện Web (Mặc định)** | `python3 launcher.py` hoặc `./CareerOS` | `LauncherModeDispatcher.launch_ui()` | Khởi chạy Streamlit UI trên cổng khả dụng (ưu tiên 8501). |
| **Máy Chủ FastMCP** | `python3 launcher.py --mcp` hoặc `./CareerOS --mcp` | `LauncherModeDispatcher.launch_mcp()` | Chạy máy chủ FastMCP qua `stdio` cho Claude Desktop / Cursor. |
| **CLI Nội Tiến Trình** | `python3 launcher.py --cli <script> [args]` | `LauncherModeDispatcher.launch_cli()` | Chạy script cốt lõi nội tiến trình, chống fork-bomb PyInstaller. |
| **PDK Developer CLI** | `python3 launcher.py --pdk <cmd> [args]` | `PDKCommandLineInterface.run()` | Quản lý skills (`list`, `create-skill`, `validate-skill`), xuất MCP config, xem `campaign-stats`. |
| **Kiểm Thử Khói** | `python3 launcher.py --smoke-test` | `SmokeTestSentinel.execute()` | Kiểm định toàn bộ phân hệ trong thư mục tạm cô lập. |

### 6.2 Chi Tiết Vận Hành Từng Chế Độ

#### 1. Giao Diện Web Streamlit (Mặc Định)
- **Cấp Phát Cổng Động**: `NetworkPortHelper.find_free_port(8501)` kiểm tra cổng 8501 và tự động dò cổng TCP trống kế tiếp nếu đang bận.
- **Khởi Chạy An Toàn**: Xác định `ui_app.py` trong `BUNDLE_DIR` hoặc `workspace_dir` và gọi `streamlit.web.cli.main()` với telemetry sử dụng đã tắt.

#### 2. Máy Chủ FastMCP (`--mcp`)
- **Không Làm Nhiễu Stdout**: Giao thức MCP JSON-RPC dùng độc quyền `sys.stdin` và `sys.stdout`. `launch_mcp()` chuyển toàn bộ log Python sang `career_os.log` và `sys.stderr`.
- **Khởi Tạo Máy Chủ**: Gọi `create_mcp_server(workspace_dir)` từ `scripts/core/mcp_server.py` và lắng nghe qua `server.run(transport="stdio")`.

#### 3. CLI Nội Tiến Trình (`--cli`)
- **Chống Fork-Bomb PyInstaller**: Trong bản đóng gói (`sys.frozen == True`), `SafeProcessAdapter(force_in_process=True)` chạy script nội tiến trình bằng `runpy.run_path`.
- **Các Script Hỗ Trợ**: `bootstrap`, `validate_ssot`, `validate_cv_rules`, `tailor_pipeline`, `compile_cv`.
  ```bash
  ./CareerOS --cli validate_ssot
  ./CareerOS --cli validate_cv_rules
  ./CareerOS --cli tailor_pipeline --self-test
  ```

#### 4. PDK Developer CLI (`--pdk`)
- Điều phối trực tiếp tới `PDKCommandLineInterface`: `list`, `create-skill`, `validate-skill`, `info`, `export-mcp-config`, `campaign-stats` (xem [PDK_DEVELOPER_GUIDE.md §3](PDK_DEVELOPER_GUIDE.md#3-giao-diện-dòng-lệnh-pdk-career-os---pdk)).

#### 5. Kiểm Thử Khói (`--smoke-test`)
- Tạo thư mục tạm cô lập `tempfile.TemporaryDirectory(prefix="career_os_smoke_")`, gán `CAREER_OS_HOME`, kiểm tra nạp module lõi, kiểm tra vòng khép kín `CompliantSecretVault(isolated=True)`, cấp phát/xác thực JWT `S0`, xuất cấu hình MCP desktop và in `CAREER_OS_SMOKE_TEST_OK` với mã thoát `0`.

---

## 7. Thực Thi Nhị Phân Độc Lập & Quản Trị Workspace

CareerOS tách biệt tuyệt đối giữa mã nhị phân ứng dụng và dữ liệu sự nghiệp của người dùng:

### 7.1 Phân Giải `BUNDLE_DIR` và `workspace_dir`
- **`BUNDLE_DIR`**: Tài nguyên đóng gói (`sys._MEIPASS` khi đóng gói, hoặc thư mục gốc repo khi chạy mã nguồn).
- **`workspace_dir` (`CareerOS_Workspace`)**:
  - Ưu tiên 1: Biến môi trường `CAREER_OS_HOME`.
  - Mặc định: `~/CareerOS_Workspace` (Linux/macOS) hoặc `%USERPROFILE%\CareerOS_Workspace` (Windows).

### 7.2 Khởi Tạo Không Ghi Đè (`ensure_workspace`)
Ở lần chạy đầu tiên, `scripts.core.config.ensure_workspace(bundle_dir, workspace_dir)` sao chép các tệp mẫu còn thiếu (`metadata/`, `cv/`, `scripts/`, `.agents/`, `docs/`, `template.config.json`, `.env.example`) và tuyệt đối không ghi đè tệp cá nhân đã tồn tại.

### 7.3 Bất Biến Bảo Toàn Dữ Liệu Khi Nâng Cấp / Gỡ Cài Đặt
Cài đặt phiên bản mới hoặc chạy trình gỡ cài đặt Inno Setup (`packaging/windows_installer.iss`) chỉ thao tác trên `{app}` và **không bao giờ xóa** `%USERPROFILE%\CareerOS_Workspace`.

---

## 8. Hướng Dẫn Vận Hành Máy Chủ FastMCP & Cấu Hình Desktop Client

CareerOS tích hợp máy chủ FastMCP chuẩn (`scripts/core/mcp_server.py`) cung cấp 4 công cụ mật mã cho các ứng dụng AI Desktop (Claude Desktop, Cursor, Antigravity IDE):

### 8.1 Danh Mục 4 Công Cụ FastMCP

```mermaid
flowchart LR
    CLIENT["Desktop AI Client<br/>(Claude Desktop / Cursor)"] <==> |JSON-RPC over stdio| SERVER["FastMCP Server<br/>(career-os)"]
    
    SERVER --> T1["1. get_ssot_context()<br/>&bull; Đầu vào: stage_token<br/>&bull; Đầu ra: S0 JWT + Ngữ Cảnh SSOT"]
    SERVER --> T2["2. submit_tailored_payload()<br/>&bull; Đầu vào: S0/S1 JWT, payload_json<br/>&bull; Đầu ra: S2 JWT + LaTeX tại dist/aux/"]
    SERVER --> T3["3. run_sentinel_audit()<br/>&bull; Đầu vào: S2 JWT<br/>&bull; Đầu ra: S3 JWT + Kết Quả Kiểm Toán"]
    SERVER --> T4["4. compile_cv_pdf()<br/>&bull; Đầu vào: S3 JWT<br/>&bull; Đầu ra: S4 JWT + PDF 1 Trang tại dist/pdf/"]
```

1. **`get_ssot_context(stage_token: str = "") -> dict`**: Nạp `metadata/core/` và `metadata/portfolio/`, phát hành mã `S0_INIT`.
2. **`submit_tailored_payload(stage_token: str, tailored_payload: str, output_filename: str = "") -> dict`**: Xác thực `S0`/`S1`, kiểm tra `_verify_path_within_root`, cưỡng chế $\text{Nums}(y) \subseteq \text{Nums}(\text{SSOT})$, thoát ký tự LaTeX, lưu `.tex` vào `dist/aux/` và phát hành `S2_AUDIT` nối chuỗi `prev_jti`.
3. **`run_sentinel_audit(stage_token: str) -> dict`**: Xác thực `S2`, chạy `SSOTSentinel` và `CVRulesSentinel`, phát hành `S3_COMPILE`.
4. **`compile_cv_pdf(stage_token: str, tex_path: str = "") -> dict`**: Xác thực `S3`, kiểm tra an toàn đường dẫn, biên dịch qua `scripts/compile_cv.py`, kiểm định `Pages == 1` qua `pdfinfo`, phát hành `S4_COMPLETE`.

### 8.2 Rào Chắn Chống Path-Traversal
Mọi đường dẫn tệp đầu vào đều bắt buộc đi qua hàm kiểm tra ranh giới workspace:
```python
def _verify_path_within_root(target_path: Path, root_dir: Path) -> Path:
    resolved_target = target_path.resolve()
    resolved_root = root_dir.resolve()
    try:
        resolved_target.relative_to(resolved_root)
    except ValueError:
        raise ValueError(f"Bảo mật: Đường dẫn '{target_path}' vượt ra ngoài thư mục workspace!")
    return resolved_target
```

### 8.3 Cấu Hình Kết Nối Claude Desktop & Cursor

Thêm khối sau vào `claude_desktop_config.json` (bản nhị phân độc lập):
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

Khi chạy trực tiếp từ mã nguồn Python:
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

## 9. Luồng Zero-API Prompt Bridge & Chuyển Trạng Thái Stage Token

Dành cho ứng viên muốn tận dụng Web LLM (Claude, ChatGPT, Gemini, DeepSeek) miễn phí không cần API key:

```mermaid
sequenceDiagram
    autonumber
    actor User as "Ứng Viên"
    participant UI as "CareerOS UI (Tab 2: CV Compiler)"
    participant Vault as "CompliantSecretVault"
    participant Token as "StageTokenManager"
    participant WebAI as "Web LLM (Claude/ChatGPT/Gemini Web)"

    User->>UI: Nhập Job Description (JD) & nhấn "Generate Bridge Prompt"
    UI->>Vault: mask_pii_payload(candidate_context)
    Vault-->>UI: MaskedText (Email/SĐT thay bằng [MASKED_EMAIL_1], [MASKED_PHONE_1])
    UI->>Token: issue_token(stage=S0, ai_mode=BRIDGE, payload=prompt)
    Token-->>UI: Signed S0 Stage JWT
    UI-->>User: Gói Prompt + S0 Token sao chép vào Clipboard
    User->>WebAI: Dán Prompt vào khung chat Web AI
    WebAI-->>User: Phản hồi JSON (tailored_payload)
    User->>UI: Dán JSON phản hồi & nhấn "Advance Bridge to S3"
    UI->>Token: verify_token(token, expected_stage=S0)
    UI->>Vault: restore_pii_payload(payload_json, mapping)
    UI->>Token: issue_token(stage=S3, prev_jti=S0_jti)
    Token-->>UI: Signed S3 Stage JWT
    UI->>UI: Tự động biên dịch PDF Harvard 1 trang
    UI-->>User: Tải PDF hoàn thiện (dist/pdf/*.pdf)
```

### 9.1 Cấu Trúc Claims Của Stage Token (RFC 7519 HS256 JWT)
Được ký bằng khóa 256-bit `STAGE_SIGNING_KEY` từ `CompliantSecretVault`:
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
- **`payload_sha256`**: Từ chối ngay lập tức nếu payload bị thay đổi dù chỉ 1 ký tự giữa các giai đoạn.
- **`prev_jti`**: Nối chuỗi mật mã `S0` $\to$ `S1` $\to$ `S2` $\to$ `S3` $\to$ `S4`, ngăn chặn bỏ qua bước kiểm toán.

### 9.2 Giao Thức Gemini Web `Import code` (Chế Độ Zero-API Nhận Biết Toàn Bộ Mã Nguồn)
Khi đính kèm kho mã nguồn vào Gemini Web qua **`+` $\to$ `More uploads` $\to$ `<> Import code`**, CareerOS áp dụng `AIMode.GEMINI_WEB_IMPORT` (đặc tả đầy đủ tại [`.agents/protocols/gemini_web_import_code_protocol.md`](../../.agents/protocols/gemini_web_import_code_protocol.md)):
1. **Vệ sinh trước khi import**: Loại trừ `.env*`, khóa bí mật, `dist/`, `.git/` và `metadata/archive/`.
2. **Bắt tay khởi tạo (`BOOT_GEMINI_WEB_IMPORT`)**: Xác nhận ngữ cảnh SSOT và rào chắn qua `CANNED_GEMINI_WEB_HANDSHAKE`.
3. **4 Hợp đồng tác vụ**: `GW_TASK_TAILOR_CV`, `GW_TASK_UPDATE_SSOT`, `GW_TASK_AUDIT_REVIEW` và `GW_TASK_INTERVIEW_PREP`.
4. **Kiểm định cục bộ & đồng bộ**: Sinh gói prompt gọn nhẹ kèm token `S0` qua `AIProviderGateway.generate_gemini_web_import_package()`, xác thực JSON trả về qua `verify_and_advance_bridge()`, gửi `DELTA_SYNC` cho thay đổi nhỏ và import lại khi thay đổi $\ge 3$ tệp.

---

## 10. Kho Bí Mật Compliant Secret Vault & Khắc Phục Sự Cố Keyring

`CompliantSecretVault` (`scripts/core/secret_vault.py`) thực thi nguyên tắc Zero-Trust và Zero-Leakage cho toàn bộ thông tin xác thực:

### 10.1 Tích Hợp OS Keyring & Dự Phòng RAM Headless
1. **OS Keyring (`service_name="career-os-vault"`)**: Lưu trữ `GEMINI_API_KEY`, `OPENAI_API_KEY` và `STAGE_SIGNING_KEY` trong Windows Credential Locker, macOS Keychain hoặc Linux Secret Service.
2. **Dự Phòng RAM Cho Môi Trường Headless**: Trên máy chủ Linux không giao diện, Docker hoặc CI runner, vault tự động chuyển sang bộ nhớ RAM tạm (`_ephemeral_store` / `_shared_ephemeral_store`), tuyệt đối không ghi khóa xuống đĩa.

### 10.2 Quyền Được Lãng Quên (`wipe_all_secrets()`)
Nhấn nút **"Xóa toàn bộ Keys (Right to Erasure)"** trên thanh bên hoặc gọi `vault.wipe_all_secrets()` sẽ xóa đồng thời khóa trong OS Keyring, biến môi trường `os.environ`, kho RAM tạm và bảng ánh xạ PII hai chiều.

### 10.3 Khắc Phục Sự Cố Keyring Trên Linux
```bash
# Cài đặt backend SecretService trên Debian/Ubuntu Desktop
sudo apt-get install -y gnome-keyring libsecret-1-0
# (Môi trường headless tự động dùng RAM fallback mà không gián đoạn)
```

---

## 11. Bộ Kiểm Thử Đơn Vị & Xác Minh Trước Phát Hành

CareerOS tích hợp **175 kiểm thử tự động trên 16 module** tại `tests/`:

```text
tests/
├── __init__.py
├── test_backup_manager.py                 # 10 tests: Sao lưu snapshot, cắt tỉa khôi phục & chống Zip-Slip
├── test_bootstrap_dynamics.py             # 3 tests: Thay thế token động & thoát ký tự
├── test_campaign_tracker_xom.py           # 9 tests: Theo dõi chiến dịch đa JD & phân tích Theme Xóm
├── test_core_architecture.py              # 26 tests: Stage JWT, SecretVault, ADK, FastMCP
├── test_cv_ocr_parser.py                  # 11 tests: OCR CV chuẩn Harvard & phân tách thực thể
├── test_database_engine.py                # 11 tests: Động cơ SQLite WAL/FTS5 & cô lập đa hồ sơ
├── test_human_writing_and_coordination.py # 6 tests: HumanWritingSentinel & điều phối workflow
├── test_integration_pipeline.py           # 8 tests: Pipeline mật mã toàn trình & bộ chuyển đổi
├── test_pdk_skill_manager.py              # 9 tests: Kiểm định & khởi tạo kỹ năng PDK
├── test_red_team_rt01_to_rt16.py          # 19 tests: Hồi quy bảo mật 16 lỗi Red Team RT-01..RT-16
├── test_security_leakage.py               # 5 tests: Rào chắn Zero-Leakage (PII, đường dẫn, bí mật)
├── test_ssot_autofill.py                  # 11 tests: Chuẩn hóa & tự điền SSOT
├── test_system_optimization.py            # 6 tests: Lazy imports, tương thích CRLF & an toàn updater
├── test_ui_apptest.py                     # 7 tests: Mô phỏng Streamlit AppTest & khả năng chịu lỗi
├── test_ui_smoke.py                       # 12 tests: Xuất module UI & cô lập tiền tố widget key
└── test_updater.py                        # 22 tests: Xác minh cập nhật tự động đa nền tảng
```

### 11.1 Các Lệnh Kiểm Định Tiêu Chuẩn
```bash
# 1. Toàn bộ 175 kiểm thử
python3 -m unittest discover tests/ -v

# 2. Kiểm toán bảo mật & Zero-Leakage
python3 -m unittest tests/test_security_leakage.py -v

# 3. Kiểm thử khói bộ khởi chạy
python3 launcher.py --smoke-test
```

### 11.2 Đóng Gói Cục Bộ & Kiểm Toán Artifact (`packaging/build_local.py`)
1. Xác nhận `pyinstaller` và biên dịch `pyinstaller packaging/career_os.spec --noconfirm --clean`.
2. Chạy `ArtifactSecurityGuardrail` trên `dist/CareerOS/` để bảo đảm 0 tệp `.env*`, 0 đường dẫn máy phát triển, 0 email ngoài RFC 2606 hay số điện thoại thực.
3. Chạy `./dist/CareerOS/CareerOS --smoke-test` và xác nhận `CAREER_OS_SMOKE_TEST_OK` trong vòng 60 giây.

---

## 12. Phân Tích Chiến Dịch Đa JD & Lịch Sử Nâng Cấp Hồ Sơ (Động Cơ Theme Xóm)

> **Tri ân**: Module này được chuyển thể từ mẫu Google Sheets **"theme cho xóm"** (CV & Interview Tracker) do **CLO-Sơn** và cộng đồng **Xóm Data** thiết kế và chia sẻ miễn phí. CareerOS chỉ kế thừa cấu trúc phân tích và bộ từ vựng; kho mã nguồn không chứa dữ liệu cá nhân, CV mẫu hay đường dẫn riêng tư của tác giả.

### 12.1 Ánh Xạ Từ Mẫu Gốc Sang SQLite

| Sheet Trong Mẫu Gốc | Thành Phần CareerOS | Bảng / Hàm SQLite |
| :--- | :--- | :--- |
| `Application_Tracker` + `Data_Dictionary` | Hồ sơ ứng tuyển mở rộng | `application_tracker_meta` (1:1 với `applications`) |
| Các cột vòng phỏng vấn `R1..R4` | Chuẩn hóa thành dòng | `interview_rounds` (`UNIQUE(application_id, round_number)`) |
| `FollowUp_Log` | Nhật ký tương tác HR | `followup_logs` |
| `Lists_Config` | Từ vựng, trọng số & ngưỡng SLA | `.agents/protocols/campaign_tracker_xom_schema.json` |
| `Tracking` | Cockpit ưu tiên tuần | `get_weekly_tracking_cockpit()` |
| `Tổng quan & Dashboard` | Phễu phỏng vấn & nút thắt | `get_funnel_and_bottleneck_diagnostics()` |
| `Phân tích Keywords & Nhu cầu` | Nhu cầu thị trường & ROI từ khóa | `get_keyword_and_demand_analytics()` |
| *(Mới)* | Lịch sử nâng cấp hồ sơ | `profile_revisions` + `detect_stale_applications()` |

### 12.2 Quy Trình 1 Hồ Sơ × Nhiều JD
1. Cập nhật SSOT trong `metadata/` $\to$ gọi `record_profile_upgrade()` (hoặc nhấn **Snapshot Nâng cấp Hồ sơ** tại tab Auto CV Compiler) để tạo revision mới.
2. Gọi `detect_stale_applications()` để liệt kê các JD đang mở có `compiled_ssot_revision` cũ hơn revision hiện tại, sắp xếp theo điểm ưu tiên.
3. Tùy biến lại các JD cần thiết; `one_click_tailor.py` tự gắn revision mới nhất nếu database đã được khởi tạo.
4. Theo dõi cockpit tuần ở chế độ chỉ-đọc qua `python3 launcher.py --pdk campaign-stats`.

### 12.3 Ngưỡng Vận Hành Mặc Định

| Tham Số | Giá Trị | Ý Nghĩa |
| :--- | :---: | :--- |
| `due_soon_days` | 2 | Cảnh báo `due_soon` |
| `hr_followup_days` | 7 | Trạng thái `follow_up_hr_7d_plus` |
| `hr_ghosted_days` | 14 | Trạng thái `ghosted_14d_plus` |
| `top_priority_queue_limit` | 16 | Số mục tối đa trong hàng đợi ưu tiên |
| `optimize_every_n_revisions` | 25 | Chu kỳ tự nén `FTS5` + `WAL` |
