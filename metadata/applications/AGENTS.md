# AGENT OPERATING RULES: APPLICATIONS TIER

1. **Context Boundary**: Each company folder in `metadata/applications/` is isolated. Never cross-contaminate job requirements or interview notes across different employers.
2. **Automated Filter Hook Enforcement**: AI agents must consult `.agents/hooks/applications_filter.json` prior to processing application folders. Inactive folders (completed or rejected) should be bypassed by default.
3. **Tracking Updates**: Keep `context.md` in active folders up to date with the latest interview stages and recruiter feedback.
