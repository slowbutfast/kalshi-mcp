# database-storage Specification

## Purpose
Persist players, tournaments, matches, and ratings to PostgreSQL through a normalized schema. Provides idempotent upserts so repeated syncs never create duplicates, validates records before insert, and manages pooled connections with retry on failure.

## Requirements
### Requirement: Store player records
The system SHALL store canonical player records in a players table with unique player_id and ATP identifier.

#### Scenario: Insert new player
- **WHEN** a match is processed with a player not already in the database
- **THEN** the system creates a new player record with player_id, atp_id, name, hand, height_cm, and country_code

#### Scenario: Update existing player
- **WHEN** a match is processed with updated player information (e.g., new ranking)
- **THEN** the system updates the existing player record without creating a duplicate

### Requirement: Store tournament records
The system SHALL store tournament information in a tournaments table with surface, court type, and tour level.

#### Scenario: Insert new tournament
- **WHEN** a match is processed from a tournament not already in the database
- **THEN** the system creates a new tournament record with name, surface, court_type, and tour_level

#### Scenario: Validate tournament surface
- **WHEN** a tournament is inserted with a surface value
- **THEN** the surface MUST be one of: Hard, Clay, Grass, Carpet

### Requirement: Store match records
The system SHALL store match results in a matches table with comprehensive match data.

#### Scenario: Insert new match
- **WHEN** a completed match is processed
- **THEN** the system creates a match record with match_id, tournament_id, match_date, winner_id, loser_id, score, best_of, round, duration_minutes, winner_rank, loser_rank, and stats (JSONB)

#### Scenario: Prevent duplicate matches
- **WHEN** a match is processed with a match_id that already exists
- **THEN** the system updates the existing record using INSERT ON CONFLICT DO UPDATE instead of creating a duplicate

#### Scenario: Validate match date
- **WHEN** a match is inserted with a match_date
- **THEN** the match_date MUST be a valid date in the past or today

#### Scenario: Validate match score format
- **WHEN** a match is inserted with a score string
- **THEN** the score MUST match the format "6-4, 3-6, 7-6" (set scores separated by commas)

### Requirement: Store player ratings
The system SHALL store ELO ratings in a player_ratings table with daily snapshots.

#### Scenario: Insert daily rating snapshot
- **WHEN** ELO ratings are updated after processing matches
- **THEN** the system creates a rating record with player_id, rating_date, overall_elo, hard_elo, clay_elo, grass_elo, and matches_played

#### Scenario: Prevent duplicate ratings for same date
- **WHEN** a rating is inserted for a player_id and rating_date that already exists
- **THEN** the system updates the existing record using INSERT ON CONFLICT DO UPDATE

#### Scenario: Store surface-specific ELO ratings
- **WHEN** a player rating is stored
- **THEN** the system MUST store separate ELO values for overall, hard, clay, and grass surfaces

### Requirement: Store pipeline metadata
The system SHALL store pipeline metadata including last_sync_timestamp in a pipeline_metadata table.

#### Scenario: Insert metadata key-value pair
- **WHEN** the pipeline needs to store state (e.g., last_sync_timestamp)
- **THEN** the system creates or updates a metadata record with key, value, and updated_at timestamp

#### Scenario: Retrieve metadata value
- **WHEN** the pipeline needs to read state (e.g., last_sync_timestamp)
- **THEN** the system retrieves the value for the specified key

### Requirement: Database connection management
The system SHALL manage database connections efficiently with connection pooling.

#### Scenario: Connection pool initialization
- **WHEN** the application starts
- **THEN** the system creates a connection pool with a maximum of 10 connections

#### Scenario: Connection failure
- **WHEN** a database connection fails
- **THEN** the system logs the error and retries up to 3 times before raising an exception

### Requirement: Data validation
The system SHALL validate all data before inserting into the database.

#### Scenario: Required field validation
- **WHEN** a record is inserted with missing required fields
- **THEN** the system raises a validation error and does not insert the record

#### Scenario: Data type validation
- **WHEN** a record is inserted with incorrect data types (e.g., string for integer field)
- **THEN** the system raises a validation error and does not insert the record

