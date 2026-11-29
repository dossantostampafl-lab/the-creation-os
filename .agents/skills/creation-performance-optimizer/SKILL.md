---
name: creation-performance-optimizer
description: Measure and improve latency, resource usage and throughput without weakening correctness. Applies to the-creation-os.
---

# creation-performance-optimizer

## Required project context
Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Establish representative workload, baseline, environment, metric and target.
2. Profile critical path, database, CPU, memory, network and external provider latency as relevant.
3. Change one measured bottleneck at a time and compare before/after on equivalent inputs.
4. Run regression and security checks; preserve correctness and operational limits.
5. Report raw measurements, sample size, variability, environment and tradeoffs; label unmeasured improvements as hypotheses.

## Completion
Respect branch protection, normal tool approvals, explicit scope and repository policies. Record evidence; never fabricate execution or completion. This skill grants no additional access or authority.
