Status: ready-for-agent

# Bugfix: Round-Based Date Offsets for Exact Match Dates

## Parent

PRD: [PRD.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/PRD.md)

## What to build

We need to resolve the inaccurate last match date for Carlos Alcaraz (shown as `2026-04-13` instead of `2026-04-16` for Barcelona). 

Because the raw Jeff Sackmann dataset only registers a single `tourney_date` (tournament start date) for all matches played in a tournament, all match dates default to that single date.

To calculate accurate individual match dates without complex third-party lookups, implement a realistic round-based day offset mechanism in `data_pipeline.py`. Each tournament round adds a specific day offset to the starting `tourney_date`:
- First rounds (R128 / R64): `+0` to `+1` days
- Middle rounds (R32 / R16): `+2` to `+3` days
- Quarterfinals (QF): `+4` days
- Semifinals (SF): `+5` days
- Finals (F): `+6` days

This lets a Barcelona 2026 match played in the R16/QF round correctly resolve its date to April 16, 2026, instead of defaulting to the April 13 tournament start date.

## Acceptance criteria

- [ ] A mapping function `get_round_offset(round_name)` is implemented to return realistic day offsets based on the match's round string.
- [ ] In `data_pipeline.py`, the calculated chronological `match_date` is adjusted dynamically using the tournament start date plus the round's day offset.
- [ ] Rebuilding the ELO database results in accurate match dates in `processed_features.csv` and `player_states.pkl`.
- [ ] Querying `Carlos Alcaraz` returns `2026-04-16` as the last match date for his final matches in Barcelona.
- [ ] Unit tests are added to verify the offset logic works correctly across different rounds and dates.

## Blocked by

- [01-correct-player-age-hand.md](file:///Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/.scratch/stats-presentation-and-cleanup/issues/01-correct-player-age-hand.md)
