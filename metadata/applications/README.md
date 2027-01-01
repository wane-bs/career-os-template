# APPLICATIONS PIPELINE & STATUS REGISTRY

> 🌐 **Language**: **English** | [Tiếng Việt](README.vi.md)
> **Navigation**: [← Docs Hub](../../docs/README.md) • [Master Rules](../../RULE.template.md) • [Applications Agent Rules](AGENTS.md) • [Archived Cold Storage](archived/README.md) • [CV Tailor Workflow](../../.agents/workflows/cv_tailor_workflow.md)

This directory tracks all customized job applications across two discrete storage tiers:

- `active/`: Ongoing recruitment pipelines, open vacancies, tailored payloads, and upcoming interviews (e.g., `active/sample_role/`).
- `archived/`: Closed pipelines, accepted offers, rejected submissions, or withdrawn candidacies (cold storage retained for retrospective analytics).

AI agents automatically bypass `archived/` applications using [`.agents/hooks/applications_filter.json`](../../.agents/hooks/applications_filter.json) to preserve $O(1)$ active scan performance.
