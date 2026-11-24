---
description: Standard operating procedure for updating personal career records, portfolio proofs, credentials, and milestones using the DSPy ReAct framework (Reasoning + Action) and standardized canned response protocols.
---

# INFORMATION UPDATE REACT WORKFLOW (DSPy ARCHITECTURE v2.0)

This workflow defines the systematic, 4-step **ReAct (Reasoning + Action)** interaction protocol for processing new candidate information into CareerOS. It ensures zero-hallucination data ingestion, automated sentinel checks, and deterministic canned response formatting.

---

## 1. Core Principles of ReAct Data Ingestion

1. **Empirical Anchoring**: Every quantitative metric, percentage, or date provided by the user MUST be anchored into `verified_numbers` within the respective entity's YAML Frontmatter.
2. **Deterministic Tool Execution**: The agent never assumes a file or compilation is valid without executing automated Sentinels (`validate_ssot.py`, `validate_cv_rules.py`).
3. **Structured Canned Responses**: The final output returned to the user must follow the standardized markdown templates defined in `.agents/protocols/canned_responses.md`.

---

## 2. DSPy Declarative Signatures

```yaml
Signature: InformationUpdateSignature
Description: Classifies candidate update intent, extracts structured entities and verified numerical tokens.
InputFields:
  - raw_user_prompt:
      type: "str"
      description: "Natural language input describing a new job, project, certificate, grade, or milestone."
  - current_ssot_index:
      type: "Dict[str, Any]"
      description: "Current registry of entities in metadata/core and metadata/portfolio."
OutputFields:
  - update_intent:
      type: "Literal['INTENT_UPDATE_EXPERIENCE', 'INTENT_UPDATE_PROJECT', 'INTENT_UPDATE_CREDENTIAL', 'INTENT_UPDATE_CORE_PROFILE', 'INTENT_UPDATE_ROADMAP_LIA', 'INTENT_INGEST_JD_TAILOR']"
      description: "Classified update intent."
  - extracted_metadata:
      type: "Dict[str, Any]"
      description: "Structured attributes (company, role, repo, tech stack, dates, issuer)."
  - verified_numbers:
      type: "List[str]"
      description: "Set of numerical tokens and percentages extracted strictly from user input."
  - action_plan:
      type: "List[Dict[str, str]]"
      description: "Sequential list of tool/skill actions to execute."
```

---

## 3. The 4-Step ReAct Execution Loop

```mermaid
sequenceDiagram
    autonumber
    actor User as "Candidate (User)"
    participant Agent as "ReAct Agent (DSPy Engine)"
    participant Tools as "Sentinel and File Tools"
    participant Protocols as "Canned Response Protocol"

    User->>Agent: "Yêu cầu cập nhật dự án tối ưu hóa danh mục đầu tư"
    Note over Agent: Step 1 (THOUGHT): Phân loại INTENT_UPDATE_PROJECT<br/>Trích xuất verified numbers và repo URL
    Agent->>Tools: Step 2 (ACTION): Ghi file metadata/portfolio/projects/proj_sample.md<br/>Chạy validate_ssot.py và validate_cv_rules.py
    Tools-->>Agent: Step 3 (OBSERVATION): Exit code 0 (All assertions passed)
    Note over Agent: Step 4 (REFINE/VERIFY): Xác nhận số liệu định lượng hợp lệ
    Agent->>Protocols: Áp dụng CANNED_PROJ_CONFIRMATION
    Protocols-->>Agent: Rendered Markdown Template
    Agent->>User: Xuất phản hồi tự động chuẩn hóa với số liệu đã neo
```

### Step 1: THOUGHT (Reasoning & Boundary Analysis)
1. **Intent Matching**: Identify which tier of CareerOS is impacted:
   - `INTENT_UPDATE_EXPERIENCE` $\to$ Tier 2: `metadata/portfolio/experiences/`
   - `INTENT_UPDATE_PROJECT` $\to$ Tier 2: `metadata/portfolio/projects/`
   - `INTENT_UPDATE_CREDENTIAL` $\to$ Tier 2: `metadata/portfolio/credentials/`
   - `INTENT_UPDATE_CORE_PROFILE` $\to$ Tier 1: `metadata/core/profile.md` & `GROUND_TRUTH.md`
   - `INTENT_UPDATE_ROADMAP_LIA` $\to$ Tier 1.5: `metadata/career_roadmap/`
   - `INTENT_INGEST_JD_TAILOR` $\to$ Tier 3: `metadata/applications/active/`
2. **Forbidden Terms Audit**: Ensure candidate is not claiming unverified, self-study, or fabricated certifications.
3. **Metric Extraction**: Tokenize all numbers ($\text{Nums}(x)$) to populate the `verified_numbers` attribute.

### Step 2: ACTION (Tool Execution)
Execute the corresponding tools mapped in `.agents/protocols/tool_routing_matrix.md`:
- Scaffold/Update markdown file with YAML Frontmatter.
- Run `python3 scripts/validate_ssot.py` to assert data integrity.
- If project, run `python3 scripts/validate_cv_rules.py` to verify repository links.
- If JD ingestion, execute `python3 scripts/compile_cv.py --payload <path>`.

### Step 3: OBSERVATION (Telemetry & Error Handling)
- If exit code is `0`: Proceed to response formatting.
- If exit code is `1` (e.g., `ERR_HALLUCINATED_NUMERIC` or link failure):
  - Enter Refine Loop (max 3 iterations).
  - Adjust metadata or request missing values from the user.

### Step 4: FINAL ANSWER (Canned Response Emission)
Format and output the response using the exact structure specified in `.agents/protocols/canned_responses.md`.
