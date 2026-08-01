# feature-engineering Specification

## Purpose
Generate pre-match predictive features from stored match data for consumption by the prediction model. Covers ELO differentials, fatigue and workload metrics, recent form and momentum, surface-transition effects, time-decayed head-to-head records, and ranking or tournament context, substituting documented defaults when inputs are missing.

## Requirements
### Requirement: Generate ELO-based features
The system SHALL generate features based on player ELO ratings and rating differences.

#### Scenario: Calculate ELO difference
- **WHEN** features are generated for a match between Player A (ELO 1600) and Player B (ELO 1400)
- **THEN** the system returns elo_diff = 200 (Player A rating minus Player B rating)

#### Scenario: Calculate surface-specific ELO difference
- **WHEN** features are generated for a hard court match
- **THEN** the system returns surface_elo_diff = Player A hard_elo minus Player B hard_elo

#### Scenario: Calculate ELO ratio
- **WHEN** features are generated for a match
- **THEN** the system returns elo_ratio = Player A overall_elo / Player B overall_elo

#### Scenario: Calculate matches played difference
- **WHEN** features are generated for a match
- **THEN** the system returns matches_played_diff = Player A matches_played minus Player B matches_played

### Requirement: Generate fatigue metrics
The system SHALL generate features capturing player fatigue and recent workload.

#### Scenario: Calculate court time in last 7 days
- **WHEN** features are generated for a match on date D
- **THEN** the system returns court_time_7d = total match duration (minutes) for the player in the 7 days before D

#### Scenario: Calculate court time in last 14 days
- **WHEN** features are generated for a match on date D
- **THEN** the system returns court_time_14d = total match duration (minutes) for the player in the 14 days before D

#### Scenario: Calculate matches played in last 7 days
- **WHEN** features are generated for a match on date D
- **THEN** the system returns matches_7d = number of matches played by the player in the 7 days before D

#### Scenario: Calculate days since last match
- **WHEN** features are generated for a match on date D
- **THEN** the system returns days_since_last = number of days since the player's last match before D

#### Scenario: Identify fatigued player
- **WHEN** a player's court_time_7d exceeds 300 minutes (5 hours)
- **THEN** the system returns is_fatigued = 1

#### Scenario: Identify back-to-back matches
- **WHEN** a player's days_since_last is 0 or 1
- **THEN** the system returns is_back_to_back = 1

### Requirement: Generate recent form features
The system SHALL generate features capturing recent match performance.

#### Scenario: Calculate last 10 matches win rate
- **WHEN** features are generated for a player
- **THEN** the system returns form_10 = wins in last 10 matches / 10 (or 0.5 if fewer than 10 matches)

#### Scenario: Calculate last 5 matches win rate
- **WHEN** features are generated for a player
- **THEN** the system returns form_5 = wins in last 5 matches / 5 (or 0.5 if fewer than 5 matches)

#### Scenario: Calculate surface-specific form
- **WHEN** features are generated for a match on surface S
- **THEN** the system returns form_5_surface = wins in last 5 matches on surface S / 5

#### Scenario: Calculate form momentum
- **WHEN** features are generated for a player
- **THEN** the system returns form_momentum = form_5 - form_90d (recent form minus longer-term form)

#### Scenario: Identify hot player
- **WHEN** a player's form_5 is >= 0.8 (won 4+ of last 5)
- **THEN** the system returns is_hot = 1

#### Scenario: Identify cold player
- **WHEN** a player's form_5 is <= 0.2 (won 0-1 of last 5)
- **THEN** the system returns is_cold = 1

### Requirement: Generate surface transition features
The system SHALL generate features capturing surface transition performance.

#### Scenario: Calculate days since last match on surface
- **WHEN** features are generated for a match on surface S
- **THEN** the system returns days_since_surface = days since player's last match on surface S (or 365 if no recent matches)

#### Scenario: Identify surface transition
- **WHEN** a player's days_since_surface exceeds 30 days
- **THEN** the system returns is_surface_transition = 1

#### Scenario: Calculate surface win rate
- **WHEN** features are generated for a match on surface S
- **THEN** the system returns surface_winrate = player's career win rate on surface S

#### Scenario: Calculate surface win rate delta
- **WHEN** features are generated for a match on surface S
- **THEN** the system returns surface_delta = surface_winrate - overall_winrate

#### Scenario: Identify clay court specialist
- **WHEN** surface is clay and surface_delta > 0.1
- **THEN** the system returns is_clay_specialist = 1

#### Scenario: Identify grass court specialist
- **WHEN** surface is grass and surface_delta > 0.1
- **THEN** the system returns is_grass_specialist = 1

### Requirement: Generate head-to-head features
The system SHALL generate features capturing historical matchup data.

#### Scenario: Calculate H2H win rate
- **WHEN** features are generated for a match between Player A and Player B
- **THEN** the system returns h2h_win_rate_a = Player A's wins against Player B / total H2H matches (or 0.5 if no H2H)

#### Scenario: Calculate time-decayed H2H
- **WHEN** features are generated for a match between Player A and Player B
- **THEN** the system returns h2h_decayed_a = time-weighted H2H win rate using exponential decay (lambda=0.5)

#### Scenario: Calculate surface-specific H2H
- **WHEN** features are generated for a match on surface S
- **THEN** the system returns h2h_surface_a = Player A's wins against Player B on surface S / total H2H matches on S (or 0.5 if no H2H on S)

#### Scenario: Identify H2H dominance
- **WHEN** h2h_win_rate_a >= 0.75
- **THEN** the system returns h2h_dominance_a = 1

#### Scenario: First-time meeting
- **WHEN** no H2H matches exist between the players
- **THEN** the system returns h2h_win_rate_a = 0.5, h2h_matches = 0, h2h_decayed_a = 0.5

### Requirement: Generate ranking context features
The system SHALL generate features capturing ranking and tournament context.

#### Scenario: Calculate ranking difference
- **WHEN** features are generated for a match
- **THEN** the system returns rank_diff = Player A ranking - Player B ranking (positive = Player B ranked higher)

#### Scenario: Identify top 10 player
- **WHEN** a player's ranking is <= 10
- **THEN** the system returns is_ranking_a = 1 (or is_ranking_b = 1 for Player B)

#### Scenario: Identify defending champion
- **WHEN** a player is defending >1000 ranking points
- **THEN** the system returns is_defending_champion_a = 1 (or is_defending_champion_b = 1)

#### Scenario: Identify Grand Slam tournament
- **WHEN** tournament level is 'G'
- **THEN** the system returns is_grand_slam = 1

#### Scenario: Identify Masters 1000 tournament
- **WHEN** tournament level is 'M'
- **THEN** the system returns is_masters = 1

### Requirement: Handle missing data
The system SHALL handle missing or incomplete data gracefully.

#### Scenario: Missing H2H data
- **WHEN** no H2H matches exist between players
- **THEN** the system returns default values: h2h_win_rate_a = 0.5, h2h_matches = 0

#### Scenario: Missing recent form data
- **WHEN** a player has fewer than 10 recent matches
- **THEN** the system calculates form based on available matches (or returns 0.5 if no matches)

#### Scenario: Missing fatigue data
- **WHEN** a player has no matches in the last 7 days
- **THEN** the system returns court_time_7d = 0, matches_7d = 0

#### Scenario: Null value handling
- **WHEN** a feature value is null or NaN
- **THEN** the system replaces it with a default value (0 for counts, 0.5 for rates)

