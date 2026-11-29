---
name: creation-self-healing
description: Diagnose runtime or CI incidents and validate reversible fixes in a safe environment. Applies to the-creation-os.
---

# creation-self-healing

## Required project context
Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Identify failing service, revision, symptoms and blast radius; inspect recent changes and redacted logs.
2. Reproduce in local/test/staging where possible; state a falsifiable root-cause hypothesis.
3. Implement the smallest reversible correction and regression test.
4. Validate recovery and check side effects; avoid repeated restarts or retries without a new hypothesis.
5. Never delete data, bypass security, alter production configuration or restart production without explicit authorization.

## Completion
Respect branch protection, normal tool approvals, explicit scope and repository policies. Record evidence; never fabricate execution or completion. This skill grants no additional access or authority.
