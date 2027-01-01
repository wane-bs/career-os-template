# QUY TẮC HỆ THỐNG & KIẾN TRÚC SINGLE SOURCE OF TRUTH (SSOT) (v2.2.3)
<!-- Bản tham chiếu tiếng Việt chỉ-đọc; tệp gốc cho bootstrap.py và AI Agent là RULE.template.md -->

> 🌐 **Ngôn ngữ**: [English (Tệp Mẫu Chuẩn Gốc)](../../RULE.template.md) | **Tiếng Việt (Bản Tham Chiếu)**
> **Điều hướng**: [← README (VI)](../../README.vi.md) • [Trung Tâm Tài Liệu](README.md) • [Cẩm Nang Vận Hành](SYSTEM_GUIDE.md) • [Sổ Tay PDK](PDK_DEVELOPER_GUIDE.md) • [Quy Tắc Scripts](../../scripts/AGENTS.md) • [Danh Mục Kỹ Năng](../../.agents/skills/SKILLS_REGISTRY.md)

> [!NOTE]
> Tệp này là bản dịch tham chiếu tiếng Việt chỉ-đọc. Tệp nguồn chuẩn để `scripts/bootstrap.py` sinh `RULE.md` và cho AI Agent nạp ngữ cảnh là [`RULE.template.md`](../../RULE.template.md).

---

## 1. TẦM NHÌN & TRIẾT LÝ THIẾT KẾ

* **Trừu tượng lõi**: Hệ điều hành sự nghiệp cá nhân tách biệt hoàn toàn dữ liệu bằng chứng thực nghiệm (`metadata/`) khỏi các định dạng trình bày (`cv/` cho LaTeX và portfolio web).
* **Nguyên tắc thiết kế**:
  * **Single Source of Truth (SSOT)**: Mọi trạng thái chuẩn mực và thông tin cá nhân chỉ tồn tại duy nhất trong `metadata/core/profile.md` và `metadata/core/`. Toàn bộ mẫu CV (`cv/*.tex`) và kênh trình bày bên ngoài đều là tầng tiêu thụ dẫn xuất.
  * **Phân Cấp Quyền Lực Dữ Liệu**:
    $$\text{metadata/core/GROUND\_TRUTH.md} \gg \text{metadata/core/} \gg \text{metadata/career\_roadmap/} \gg \text{metadata/portfolio/} \gg \text{metadata/applications/} \gg \text{cv/*.tex} \gg \text{metadata/archive/ (CẤM)}$$
  * **Cô Lập Ranh Giới Nghiêm Ngặt**:
    - Tuyệt đối không ghi cứng bí mật, access token hay thông tin đăng nhập vào lịch sử commit.
    - Cổng công khai (`README.md` / `README.vi.md`) phải gọn nhẹ; tài liệu kỹ thuật chi tiết đặt trong `docs/` và `docs/vi/`.
    - Cấm xóa không phép các thư mục nguồn (`metadata/`, `cv/`, `scripts/`, `docs/`, `.agents/`).

---

## 2. CẤU TRÚC THƯ MỤC CHUẨN

Cây thư mục đầy đủ từng tệp được duy trì tại [`RULE.template.md §2`](../../RULE.template.md#2-canonical-directory-structure), gồm 8 khối chính:

| Khối Thư Mục | Vai Trò Cốt Lõi |
| :--- | :--- |
| **Root** (`launcher.py`, `ui_app.py`, `pyproject.toml`, `template.config.json`, `README.md`, `README.vi.md`, `PUBLISH_GUIDE.md`, `PROJECT.md`, `RULE.template.md`) | Điểm khởi chạy hợp nhất (UI, MCP, CLI, PDK, Smoke), cấu hình tham số động và tài liệu cổng. |
| **`.agents/`** (`hooks/`, `protocols/`, `skills/`, `workflows/`) | Bộ lọc O(1) hồ sơ, 6 kỹ năng PDK cốt lõi, giao thức định tuyến/canned responses/Gemini Web Import và 3 quy trình chuẩn. |
| **`.github/workflows/`** (`ci.yml`, `release.yml`) | Kiểm thử CI tự động (175 tests) và pipeline phát hành đa nền tảng Win/Linux/macOS. |
| **`cv/`** (`Harvard_Master_Resume.template.tex`, `AGENTS.md`) | Tầng xuất bản LaTeX chuẩn Harvard 1 trang với Block Markers (cấm AI sửa trực tiếp `.tex`). |
| **`dist/`** (`aux/`, `pdf/`) | Cô lập tệp phụ biên dịch LaTeX và tệp PDF 1 trang thành phẩm. |
| **`docs/` & `docs/vi/`** | Trung tâm tài liệu song ngữ Anh – Việt (`README`, `SYSTEM_GUIDE`, `PDK_DEVELOPER_GUIDE`, `RELEASE_NOTES_v2.0..v2.2`). |
| **`metadata/`** (`core/`, `career_roadmap/`, `portfolio/`, `applications/`) | Kho lưu trữ SSOT 4 tầng và hồ sơ ứng tuyển `active/` / `archived/`. |
| **`scripts/` & `tests/`** (`scripts/core/` 19 module, `scripts/ui/` 4 module, `tests/` 16 module / 175 tests) | Thư viện OOP lõi, giao diện Streamlit và bộ kiểm thử hồi quy + Zero-Leakage. |

---

## 3. NEO DỮ LIỆU BẤT BIẾN (CANONICAL CONSTANTS)

Mỗi ứng viên thiết lập chuẩn bất biến tại `metadata/core/GROUND_TRUTH.md`:
- **Họ và tên chuẩn**: `[CANDIDATE_NAME]`
- **Email chính**: `[CONTACT_EMAIL]`
- **Số điện thoại**: `[PHONE_NUMBER]`
- **Tình trạng học vị**: `[GRADUATION_STATUS]` tại `[UNIVERSITY_NAME]`
- **Điểm GPA chính thức**: `[GPA]`
- **Định hướng mục tiêu**: `[TARGET_ROLE]`

---

## 4. GIAO THỨC KIỂM ĐỊNH CỤC BỘ

Trước khi commit hoặc gửi thay đổi:
```bash
# 1. Kiểm toán toàn vẹn SSOT & xác thực số liệu
python3 scripts/validate_ssot.py

# 2. Kiểm tra quy tắc CV, liên kết & độ phủ từ khóa ATS
python3 scripts/validate_cv_rules.py

# 3. Biên dịch Master Resume kèm Page Count Sentinel (đúng 1 trang)
python3 scripts/compile_cv.py Harvard_Master_Resume.template.tex
# (Hoặc sau bootstrap: python3 scripts/compile_cv.py Harvard_Master_Resume.tex)

# 4. Chạy trọn bộ 175 kiểm thử & kiểm toán Zero-Leakage
python3 -m unittest discover tests/ -v
python3 -m unittest tests/test_security_leakage.py -v

# 5. Kiểm thử khói bộ khởi chạy hợp nhất
python3 launcher.py --smoke-test
```

---

## 5. TƯƠNG TÁC DSPY REACT, TRẠNG THÁI MẬT MÃ & GIAO THỨC AGENT

1. **Vòng Nạp ReAct**: Agent thực thi vòng 4 bước tại `.agents/workflows/information_update_react_workflow.md`:
   $$\text{Thought} \longrightarrow \text{Action} \longrightarrow \text{Observation} \longrightarrow \text{Final Answer}$$
2. **Neo Số Liệu Thực Nghiệm**: Mọi con số người dùng cung cấp phải được neo trong `verified_numbers` của YAML Frontmatter tương ứng.
3. **Phản Hồi Chuẩn Hóa**: Mọi xác nhận tương tác tuân thủ `.agents/protocols/canned_responses.md`.
4. **Cấm Sửa Trực Tiếp LaTeX**: Mọi tùy biến chỉ xuất ra `tailored_payload.json` và biên dịch qua `scripts/compile_cv.py --payload`.
5. **Chuỗi Stage Token Mật Mã (RFC 7519 HS256 JWT)**: Mọi chuyển trạng thái được kiểm soát bởi `StageTokenManager` (`S0` $\to$ `S1` $\to$ `S2` $\to$ `S3` $\to$ `S4`) kèm `payload_sha256` và `prev_jti`.
6. **Quản Trị Kho Bí Mật (`CompliantSecretVault`)**: Lưu khóa trong OS Keyring (`career-os-vault`), tự động dự phòng RAM ở môi trường headless, hỗ trợ Quyền Được Lãng Quên (`wipe_all_secrets()`) và ẩn danh PII đảo ngược (`mask_pii_payload()` / `restore_pii_payload()`).
7. **Quy Tắc Máy Chủ FastMCP**: Cung cấp 4 công cụ mật mã qua `stdio`, tuyệt đối không in log ra `stdout` và luôn xác thực chống path-traversal (`_verify_path_within_root`).
8. **Giao Thức Gemini Web `Import code` (`AIMode.GEMINI_WEB_IMPORT`)**: Tuân thủ `.agents/protocols/gemini_web_import_code_protocol.md`, trung thực chế độ chỉ-đọc, khởi tạo `BOOT_GEMINI_WEB_IMPORT`, dùng 4 hợp đồng tác vụ `GW_TASK_*` và kiểm định cục bộ trước khi xuất PDF.
