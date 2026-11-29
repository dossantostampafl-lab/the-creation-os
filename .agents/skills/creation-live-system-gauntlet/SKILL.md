---
name: creation-live-system-gauntlet
description: Validate Creation OS API, worker, frontend and persisted mission flow in a safe environment.
---

# creation-live-system-gauntlet

Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Read README.md, compose configuration and current CI/runbooks.
2. Use documented local or authorized staging setup; verify API, PostgreSQL, Redis, worker and frontend.
3. Exercise a non-destructive authorized mission from request through approval, execution, Chronicle and UI projection.
4. Run backend/tests/test_system_gauntlet.py and frontend live gauntlet when dependencies and environment allow; inspect actual outcomes.
5. Check chat response, dashboard, SSE and recovery; record unavailable real-provider or voice tests separately.

## Completion
Report exact evidence and blockers; do not bypass approvals or repository policies.
