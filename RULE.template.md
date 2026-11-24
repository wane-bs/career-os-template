# MASTER RULES & SINGLE SOURCE OF TRUTH (SSOT) ARCHITECTURE
<!-- Template for Personal Career Operating System & Harvard CV Engine -->

## 1. VISION & DESIGN PHILOSOPHY

* **Core Abstraction**: An integrated personal career operating system separating empirical records (`metadata/`) from presentation formats (`cv/` for LaTeX and web portfolios).
* **Design Principles**:
  * **Single Source of Truth (SSOT)**: All canonical states and personal metadata exist exclusively in `metadata/core/profile.md` and `metadata/core/`. All CV templates (`cv/*.tex`) and external presentations are derived consumers.
  * **Hierarchical Data Authority**:
    $$\text{metadata/core/GROUND\_TRUTH.md} \gg \text{metadata/core/} \gg \text{metadata/career\_roadmap/} \gg \text{metadata/portfolio/} \gg \text{metadata/applications/} \gg \text{cv/*.tex} \gg \text{metadata/archive/ (FORBIDDEN)}$$
  * **Strict Boundary Isolation**: AI assistants and automated tools must respect repository boundaries:
    - Never hardcode secrets, access tokens, or private credentials into commit history.
    - Public gateway (`README.md`) must be kept clean; technical documentation belongs in `docs/`.
    - No unsanctioned deletion of source directories (`metadata/`, `cv/`, `scripts/`, `docs/`, `.agents/`).

---

## 2. CANONICAL DIRECTORY STRUCTURE

```
career-os/
├── README.md                     # Overview & Quick Start
├── PUBLISH_GUIDE.md              # Publishing Guide for GitHub
├── RULE.md                       # Master System Rules & SSOT Guardrails
├── template.config.json          # Dynamic parameters & guardrails configuration
├── .agentignore                  # Context Boundary Rules for AI Agents
├── .agents/                      # Autonomous Agent Protocols
│   ├── hooks/
│   │   └── applications_filter.json # Active/Archive Application Routing Hook
│   ├── protocols/                # Standardized Canned Protocols & Matrix
│   │   ├── canned_responses.md   # Human-readable response templates
│   │   ├── canned_responses.json # Machine-readable protocol registry
│   │   └── tool_routing_matrix.md# Tool, skill & MCP routing matrix
│   └── workflows/
│       ├── career_tracking_workflow.md        # 4-step Career Tracking (LIA)
│       ├── cv_tailor_workflow.md              # 4-part JD Decoding & CV Tailoring
│       └── information_update_react_workflow.md # 4-step ReAct update loop
├── metadata/                     # SSOT Storage Layer
│   ├── core/                     # [Tier 1] Supreme SSOT (Ground truth, profile, skills)
│   │   ├── GROUND_TRUTH.md       # Canonical Anchor of immutable values
│   │   ├── profile.md            # Verified contact, university, degree, GPA
│   │   ├── skills.md             # Categorized skill taxonomy
│   │   └── career_philosophy.md  # Career thesis and core professional framework
│   ├── career_roadmap/           # [Tier 1.5] Competency Architecture & Blueprint
│   │   ├── README.md             # Roadmap overview
│   │   ├── five_stages_blueprint.md # 5-stage career milestones
│   │   ├── skills_development_matrix.md # 5-axis competency matrix
│   │   └── gap_analysis_and_action_plan.md # Quarterly goals and action plans
│   ├── portfolio/                # [Tier 2] Empirical Proof
│   │   ├── experiences/          # STAR-formatted work experiences
│   │   ├── projects/             # Deep-dive project logs and architecture
│   │   └── credentials/          # Verified certifications and academic records
│   ├── applications/             # [Tier 3] Localized Job Applications
│   │   ├── active/               # Active job pipelines
│   │   ├── completed/            # Completed or accepted offers
│   │   └── rejected/             # Closed or archived applications
│   └── archive/                  # [Tier 4] Cold Storage (Forbidden from automatic agent reads)
├── cv/                           # [Consumer Layer] LaTeX CV Publishing
│   ├── AGENTS.md                 # LaTeX styling rules & geometry guide
│   └── Harvard_Master_Resume.tex # Strictly 1-page Harvard Resume template
├── docs/                         # Internal System Documentation Hub
│   ├── README.md                 # System Architecture & Operations
│   ├── SYSTEM_GUIDE.md           # Operating manual & troubleshooting guide
│   └── RELEASE_NOTES_v2.0.md     # Version 2.0 release notes
├── tests/                        # Security & Deterministic Test Suites
│   ├── test_security_leakage.py  # Zero-leakage & PII/Secret sentinel
│   └── test_bootstrap_dynamics.py# Parameter substitution tests
└── scripts/                      # Automation & Sentinel Scripts
    ├── bootstrap.py              # Repository initializer
    ├── react_update_engine.py    # DSPy ReAct interaction engine
    ├── one_click_tailor.py       # One-click JD-to-PDF pipeline
    ├── tailor_pipeline.py        # LaTeXSafeAdapter & Guardrail evaluator
    ├── compile_cv.py             # LaTeX compiler with Page Count Sentinel
    ├── validate_ssot.py          # Continuous SSOT integrity auditor
    ├── validate_cv_rules.py      # Structural rules and links validator
    └── core/                     # OOP architecture modules (Config, Guardrails, Sentinels)
```

---

## 3. IMMUTABLE DATA ANCHORS (CANONICAL CONSTANTS)

Every candidate must establish their immutable baseline in `metadata/core/GROUND_TRUTH.md`:
- **Canonical Name**: `[CANDIDATE_NAME]`
- **Primary Email**: `[CONTACT_EMAIL]`
- **Phone Number**: `[PHONE_NUMBER]`
- **Degree Status**: `[GRADUATION_STATUS]` at `[UNIVERSITY_NAME]`
- **Official GPA**: `[GPA]`
- **Target Track**: `[TARGET_ROLE]`

---

## 4. LOCAL VERIFICATION PROTOCOL

Before committing or submitting changes:
```bash
# 1. Audit SSOT integrity
python3 scripts/validate_ssot.py

# 2. Check rule constraints
python3 scripts/validate_cv_rules.py

# 3. Compile Master Resume with Page Count Sentinel
python3 scripts/compile_cv.py Harvard_Master_Resume.tex
```

---

## 5. DSPY REACT INTERACTION & CANNED RESPONSE PROTOCOLS (ARCHITECTURE v2.0)

When updating candidate records or processing natural language input:
1. **ReAct Ingestion Cycle**: Agents must execute the 4-step loop defined in `.agents/workflows/information_update_react_workflow.md`:
   $$\text{Thought} \longrightarrow \text{Action} \longrightarrow \text{Observation} \longrightarrow \text{Final Answer}$$
2. **Empirical Number Anchoring**: Every numeric metric mentioned in user input must be formally anchored in the entity's `verified_numbers` YAML Frontmatter list.
3. **Standardized Output**: All interactive confirmations returned to the candidate must strictly conform to `.agents/protocols/canned_responses.md` (`CANNED_EXP_CONFIRMATION`, `CANNED_PROJ_CONFIRMATION`, `CANNED_CRED_CONFIRMATION`, `CANNED_CORE_CONFIRMATION`, `CANNED_ROADMAP_LIA_CONFIRMATION`).
4. **Zero Direct LaTeX Edits**: Customizations are emitted exclusively to `tailored_payload.json` and compiled via `scripts/compile_cv.py --payload`.
