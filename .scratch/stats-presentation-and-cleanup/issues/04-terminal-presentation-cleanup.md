Status: ready-for-agent

# Feature: Standardized Terminal Markdown Presentation Layer

## Parent

PRD: [PRD.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/PRD.md)

## What to build

Currently, raw Markdown blocks and JSON structures returned by MCP tools are printed directly to the command line by `src/query_mcp.py` during local interactive REPL queries. This looks untidy in a CLI interface.

To align with modern, premium developer experience standards, implement a clean console presentation layer inside `src/query_mcp.py`. The formatter will parse tool results and print beautifully styled outputs using:
- Sleek ASCII or ANSI-based box/border structures.
- Organized tabular structures for ELO values and player statistics.
- Elegant terminal colors (using ANSI color codes).
- Styled list items and bullet points instead of raw Markdown text.

This should make the interactive `tennis-bot` CLI interface feel dynamic, responsive, and aesthetically premium.

## Acceptance criteria

- [ ] A formatter module or class is added to `src/query_mcp.py` to parse and render Markdown / tabular JSON responses cleanly.
- [ ] No raw Markdown characters (e.g. `###`, `|`, `*`) are printed directly in the interactive prompt's final tool results presentation.
- [ ] Columns are perfectly aligned and readable using terminal-width safe ASCII layouts.
- [ ] Color schemes match the premium dark-mode developer aesthetics (using harmonious ANSI styling codes).
- [ ] The CLI output is dynamic and adapts smoothly based on whether the output is a high-level summary or verbose tables.

## Blocked by

None - can start immediately.
