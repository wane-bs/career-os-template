---
name: job-application-architect
description: Automate Job Description (JD) decoding into a 4-part analytical matrix, scaffold standardized application directories under metadata/applications/, and generate targeted strategy deliverables.
version: 2.1.0
author: CareerOS Community
tags: [job-application, jd-decoding, tailoring, strategy]
---

# Job Application Architect Protocol

> Systematically decodes candidate target Job Descriptions (JDs), establishes dedicated tracking contexts, and prepares high-precision tailoring strategies.

---

## 1. The 4-Part Analytical Matrix

When provided with a raw Job Description, the agent must deconstruct it into four distinct dimensions:

1. **Part 1: Core Technical Skills & Tech Stack**
   - Explicit programming languages, frameworks, libraries, cloud infrastructure, and databases required.
2. **Part 2: Functional Domain & Industry Mechanics**
   - Business logic, compliance requirements (e.g., ISO, GDPR, SOC2, financial regulations), and domain-specific methodologies.
3. **Part 3: Soft Skills & Cross-Functional Dynamics**
   - Leadership style, communication cadence, team topologies, and stakeholder engagement expectations.
4. **Part 4: Key Deliverables & Quantitative Targets**
   - Core KPIs, SLAs, performance metrics, and expected business impact within the first 30-90 days.

---

## 2. Application Scaffolding Standard

For each new role application, scaffold a dedicated directory under:
`metadata/applications/active/[company]_[role]/`

Required artifacts:
- `context.md`: The 4-part analytical breakdown and target keywords.
- `tailored_payload.json`: Selected bullet point IDs and verified evidence mapped from `metadata/portfolio/`.
- `checklist.md`: Stages from initial application, interview screening, technical round to final offer.

---

## 3. Evidence Mapping Strategy

1. Identify the top 3 must-have requirements from Part 1 and Part 4 of the JD matrix.
2. Query `metadata/portfolio/` for matching STAR experiences and project entries.
3. Verify that every selected bullet has matching keywords and strictly verified numbers.
4. Emit the structured payload to `tailored_payload.json` without modifying `.tex` templates directly.
