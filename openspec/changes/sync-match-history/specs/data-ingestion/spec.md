# data-ingestion Specification

## MODIFIED Requirements

### Requirement: Fetch matches since timestamp
The system SHALL provide a method to fetch all matches completed after a given timestamp.

Fetching SHALL be match-centric: a single date-range request SHALL cover every player who competed in that window, and the system SHALL NOT issue one request per tracked player. A returned match record SHALL identify both participants, so no per-player follow-up request is required to know who played.

Match-centric fetching is required for two independent reasons, both of which SHALL be preserved by any future change to this requirement. Cost: per-player fetching scales with the number of tracked players against a fixed monthly request budget, while date-range fetching costs one request per window regardless. Correctness: ratings are a fold over a globally ordered match stream, so a match between two players outside a synced subset is invisible to that subset while still altering ratings that later feed players within it — partial player coverage therefore produces incorrect ratings, not merely stale ones.

Where no previous sync timestamp is supplied, the caller SHALL determine the starting point from ingested history rather than this method assuming a fixed lookback.

#### Scenario: Fetch matches since last sync
- **WHEN** fetch_matches_since is called with a timestamp (e.g., 2026-01-25T10:30:00Z)
- **THEN** the system fetches all matches completed after that timestamp up to the current time

#### Scenario: One request covers all players in the window
- **WHEN** matches are fetched for a date range in which many different players competed
- **THEN** the system issues a single date-range request rather than one request per player
- **AND** the returned records identify both participants of every match

#### Scenario: Starting point comes from the caller
- **WHEN** fetch_matches_since is called with no previous sync timestamp
- **THEN** the starting point is supplied by the caller from ingested history
- **AND** the method does not substitute a fixed lookback of its own

#### Scenario: No new matches since timestamp
- **WHEN** fetch_matches_since is called and no matches have been completed since the timestamp
- **THEN** the system returns an empty list
