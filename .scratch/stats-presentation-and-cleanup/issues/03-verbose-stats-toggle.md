Status: ready-for-agent

# Feature: Support Verbose / Non-Verbose Parameter in Player State and H2H Tools

## Parent

PRD: [PRD.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/PRD.md)

## What to build

To allow client NLP orchestrators to query concise or highly detailed summaries, the `get_player_stats` tool in `src/mcp_server.py` must support a `verbose` boolean parameter (defaulting to `False`).

- **Non-verbose mode (`verbose=False`)**: Returns a clean, lightweight JSON with high-level player details (overall ELO, form category, overall H2H count).
- **Verbose mode (`verbose=True`)**: Returns complete granular details (surface-specific ELOs, full serving/returning mid-tournament statistics, complete breakdown of past H2H meetings including dates, tournaments, and surfaces).

Update both the FastMCP tool schema, the underlying implementation handlers, and the REPL clients to seamlessly use and pass this option.

## Acceptance criteria

- [ ] `get_player_stats` tool in `src/mcp_server.py` accepts a boolean `verbose` parameter (default `False`) in its signature and docstring.
- [ ] In non-verbose mode, the JSON output is slimmed down to prevent token bloat and clutter in simple contexts.
- [ ] In verbose mode, full detailed stats (surface ELOs, server rates, complete H2H listings) are returned in the JSON payload.
- [ ] The FastMCP server auto-generates schema definitions containing the new parameter.
- [ ] Tests in `tests/test_mcp_server.py` assert correct behavior and schema validation for both verbose and non-verbose calls.

## Blocked by

- [01-correct-player-age-hand.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/issues/01-correct-player-age-hand.md)
