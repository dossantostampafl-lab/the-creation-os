---
name: creation-multi-agent-coordination
description: Coordinate independent Devin, Claude Code and Codex workstreams without branch conflicts. Applies to the-creation-os.
---

# creation-multi-agent-coordination

## Required project context
Read CLAUDE.md, README.md, UX-CONTRACT.md and relevant architecture/policy docs. Preserve Creator authorization (Sopro), governed Mission/Task/Agent capability execution, DEUS as interface rather than direct executor, audit lineage, and security policies. Never bypass approval or execute destructive operations.

## Procedure
1. Read current branches and open PRs; assign non-overlapping tasks and name a single integration owner.
2. Use distinct feature branches per agent; record baseline SHA, owned paths, contracts and acceptance checks.
3. Dispatch only through available authorized integrations; never claim another agent ran without evidence.
4. Exchange concise handoff notes with commit SHA, diff scope, tests, blockers and dependencies.
5. Resolve overlapping changes through review; integrate only with required checks and explicit merge authorization.

## Completion
Respect branch protection, normal tool approvals, explicit scope and repository policies. Record evidence; never fabricate execution or completion. This skill grants no additional access or authority.
