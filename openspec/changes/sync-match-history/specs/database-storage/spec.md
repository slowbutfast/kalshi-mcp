# database-storage Specification

## ADDED Requirements

### Requirement: Expose the maximum stored match date
The system SHALL provide a query returning the most recent match date across all stored matches, for use as the seed value of a synchronisation watermark.

Where no matches are stored, the query SHALL return an absent value rather than a default or epoch date, so a caller can distinguish an empty store from a store whose history begins at the epoch.

#### Scenario: Store with matches
- **WHEN** the maximum stored match date is queried and matches exist
- **THEN** the most recent match date across all stored matches is returned

#### Scenario: Empty store
- **WHEN** the maximum stored match date is queried and no matches exist
- **THEN** an absent value is returned rather than a default or epoch date

### Requirement: Derive per-player match recency
The system SHALL provide a query returning the most recent match date for a given player, computed from stored matches.

Per-player recency SHALL be derived on demand from the match table and SHALL NOT be maintained as stored per-player synchronisation state, so that it cannot drift from the matches it describes and cannot be mistaken for a fetching cursor.

The query SHALL consider matches in which the player appears in either position, not only one.

#### Scenario: Player with stored matches
- **WHEN** recency is queried for a player who has stored matches
- **THEN** the most recent date among those matches is returned

#### Scenario: Player appearing as either participant
- **WHEN** a player's most recent match is one in which they appear in the second participant position
- **THEN** that match's date is still returned as their recency

#### Scenario: Player with no stored matches
- **WHEN** recency is queried for a player with no stored matches
- **THEN** an absent value is returned

#### Scenario: Recency follows the match table
- **WHEN** a new match for a player is stored
- **THEN** the next recency query for that player reflects it with no separate update step
