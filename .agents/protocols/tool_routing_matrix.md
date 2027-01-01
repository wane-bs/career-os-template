# TOOL, SKILL, FASTMCP & AI MODE ROUTING MATRIX (ARCHITECTURE v2.2.3)

> **Navigation**: [← Master Rules](../../RULE.template.md) • [Docs Hub](../../docs/README.md) • [Skills Registry](../skills/SKILLS_REGISTRY.md) • [Canned Responses](canned_responses.md) • [Gemini Web Import Code](gemini_web_import_code_protocol.md)

> This document defines the explicit dispatching rules connecting candidate intents, workspace skills, FastMCP server tools, AI execution modes, and cryptographic Stage Token transitions.

---

## 1. Matrix Overview & Execution Routing

```mermaid
flowchart TD
    INPUT["Candidate Input / Operation"] --> ROUTER{"Intent & Mode Router"}

    subgraph FastMCP_Pipeline["FastMCP Tool Pipeline (scripts/core/mcp_server.py)"]
        T1["get_ssot_context()<br/>&rarr; Issues S0 Stage JWT"]
        T2["submit_tailored_payload()<br/>&rarr; Verifies S0/S1 &rarr; Emits S2 Stage JWT"]
        T3["run_sentinel_audit()<br/>&rarr; Verifies S2 &rarr; Emits S3 Stage JWT"]
        T4["compile_cv_pdf()<br/>&rarr; Verifies S3 &rarr; Emits S4 Stage JWT"]
        
        T1 -->|prev_jti| T2
        T2 -->|prev_jti| T3
        T3 -->|prev_jti| T4
    end

    subgraph AI_Modes["4 AI Provider Gateways (scripts/core/adk_orchestrator.py)"]
        M_BYOK["1. Direct API (BYOK)<br/>Google ADK LlmAgent / LoopAgent"]
        M_MCP["2. Local FastMCP Server<br/>stdio Transport for Desktop Clients"]
        M_BRIDGE["3. Zero-API Prompt Bridge<br/>S0 JWT + PII Masked Prompt Bundle"]
        M_GEMINI_IMPORT["4. Gemini Web Import Code<br/>Codebase-Aware Read-Only Snapshot + S0 JWT"]
    end

    subgraph Launcher_Modes["Launcher Operational Modes (launcher.py)"]
        L_UI["Default: Interactive Streamlit UI"]
        L_MCP["--mcp: FastMCP stdio Server"]
        L_CLI["--cli &lt;script&gt;: In-Process CLI Runner"]
        L_PDK["--pdk &lt;cmd&gt;: PDK Skills &amp; Campaign Stats"]
        L_SMOKE["--smoke-test: Subsystem Smoke Test"]
    end

    ROUTER -->|"Desktop MCP Client (Claude/Cursor)"| FastMCP_Pipeline
    ROUTER -->|"AI Provider Gateway Selection"| AI_Modes
    ROUTER -->|"Execution Invocation"| Launcher_Modes
```

---

## 2. Dispatching & Tool Invocation Rules

| Ý Định Cập Nhật / Tác Vụ | AI Mode / Workspace Skills | FastMCP Tool / MCP Server | Python Tools Tất Định Bắt Buộc | Rào Chắn Kiểm Định (Guardrails) |
| :--- | :--- | :--- | :--- | :--- |
| **`INTENT_UPDATE_EXPERIENCE`** | `cv-ssot`, `career-path-lia` | (Tùy chọn FastMCP) | `scripts/validate_ssot.py`, `scripts/tailor_pipeline.py` | Kiểm tra $\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$, tối đa 4 bullets, độ dài $\le 160$ ký tự. |
| **`INTENT_UPDATE_PROJECT`** | `cv-ssot`, `core-test` | `stitch` (khi sinh UI component) | `scripts/validate_cv_rules.py` | Kiểm tra tính hợp lệ của liên kết GitHub/Demo repository. |
| **`INTENT_UPDATE_CREDENTIAL`** | `cv-ssot` | `google-developer-knowledge` | `scripts/validate_ssot.py` | Quét chặn Forbidden Terms (chứng chỉ không chính thức hoặc chưa qua sát hạch). |
| **`INTENT_UPDATE_CORE_PROFILE`**| `cv-ssot` | (Không) | `scripts/validate_ssot.py` | Đối soát 2 chiều đồng bộ tuyệt đối giữa `profile.md` và `GROUND_TRUTH.md`. |
| **`INTENT_UPDATE_ROADMAP_LIA`** | `career-path-lia`, `talent-pool-manager` | `notebooklm` (tổng hợp báo cáo) | `git tag applied/...` | Kiểm tra tính liên tục của 5 giai đoạn sự nghiệp. |
| **`INTENT_INGEST_JD_TAILOR`** | `job-application-architect`, `cv-generator` | `FastMCP: submit_tailored_payload` | `scripts/compile_cv.py --payload`, `pdftotext` | Kiểm tra `Pages == 1` và tính toán ATS Keyword Match. |
| **`MCP_FETCH_SSOT`** | `cv-ssot` | `FastMCP: get_ssot_context` | `StageTokenManager.issue_token(S0)` | Khởi tạo token `S0_INIT`, nạp context từ `metadata/core/` và `metadata/portfolio/`. |
| **`MCP_SUBMIT_PAYLOAD`** | `cv-generator` | `FastMCP: submit_tailored_payload` | `LaTeXSafeAdapter`, `TailorEngine` | Xác thực token S0/S1, kiểm tra anti-traversal, xuất LaTeX sang `dist/aux/`, phát hành S2. |
| **`MCP_AUDIT_SENTINELS`** | `core-test` | `FastMCP: run_sentinel_audit` | `SSOTSentinel`, `CVRulesSentinel` | Xác thực token S2, kiểm tra 0 vi phạm SSOT và liên kết CV, phát hành S3. |
| **`MCP_COMPILE_PDF`** | (LaTeX Engine) | `FastMCP: compile_cv_pdf` | `scripts/compile_cv.py`, `pdfinfo` | Xác thực token S3, kiểm tra anti-traversal, biên dịch PDF 1 trang strict, phát hành S4_COMPLETE. |
| **`GEMINI_WEB_IMPORT_CODE`** | `cv-ssot`, `cv-generator`, `job-application-architect` | (Zero-API — Gemini Web `<> Import code`) | `AIProviderGateway.generate_gemini_web_import_package`, `verify_and_advance_bridge`, `scripts/validate_ssot.py`, `scripts/compile_cv.py` | Handshake `BOOT_GEMINI_WEB_IMPORT`, loại trừ `metadata/archive/` & `.env`, mask PII JD, xác thực S0 $\to$ S2 $\to$ S3 cục bộ. |

---

## 3. Protocol for AI Provider Modes & Stage Token Lifecycle

### 3.1 AI Provider Mode Routing Contracts
1. **`AIMode.BYOK` (Direct API)**:
   - Dùng khi người dùng cấu hình API key cá nhân (`GEMINI_API_KEY` hoặc `OPENAI_API_KEY`) trong OS Vault.
   - Sử dụng Google ADK `LlmAgent` hoặc `LoopAgent` với lifecycle callbacks: tự động mask PII trước khi gửi đến model và unmask khi nhận kết quả.
2. **`AIMode.MCP` (Local FastMCP Server)**:
   - Dùng cho Claude Desktop hoặc Cursor kết nối qua stdio.
   - Giao tiếp thuần túy qua 4 công cụ FastMCP; zero stdout logging đảm bảo tính toàn vẹn của JSON-RPC.
3. **`AIMode.BRIDGE` (Zero-API Prompt Bridge)**:
   - Hoàn toàn miễn phí, không yêu cầu API key.
   - `generate_bridge_package`: Sinh mã S0 JWT kèm prompt đã mask PII để dán vào Web AI (Claude/ChatGPT/Gemini Web).
   - `verify_and_advance_bridge`: Dán JSON phản hồi để xác thực token S0, phục hồi PII, kiểm toán SSOT và chuyển tiếp sang token S3.
4. **`AIMode.GEMINI_WEB_IMPORT` (Gemini Web `<> Import code` Codebase-Aware Protocol)**:
   - Dành riêng cho quy trình đính kèm trực tiếp kho mã nguồn vào Gemini Web qua **`+` $\to$ `More uploads` $\to$ `<> Import code`** (xem đặc tả chi tiết tại `.agents/protocols/gemini_web_import_code_protocol.md`).
   - `generate_gemini_web_import_package`: Sinh mã S0 JWT (`ai_mode="GEMINI_WEB_IMPORT"`), danh mục đường dẫn tương đối (`manifest`) và prompt gọn nhẹ (không nhồi lại toàn bộ nội dung SSOT đã import), tự động mask PII trong JD.
   - Hỗ trợ 4 hợp đồng tác vụ chuẩn hóa (`GW_TASK_TAILOR_CV`, `GW_TASK_UPDATE_SSOT`, `GW_TASK_AUDIT_REVIEW`, `GW_TASK_INTERVIEW_PREP`) cùng cơ chế đồng bộ thay đổi `DELTA_SYNC`.
   - `verify_and_advance_bridge`: Xác thực JSON trả về từ Gemini Web, bảo toàn `ai_mode="GEMINI_WEB_IMPORT"`, chạy kiểm toán SSOT S2 và phát hành token S3 sẵn sàng biên dịch cục bộ.

### 3.2 Stage Token Transition Hash Chain
Mọi công cụ và gateway phải tuân thủ nghiêm ngặt chuỗi xích mật mã:
$$\text{S0 (SSOT Grounding)} \xrightarrow{\text{prev\_jti}} \text{S1 (Tailor)} \xrightarrow{\text{prev\_jti}} \text{S2 (Audit)} \xrightarrow{\text{prev\_jti}} \text{S3 (Compile Ready)} \xrightarrow{\text{prev\_jti}} \text{S4 (Complete Delivery)}$$

---

## 4. Launcher CLI Dispatching Modes

| Tham Số Dòng Lệnh | Chế Độ Khởi Chạy | Tiến Trình Thực Thi |
| :--- | :--- | :--- |
| `launcher.py` (hoặc `./CareerOS`) | Default Interactive UI | Tìm cổng mở (8501) và khởi chạy Streamlit `ui_app.py`. |
| `launcher.py --mcp` | FastMCP stdio Server | Chạy máy chủ FastMCP với log cách ly vào `career_os.log` và `stderr`. |
| `launcher.py --cli <script> [args]` | In-Process CLI Runner | Chạy in-process script (`bootstrap`, `validate_ssot`, `validate_cv_rules`, `tailor_pipeline`, `compile_cv`) qua `SafeProcessAdapter`. |
| `launcher.py --pdk <cmd> [args]` | PDK Developer CLI | Quản lý skills (`list`, `create-skill`, `validate-skill`, `info`), `export-mcp-config`, và `campaign-stats`. |
| `launcher.py --smoke-test` | Subsystem Smoke Test | Chạy kiểm thử khói trong thư mục tạm, xuất marker `CAREER_OS_SMOKE_TEST_OK`. |
