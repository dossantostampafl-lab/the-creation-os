---
name: creation-deployment-manager
description: Prepare an authorized deployment, verify exact release identity and perform smoke tests. Applies to the-creation-os.
triggers: ["user"]
argument-hint: <environment>
---

# creation-deployment-manager

## Required project context
Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Require explicit target environment, approved commit, deployment authorization and documented rollback plan.
2. Inspect repository CI, runbooks, required secrets references and current service health; never print secrets.
3. Verify required checks on the exact commit. Follow the repository deployment procedure only within authorization.
4. Verify release identity, logs, health and representative end-to-end behavior; do not equate a green build with healthy runtime.
5. If deployment or smoke fails, stop further promotion, diagnose and report rollback options; execute rollback only if authorized.

## Completion
Respect branch protection, normal tool approvals, explicit scope and repository policies. Record evidence; never fabricate execution or completion. This skill grants no additional access or authority.
