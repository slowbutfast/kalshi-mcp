# name-normalization Specification

## Purpose
Map inconsistent external player names from upstream APIs onto canonical player IDs. Resolves via exact alias lookup, then country-code stripping, then fuzzy matching above a similarity threshold, recording new aliases as they are discovered and caching lookups in memory for bulk loads.

## Requirements
### Requirement: Map external names to canonical player IDs
The system SHALL map player names from external APIs (RapidAPI) to canonical player IDs in the database.

#### Scenario: Exact name match
- **WHEN** a RapidAPI player name exactly matches an alias in the player_aliases table
- **THEN** the system returns the corresponding canonical player_id

#### Scenario: Name with country code
- **WHEN** a RapidAPI player name includes a country code (e.g., "Roger Federer SUI")
- **THEN** the system strips the country code and matches against the base name ("Roger Federer")

#### Scenario: Name variation match
- **WHEN** a RapidAPI player name is a known variation (e.g., "R. Federer", "FedRoger")
- **THEN** the system matches against the alias in player_aliases and returns the canonical player_id

### Requirement: Fuzzy matching fallback
The system SHALL use fuzzy string matching when exact match fails.

#### Scenario: Fuzzy match above threshold
- **WHEN** no exact match is found and fuzzy matching returns a similarity score >= 80%
- **THEN** the system returns the canonical player_id of the best match

#### Scenario: Fuzzy match below threshold
- **WHEN** fuzzy matching returns a similarity score < 80% for all candidates
- **THEN** the system returns None (unknown player) and logs a warning

#### Scenario: Multiple fuzzy matches
- **WHEN** multiple candidates have similarity scores >= 80%
- **THEN** the system returns the candidate with the highest similarity score

### Requirement: Create player alias records
The system SHALL create new alias records when unknown players are encountered.

#### Scenario: New player encountered
- **WHEN** a player name cannot be matched (exact or fuzzy)
- **THEN** the system creates a new player record and adds the name to player_aliases with source='rapidapi'

#### Scenario: Manual alias addition
- **WHEN** a user manually adds an alias for a player
- **THEN** the system adds the alias to player_aliases with source='manual'

### Requirement: Player alias table structure
The system SHALL maintain a player_aliases table mapping name variations to canonical player IDs.

#### Scenario: Table schema
- **WHEN** the player_aliases table is created
- **THEN** the table MUST have columns: alias_id (serial primary key), player_id (foreign key to players), alias_name (varchar unique), source (varchar), created_at (timestamp)

#### Scenario: Unique alias constraint
- **WHEN** an alias is inserted
- **THEN** the alias_name MUST be unique across all sources

### Requirement: Name normalization for Sackmann data
The system SHALL normalize player names from Jeff Sackmann's dataset to match canonical player IDs.

#### Scenario: Sackmann name format
- **WHEN** a Sackmann player name is processed (e.g., "Roger Federer")
- **THEN** the system matches against the canonical name in the players table

#### Scenario: Sackmann name with different spelling
- **WHEN** a Sackmann name has a different spelling than RapidAPI (e.g., "Potito Starace" vs "P. Starace")
- **THEN** the system uses fuzzy matching to find the canonical player_id

### Requirement: Handle unknown players
The system SHALL handle players not found in the database.

#### Scenario: Unknown player in match
- **WHEN** a match contains a player that cannot be normalized
- **THEN** the system logs a warning with the player name and skips the match

#### Scenario: Create placeholder player
- **WHEN** an unknown player is encountered and auto-create is enabled
- **THEN** the system creates a new player record with the raw name and assigns a new player_id

### Requirement: Batch normalization
The system SHALL support batch normalization of player names for bulk data loading.

#### Scenario: Batch normalize match list
- **WHEN** a list of matches is provided for normalization
- **THEN** the system normalizes all player names and returns matches with canonical player_ids

#### Scenario: Batch normalization report
- **WHEN** batch normalization completes
- **THEN** the system returns a report with counts: matched, fuzzy_matched, unknown

### Requirement: Alias lookup performance
The system SHALL provide fast alias lookup for real-time normalization.

#### Scenario: Exact match lookup time
- **WHEN** an exact match is performed
- **THEN** the lookup MUST complete in < 10ms

#### Scenario: Fuzzy match lookup time
- **WHEN** fuzzy matching is performed against 10,000 aliases
- **THEN** the lookup MUST complete in < 500ms

### Requirement: Alias cache
The system SHALL cache player aliases in memory for fast lookup.

#### Scenario: Cache initialization
- **WHEN** the application starts
- **THEN** the system loads all aliases from the database into memory

#### Scenario: Cache invalidation
- **WHEN** a new alias is added to the database
- **THEN** the system updates the in-memory cache

#### Scenario: Cache miss
- **WHEN** an alias is not found in the cache
- **THEN** the system queries the database and updates the cache

