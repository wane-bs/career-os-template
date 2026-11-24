---
name: cv-ssot
description: Single Source of Truth (SSOT) navigation, authority hierarchy, and strict compliance enforcement for candidate career records.
version: 2.1.0
author: CareerOS Community
tags: [ssot, validation, compliance, resume]
---

# CV Single Source of Truth (SSOT) Governance Protocol

> This skill governs the absolute authority, verification criteria, and immutable boundaries of candidate career records within CareerOS.

---

## 1. Authority Hierarchy

All agents, tools, and scripts operating within CareerOS must adhere to the strict precedence of data sources:

$$\text{GROUND\_TRUTH.md} \gg \text{metadata/core/} \gg \text{metadata/portfolio/} \gg \text{metadata/applications/} \gg \text{cv/*.tex}$$

1. **Level 1 — Supreme Ground Truth Anchor (`metadata/core/GROUND_TRUTH.md`)**:
   - Contains immutable identity constants: Legal Full Name, Canonical Email, Phone Number, GPA, Degree Status, Verified Certifications.
   - Any assertion contradicting this file is strictly rejected as a hallucination.
2. **Level 2 — Core Profile (`metadata/core/profile.md`, `skills.md`)**:
   - Contains contact details, academic history, and standardized taxonomy of verified skills.
3. **Level 3 — Verified Evidence Pool (`metadata/portfolio/`)**:
   - `experiences/`: STAR-formatted employment records, duration, and verified metrics.
   - `projects/`: Technical architecture, repository links, tech stacks, and quantitative results.
   - `credentials/`: Accredited certifications and degree milestones.
4. **Level 4 — Application Specific Context (`metadata/applications/active/`)**:
   - Job Descriptions, 4-part analytical matrices, and application tailoring notes.
5. **Level 5 — Consumer Artifacts (`cv/*.tex`, `dist/pdf/`)**:
   - Output LaTeX resumes compiled from validated JSON payloads. AI agents must NEVER edit `.tex` files directly.

---

## 2. Quantitative Groundedness Rule

All numerical figures used in resume bullets or cover letters must satisfy the subset invariant:

$$\text{Nums}(\text{Payload}) \subseteq \text{Nums}(\text{SSOT})$$

- If an outcome metric (e.g., `40%`, `10,000 users`, `99.9% uptime`) does not exist in `metadata/portfolio/` YAML frontmatter under `verified_numbers`, it cannot be introduced during tailoring.
- AI agents must flag unverified metrics and prompt the candidate to update the SSOT first before compiling.

---

## 3. Sentinel Pre-Flight Checklist

Before confirming any SSOT modification:
1. Ensure all updated files reside strictly within `metadata/`.
2. Verify that `scripts/core/backup_manager.py` has created a pre-write snapshot in `.backups/`.
3. Execute the SSOT Sentinel audit:
   ```bash
   python scripts/validate_ssot.py
   ```
4. Verify that the exit code is `0` with zero error assertions.
