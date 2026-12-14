# Project handoff context

This folder is the portable handoff bundle for an AI assistant or developer who has not seen the prior conversation. It records the user's goal, current implementation, design constraints, device evidence, and next steps.

## Read in this order

1. [`PROJECT-OVERVIEW.md`](PROJECT-OVERVIEW.md) — what KeyboardSync is and what the user is building now.
2. [`USER-REQUIREMENTS.md`](USER-REQUIREMENTS.md) — confirmed choices, current scope, and what must wait for a later phase.
3. [`PROGRESS-TRACKER.md`](PROGRESS-TRACKER.md) — what works, the current state, and the next task.
4. [`ARCHITECTURE.md`](ARCHITECTURE.md) — module responsibilities and data flow.
5. [`UI-CONTEXT.md`](UI-CONTEXT.md) — the intended look and behavior of the two small Tkinter windows.
6. [`DEVICE-AND-REVERSE-ENGINEERING.md`](DEVICE-AND-REVERSE-ENGINEERING.md) — known Legion C195 facts, evidence, and limitations.

The repository's [`CLAUDE.md`](../CLAUDE.md) gives coding assistants the short version of the active user constraints. The implementation and [`docs/`](../docs/) remain authoritative if a context note becomes stale. Update this bundle when the project's direction or verified behavior changes.
