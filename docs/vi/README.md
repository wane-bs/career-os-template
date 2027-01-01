# SỔ TAY KIẾN TRÚC HỆ THỐNG & VẬN HÀNH (KIẾN TRÚC v2.2.3)
<!-- Trung Tâm Tài Liệu & Sổ Tay Tham Chiếu Kỹ Thuật Cho CareerOS -->

> 🌐 **Ngôn ngữ**: [English](../README.md) | **Tiếng Việt**
> **Điều hướng**: [← README (VI)](../../README.vi.md) • [Cẩm Nang Vận Hành](SYSTEM_GUIDE.md) • [Sổ Tay PDK](PDK_DEVELOPER_GUIDE.md) • [Ghi Chú v2.2](RELEASE_NOTES_v2.2.md) • [Hướng Dẫn Phát Hành](PUBLISH_GUIDE.md) • [Quy Tắc Hệ Thống](RULE.md)

Chào mừng đến với **Trung Tâm Tài Liệu & Sổ Tay Kiến Trúc Hệ Thống CareerOS**. Sử dụng bảng chỉ mục bên dưới để đi thẳng tới tài liệu phù hợp với vai trò của bạn (bằng tiếng Việt hoặc tiếng Anh), hoặc tiếp tục đọc để nắm trọn kiến trúc 5 tầng, phân cấp quyền lực dữ liệu và ma trận sentinel.

## 🧭 Chỉ Mục Trung Tâm Tài Liệu

| Vai Trò / Mục Tiêu | Bản Tiếng Việt | Bản Tiếng Anh (Chuẩn Gốc) | Nội Dung Chính |
| :--- | :--- | :--- | :--- |
| **Bắt Đầu Nhanh & Tổng Quan** | [`README.vi.md`](../../README.vi.md) | [`README.md`](../../README.md) | Cài đặt nhanh, tổng quan Streamlit UI, tải gói độc lập, cấu trúc repo |
| **Vận Hành & Xử Lý Sự Cố** | [`SYSTEM_GUIDE.md`](SYSTEM_GUIDE.md) | [`../SYSTEM_GUIDE.md`](../SYSTEM_GUIDE.md) | Vòng LIA, xử lý tràn trang, 5 chế độ launcher, FastMCP, Prompt Bridge, Secret Vault, Theme Xóm |
| **Lập Trình Viên & Kỹ Năng PDK** | [`PDK_DEVELOPER_GUIDE.md`](PDK_DEVELOPER_GUIDE.md) | [`../PDK_DEVELOPER_GUIDE.md`](../PDK_DEVELOPER_GUIDE.md) | 6 kỹ năng cốt lõi, tạo skill tùy biến (`--pdk`), `StageTokenManager`, `CompliantSecretVault`, ADK APIs |
| **Phát Hành & Cài Đặt Người Dùng** | [`PUBLISH_GUIDE.md`](PUBLISH_GUIDE.md) | [`../../PUBLISH_GUIDE.md`](../../PUBLISH_GUIDE.md) | Fork, `bootstrap.py`, kiểm toán Zero-Leakage, GitHub Actions release đa nền tảng |
| **Quản Trị & Đặc Tả Dự Án** | [`RULE.md`](RULE.md) • [`PROJECT.md`](PROJECT.md) | [`../../RULE.template.md`](../../RULE.template.md) • [`../../PROJECT.md`](../../PROJECT.md) | Quy tắc quyền lực SSOT, cây thư mục chuẩn, danh mục 19 module lõi v2.2.3 |
| **Danh Mục Hồ Sơ Ứng Tuyển** | [`metadata/applications/README.vi.md`](../../metadata/applications/README.vi.md) • [`archived/README.vi.md`](../../metadata/applications/archived/README.vi.md) | [`metadata/applications/README.md`](../../metadata/applications/README.md) • [`archived/README.md`](../../metadata/applications/archived/README.md) | Vòng đời hồ sơ `active/` so với lưu trữ lạnh `archived/` |
| **Quy Tắc & Giao Thức AI Agent** | *(Giữ chuẩn gốc cho Agent)* | [`scripts/AGENTS.md`](../../scripts/AGENTS.md) • [`SKILLS_REGISTRY.md`](../../.agents/skills/SKILLS_REGISTRY.md) | Quy tắc vận hành Agent, cô lập khóa widget, ma trận công cụ, mẫu phản hồi |
| **Lịch Sử Phát Hành** | [`v2.2`](RELEASE_NOTES_v2.2.md) • [`v2.1`](RELEASE_NOTES_v2.1.md) • [`v2.0`](RELEASE_NOTES_v2.0.md) | [`v2.2 (EN)`](../RELEASE_NOTES_v2.2.md) • [`v2.1 (EN)`](../RELEASE_NOTES_v2.1.md) • [`v2.0 (EN)`](../RELEASE_NOTES_v2.0.md) | Toàn bộ thay đổi từ v2.0.0 tới v2.2.3 (16 bản vá Red Team `RT-01`–`RT-16`) |

---

## 1. Kiến Trúc Đa Chế Độ Tách Rời (Kiến Trúc v2.2.3)

CareerOS tách biệt bằng chứng thực nghiệm khỏi định dạng xuất bản bằng các bộ chuyển đổi Python tất định, mã trạng thái mật mã và bộ khởi chạy hợp nhất, giúp triệt tiêu trôi dạt ngữ cảnh và lỗi biên dịch trên môi trường web, CLI, PDK và MCP.

```mermaid
flowchart TD
    subgraph Layer0["0. Bộ Khởi Chạy Hợp Nhất (launcher.py)"]
        LAUNCHER["launcher.py<br/><i>LauncherModeDispatcher</i>"]
        LAUNCHER -->|Mặc định| UI["Streamlit UI (ui_app.py & scripts/ui/)<br/>Tự dò cổng từ 8501"]
        LAUNCHER -->|--mcp| MCP["Máy chủ FastMCP stdio (scripts/core/mcp_server.py)<br/>Không log stdout"]
        LAUNCHER -->|--cli| CLI["CLI Nội Tiến Trình (SafeProcessAdapter)<br/>Chống Fork-Bomb"]
        LAUNCHER -->|--pdk| PDK["PDK Developer CLI (scripts/core/pdk_cli.py)<br/>Skills, MCP Config & Campaign Stats"]
        LAUNCHER -->|--smoke-test| SMOKE["SmokeTestSentinel<br/>Thư mục tạm cô lập"]
    end

    subgraph Layer1["1. Tầng Dữ Liệu & Khế Ước SSOT"]
        GT["GROUND_TRUTH.template.md<br/><i>Neo Danh Tính Chuẩn</i>"]
        PROF["profile.template.md<br/><i>Liên Hệ & Học Vấn Xác Thực</i>"]
        PORT["metadata/portfolio/<br/><i>Bản Ghi STAR YAML Frontmatter</i>"]
        ROADMAP["metadata/career_roadmap/<br/><i>Lộ Trình 5 Giai Đoạn & Ma Trận LIA</i>"]
        APPS["metadata/applications/<br/><i>Hồ Sơ Ứng Tuyển active/</i>"]
    end

    subgraph Layer2["2. Điều Phối Agent, Cổng AI & Kho Bí Mật"]
        VAULT["CompliantSecretVault (scripts/core/secret_vault.py)<br/>• OS Keyring & Dự phòng RAM<br/>• Quyền Được Lãng Quên (wipe_all_secrets)<br/>• Ẩn Danh / Phục Hồi PII Đảo Ngược"]
        GATEWAY["AIProviderGateway (scripts/core/adk_orchestrator.py)<br/>• BYOK (Google ADK + SafeSSL OpenAI Fallback)<br/>• FastMCP 4 Công Cụ (stdio)<br/>• Zero-API Prompt Bridge (S0 JWT)<br/>• Gemini Web Import Code (Chỉ-Đọc)"]
        REACT["Động Cơ ReAct (scripts/react_update_engine.py)<br/>Thought &rarr; Action &rarr; Observation"]
        VAULT <--> GATEWAY
        PORT --> REACT
        GT -.-> REACT
        PROF -.-> REACT
    end

    subgraph Layer3["3. Động Cơ Trạng Thái Mật Mã (RFC 7519 JWT)"]
        TOKEN_MGR["StageTokenManager (scripts/core/stage_token.py)<br/>HS256 JWT ký bằng STAGE_SIGNING_KEY"]
        S0["S0: Neo SSOT"] -->|prev_jti| S1["S1: Tùy Biến"]
        S1 -->|prev_jti| S2["S2: Kiểm Định Sentinel"]
        S2 -->|prev_jti| S3["S3: Sẵn Sàng Biên Dịch"]
        S3 -->|prev_jti| S4["S4: Hoàn Tất Bàn Giao"]
        TOKEN_MGR -.-> S0
    end

    subgraph Layer4["4. Bộ Sentinel Tự Động & 175 Kiểm Thử"]
        SSOT_S["validate_ssot.py<br/><i>Nums(Payload) &sube; Nums(SSOT)</i>"]
        RULE_S["validate_cv_rules.py<br/><i>YAML Schema & Liên Kết Dự Án</i>"]
        ATS_S["pdftotext ATS Scanner<br/><i>Độ Phủ Từ Khóa (&ge; 80%)</i>"]
        TEST_S["175 Kiểm Thử Đơn Vị (tests/)<br/><i>Dynamics, Core, Integration, UI, Red Team, Leakage</i>"]
        SMOKE_S["launcher.py --smoke-test<br/><i>CAREER_OS_SMOKE_TEST_OK</i>"]
    end

    subgraph Layer5["5. Tầng Trình Bày, UI Tabs & Bộ Chuyển LaTeX Tất Định"]
        UI_TABS["ui_app.py (Streamlit)<br/>Tab 1: SSOT | Tab 2: CV Compiler | Tab 3: Interview"]
        ADAPTER["LaTeXSafeAdapter (scripts/core/latex_adapter.py)<br/><i>Tự Thoát Ký Tự Đặc Biệt LaTeX</i>"]
        TEX["cv/Harvard_Master_Resume.template.tex<br/><i>Mẫu Harvard Kèm Block Markers</i>"]
        COMPILER["scripts/compile_cv.py<br/><i>pdflatex đa pass + pdfinfo (Đúng 1 Trang)</i>"]
        PDF["dist/pdf/*.pdf<br/><i>CV Harvard 1 Trang Xác Thực</i>"]
    end

    UI --> UI_TABS
    GATEWAY <==> TOKEN_MGR
    TOKEN_MGR <==> Layer4
    Layer4 --> ADAPTER
    ADAPTER --> TEX
    TEX --> COMPILER
    COMPILER --> PDF
    PDF --> ATS_S
    PDF --> SSOT_S
    PDF --> RULE_S
```

---

## 2. Phân Cấp Quyền Lực Dữ Liệu 4 Tầng

Quyền lực dữ liệu được thực thi nghiêm ngặt theo thứ tự:

```text
metadata/core/GROUND_TRUTH.md >> metadata/core/ >> metadata/career_roadmap/ >> metadata/portfolio/ >> metadata/applications/ >> cv/*.tex >> metadata/archive/ (CẤM)
```

- **Tầng 1 (Core)**: Hằng số danh tính chuẩn (`GROUND_TRUTH.md`), thông tin liên hệ & học vấn xác thực (`profile.md`), danh mục kỹ năng và triết lý sự nghiệp.
- **Tầng 1.5 (Roadmap)**: Bản thiết kế sự nghiệp 5 giai đoạn, ma trận năng lực 5 trục LIA và kế hoạch hành động theo quý.
- **Tầng 2 (Portfolio)**: Kinh nghiệm STAR, dự án kỹ thuật và chứng chỉ chính thức có cấu trúc YAML Frontmatter.
- **Tầng 3 (Applications)**: Hồ sơ ứng tuyển theo từng nhà tuyển dụng (`active/`) và `tailored_payload.json`.
- **Tầng 4 (Archive)**: Hồ sơ lịch sử đã đóng (`archived/`) được bỏ qua tự động bởi `.agents/hooks/applications_filter.json`.

---

## 3. Máy Trạng Thái Vòng Đời Hồ Sơ Ứng Tuyển

Hồ sơ ứng tuyển đi qua 5 trạng thái tất định để duy trì tốc độ quét $O(1)$ trên thư mục `active/`:

```mermaid
stateDiagram-v2
    [*] --> draft: Tạo thư mục trong active/[role]/
    draft --> validated: Hoàn thiện context.md và tailored_payload.json (Đạt SSOT)
    validated --> compiled: compile_cv.py --payload (Đạt chuẩn 1 trang)
    compiled --> applied: Nộp CV và gắn thẻ git applied/[role]-[YYYYMMDD]
    applied --> archived: Kết thúc đợt tuyển dụng: Chuyển sang applications/archived/
    archived --> [*]
```

---

## 4. Bộ Sentinel Tất Định & Hệ Thống Kiểm Định

CareerOS tích hợp sẵn bộ sentinel tự động và hệ thống kiểm thử 175 test:

| Công Cụ / Sentinel Script | Vai Trò Kỹ Thuật | Tiêu Chuẩn Đạt |
| :--- | :--- | :--- |
| **`scripts/validate_ssot.py`** | Kiểm toán toàn vẹn dữ liệu, chặn email/danh tính cấm, đối soát số liệu định lượng ($\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$). | Exit code 0, 470+ assertions đạt. |
| **`scripts/validate_cv_rules.py`** | Kiểm tra YAML Frontmatter, xác thực liên kết GitHub và đo độ phủ từ khóa ATS trên PDF qua `pdftotext`. | Exit code 0, ATS Keyword Match $\ge 80\%$. |
| **`scripts/tailor_pipeline.py`** | Thoát ký tự đặc biệt LaTeX (`LaTeXSafeAdapter`), kiểm tra giới hạn 160 ký tự/bullet, bơm payload vào template. | Exit code 0, self-test đạt. |
| **`scripts/react_update_engine.py`** | Động cơ tương tác DSPy ReAct phân loại 5 ý định cập nhật và sinh mẫu phản hồi chuẩn hóa. | Exit code 0, độ chính xác phân loại 100%. |
| **`scripts/compile_cv.py`** | Biên dịch đa pass `pdflatex`, cô lập tệp `.aux` vào `dist/aux/`, kiểm tra `Pages == 1` bằng `pdfinfo`. | Exit code 0, xuất PDF đúng 1 trang. |
| **`tests/` (175 Unit Tests)** | Kiểm thử bootstrap, tầng lõi mật mã, SQLite FTS5, phân tích chiến dịch, OCR, UI smoke/AppTest, Red Team `RT-01`–`RT-16` và Zero-Leakage. | Exit code 0, 175 tests OK. |
| **`launcher.py --smoke-test`** | Kiểm thử khói trong thư mục tạm cô lập: nạp module, kiểm tra vault, cấp phát StageToken S0 và xuất MCP config. | Exit code 0, in ra `CAREER_OS_SMOKE_TEST_OK`. |
| **`packaging/build_local.py`** | Rà soát an ninh gói đóng gói PyInstaller (`ArtifactSecurityGuardrail`), chặn `.env*`, PII và đường dẫn máy cục bộ. | Exit code 0, kiểm toán toàn bộ `dist/CareerOS/`. |

---

## 5. Tài Liệu Vận Hành & Ghi Chú Phát Hành

- **Cẩm nang vận hành & xử lý sự cố**: [SYSTEM_GUIDE.md](SYSTEM_GUIDE.md) (5 chế độ launcher, FastMCP, Prompt Bridge, Secret Vault, tràn trang, Theme Xóm).
- **Sổ tay lập trình viên & kỹ năng PDK**: [PDK_DEVELOPER_GUIDE.md](PDK_DEVELOPER_GUIDE.md) (6 kỹ năng cốt lõi, `--pdk` CLI, Core Python APIs).
- **Ghi chú phát hành theo phiên bản**:
  - [RELEASE_NOTES_v2.2.md](RELEASE_NOTES_v2.2.md): Kiến trúc CareerOS v2.2.0 – v2.2.3 (SafeSSL/OpenAI Fallback, Harvard CV OCR, SQLite FTS5 & 16 bản vá Red Team).
  - [RELEASE_NOTES_v2.1.md](RELEASE_NOTES_v2.1.md): Kiến trúc CareerOS v2.1.0 (Bộ khởi chạy hợp nhất, đóng gói đa nền tảng, Stage Tokens & FastMCP).
  - [RELEASE_NOTES_v2.0.md](RELEASE_NOTES_v2.0.md): Kiến trúc CareerOS v2.0.0 (Nền tảng DSPy Program-Centric).
