---
name: core-planning
description: Coordinate and orchestrate task execution in a Hub-and-Spoke architecture. Decompose complex objectives into atomic, test-driven steps before implementation.
version: 2.1.0
author: CareerOS Community
tags: [orchestration, planning, workflow, tasks]
---

# Core Planning & Task Decomposition Protocol

> Orchestrates execution planning, decomposes ambiguous user requirements into atomic steps, and manages test-driven verification cycles.

---

## 1. Planning Principles

1. **Spec Before Code**: Never write production code without an explicit specification or approved plan.
2. **Atomic Task Decomposition**: Break down tasks into single-responsibility units that can be verified independently.
3. **Test-Driven Sentinel Gate**: Every atomic task must define its verification criteria (unit tests, security audit, regression checks).

---

## 2. Standard Execution Workflow

```
[User Request / Goal]
        │
        ▼
[Step 1: Environmental Discovery & Telemetry Audit]
        │
        ▼
[Step 2: Technical Design & Edge-Case Identification]
        │
        ▼
[Step 3: Atomic Task Decomposition]
        │
        ▼
[Step 4: Implementation in Dependencies Order]
        │
        ▼
[Step 5: Automated Test Suite & Sentinel Validation]
        │
        ▼
[Step 6: Walkthrough Documentation & Handover]
```

---

## 3. Safety Guardrails

- Enforce Zero-Trust: Never write plaintext secrets, API keys, or absolute local machine paths.
- Enforce File Hygiene: Never leave temporary files (`tmp*`, `scratch/`, `test.txt`) in root directories.
- Always run pre-commit tests and check exit codes before confirming task completion.
