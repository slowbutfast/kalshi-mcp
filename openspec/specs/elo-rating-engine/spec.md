# elo-rating-engine Specification

## Purpose
Maintain surface-specific ELO ratings (hard, clay, grass) plus a weighted overall rating for every player. Processes matches chronologically using a dynamic K-factor that scales with experience and inflates for players returning from long layoffs, and persists each rating snapshot for historical lookup.

## Requirements
### Requirement: Calculate surface-specific ELO ratings
The system SHALL maintain separate ELO ratings for each player on each surface (overall, hard, clay, grass).

#### Scenario: Initialize new player ratings
- **WHEN** a player is encountered for the first time
- **THEN** the system initializes all ELO ratings (overall, hard, clay, grass) to 1500.0

#### Scenario: Update surface-specific ELO after match
- **WHEN** a match is processed on a specific surface (e.g., hard)
- **THEN** the system updates the winner's and loser's hard_court ELO ratings based on the match outcome

#### Scenario: Update overall ELO as weighted average
- **WHEN** surface-specific ELO ratings are updated
- **THEN** the system recalculates overall_elo as a weighted average: 50% hard, 25% clay, 25% grass

### Requirement: Implement dynamic K-factor
The system SHALL calculate a dynamic K-factor based on player experience and return status.

#### Scenario: New player K-factor
- **WHEN** a player has 0 matches played
- **THEN** the K-factor is 32.0 (fast rating adjustment)

#### Scenario: Veteran player K-factor
- **WHEN** a player has 200 matches played
- **THEN** the K-factor is calculated as 32.0 / (1.0 + 0.005 * 200) = 16.0, floored at minimum 12.0

#### Scenario: Returning player K-factor
- **WHEN** a player is returning from a break (>150 days inactive)
- **THEN** the K-factor is multiplied by 1.5 to allow faster recalibration

#### Scenario: Minimum K-factor floor
- **WHEN** the calculated K-factor is below 12.0
- **THEN** the system uses 12.0 as the minimum K-factor

### Requirement: Calculate expected win probability
The system SHALL calculate expected win probability using the ELO formula.

#### Scenario: Calculate expectation for equal ratings
- **WHEN** two players have equal ELO ratings (e.g., both 1500)
- **THEN** the expected win probability is 0.5 (50%)

#### Scenario: Calculate expectation for rating difference
- **WHEN** Player A has ELO 1600 and Player B has ELO 1400 (200 point difference)
- **THEN** the expected win probability for Player A is 1 / (1 + 10^((1400 - 1600) / 400)) = 0.76 (76%)

### Requirement: Update ratings sequentially
The system SHALL process matches in chronological order and update ratings sequentially.

#### Scenario: Process multiple matches on same date
- **WHEN** multiple matches are processed for the same date
- **THEN** the system sorts matches by match_num (or match_id) and processes them in order

#### Scenario: Update ratings after each match
- **WHEN** a match is processed
- **THEN** the system immediately updates both players' ratings before processing the next match

### Requirement: Detect returning players
The system SHALL detect when a player is returning from a long break (>150 days inactive).

#### Scenario: Player returning from break
- **WHEN** a player's last_match_date is more than 150 days before the current match_date
- **THEN** the system marks the player as "returning" and increases their K-factor by 1.5x

#### Scenario: Active player
- **WHEN** a player's last_match_date is within 150 days of the current match_date
- **THEN** the system does not apply the returning player K-factor adjustment

### Requirement: Track match count
The system SHALL track the total number of matches played by each player.

#### Scenario: Increment match count
- **WHEN** a match is processed for a player
- **THEN** the system increments the player's matches_played counter by 1

#### Scenario: Update last match date
- **WHEN** a match is processed for a player
- **THEN** the system updates the player's last_match_date to the current match_date

### Requirement: Persist ratings to database
The system SHALL save updated ratings to the player_ratings table after processing all matches for a date.

#### Scenario: Save daily rating snapshot
- **WHEN** all matches for a date are processed
- **THEN** the system inserts a rating record for each player with their updated ELO values and the rating_date

#### Scenario: Update existing rating for same date
- **WHEN** a rating already exists for a player on a given date
- **THEN** the system updates the existing record using INSERT ON CONFLICT DO UPDATE

### Requirement: Calculate blended rating for predictions
The system SHALL provide a method to get a blended rating for a specific surface.

#### Scenario: Get blended rating for hard court
- **WHEN** a prediction is needed for a hard court match
- **THEN** the system returns a blended rating: 50% overall_elo + 50% hard_elo

#### Scenario: Get blended rating for clay court
- **WHEN** a prediction is needed for a clay court match
- **THEN** the system returns a blended rating: 50% overall_elo + 50% clay_elo

#### Scenario: Get blended rating for grass court
- **WHEN** a prediction is needed for a grass court match
- **THEN** the system returns a blended rating: 50% overall_elo + 50% grass_elo

