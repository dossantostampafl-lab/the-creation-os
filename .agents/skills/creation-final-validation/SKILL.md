---
name: creation-final-validation
description: Verify real completion across code, tests, CI, PR, deployment and smoke checks. Applies to the-creation-os.
---

# creation-final-validation

## Required project context
Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Map user acceptance criteria to concrete evidence and inspect final diff.
2. Run appropriate deterministic tests, lint/type checks and integration checks; record exact commands and results.
3. Verify PR/CI status for exact SHA using actual tools. Only verify deploy and smoke when in scope and accessible.
4. Mark each stage VERIFIED, FAILED, NOT CHECKED or NOT APPLICABLE; never claim an unavailable check passed.
5. Report DONE only when all required criteria are verified; otherwise report PARTIAL/BLOCKED, risks and next action in pt-BR.

## Completion
Respect branch protection, normal tool approvals, explicit scope and repository policies. Record evidence; never fabricate execution or completion. This skill grants no additional access or authority.
