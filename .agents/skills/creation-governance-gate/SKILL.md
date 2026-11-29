---
name: creation-governance-gate
description: Verify Creator approval, Sopro and governed Mission/Task/Agent capability execution.
---

# creation-governance-gate

Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Trace request through approval, Mission, DAG Tasks, AgentExecution, capability policy and Chronicle.
2. Check that DEUS only proposes and that execution remains in the governed runtime.
3. Verify missing, expired or invalid authorization fails closed and destructive actions remain Creator-controlled.
4. Run existing governance and authorization regression tests with safe fixtures; report evidence.

## Completion
Report exact evidence and blockers; do not bypass approvals or repository policies.
