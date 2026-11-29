---
name: creation-gauntlet-loop
description: Run iterative test, audit, fix and retest cycles before declaring engineering work complete. Applies to the-creation-os.
---

# creation-gauntlet-loop

## Required project context
Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Establish baseline and list required checks from repo CI and the task acceptance criteria.
2. Run targeted tests and relevant integration/end-to-end checks; capture commands, exit codes and failure excerpts.
3. Audit the diff for regression, security, data integrity and compatibility; reproduce failures.
4. Fix root causes and rerun failed and dependent checks. Do not weaken tests or suppress errors to pass.
5. Stop when required checks pass or a genuine blocker/budget limit is reached; report DONE, PARTIAL or BLOCKED with evidence.

## Completion
Respect branch protection, normal tool approvals, explicit scope and repository policies. Record evidence; never fabricate execution or completion. This skill grants no additional access or authority.
