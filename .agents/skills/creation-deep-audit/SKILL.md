---
name: creation-deep-audit
description: Audit architecture, code, data flow, infrastructure and tests with reproducible findings. Applies to the-creation-os.
---

# creation-deep-audit

## Required project context
Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Map relevant entry points, dependencies, trust boundaries, data flow and runtime configuration.
2. Trace actual code paths and compare contracts with tests and documentation.
3. Classify findings by severity, likelihood and impact; include file and line references and reproducible checks.
4. Distinguish verified defects from hypotheses; propose minimal corrective patches and regression tests.
5. Do not modify files during audit unless the user also authorizes implementation.

## Completion
Respect branch protection, normal tool approvals, explicit scope and repository policies. Record evidence; never fabricate execution or completion. This skill grants no additional access or authority.
