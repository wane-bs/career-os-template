---
description: Standard operating procedure for tailoring 1-page Harvard LaTeX CVs to specific Job Descriptions (JDs) using the 4-part analytical matrix and DSPy-decoupled tailoring harness.
---

# HARVARD CV TAILORING WORKFLOW (DSPy ARCHITECTURE v2.0)

This workflow defines the systematic, 4-step process for analyzing a Job Description (JD), selecting high-impact empirical proofs from `metadata/portfolio/`, emitting a deterministic `tailored_payload.json`, validating assertions, and compiling a single-page Harvard CV.

---

## 1. Core Principles of Architecture v2.0

1. **Strict 1-Page Constraint**: The CV must fit exactly on a single page (`Pages == 1`). A second page is considered an unformatted draft.
2. **Decoupled Architecture (Zero Direct LaTeX Edits)**:
   $$\text{SSOT Data} \xrightarrow{\text{Signatures}} \text{LLM Reasoning (JSON Payload)} \xrightarrow{\text{Assertions}} \text{LaTeXSafeAdapter} \xrightarrow{\text{compile\_cv.py}} \text{1-Page PDF}$$
   AI agents **NEVER** edit `.tex` files directly. All tailored content is output to `tailored_payload.json`.
3. **The Google XYZ / Harvard Action-Verb Formula**:
   $$\text{[Strong Action Verb]} + \text{[Context / Task]} + \text{[Quantifiable Impact / Metric / Method]}$$
4. **Empirical SSOT Grounding**: All numeric tokens in tailored bullets must satisfy $\text{Nums}(\text{Payload}) \subseteq \text{Nums}(\text{SSOT})$.

---

## 2. 4-Step Execution Loop

```
┌────────────────────────────────────────────────────────────────────────┐
│                   JD DECODING & CV TAILORING PIPELINE                  │
│                                                                        │
│  [Step 1: Decode JD Matrix]   ──>  [Step 2: Select Portfolio Proofs]   │
│  Extract Hard/Soft Skills,         Filter STAR records & extract IDs   │
│  Domain Knowledge & Deliverables   from metadata/portfolio/            │
│              │                                    │                    │
│              ▼                                    ▼                    │
│  [Step 4: Deterministic Guardrails]<── [Step 3: Emit tailored_payload] │
│  validate_ssot, tailor_pipeline    Emit structured JSON payload        │
│  & compile_cv.py --payload         (Zero-direct-LaTeX modification)    │
└────────────────────────────────────────────────────────────────────────┘
```

### Step 1: Decode JD into 4-Part Analytical Matrix
Create `metadata/applications/active/[company]_[role]/context.md` and breakdown the JD:
1. *Part 1: Core Technical Skills & Tech Stack* (languages, frameworks, databases, tools).
2. *Part 2: Functional Domain Expertise* (industry mechanics, compliance, accounting/modeling standards).
3. *Part 3: Soft Skills & Team Dynamics* (cross-functional communication, initiative, leadership).
4. *Part 4: Key Deliverables & Target Metrics* (outcomes, SLAs, error reduction, performance goals).

### Step 2: Select Portfolio Evidence & Bullet IDs
- Match JD requirements with empirical records in `metadata/portfolio/experiences/` and `metadata/portfolio/projects/`.
- Select up to 2–3 experiences and 1–2 projects.
- Extract pre-verified bullets or craft targeted bullets strictly grounded in the entity's `verified_numbers`.

### Step 3: Emit `tailored_payload.json`
Write the tailored data to `metadata/applications/active/[company]_[role]/tailored_payload.json`:
```json
{
  "target_role": "[TARGET_ROLE]",
  "company": "[COMPANY_NAME]",
  "professional_summary": "Results-driven [TARGET_ROLE] with empirical expertise in...",
  "experiences": [
    {
      "id": "exp_sample_01",
      "company": "[COMPANY_NAME]",
      "role": "[ROLE_TITLE]",
      "duration": "2024 – Present",
      "location": "City, Country",
      "bullets": [
        {
          "text": "Engineered automated reporting pipeline in Python and SQL, eliminating 12 hours of weekly reconciliation overhead.",
          "keywords": ["Python", "SQL", "ETL", "pipeline"]
        }
      ]
    }
  ],
  "projects": [
    {
      "id": "proj_sample_01",
      "name": "[PROJECT_NAME]",
      "tech_stack": "Python, PostgreSQL, Docker",
      "repository": "https://github.com/...",
      "bullets": [
        {
          "text": "Architected quantitative portfolio optimization engine in Python using SciPy and Monte Carlo simulations across 10,000 runs.",
          "keywords": ["Python", "portfolio optimization", "Monte Carlo"]
        }
      ]
    }
  ]
}
```

### Step 4: Verification & Automated Sentinel Compilation
Run the automated deterministic compiler with the payload:
```bash
python3 scripts/compile_cv.py --payload metadata/applications/active/[company]_[role]/tailored_payload.json --output-name [Candidate]_[TargetRole]
```
1. `tailor_pipeline.py` executes `DeterministicGuardrailEvaluator`:
   - Checks SSOT grounding ($\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$).
   - Checks character length ($\le 160$ chars/bullet) and bullet count ($\le 4$).
   - If assertions fail, returns structured error codes (`ERR_HALLUCINATED_NUMERIC`, `ERR_RULE_OVERLENGTH`) for AI Agent self-refinement (max 3 loops).
2. `LaTeXSafeAdapter` renders syntax-safe LaTeX into `dist/aux/`.
3. `pdflatex` compiles the PDF into `dist/pdf/`.
4. `pdfinfo` verifies `Pages == 1`.


### ⚡ Tùy Chọn Tự Động Hóa 1 Thao Tác (One-Click Automated Flow)
Nếu có liên kết tuyển dụng trực tuyến (URL), toàn bộ chu trình 4 bước trên có thể được thực thi tự động qua engine:
```bash
python3 scripts/one_click_tailor.py --url "<JOB_POSTING_URL>" --company "<COMPANY>" --role "<ROLE>"
```
Lệnh trên sẽ tự động:
1. Bóc tách DOM web sang Markdown sạch (lấy cảm hứng từ markdownload).
2. Lập ma trận 4 phần trong `context.md`.
3. Khớp nối bullet pool từ `metadata/portfolio/` sang `tailored_payload.json`.
4. Render LaTeX an toàn và biên dịch ra file PDF 1 trang Harvard đã kiểm định.
