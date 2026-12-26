# CAREEROS SKILLS REGISTRY (SKILLS_REGISTRY.md)

> Central catalog of installed and available Skill Packs within `.agents/skills/`.

---

## 1. Core Curated Skills (Included by Default)

| Skill Name | Path | Description & Trigger Conditions |
| :--- | :--- | :--- |
| **`cv-ssot`** | `.agents/skills/cv-ssot/` | Enforces Single Source of Truth authority hierarchy, zero-hallucination policies, and numerical veracity checks before any data modifications. |
| **`job-application-architect`** | `.agents/skills/job-application-architect/` | Decodes target Job Descriptions (JDs) into a 4-part analytical matrix and scaffolds dedicated application tracking directories. |
| **`cv-generator`** | `.agents/skills/cv-generator/` | Generates and tailors single-page ATS-optimized Harvard LaTeX resumes using Google XYZ action-verbs without direct LaTeX edits. |
| **`core-planning`** | `.agents/skills/core-planning/` | Decomposes complex career operations and system tasks into atomic, verifiable steps following test-driven execution. |
| **`copywriting`** | `.agents/skills/copywriting/` | Produces clear, credible, outcome-driven career copy with strict claim discipline and zero fabricated metrics. |
| **`human-writing`** | `.agents/skills/human-writing/` | Scrubs AI-tell cliches, weak passive openers, and corporate fluff while enforcing 100% SSOT numerical invariance. |

---

## 2. Extending With Custom User Skills

CareerOS provides an open, pluggable architecture. End-users can define their own skills without vendor lock-in.

### How to Create a Custom Skill:
1. Run the PDK CLI command:
   ```bash
   python launcher.py --pdk create-skill my-custom-skill --desc "My domain-specific career skill"
   ```
2. Edit `.agents/skills/my-custom-skill/SKILL.md` to define instructions, inputs, and outputs.
3. Validate your skill against CareerOS safety standards:
   ```bash
   python launcher.py --pdk validate-skill my-custom-skill
   ```
4. CareerOS automatically discovers all valid skills in `.agents/skills/` and makes them available to Google ADK and FastMCP servers.
