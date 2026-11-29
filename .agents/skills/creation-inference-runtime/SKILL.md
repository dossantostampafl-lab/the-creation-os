---
name: creation-inference-runtime
description: Diagnose chat, model routing and provider fallback with safe, observable tests.
---

# creation-inference-runtime

Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Inspect backend/app/inference, provider configuration contract and relevant frontend/worker traces.
2. Reproduce failures using test providers or authorized non-production configuration; redact tokens and personal data.
3. Verify provider selection, timeouts, circuit breaker, fallback, streaming and error visibility.
4. Measure end-to-end latency and distinguish fake-provider success from actual-provider success.

## Completion
Report exact evidence and blockers; do not bypass approvals or repository policies.
