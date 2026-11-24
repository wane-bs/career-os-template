# TOOL, SKILL & MCP ROUTING MATRIX (ARCHITECTURE v2.0)

> This document defines the explicit dispatching rules connecting DSPy ReAct intents with workspace skills, MCP servers, and deterministic Python sentinel tools.

---

## 1. Matrix Overview

```mermaid
flowchart LR
    INTENT["User Update Intent"] --> ROUTER{"DSPy Intent Router"}
    
    ROUTER -->|"Experience / STAR"| S_EXP["Skills: cv-ssot, career-path-lia<br/>Tools: validate_ssot, tailor_pipeline"]
    ROUTER -->|"Project / Code"| S_PROJ["Skills: cv-ssot, core-test<br/>MCP: stitch (Web UI)<br/>Tools: validate_cv_rules"]
    ROUTER -->|"Credential"| S_CRED["Skills: cv-ssot<br/>MCP: google-developer-knowledge<br/>Tools: validate_ssot"]
    ROUTER -->|"Core Profile / GPA"| S_CORE["Skills: cv-ssot<br/>Tools: validate_ssot (2-way sync)"]
    ROUTER -->|"Roadmap / LIA"| S_LIA["Skills: career-path-lia, talent-pool-manager<br/>MCP: notebooklm<br/>Tools: Git Tag CLI"]
    ROUTER -->|"Target JD Ingestion"| S_JD["Skills: job-application-architect, cv-generator<br/>Tools: compile_cv --payload, pdftotext"]
```

---

## 2. Dispatching & Tool Invocation Rules

| Ý Định Cập Nhật | Workspace Skills Kích Hoạt | MCP Server Phù Hợp | Python Tools Tất Định Bắt Buộc | Rào Chắn Kiểm Định (Guardrails) |
| :--- | :--- | :--- | :--- | :--- |
| **`INTENT_UPDATE_EXPERIENCE`** | `cv-ssot`, `career-path-lia` | (Không bắt buộc) | `scripts/validate_ssot.py`, `scripts/tailor_pipeline.py` | Kiểm tra $\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$, tối đa 4 bullets, độ dài $\le 160$ ký tự. |
| **`INTENT_UPDATE_PROJECT`** | `cv-ssot`, `core-test` | `stitch` (nếu cần sinh giao diện dashboard) | `scripts/validate_cv_rules.py` | Kiểm tra hợp lệ của liên kết GitHub/Demo repository. |
| **`INTENT_UPDATE_CREDENTIAL`** | `cv-ssot` | `google-developer-knowledge` | `scripts/validate_ssot.py` | Quét chặn Forbidden Terms (chứng chỉ không chính thức hoặc tự học chưa qua sát hạch). |
| **`INTENT_UPDATE_CORE_PROFILE`**| `cv-ssot` | (Không) | `scripts/validate_ssot.py` | Đối soát 2 chiều đồng bộ tuyệt đối giữa `profile.md` và `GROUND_TRUTH.md`. |
| **`INTENT_UPDATE_ROADMAP_LIA`** | `career-path-lia`, `talent-pool-manager` | `notebooklm` (tổng hợp tài liệu/báo cáo) | `git tag applied/...` | Kiểm tra tính liên tục của 5 giai đoạn sự nghiệp. |
| **`INTENT_INGEST_JD_TAILOR`** | `job-application-architect`, `cv-generator` | (Không) | `scripts/compile_cv.py --payload`, `pdftotext` | Kiểm tra `Pages == 1` và tính toán ATS Keyword Match. |

---

## 3. Protocol for Invoking Workspace Skills & MCP Servers

1. **Workspace Skills Integration**:
   - Khi cần kiểm tra thông tin cá nhân: đọc tham chiếu từ [.agents/skills/cv-ssot](skills/cv-ssot/SKILL.md).
   - Khi cần phân tích lộ trình sự nghiệp theo LIA: đọc tham chiếu từ [.agents/skills/career-path-lia](skills/career-path-lia/SKILL.md).
   - Khi cần giải mã JD 4 phần: đọc tham chiếu từ [.agents/skills/job-application-architect](skills/job-application-architect/SKILL.md).
2. **MCP Tool Integration**:
   - Khi dự án liên quan đến UI/Frontend: sử dụng MCP `stitch` để sinh layout component.
   - Khi dự án liên quan đến tài liệu nghiên cứu: sử dụng MCP `notebooklm` để tổng hợp báo cáo.
   - Khi triển khai ứng dụng Edge: sử dụng MCP `cloudflare` để kiểm tra build và deploy.
