# Agent Profiles and Settings

Welcome to the agent-specific documentation for this repository. This file serves as the landing page for AI agents working in this codebase, explaining local configurations, constraints, and tool interfaces.

## Agent skills

### Issue tracker

Issues, features, and PRDs are tracked using **GitHub Issues** on the remote repository. AI agents should interact with issues via the user or standard GitHub operations rather than creating local files in `.scratch/`.

### Triage labels

Five canonical triage roles matching default strings are used to track ticket status. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context repository layout using `CONTEXT.md` and `docs/adr/` at the root. See `docs/agents/domain.md`.
