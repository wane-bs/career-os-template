---
name: cv-generator
description: Generate professional, ATS-optimized 1-page Harvard LaTeX CVs from verified SSOT evidence using the Google XYZ action-verb formula and high-density geometry.
version: 2.1.0
author: CareerOS Community
tags: [resume, cv, harvard-cv, latex, ats]
---

# Harvard CV Generator & ATS Optimization Protocol

> Precision tailoring and compilation protocol for single-page Harvard format resumes adhering to strict geometry and numerical verification invariants.

---

## 1. Core Invariants

1. **Strict 1-Page Constraint**: The compiled PDF resume must fit on exactly one page (`Pages == 1`). A second page is considered an unformatted draft.
2. **Decoupled Architecture (Zero Direct LaTeX Edits)**:
   $$\text{SSOT Portfolio} \xrightarrow{\text{Tailoring Engine}} \text{tailored\_payload.json} \xrightarrow{\text{LaTeXSafeAdapter}} \text{Single-Page PDF}$$
   AI agents and scripts must NEVER edit `.tex` source files directly.
3. **The Google XYZ / Harvard Action-Verb Formula**:
   $$\text{[Strong Action Verb]} + \text{[Context / Problem]} + \text{[Quantifiable Impact / Metric / Method]}$$
4. **Empirical SSOT Grounding**:
   All numbers must satisfy $\text{Nums}(\text{Payload}) \subseteq \text{Nums}(\text{SSOT})$.

---

## 2. Harvard High-Density Geometry Standards

All templates in `cv/` must enforce standard high-density margins:
```latex
\addtolength{\oddsidemargin}{-0.65in}
\addtolength{\evensidemargin}{-0.65in}
\addtolength{\textwidth}{1.3in}
\addtolength{\topmargin}{-.85in}
\addtolength{\textheight}{1.75in}
\setlength{\footskip}{4pt}
\linespread{0.96}\selectfont
```

---

## 3. Tailoring & Compilation Pipeline

1. **Payload Generation**: Output candidate bullet selections to `dist/aux/tailored_payload.json`.
2. **Sentinel Verification**:
   ```bash
   python scripts/validate_cv_rules.py
   ```
3. **LaTeX Safe Compilation**:
   ```bash
   python scripts/compile_cv.py
   ```
4. Confirm `dist/pdf/` output exists and verify that `pdfinfo` or Sentinel reports `Pages: 1`.
