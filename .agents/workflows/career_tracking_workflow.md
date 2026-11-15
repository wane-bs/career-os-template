---
description: Standard operating procedure for career roadmap tracking, gap analysis, and milestone evaluation using the 4-step Layered Intelligence Architecture (LIA) framework and immutable Git tagging.
---

# CAREER ROADMAP TRACKING & EVALUATION WORKFLOW (LIA FRAMEWORK)

This workflow outlines the continuous career evaluation loop powered by the **Layered Intelligence Architecture (LIA)** framework. It enables **[CANDIDATE_NAME]** to track empirical progress, audit skill gaps, recalculate multi-year blueprints, and systematically progress toward executive career goals (e.g., **[TARGET_ROLE]**).

---

## 1. Core Principles

1. **Empirical Grounding (Zero Sycophancy)**: AI agents and evaluators must evaluate candidates based strictly on verified evidence in `metadata/portfolio/`, not aspirational desires.
2. **Deterministic vs. Probabilistic Separation**: Keep concrete facts (degrees, GPA, certifications, code repositories) strictly isolated from generative projections.
3. **Continuous Execution Disciplines**:
   $$\text{Manual Action} \xrightarrow{\text{Repeat 2x}} \text{Scripted Pipeline} \xrightarrow{\text{Repeat 3x}} \text{Autonomous System}$$

---

## 2. The 6-Layer Input Ingestion Architecture (LIA)

| Layer | Focus Area | Core Question |
| :--- | :--- | :--- |
| **L1: Core Identity** | Long-term identity vs. short-term job | *"Where do you want to be in 5–10 years? Builder, advisor, or decision-maker?"* |
| **L2: Personal Needs** | Core intrinsic driver | *"Financial upside, technical mastery, or organizational impact?"* |
| **L3: Target Environment**| Ideal operational context | *"High-growth tech scaleup, enterprise consulting, or research lab?"* |
| **L4: Barrier Awareness** | Hard and soft blockers | *"What are the biggest skill, credential, or experience gaps?"* |
| **L5: AI Positioning** | Role in the AI-accelerated future | *"System architect, pipeline operator, or qualitative risk supervisor?"* |
| **L6: Hard Constraints** | Non-negotiable boundaries | *"Location, graduation date, minimum salary, personal runway?"* |

---

## 3. Operational 4-Step Loop

```
┌────────────────────────────────────────────────────────────────────────┐
│                   LIA 4-STEP CAREER EVALUATION LOOP                    │
│                                                                        │
│  [Step 1: Input Ingestion]    ──>  [Step 2: Gap Analysis]              │
│  Audit new milestones,             Benchmark empirical skills          │
│  GPA, projects, credentials        against 5-axis target roadmap       │
│              │                                    │                    │
│              ▼                                    ▼                    │
│  [Step 4: Downstream Sync]    <──  [Step 3: Roadmap Recalculation]     │
│  Update profile.md, skills,        Adjust 5-stage blueprint &          │
│  portfolio records & Git Tags      quarterly action plans              │
└────────────────────────────────────────────────────────────────────────┘
```

### Step 1: Input Ingestion & Milestone Delta Audit
- **Triggers**:
  - *Mode A (Delta Update)*: New grade, credential completion, project deployment, internship offer.
  - *Mode B (Comprehensive Audit)*: Semi-annual or annual deep-dive re-evaluation across all 6 LIA layers.
- Check inputs against `metadata/core/GROUND_TRUTH.md` for consistency.

### Step 2: Multi-Axis Gap Analysis
- Benchmark current verified abilities (`metadata/portfolio/`) against target requirements (`metadata/career_roadmap/skills_development_matrix.md`).
- Measure proficiency across 5 key axes:
  1. *Core Quantitative / Technical Skills*
  2. *Domain Functional Expertise*
  3. *Systems, Cloud & Data Infrastructure*
  4. *AI / Autonomous Automation & Tools*
  5. *Strategic Communication & Leadership*

### Step 3: Roadmap Recalculation & Milestone Planning
- Update `metadata/career_roadmap/gap_analysis_and_action_plan.md`:
  - Set concrete OKRs for the upcoming quarter.
  - Plan next Flagship Project in `metadata/career_roadmap/five_stages_blueprint.md`.
  - Define clear Promotion / Stage-Transition Triggers.

### Step 4: Downstream Synchronization & Application Archival
- Synchronize verified updates to:
  - `metadata/core/skills.md`: Add newly mastered technologies.
  - `metadata/portfolio/`: Formalize completed initiatives into STAR documentation with YAML Frontmatter.
  - Run validation: `python3 scripts/validate_ssot.py`.

### Step 5: Immutable Version Tagging (Applied State)
When an application is formally submitted:
1. Update `metadata/applications/active/<target>/context.md`:
   - Change `status: applied`.
   - Record submission date and exact commit hash.
2. Create an immutable Git tag (from `resume-as-code` pattern):
   ```bash
   git tag applied/<company>-<role>-YYYYMMDD
   ```
3. Once the hiring cycle concludes (offer accepted or closed), migrate the folder to `metadata/applications/archived/<target>/` to keep active scan performance at $O(1)$.
