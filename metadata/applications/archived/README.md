# ARCHIVED APPLICATIONS (COLD STORAGE)

This directory stores historical, closed, or fulfilled application contexts and tailored payloads.

## State Machine Transition
When an application reaches the end of its lifecycle:
1. Update `status: "archived"` in `context.md`.
2. Move the target folder from `metadata/applications/active/<target>` to `metadata/applications/archived/<target>`.
3. This keeps `metadata/applications/active/` minimal, guaranteeing $O(1)$ fast scans by `.agents/hooks/applications_filter.json`.
