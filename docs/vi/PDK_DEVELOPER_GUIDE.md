# SỔ TAY PHÁT TRIỂN CAREEROS (PDK) & LÕI AGENT (v2.2.3)
<!-- Tài Liệu Tham Chiếu Lập Trình Cho Custom Skills, FastMCP, ADK Gateways & StageToken Engine -->

> 🌐 **Ngôn ngữ**: [English](../PDK_DEVELOPER_GUIDE.md) | **Tiếng Việt**
> **Điều hướng**: [← Trung Tâm Tài Liệu](README.md) • [README (VI)](../../README.vi.md) • [Cẩm Nang Vận Hành](SYSTEM_GUIDE.md) • [Ghi Chú v2.2](RELEASE_NOTES_v2.2.md) • [Danh Mục Kỹ Năng](../../.agents/skills/SKILLS_REGISTRY.md)

Chào mừng đến với **CareerOS Product Development Kit (PDK)**. Tài liệu này cung cấp kiến trúc kỹ thuật và hướng dẫn thực hành để mở rộng CareerOS, xây dựng kỹ năng Agent tùy biến, triển khai công cụ FastMCP và tích hợp các mô hình AI bên ngoài.

---

## 1. Tổng Quan Kiến Trúc Hệ Thống

```mermaid
flowchart TD
    subgraph Clients["1. Client & Giao Diện Gọi"]
        CLI["Bộ Khởi Chạy CLI (launcher.py / career-os)"]
        UI["Giao Diện Web Streamlit (ui_app.py)"]
        MCP_CLI["Ứng Dụng Desktop Ngoài (Cursor, Claude Desktop, Antigravity)"]
    end

    subgraph PDK_Core["2. Cổng PDK & Lõi Agent"]
        PDK_CLI["PDK CLI Router (scripts/core/pdk_cli.py)"]
        SKILL_MGR["SkillManager & Validator (scripts/core/skill_manager.py)"]
        ADK_GW["AIProviderGateway (scripts/core/adk_orchestrator.py)"]
        FAST_MCP["Máy Chủ FastMCP stdio (scripts/core/mcp_server.py)"]
    end

    subgraph Security_State["3. Máy Trạng Thái & Tầng Bảo Mật"]
        TOKEN_MGR["StageTokenManager (RFC 7519 HS256 JWT S0 -> S4)"]
        VAULT["CompliantSecretVault (OS Keyring + RAM + Ẩn Danh PII Đảo Ngược)"]
        GUARDRAILS["DeterministicGuardrailEvaluator (Nums(Payload) ⊆ Nums(SSOT))"]
        SENTINELS["AbstractSentinel (SSOTSentinel + CVRulesSentinel)"]
    end

    subgraph Workspace["4. Không Gian Dữ Liệu Chuẩn"]
        SKILLS_DIR[".agents/skills/ (Kỹ Năng Cốt Lõi + Tùy Biến)"]
        METADATA["metadata/ (core, portfolio, applications)"]
        CV_TEMPLATES["cv/ (Mẫu LaTeX Chuẩn Harvard)"]
        BACKUPS[".backups/ (Lưu Giữ 5 Snapshot)"]
    end

    CLI --> PDK_CLI
    CLI --> ADK_GW
    UI --> ADK_GW
    MCP_CLI --> FAST_MCP

    PDK_CLI --> SKILL_MGR
    SKILL_MGR --> SKILLS_DIR
    ADK_GW --> TOKEN_MGR
    ADK_GW --> VAULT
    FAST_MCP --> TOKEN_MGR
    FAST_MCP --> GUARDRAILS

    TOKEN_MGR --> SENTINELS
    SENTINELS --> METADATA
    SENTINELS --> CV_TEMPLATES
```

---

## 2. Khung Kỹ Năng Mở Rộng (Pluggable Skill Framework)

CareerOS được thiết kế theo **Kiến Trúc Mở Cắm-Rút (Open Pluggable Architecture)**. Bạn có thể dùng 6 kỹ năng cốt lõi có sẵn hoặc tự tạo kỹ năng riêng mà không bị khóa vào nhà cung cấp.

### 2.1 6 Kỹ Năng Cốt Lõi Được Tuyển Chọn
| Kỹ Năng | Thư Mục | Mục Đích |
| :--- | :--- | :--- |
| **`cv-ssot`** | `.agents/skills/cv-ssot/` | Thực thi phân cấp quyền lực SSOT, quy tắc chống ảo giác và kiểm định số liệu xác thực. |
| **`job-application-architect`** | `.agents/skills/job-application-architect/` | Giải mã Job Description (JD) thành ma trận phân tích 4 phần và khởi tạo thư mục theo dõi ứng tuyển. |
| **`cv-generator`** | `.agents/skills/cv-generator/` | Tùy biến CV Harvard 1 trang theo công thức động từ hành động Google XYZ mà không sửa trực tiếp tệp LaTeX. |
| **`core-planning`** | `.agents/skills/core-planning/` | Phân rã các tác vụ sự nghiệp và kỹ thuật phức tạp thành các bước nguyên tử, kiểm thử được theo TDD. |
| **`copywriting`** | `.agents/skills/copywriting/` | Viết nội dung nghề nghiệp sắc bén, hướng kết quả với kỷ luật bằng chứng nghiêm ngặt và không bịa đặt số liệu. |
| **`human-writing`** | `.agents/skills/human-writing/` | Loại bỏ văn phong máy móc (AI-tell), câu bị động và từ sáo rỗng nhưng bảo toàn 100% độ chính xác số liệu SSOT. |

### 2.2 Chuẩn Thư Mục Kỹ Năng
Mỗi kỹ năng đặt tại `.agents/skills/<skill-name>/` và bắt buộc có tệp `SKILL.md`:
```
.agents/skills/my-custom-skill/
└── SKILL.md
```

### 2.3 Lược Đồ YAML Frontmatter
Tệp `SKILL.md` bắt đầu bằng khối YAML frontmatter được kiểm định nghiêm ngặt:
```yaml
---
name: my-custom-skill
description: Tóm tắt ngắn gọn chức năng và điều kiện kích hoạt kỹ năng.
version: 1.0.0
author: Tên / Tổ Chức
tags: [custom, domain]
---

# Tiêu Đề Giao Thức Kỹ Năng

> Tóm lược ngắn.

## 1. Tổng Quan & Mục Tiêu
...
```

### 2.4 Rào Chắn An Toàn & Quyền Riêng Tư Cho Kỹ Năng
`PDKSkillValidator` cưỡng chế 4 quy tắc bắt buộc trước khi đăng ký kỹ năng:
1. **Khớp Tên**: Trường `name` trong frontmatter phải khớp chính xác tên thư mục (`^[a-z0-9][a-z0-9_-]{1,63}$`).
2. **Chính Sách Zero-PII**: Cấm ghi cứng email cá nhân hay số điện thoại thực; sử dụng placeholder `[CONTACT_EMAIL]` hoặc `[PHONE_NUMBER]`.
3. **Chính Sách Không Đường Dẫn Cục Bộ**: Cấm đường dẫn tuyệt đối hệ điều hành; chỉ dùng đường dẫn tương đối tính từ thư mục gốc workspace.
4. **Cấm Lệnh Nguy Hiểm**: Không chứa các lời gọi nguy hiểm như `eval()`, `exec()` hoặc lệnh hệ thống thô.

---

## 3. Giao Diện Dòng Lệnh PDK (`career-os --pdk`)

PDK CLI cung cấp các lệnh quản trị và phát triển kỹ năng tức thì:

```bash
# 1. Liệt kê tất cả kỹ năng đã cài và trạng thái kiểm định
career-os --pdk list
# hoặc: python3 launcher.py --pdk list

# 2. Khởi tạo khung mẫu cho kỹ năng tùy biến mới
career-os --pdk create-skill interview-negotiator --desc "Chiến thuật đàm phán lương cấp quản lý"

# 3. Kiểm toán an toàn và lược đồ của một kỹ năng
career-os --pdk validate-skill interview-negotiator

# 4. Hiển thị thông số telemetry PDK và trạng thái sẵn sàng của framework
career-os --pdk info

# 5. Xuất cấu hình MCP desktop cho các IDE (Cursor, Claude Desktop, Antigravity)
career-os --pdk export-mcp-config --client cursor

# 6. Xem thống kê chiến dịch ứng tuyển đa JD (chỉ-đọc, Động cơ Theme Xóm)
career-os --pdk campaign-stats
career-os --pdk campaign-stats --json
```

---

## 4. API Lập Trình Lõi Agent

### 4.1 Quản Lý Kỹ Năng Bằng Mã Python (`SkillManager`)
```python
from scripts.core.skill_manager import SkillManager

mgr = SkillManager()

# Liệt kê toàn bộ kỹ năng hợp lệ
for skill in mgr.list_installed_skills():
    print(f"[{skill['name']}] v{skill['version']} - Valid: {skill['is_valid']}")

# Khởi tạo kỹ năng tùy biến mới
new_dir = mgr.scaffold_custom_skill(
    name="tech-interview-prep",
    description="Huấn luyện phỏng vấn thuật toán và thiết kế hệ thống",
    author="Candidate",
    category="interview",
)

# Xuất gói ngữ cảnh kỹ năng cho system prompt của LLM
prompt_context = mgr.export_skills_prompt_context()
```

### 4.2 Stage Token Mật Mã (`StageTokenManager`)
CareerOS sử dụng RFC 7519 HS256 JWT để cưỡng chế các bước chuyển trạng thái tất định:
```math
\text{S0-INIT} \longrightarrow \text{S1-TAILOR} \longrightarrow \text{S2-AUDIT} \longrightarrow \text{S3-COMPILE} \longrightarrow \text{S4-COMPLETE}
```

```python
from scripts.core.stage_token import StageTokenManager

token_mgr = StageTokenManager()

token_s0 = token_mgr.issue_token(
    run_id="run-1234",
    stage="S0",
    payload_bytes=b"raw_input",
    ai_mode="BYOK",
)

claims = token_mgr.verify_token(token_s0, expected_stage="S0")

token_s1 = token_mgr.issue_token(
    run_id="run-1234",
    stage="S1",
    payload_bytes=b"tailored_data",
    ai_mode="BYOK",
    prev_jti=claims["jti"],
)
```

### 4.3 Kho Bí Mật Tuân Thủ (`CompliantSecretVault`)
Không lưu khóa dạng văn bản thuần. Mọi bí mật lưu trong OS Keyring kèm dự phòng RAM tạm thời trong môi trường headless/CI:
```python
from scripts.core.secret_vault import CompliantSecretVault

vault = CompliantSecretVault()
vault.set_secret("GEMINI_API_KEY", "your-key")
api_key = vault.get_secret("GEMINI_API_KEY")

# Ẩn danh PII đảo ngược
masked_text = vault.mask_pii_payload("Send offer to target recipient or call contact number")
restored_text = vault.restore_pii_payload(masked_text)

# Quyền Được Lãng Quên (Right to Erasure)
vault.wipe_all_secrets()
```

### 4.4 Bộ Điều Phối Google ADK & Workflow Adapter
```python
from scripts.core.adk_orchestrator import AIProviderGateway, AIMode

gateway = AIProviderGateway(mode=AIMode.BYOK)
agent = gateway.build_adk_agent(
    name="PrecisionTailor",
    model="gemini-2.0-flash",
    loop_mode=True,
    max_iterations=3,
)
```

---

## 5. Giao Thức Kiểm Định Trước Khi Đóng Góp

```bash
# 1. Chạy toàn bộ 175 kiểm thử đơn vị
python3 -m unittest discover -s tests -p "test_*.py" -v

# 2. Chạy kiểm toán bảo mật & Zero-Leakage
python3 -m unittest tests/test_security_leakage.py -v

# 3. Chạy kiểm thử khói launcher
python3 launcher.py --smoke-test

# 4. Xác minh các sentinel SSOT và quy tắc CV
python3 scripts/validate_ssot.py
python3 scripts/validate_cv_rules.py
```
