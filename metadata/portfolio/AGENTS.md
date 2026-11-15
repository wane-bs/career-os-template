# AGENT SIGNATURE CONTRACT: PORTFOLIO TIER (ARCHITECTURE v2.0)

> This document defines the DSPy-style declarative signature and interface contract for interacting with `metadata/portfolio/`.

## 1. Declarative Signature: PortfolioTailoringSignature

```yaml
SignatureName: PortfolioTailoringSignature
Description: Maps verified portfolio proofs into structured CV payload targeting a specific JD.
InputFields:
  - jd_matrix:
      type: "Dict[str, List[str]]"
      source: "metadata/applications/active/<role>/context.md (4-Part Analytical Matrix)"
      description: "Target job requirements covering hard skills, domain knowledge, soft skills, and key deliverables."
  - verified_experiences:
      type: "List[ExperienceRecord]"
      source: "metadata/portfolio/experiences/*.md (YAML Frontmatter + STAR body)"
      description: "Immutable work experience records with verified IDs, metrics, and bullet pools."
  - verified_projects:
      type: "List[ProjectRecord]"
      source: "metadata/portfolio/projects/*.md (YAML Frontmatter + Architecture)"
      description: "Immutable technical projects with GitHub links, tech stack, and verified metrics."
  - verified_credentials:
      type: "List[CredentialRecord]"
      source: "metadata/portfolio/credentials/*.md (YAML Frontmatter)"
      description: "Verified certifications and professional credentials."
OutputFields:
  - selected_entity_ids:
      type: "List[str]"
      destination: "metadata/applications/active/<role>/tailored_payload.json -> selected_ids"
      description: "Exact IDs of experiences and projects selected for inclusion (max 3 experiences, max 2 projects)."
  - tailored_bullets:
      type: "List[TailoredBulletSignature]"
      destination: "metadata/applications/active/<role>/tailored_payload.json -> bullets"
      description: "Targeted bullets matching XYZ formula with strict SSOT grounding."
```

## 2. Invariant Rules & Constraints
1. **SSOT Grounding**: Every numeric token in `tailored_bullets` MUST exist in the entity's `verified_numbers` set ($\text{Nums}(y) \subseteq \text{Nums}(\mathcal{G})$).
2. **Deterministic Output Format**: AI agents NEVER write directly to `.tex` files. All outputs must be serialized to `tailored_payload.json`.
3. **Bullet Limits**:
   - Maximum characters per bullet: 160 characters.
   - Maximum bullets per entry: 3 to 4 bullets.
