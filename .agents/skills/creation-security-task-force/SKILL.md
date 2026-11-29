---
name: creation-security-task-force
description: Review and harden authorized repository and sandbox security controls. Applies to the-creation-os.
---

# creation-security-task-force

## Required project context
Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Confirm authorized scope and isolate tests to owned or explicitly authorized environments.
2. Inspect authentication, authorization, secrets handling, dependencies, input validation, network boundaries and auditability.
3. Run existing safe scanners and regression tests; use inert fixtures and redacted evidence.
4. Propose and, when authorized, implement minimal mitigations; validate fail-closed behavior.
5. Never target third-party systems, expose secrets, disable controls or change production policy without explicit authorization.

## Completion
Respect branch protection, normal tool approvals, explicit scope and repository policies. Record evidence; never fabricate execution or completion. This skill grants no additional access or authority.
