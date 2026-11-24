# SYSTEM ARCHITECTURE & OPERATIONS MANUAL (ARCHITECTURE v2.0)
<!-- Technical Reference Manual for CareerOS Core Architecture -->

Welcome to the **CareerOS System Architecture & Operations Manual**. This document details the decoupled 4-layer design, data storage hierarchies, automated sentinel suites, and state machine lifecycles powering CareerOS.

---

## 1. Decoupled 4-Layer Architecture (DSPy Program-Centric)

CareerOS separates empirical evidence from output presentations using deterministic Python adapters, preventing prompt drift and compilation failures.

```mermaid
flowchart TD
    subgraph Layer1["1. SSOT Data and Contract Layer"]
        GT["GROUND_TRUTH.template.md<br/><i>Canonical Identity Anchor</i>"]
        PROF["profile.template.md<br/><i>Verified Contact and Education</i>"]
        PORT["metadata/portfolio/<br/><i>YAML Frontmatter STAR Records</i>"]
    end

    subgraph Layer2["2. DSPy ReAct Ingestion and Reasoning Engine"]
        REACT["ReAct Engine (scripts/react_update_engine.py)<br/>Thought &rarr; Action &rarr; Observation"]
        PAYLOAD["tailored_payload.json<br/><i>Structured Candidate Data</i>"]
    end

    subgraph Layer3["3. Automated Sentinels and Objective Functions"]
        SSOT_S["validate_ssot.py<br/><i>Nums(Payload) &sube; Nums(SSOT)</i>"]
        RULE_S["validate_cv_rules.py<br/><i>YAML Schema and Project Links</i>"]
        ATS_S["pdftotext ATS Scanner<br/><i>Lexical Keyword Match (100%)</i>"]
    end

    subgraph Layer4["4. Presentation and Deterministic LaTeX Adapter"]
        ADAPTER["LaTeXSafeAdapter (scripts/tailor_pipeline.py)<br/><i>Escapes LaTeX Special Characters</i>"]
        TEX["cv/Harvard_Master_Resume.template.tex<br/><i>Block Markers Layout</i>"]
        COMPILER["scripts/compile_cv.py<br/><i>Multi-pass pdflatex + pdfinfo (1 Page)</i>"]
        PDF["dist/pdf/*.pdf<br/><i>Harvard 1-Page Certified</i>"]
    end

    PORT --> REACT
    GT -.-> REACT
    PROF -.-> REACT
    REACT --> PAYLOAD
    PAYLOAD --> SSOT_S
    PAYLOAD --> ADAPTER
    ADAPTER --> TEX
    TEX --> COMPILER
    COMPILER --> PDF
    PDF --> ATS_S
    PDF --> RULE_S
```

---

## 2. 4-Tier Data Authority Hierarchy

Data authority is strictly enforced according to the hierarchical mathematical relation:

$$\text{metadata/core/GROUND\_TRUTH.md} \gg \text{metadata/core/} \gg \text{metadata/career\_roadmap/} \gg \text{metadata/portfolio/} \gg \text{metadata/applications/} \gg \text{cv/*.tex} \gg \text{metadata/archive/ (FORBIDDEN)}$$

- **Tier 1 (Core)**: Canonical constants (`GROUND_TRUTH.md`), verified contact info (`profile.md`), skill catalog, and philosophy.
- **Tier 1.5 (Roadmap)**: Multi-year career blueprint, 5-axis capability matrix, and quarterly action plans.
- **Tier 2 (Portfolio)**: Verified STAR experiences, technical project write-ups, and official credentials with structured YAML Frontmatter.
- **Tier 3 (Applications)**: Employer-specific application dossiers (`active/`) and tailored payloads.
- **Tier 4 (Archive)**: Inactive historical applications (`archived/`) bypassed automatically by `.agents/hooks/applications_filter.json`.

---

## 3. Application Lifecycle State Machine

Applications transition through 5 deterministic states to maintain $O(1)$ scan performance on active files:

```mermaid
stateDiagram-v2
    [*] --> draft: Create folder under active/[role]/
    draft --> validated: Complete context.md and tailored_payload.json (Pass SSOT)
    validated --> compiled: compile_cv.py --payload (Pass 1-Page Strictness)
    compiled --> applied: Submit CV and create git tag applied/[role]-[YYYYMMDD]
    applied --> archived: Cycle completed: Move to applications/archived/
    archived --> [*]
```

---

## 4. Deterministic Sentinels Suite

CareerOS ships with 4 independent, zero-dependency Python tools:

| Sentinel Script | Vai Trò Kỹ Thuật | Tiêu Chuẩn Đạt (Pass Criteria) |
| :--- | :--- | :--- |
| **`scripts/validate_ssot.py`** | Kiểm toán toàn vẹn dữ liệu, chống rò rỉ email/danh tính cấm, đối soát số liệu định lượng ($\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$). | Exit code 0, 394+ assertions passed. |
| **`scripts/validate_cv_rules.py`** | Kiểm tra cú pháp YAML Frontmatter, tính hợp lệ của liên kết GitHub, và đo độ phủ từ khóa ATS từ PDF thành phẩm qua `pdftotext`. | Exit code 0, ATS Keyword Match $\ge 80\%$. |
| **`scripts/tailor_pipeline.py`** | Mã hóa ký tự đặc biệt LaTeX (`LaTeXSafeAdapter`), kiểm tra giới hạn 160 ký tự/bullet, bơm dữ liệu vào template. | Exit code 0, unit tests passed. |
| **`scripts/react_update_engine.py`** | Động cơ tương tác DSPy ReAct, phân loại 5 ý định cập nhật và sinh mẫu phản hồi chuẩn hóa. | Exit code 0, 100% intent accuracy. |
| **`scripts/compile_cv.py`** | Biên dịch đa pass `pdflatex`, cô lập tệp `.aux` vào `dist/aux/`, kiểm tra `Pages == 1` bằng `pdfinfo`. | Exit code 0, PDF generated strictly on 1 page. |

For operational troubleshooting and page overflow instructions, see [SYSTEM_GUIDE.md](SYSTEM_GUIDE.md).
