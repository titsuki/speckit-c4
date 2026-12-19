---
description: Refresh C4 through the installed Spec Kit Memory workflow
---

From the project root run `python3 .specify/extensions/c4/scripts/check_memory.py`.
On failure show the installation instructions and stop.

Invoke `speckit.memory.sync` exactly once and wait for completion. If command dispatch
is unavailable, use the complete installed `.specify/extensions/memory/commands/sync.md`
workflow as the single invocation. Report whether c4.md was saved or unchanged.
On error relay the failure. Never write memory directly, re-enter refresh, or invoke hooks.
