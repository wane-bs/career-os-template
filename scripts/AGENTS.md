# AGENT OPERATING RULES: SCRIPTS & SENTINELS

1. **Standalone Execution**: All scripts in `scripts/` are standalone and execute relative to the repository root.
2. **Sentinel Invariant**: `validate_ssot.py`, `validate_cv_rules.py`, and `compile_cv.py` must always return `exit code 0`.
3. **No Unsanctioned Modifications**: Do not alter sentinel check criteria without candidate consent.
