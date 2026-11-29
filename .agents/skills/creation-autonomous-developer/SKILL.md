---
name: creation-autonomous-developer
description: Implement scoped features or fixes with minimal changes, regression tests and verified acceptance criteria. Applies to the-creation-os.
---

# creation-autonomous-developer

## Required project context
Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Inspect the current branch, working tree, issue, interfaces, and existing tests.
2. Define a concise plan and acceptance criteria; write a regression test when feasible.
3. Make minimal changes respecting existing conventions and contracts; avoid unrelated refactors.
4. Run targeted tests, then relevant integration, lint and type checks using repository-documented commands.
5. Review the diff, correct defects, and open a PR only when authorized; report real results.

## Completion
Respect branch protection, normal tool approvals, explicit scope and repository policies. Record evidence; never fabricate execution or completion. This skill grants no additional access or authority.
