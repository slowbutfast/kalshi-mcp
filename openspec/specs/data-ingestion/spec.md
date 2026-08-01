# data-ingestion Specification

## Purpose
Fetch completed tennis match results and player statistics from RapidAPI and return them in a standardized format. Supports date-range queries and timestamp-based incremental sync, and degrades gracefully on network errors and rate limits so a failed fetch never aborts the pipeline.

## Requirements
### Requirement: Fetch match results by date range
The system SHALL fetch completed match results from RapidAPI for a specified date range and return them in a standardized format.

#### Scenario: Successful fetch for a date range with matches
- **WHEN** the fetcher is called with a start_date and end_date (YYYY-MM-DD format)
- **THEN** the system returns a list of match dictionaries containing match_id, tournament, surface, round, player names, scores, winner, duration, and statistics

#### Scenario: Fetch for a date range with no matches
- **WHEN** the fetcher is called with a date range that has no completed matches
- **THEN** the system returns an empty list

#### Scenario: API request fails
- **WHEN** the RapidAPI request fails due to network error or rate limit
- **THEN** the system logs the error and returns an empty list without raising an exception

### Requirement: Fetch matches since timestamp
The system SHALL provide a method to fetch all matches completed after a given timestamp.

#### Scenario: Fetch matches since last sync
- **WHEN** fetch_matches_since is called with a timestamp (e.g., 2026-01-25T10:30:00Z)
- **THEN** the system fetches all matches completed after that timestamp up to the current time

#### Scenario: First sync with no previous timestamp
- **WHEN** fetch_matches_since is called with no previous sync timestamp
- **THEN** the system defaults to fetching matches from 7 days ago

#### Scenario: No new matches since timestamp
- **WHEN** fetch_matches_since is called and no matches have been completed since the timestamp
- **THEN** the system returns an empty list

### Requirement: Fetch player statistics
The system SHALL fetch detailed player statistics from RapidAPI for a given player identifier.

#### Scenario: Successful player stats fetch
- **WHEN** the fetcher is called with a valid player_id
- **THEN** the system returns a dictionary containing player ranking, country, hand, height, and recent match history

#### Scenario: Player not found
- **WHEN** the fetcher is called with an unknown player_id
- **THEN** the system returns an empty dictionary

### Requirement: Fetch today's schedule
The system SHALL provide a convenience method to fetch today's scheduled matches.

#### Scenario: Fetch today's schedule
- **WHEN** the fetch_today_schedule method is called
- **THEN** the system calculates today's date and returns the scheduled matches for that date

### Requirement: Rate limit awareness
The system SHALL track API usage to avoid exceeding RapidAPI rate limits.

#### Scenario: Approaching rate limit
- **WHEN** the system has made 80% of available monthly requests
- **THEN** the system logs a warning message with current usage count

#### Scenario: Rate limit exceeded
- **WHEN** RapidAPI returns a 429 status code
- **THEN** the system logs the error, waits for the retry-after period, and retries up to 3 times

