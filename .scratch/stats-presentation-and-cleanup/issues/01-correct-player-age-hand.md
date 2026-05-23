Status: ready-for-agent

# Bugfix: Correct Player State Profiles for Carlos Alcaraz

## Parent

PRD: [PRD.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/PRD.md)

## What to build

We need to resolve the inaccurate player stats (e.g. Carlos Alcaraz's age is shown as `28` instead of `23` and his hand is not dynamically updated). 

Currently, `calculate_elo_ratings` in the data pipeline builds player states containing ELO ratings but entirely ignores the actual player age (`winner_age` / `loser_age`) and hand (`winner_hand` / `loser_hand`) present in the raw match CSV files from Jeff Sackmann's datasets. This causes `TennisInferenceEngine` to fall back to a default average age of `28.0` and hand `'R'` for all players not explicitly mock-profiled.

To fix this, update the chronological ELO pipeline to dynamically extract and store each player's real age and hand from match records, saving them directly inside `player_states.pkl` so that subsequent inference tool calls yield true **Player State Profiles**.

## Acceptance criteria

- [x] `calculate_elo_ratings` in `src/data_pipeline.py` extracts `winner_age` / `loser_age` and `winner_hand` / `loser_hand` dynamically from match rows during rating updates, keeping the latest non-null value for each player.
- [x] The updated metadata is successfully persisted in `player_states.pkl` at the end of the pipeline run.
- [x] `TennisInferenceEngine.get_player_data` retrieves the real age and hand dynamically from `player_states`.
- [x] Tool calls to `get_player_stats` for `Carlos Alcaraz` correctly return his real age (approx. `22.9` - `23.0` depending on match date) instead of falling back to `28.0`.
- [x] Tests verify that player profiles in `player_states.pkl` contain accurate real-world values for several key players.

## Blocked by

None - can start immediately.

## Comments

- **Resolved**: This issue has been fully resolved. Chronological age and hand metadata extraction was added to `src/data_pipeline.py`, dynamic safe defaults were added in `src/inference.py`, the training script `train.py` was executed to rebuild `player_states.pkl` with the true statistics, and extensive unit tests were added to `tests/test_mcp_server.py` to prevent regressions. All 15 tests are passing.
