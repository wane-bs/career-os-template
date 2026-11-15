# AGENT OPERATING RULES: LATEX CV & HARVARD ENGINE (ARCHITECTURE v2.0)

> **CRITICAL DIRECTIVE (DSPy Decoupled Architecture)**:
> AI Agents **MUST NEVER** edit `.tex` files directly. Direct LaTeX editing introduces unescaped characters, breaks brackets, and causes compiler syntax errors.
> All customization must be emitted into `tailored_payload.json` and compiled via `scripts/compile_cv.py --payload <path>`.

---

## 1. Zero-Direct-Edit Invariant
1. **Source of Truth & Reasoning Output**: Agents reason over `metadata/portfolio/` and write structured data into `metadata/applications/active/<role>/tailored_payload.json`.
2. **Deterministic LaTeX Adapter**: `scripts/tailor_pipeline.py` reads `tailored_payload.json`, escapes special LaTeX characters (`&, %, $, #, _, {, }, ~, ^`), formats itemize environments, and replaces predefined block markers (`%%% BLOCK:... %%%`).
3. **Compilation Pipeline**: Call `python3 scripts/compile_cv.py --payload <path_to_payload.json> --output-name <role_name>`.

---

## 2. Strict 1-Page Rule (`Pages == 1`)
- Every compiled CV PDF in `dist/pdf/` must have exactly 1 page.
- If a file exceeds 1 page (`Pages > 1`), `compile_cv.py` exits with code 1.
- To resolve overflow, follow the 7-Step Overflow Escalation Protocol in `docs/SYSTEM_GUIDE.md` (reduce bullet counts, shorten descriptions, or tune itemsep).

---

## 3. Standard Harvard Geometry & Spacing
- `\topmargin`: `-.85in`
- `\textheight`: `1.75in`
- `\oddsidemargin` / `\evensidemargin`: `-0.65in`
- `\textwidth`: `1.3in`
- `\footskip`: `4pt`
- Global linespread: `\linespread{0.96}\selectfont`
- List environments: `[leftmargin=0.18in, itemsep=-2pt, topsep=0pt, parsep=0pt]` with `\small{...}`
- Column layouts: Dynamic `\begin{tabularx}{\linewidth}{@{}L{0.75\linewidth} R{0.25\linewidth}@{}}`
