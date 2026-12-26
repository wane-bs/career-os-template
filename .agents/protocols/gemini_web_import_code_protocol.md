# GEMINI WEB `IMPORT CODE` COMMUNICATION PROTOCOL (ARCHITECTURE v2.1)

> **Purpose**: Standardizes human-in-the-loop and agentic communication with **Gemini Web** when referencing the CareerOS codebase via **`+` -> `More uploads` -> `<> Import code`** (local folder or GitHub repository import).
>
> **Core Property**: Codebase-Aware, Zero-API, Read-Only Snapshot Execution — Gemini Web reads your SSOT, protocols, and LaTeX templates directly from the imported codebase without pasting raw markdown dumps, while all file mutations, cryptographic StageToken verification, SSOT sentinels, and LaTeX PDF compilation remain deterministic on the local machine.

---

## 1. Operational Boundaries & Architecture Overview

When you attach the CareerOS workspace to Gemini Web using **`Import code`**, the runtime has strict structural properties:

| Dimension | Capability in Gemini Web (`Import code`) | Local CareerOS Responsibility |
| :--- | :--- | :--- |
| **Codebase Visibility** | Full read-only access to imported repository files (`metadata/`, `cv/`, `.agents/`, `template.config.json`) | Source of Truth storage & Git history |
| **File System Writes** | **None** — cannot edit local files directly | Apply emitted JSON/Markdown artifacts via UI or local editor |
| **Terminal & Sentinels** | **None** — cannot execute `python3 scripts/validate_ssot.py` or `pdflatex` | Run deterministic sentinels, `compile_cv.py`, and unit tests |
| **Cryptographic State** | Receives signed `S0` StageToken (`ai_mode="GEMINI_WEB_IMPORT"`) and echoes `run_id` / structured JSON | `AIProviderGateway.verify_and_advance_bridge()` validates `S0 -> S2 -> S3` |
| **Snapshot Freshness** | Static snapshot at import time (does not auto-refresh on local edits) | Send `DELTA_SYNC` patch or re-import via `<> Import code` after major SSOT updates |

```mermaid
sequenceDiagram
    autonumber
    actor Candidate as "Candidate"
    participant Local as "Local CareerOS (Vault & Sentinels)"
    participant GeminiWeb as "Gemini Web (More uploads -> Import code)"

    Candidate->>Local: 1. Pre-flight Zero-Leakage Check (exclude .env, dist/, metadata/archive/)
    Candidate->>GeminiWeb: 2. Click (+) -> More uploads -> Import code (Select repo / folder)
    Candidate->>GeminiWeb: 3. Send BOOT_GEMINI_WEB_IMPORT Handshake Prompt
    GeminiWeb-->>Candidate: 4. Return CANNED_GEMINI_WEB_HANDSHAKE (SSOT & Guardrail ACK)
    Candidate->>Local: 5. (Optional) Generate S0 Token Package via generate_gemini_web_import_package()
    Candidate->>GeminiWeb: 6. Send Task Contract (GW_TASK_TAILOR_CV / GW_TASK_UPDATE_SSOT / GW_TASK_AUDIT_REVIEW / GW_TASK_INTERVIEW_PREP)
    GeminiWeb-->>Candidate: 7. Emit Strict JSON Payload / YAML-MD Block + Local CLI Verification Commands
    Candidate->>Local: 8. Paste JSON into verify_and_advance_bridge() or save file & run sentinels
    Local->>Local: 9. Verify S0 -> S2 (Nums(y) subset Nums(SSOT)) -> S3 -> Compile 1-Page Harvard PDF
    Local-->>Candidate: 10. Deliver dist/pdf/*.pdf (Harvard 1-Page Certified)
```

---

## 2. Phase 0: Pre-Import Security & Scope Hygiene (Mandatory)

Before clicking **`More uploads -> Import code`** in Gemini Web, verify the workspace obeys Zero-Secret and Data Authority isolation:

1. **Never Import Secret Files**: Confirm `.env`, `.env.local`, private keys, or credential dumps are absent from the imported directory (all API keys belong exclusively in `CompliantSecretVault` / OS Keyring).
2. **Exclude Build & Cold Storage Noise**:
   - Respect `.agentignore` boundaries (`dist/`, `.git/`, `.venv/`, `__pycache__/`, `metadata/archive/`).
   - If importing a local folder containing `metadata/archive/` or `dist/`, explicitly instruct Gemini Web in the Handshake Prompt to treat `metadata/archive/` as a **FORBIDDEN DEAD ZONE**.
3. **Optional Local Pre-Flight Check**:
   ```bash
   python3 -m unittest tests/test_security_leakage.py -v
   python3 scripts/validate_ssot.py
   ```

---

## 3. Phase 1: Upload & Session Handshake Protocol (`BOOT_GEMINI_WEB_IMPORT`)

### 3.1 UI Invocation Path in Gemini Web
1. Open Gemini Web chat input bar.
2. Click **`+`** -> **`More uploads`** -> **`<> Import code`**.
3. Select either:
   - Your **GitHub repository** (e.g., `career-os` or your forked personal CareerOS repo), or
   - Your **local CareerOS workspace folder**.

### 3.2 Canonical Session Bootstrap Prompt (Copy & Paste as Turn 1)

```text
[PROTOCOL: BOOT_GEMINI_WEB_IMPORT | CareerOS v2.1]
You are operating as the CareerOS Codebase-Aware Reasoning Engine via Gemini Web "Import code".

MANDATORY GROUNDING & AUTHORITY HIERARCHY:
1. Read and strictly obey:
   - RULE.template.md (or RULE.md if bootstrapped)
   - template.config.json (all forbidden_academic_terms, max_char_per_bullet <= 160, max_bullets_per_entry <= 4)
   - .agents/protocols/tool_routing_matrix.md
   - .agents/protocols/canned_responses.json and .agents/protocols/canned_responses.md
2. Authority Hierarchy (strict precedence):
   metadata/core/GROUND_TRUTH* >> metadata/core/* >> metadata/career_roadmap/* >> metadata/portfolio/* >> metadata/applications/active/* >> cv/*.tex
3. HARD EXCLUSION (FORBIDDEN DEAD ZONE):
   NEVER read, cite, or infer data from metadata/archive/, dist/, or .git/.

OPERATING CONSTRAINTS (READ-ONLY IMPORT MODE):
- You CANNOT write files or run shell commands. Never claim you executed a script or edited a file on disk.
- ZERO DIRECT LATEX EDITS: Never rewrite cv/*.tex directly; always output structured JSON payloads (tailored_payload.json) or complete copy-pasteable YAML-frontmatter Markdown files.
- MATHEMATICAL GROUNDING INVARIANT: Every numeric metric in your output MUST exist verbatim in the source entity's YAML `verified_numbers` list: Nums(output) ⊆ Nums(SSOT). Zero fabrication.
- Always conclude actionable outputs with the exact local verification commands the user must run.

ACTION REQUIRED NOW:
Inspect the imported repository and reply ONLY with the `CANNED_GEMINI_WEB_HANDSHAKE` manifest confirming:
1. Loaded Tier 1 anchor files (`metadata/core/`).
2. Count and IDs of Tier 2 entities (`metadata/portfolio/experiences/`, `projects/`, `credentials/`).
3. Active applications found in `metadata/applications/active/`.
4. Active guardrails loaded from `template.config.json` (max_char_per_bullet, max_bullets_per_entry, forbidden terms count).
5. Readiness status (`READY_FOR_GW_TASKS`).
```

### 3.3 Expected Handshake Verification
Before proceeding to Phase 2, verify that Gemini Web's `CANNED_GEMINI_WEB_HANDSHAKE` response accurately lists your real entity IDs (e.g., `exp_sample_01`, `proj_sample_01`) and guardrail limits (`160` chars, `4` bullets). If any file is missing, re-upload via `<> Import code` or paste the missing file explicitly.

---

## 4. Phase 2: Standardized Task Contracts (4 Interaction Modes)

All subsequent prompts in the Gemini Web session MUST declare one of the 4 explicit task contract headers below so output parsing stays deterministic.

### 4.1 `GW_TASK_TAILOR_CV` — JD-to-Payload Tailoring (Recommended with S0 StageToken)

Use `AIProviderGateway.generate_gemini_web_import_package()` (or paste the template below) to request a tailored JSON payload without copying SSOT text into the prompt:

```text
[PROTOCOL: GW_TASK_TAILOR_CV | CareerOS v2.1]
run_id: <RUN_ID_OR_DATE_SLUG>
stage_token_s0: <OPTIONAL_S0_JWT_FROM_LOCAL_BRIDGE>
target_company: <COMPANY_NAME>
target_role: <ROLE_TITLE>
target_application_dir: metadata/applications/active/<company_role_slug>/

INSTRUCTIONS:
1. Cross-reference the imported `metadata/core/` and `metadata/portfolio/` entities directly from the attached codebase.
2. Decode the Job Description below into the 4-Part Analytical Matrix (Hard Skills, Domain, Soft Skills, Deliverables).
3. Select the highest-relevance verified entities and craft Harvard/Google XYZ bullet points:
   - Strictly ground all numbers: Nums(y) ⊆ Nums(SSOT verified_numbers).
   - <= 160 characters per bullet, <= 4 bullets per entry.
   - Zero forbidden terms from `template.config.json`.
   - Preserve any `[MASKED_EMAIL_*]` / `[MASKED_PHONE_*]` tokens verbatim if present.
4. Emit TWO fenced blocks only:
   (A) `context.md` summary (4-Part Matrix + ATS keyword gap analysis).
   (B) Strictly valid JSON matching CareerOS `tailored_payload.json` schema (`tailored_bullets` / `experiences` with `source_entity_id`).
5. End with the exact local verification & compilation CLI commands.

=== JOB DESCRIPTION ===
<PASTE_JD_HERE>
```

**Local Handoff Commands (After Copying JSON from Gemini Web)**:
- **Via CareerOS UI / Python Gateway (Cryptographic Verification)**:
  Paste the JSON output into `AIProviderGateway.verify_and_advance_bridge(bridge_output_json, stage_token)` (advances `S0 -> S2 Audit -> S3 Compile Ready` while preserving `ai_mode="GEMINI_WEB_IMPORT"`).
- **Via Local CLI**:
  ```bash
  python3 scripts/validate_ssot.py
  python3 scripts/validate_cv_rules.py
  python3 scripts/compile_cv.py --payload metadata/applications/active/<company_role_slug>/tailored_payload.json --output-name <Candidate_Role>
  ```

---

### 4.2 `GW_TASK_UPDATE_SSOT` — ReAct Candidate Record Ingestion

Use when adding a new internship, technical project, certification, GPA update, or LIA roadmap milestone:

```text
[PROTOCOL: GW_TASK_UPDATE_SSOT | CareerOS v2.1]
intent: <INTENT_UPDATE_EXPERIENCE | INTENT_UPDATE_PROJECT | INTENT_UPDATE_CREDENTIAL | INTENT_UPDATE_CORE_PROFILE | INTENT_UPDATE_ROADMAP_LIA>

INSTRUCTIONS:
1. Follow the 4-step ReAct loop in `.agents/workflows/information_update_react_workflow.md`.
2. Inspect existing files in the target directory from the imported codebase to match YAML frontmatter schema and naming conventions.
3. Anchor every quantitative metric from my input into `verified_numbers`. Never invent or extrapolate metrics.
4. Output:
   - Target relative file path (e.g., `metadata/portfolio/projects/proj_02.md`).
   - Complete, copy-pasteable Markdown file content with valid YAML frontmatter.
   - Matching Canned Confirmation block from `.agents/protocols/canned_responses.md`.
   - Exact local sentinel command to run after saving.

=== RAW UPDATE ===
<DESCRIBE_ACHIEVEMENT_OR_UPDATE_HERE>
```

---

### 4.3 `GW_TASK_AUDIT_REVIEW` — Static SSOT, Security & Code Audit

Use to ask Gemini Web to inspect the imported repository for rule violations, ATS gaps, or architecture regressions:

```text
[PROTOCOL: GW_TASK_AUDIT_REVIEW | CareerOS v2.1]
scope: <SSOT_CONSISTENCY | ATS_GAP | LATEX_OVERFLOW_RISK | SECURITY_ZERO_LEAKAGE>

INSTRUCTIONS:
1. Inspect the imported repository files relevant to `scope` (excluding `metadata/archive/`).
2. Cross-check against `template.config.json`, `RULE.template.md`, and `scripts/core/sentinels.py`.
3. Output a structured Markdown table:
   | File Path | Line / Section | Rule Violated | Severity | Exact Recommended Fix |
4. Provide the exact local `unittest` / sentinel commands to confirm fixes after applying locally.
```

---

### 4.4 `GW_TASK_INTERVIEW_PREP` — Grounded STAR & Technical Drill Generation

```text
[PROTOCOL: GW_TASK_INTERVIEW_PREP | CareerOS v2.1]
target_application_dir: metadata/applications/active/<company_role_slug>/

INSTRUCTIONS:
1. Read `context.md` and `tailored_payload.json` inside `target_application_dir` plus corresponding source records in `metadata/portfolio/`.
2. Generate:
   - 5 STAR Behavioral questions strictly anchored to verified numbers in the candidate's SSOT.
   - 5 Deep-Dive Technical / Domain questions mapped to the JD's Hard Skills.
   - A 30-60-90 day deliverable outline grounded in the candidate's proven tech stack.
3. Format output ready to append to `<target_application_dir>/interview_notes.md`.
```

---

## 5. Phase 3: Snapshot Synchronization (`DELTA_SYNC`) & Error Recovery

### 5.1 Handling Snapshot Staleness (`DELTA_SYNC`)
Because Gemini Web `Import code` captures a point-in-time snapshot:
- **Minor local edit (1–2 files changed)**: Send a `DELTA_SYNC` block in the same thread so Gemini Web overrides its cached view of those files:
  ```text
  [PROTOCOL: DELTA_SYNC | CareerOS v2.1]
  The following local files have changed since the initial Import code snapshot.
  Treat the contents below as superseding the imported snapshot for the rest of this session:

  --- FILE: metadata/portfolio/projects/proj_02.md ---
  <UPDATED_FILE_CONTENT>
  --- END FILE ---

  Acknowledge updated entity IDs and verified_numbers only.
  ```
- **Major refactor or >= 3 files changed**: Start a fresh Gemini Web session, re-import the updated codebase via **`+` -> `More uploads` -> `<> Import code`**, and re-run `BOOT_GEMINI_WEB_IMPORT`.

### 5.2 Deterministic Error Recovery Matrix

| Failure Signal | Root Cause | Recovery Prompt / Local Action |
| :--- | :--- | :--- |
| **`ERR_HALLUCINATED_NUMERIC`** from local `TailorEngine` / `validate_ssot.py` | Gemini Web introduced or rounded a number not present in `verified_numbers` | Reply: `"[ERROR: ERR_HALLUCINATED_NUMERIC] Numbers <X> are not in verified_numbers of <entity_id>. Re-read <file_path> from imported code and re-emit JSON using ONLY exact verified_numbers."` |
| **`ERR_RULE_OVERLENGTH`** (`> 160` chars) | Bullet exceeded Harvard single-line density budget | Reply: `"[ERROR: ERR_RULE_OVERLENGTH] Bullet <id> has <N> chars (max 160). Compress phrasing while keeping exact verified numbers."` |
| **Markdown prose wrapped around JSON** | Gemini Web added commentary inside or broke JSON syntax | Reply: `"Re-emit ONLY a single valid RFC 8259 JSON code block with zero trailing commas or comments."` |
| **Missing file in imported snapshot** | File was gitignored, excluded, or added after import | Paste file via `[PROTOCOL: DELTA_SYNC]` or re-run `<> Import code`. |
| **PDF overflows to Page 2 (`Pages > 1`)** | Combined bullets exceed Harvard 1-page geometry | Follow the 7-Step Overflow Escalation Protocol in `docs/SYSTEM_GUIDE.md` Section 3, or instruct Gemini Web to trim 1 bullet from the lowest-relevance entry. |

---

## 6. Programmatic Helper Integration (`AIProviderGateway`)

CareerOS provides native Python support for generating lightweight, PII-masked `GEMINI_WEB_IMPORT` prompt packages with signed `S0` StageTokens:

```python
from scripts.core.adk_orchestrator import AIProviderGateway, AIMode

gateway = AIProviderGateway(mode=AIMode.GEMINI_WEB_IMPORT)
package = gateway.generate_gemini_web_import_package(
    run_id="run_2026_target_role",
    job_description="Seeking Quantitative Analyst with Python and SQL...",
    role_slug="target_company_quant",
)
# 1. Import repository in Gemini Web via (+) -> More uploads -> Import code
# 2. Paste package["prompt"] into Gemini Web
# 3. Pass Gemini Web's JSON response back into local verification:
result = gateway.verify_and_advance_bridge(
    bridge_output_json=gemini_web_json_response,
    stage_token=package["stage_token"],
)
```
