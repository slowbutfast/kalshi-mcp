# PRD: Player Stats Inaccuracies and Presentation Cleanup

This epic focuses on correcting high-priority player profile statistics (specifically Carlos Alcaraz's age and last match date) in our predictive model pipeline, introducing granularity/verbosity options for the ELO stats tools, and polishing the terminal presentation layer of the natural language REPL interface.

## Background & Rationale

During initial testing of the FastMCP server, querying player statistics for Carlos Alcaraz revealed two major database/pipeline inaccuracies and a visual polish opportunity:
1. **Age Inaccuracy**: Carlos Alcaraz's age was displayed as `28` instead of `23`. This occurs because individual player age and hand metadata are never extracted from match records and saved to `player_states.pkl` during the Chronological ELO calculation pipeline. The model inference engine falls back to a default age of `28.0` for all players not explicitly registered in mock profiles.
2. **Last Match Date Inaccuracy**: Carlos Alcaraz's last match was shown as `2026-04-13` (the start of the Barcelona tournament) instead of `2026-04-16` (the actual match day). The raw Jeff Sackmann ATP dataset only provides a `tourney_date` (tournament start date), causing all matches within a tournament to default to that date.
3. **Presentation & Verbosity**:
   - The CLI interface displays raw markdown tool responses directly to the terminal, which is hard to read and lacks visual polish.
   - The `get_player_stats` tool does not have a toggle between verbose serving statistics and brief, high-level player state summaries.

## Core Requirements

- **Inference Pipeline & Dataset Update**:
  - Extract and save actual age and hand metadata for every player dynamically during chronological ELO generation, storing them in `player_states.pkl`.
  - Implement a round-based date offset mechanism (e.g. +3 days for R16) to resolve actual match dates within a tournament instead of defaulting to the tournament start date.
- **MCP Server Capabilities**:
  - Add a `verbose` parameter (default `False`) to `get_player_stats` to allow toggling detailed surface ELO and form stats.
- **Terminal Polish**:
  - Implement a robust presentation formatter in `src/query_mcp.py` to cleanly render markdown tables, bullet points, and player profiles with a premium terminal aesthetic.

## Feature Breakdown

- [01-correct-player-age-hand.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/issues/01-correct-player-age-hand.md): Extract and persist real age and hand metadata in ELO states.
- [02-round-based-match-dates.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/issues/02-round-based-match-dates.md): Estimate exact match dates using tournament round offsets.
- [03-verbose-stats-toggle.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/issues/03-verbose-stats-toggle.md): Add verbose/non-verbose parameter to tools.
- [04-terminal-presentation-cleanup.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/issues/04-terminal-presentation-cleanup.md): Clean up the presentation layer in the terminal REPL.
