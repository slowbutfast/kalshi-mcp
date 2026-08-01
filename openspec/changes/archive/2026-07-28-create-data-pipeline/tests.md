## Automated Tests

### Unit Tests

**Data Ingestion Tests**
- `pytest tests/test_fetchers.py::test_fetch_matches_success`: Verifies RapidAPI fetcher returns standardized match dictionaries with all required fields (match_id, tournament, surface, players, scores, winner, duration, stats)
- `pytest tests/test_fetchers.py::test_fetch_matches_empty`: Verifies fetcher returns empty list when no matches exist for date range
- `pytest tests/test_fetchers.py::test_fetch_matches_api_failure`: Verifies fetcher handles API failures gracefully, retries 3 times with 60-second delays, and returns empty list on exhaustion
- `pytest tests/test_fetchers.py::test_fetch_matches_since_timestamp`: Verifies fetch_matches_since correctly fetches matches after a given timestamp
- `pytest tests/test_fetchers.py::test_rate_limit_warning`: Verifies system logs warning when approaching 80% of monthly API limit

**Name Normalization Tests**
- `pytest tests/test_name_normalizer.py::test_exact_match`: Verifies exact name lookup returns correct canonical player_id
- `pytest tests/test_name_normalizer.py::test_country_code_stripping`: Verifies "Roger Federer SUI" correctly maps to "Roger Federer"
- `pytest tests/test_name_normalizer.py::test_fuzzy_match_above_threshold`: Verifies fuzzy matching with 80%+ similarity returns correct player
- `pytest tests/test_name_normalizer.py::test_fuzzy_match_below_threshold`: Verifies fuzzy matching with <80% similarity returns None
- `pytest tests/test_name_normalizer.py::test_unknown_player_creation`: Verifies new player record created when no match found
- `pytest tests/test_name_normalizer.py::test_cache_performance`: Verifies alias lookup completes in <10ms for exact match, <500ms for fuzzy match

**Database Storage Tests**
- `pytest tests/test_database.py::test_player_upsert`: Verifies player insert and update without duplicates
- `pytest tests/test_database.py::test_match_upsert_no_duplicates`: Verifies INSERT ON CONFLICT DO UPDATE prevents duplicate matches
- `pytest tests/test_database.py::test_match_validation_required_fields`: Verifies validation error raised for missing required fields
- `pytest tests/test_database.py::test_match_validation_score_format`: Verifies validation error raised for invalid score format
- `pytest tests/test_database.py::test_match_validation_surface_values`: Verifies surface constrained to Hard/Clay/Grass/Carpet
- `pytest tests/test_database.py::test_elo_rating_upsert`: Verifies rating insert and update for same date
- `pytest tests/test_database.py::test_pipeline_metadata_timestamp`: Verifies last_sync_timestamp stored and retrieved correctly
- `pytest tests/test_database.py::test_connection_pooling`: Verifies connection pool maintains max 10 connections
- `pytest tests/test_database.py::test_connection_retry`: Verifies connection failure retries 3 times before raising exception

**ELO Rating Engine Tests**
- `pytest tests/test_elo_engine.py::test_initial_rating`: Verifies new player initializes at 1500.0 for all surfaces
- `pytest tests/test_elo_engine.py::test_expected_probability_equal_ratings`: Verifies 50% probability for equal ratings
- `pytest tests/test_elo_engine.py::test_expected_probability_200_point_diff`: Verifies 76% probability for 200-point rating difference
- `pytest tests/test_elo_engine.py::test_dynamic_k_new_player`: Verifies K=32.0 for player with 0 matches
- `pytest tests/test_elo_engine.py::test_dynamic_k_veteran`: Verifies K decays to minimum 12.0 for veteran players
- `pytest tests/test_elo_engine.py::test_dynamic_k_returning_player`: Verifies 1.5x K multiplier for players inactive >150 days
- `pytest tests/test_elo_engine.py::test_surface_specific_elo_update`: Verifies hard/clay/grass ELO updated independently
- `pytest tests/test_elo_engine.py::test_overall_elo_weighted_average`: Verifies overall ELO = 50% hard + 25% clay + 25% grass
- `pytest tests/test_elo_engine.py::test_sequential_processing`: Verifies matches processed in chronological order
- `pytest tests/test_elo_engine.py::test_rating_persistence`: Verifies ratings saved to player_ratings table
- `pytest tests/test_elo_engine.py::test_top_player_baseline`: Verifies top players have ELO ratings in 2000-2700 range

**Feature Engineering Tests**
- `pytest tests/test_feature_engineer.py::test_elo_features`: Verifies elo_diff, surface_elo_diff, elo_ratio calculated correctly
- `pytest tests/test_feature_engineer.py::test_fatigue_metrics`: Verifies court_time_7d, court_time_14d, matches_7d, days_since_last calculated correctly
- `pytest tests/test_feature_engineer.py::test_fatigue_indicators`: Verifies is_fatigued (court_time_7d > 300) and is_back_to_back (days_since_last <= 1) set correctly
- `pytest tests/test_feature_engineer.py::test_recent_form`: Verifies form_5, form_10, form_5_surface, form_momentum calculated correctly
- `pytest tests/test_feature_engineer.py::test_form_indicators`: Verifies is_hot (form_5 >= 0.8) and is_cold (form_5 <= 0.2) set correctly
- `pytest tests/test_feature_engineer.py::test_surface_transition`: Verifies days_since_surface, surface_winrate, surface_delta calculated correctly
- `pytest tests/test_feature_engineer.py::test_surface_specialist`: Verifies is_clay_specialist and is_grass_specialist set when surface_delta > 0.1
- `pytest tests/test_feature_engineer.py::test_h2h_features`: Verifies h2h_win_rate, h2h_decayed, h2h_surface calculated correctly
- `pytest tests/test_feature_engineer.py::test_h2h_time_decay`: Verifies exponential decay (lambda=0.5) applied to historical H2H matches
- `pytest tests/test_feature_engineer.py::test_h2h_first_meeting`: Verifies default values (0.5) returned for first-time meetings
- `pytest tests/test_feature_engineer.py::test_ranking_features`: Verifies rank_diff, is_ranking, is_defending_champion calculated correctly
- `pytest tests/test_feature_engineer.py::test_tournament_context`: Verifies is_grand_slam and is_masters set correctly
- `pytest tests/test_feature_engineer.py::test_missing_data_handling`: Verifies default values (0 for counts, 0.5 for rates) for missing data

**Pipeline Orchestration Tests**
- `pytest tests/test_pipeline.py::test_first_run_default_timestamp`: Verifies first run defaults to 7 days ago when no last_sync_timestamp exists
- `pytest tests/test_pipeline.py::test_subsequent_run_uses_timestamp`: Verifies subsequent runs fetch only matches after last_sync_timestamp
- `pytest tests/test_pipeline.py::test_no_new_matches`: Verifies pipeline completes successfully when no new matches since last sync
- `pytest tests/test_pipeline.py::test_timestamp_update_on_success`: Verifies last_sync_timestamp updated to most recent match completion time after successful sync
- `pytest tests/test_pipeline.py::test_timestamp_not_updated_on_failure`: Verifies last_sync_timestamp not updated when pipeline fails
- `pytest tests/test_pipeline.py::test_timestamp_atomicity`: Verifies timestamp update occurs within same transaction as match upserts
- `pytest tests/test_pipeline.py::test_task_execution_order`: Verifies tasks execute in order: fetch → validate/store → update ELO → update timestamp
- `pytest tests/test_pipeline.py::test_task_failure_stops_pipeline`: Verifies pipeline stops without updating timestamp when task fails
- `pytest tests/test_pipeline.py::test_environment_variables`: Verifies DATABASE_URL and RAPIDAPI_KEY loaded from environment
- `pytest tests/test_pipeline.py::test_missing_environment_variable`: Verifies pipeline exits with non-zero status when required env var missing

### Integration Tests

**End-to-End Pipeline Tests**
- `pytest tests/integration/test_full_pipeline.py::test_pipeline_with_sample_data`: Verifies full pipeline execution with sample match data, validates ELO ratings and features
- `pytest tests/integration/test_full_pipeline.py::test_pipeline_idempotency`: Verifies running pipeline twice with same data produces same results (no duplicates)
- `pytest tests/integration/test_full_pipeline.py::test_pipeline_resume_after_failure`: Verifies pipeline can resume from last_sync_timestamp after failure
- `pytest tests/integration/test_full_pipeline.py::test_pipeline_with_1_week_data`: Validates pipeline with 1 week of historical data
- `pytest tests/integration/test_full_pipeline.py::test_pipeline_with_1_month_data`: Validates pipeline with 1 month of historical data

**Feature Validation Tests**
- `pytest tests/integration/test_feature_validation.py::test_features_match_manual_calculation`: Compares generated features against manual calculations for sample matches
- `pytest tests/integration/test_feature_validation.py::test_elo_ratings_match_baseline`: Validates ELO ratings against known baselines (top players 2000-2700)

### Test Execution Commands

```bash
# Run all unit tests
pytest tests/ -v

# Run specific test module
pytest tests/test_fetchers.py -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html

# Run integration tests
pytest tests/integration/ -v

# Run tests matching pattern
pytest tests/ -k "test_elo" -v
```

## Manual Verification

### Database Schema Verification

**Schema Creation:**
- **WHEN** running `python src/db/setup_schema.py`
- **THEN** all tables created: players, player_aliases, tournaments, matches, player_ratings, pipeline_metadata
- **THEN** all indexes created on match_date, player_id, rating_date
- **THEN** all constraints enforced (surface values, score format, etc.)

**Data Integrity:**
- **WHEN** querying `SELECT COUNT(*) FROM matches`
- **THEN** count matches expected number of matches for date range
- **WHEN** querying `SELECT COUNT(*) FROM player_ratings`
- **THEN** count matches expected number of player-date combinations
- **WHEN** checking for duplicates: `SELECT match_id, COUNT(*) FROM matches GROUP BY match_id HAVING COUNT(*) > 1`
- **THEN** query returns zero rows (no duplicates)

### ELO Rating Verification

**Initial Ratings:**
- **WHEN** querying new players: `SELECT * FROM player_ratings WHERE matches_played = 0`
- **THEN** all ELO values (overall, hard, clay, grass) equal 1500.0

**Top Player Baselines:**
- **WHEN** querying top players: `SELECT player_id, overall_elo FROM player_ratings WHERE rating_date = CURRENT_DATE ORDER BY overall_elo DESC LIMIT 10`
- **THEN** top 10 players have ELO ratings in 2000-2700 range
- **THEN** ratings are plausible (e.g., Djokovic, Alcaraz, Sinner should be >2500)

**Rating Updates:**
- **WHEN** comparing ratings before and after a match
- **THEN** winner's ELO increased, loser's ELO decreased
- **THEN** rating changes are proportional to K-factor and expected probability
- **THEN** surface-specific ELO updated for match surface

### Feature Verification

**Feature Completeness:**
- **WHEN** querying features for a match: `SELECT * FROM match_features WHERE match_id = '<sample_id>'`
- **THEN** all 20+ features present and non-null
- **THEN** features have plausible values (e.g., form_5 between 0 and 1, court_time_7d >= 0)

**Feature Consistency:**
- **WHEN** comparing features for same player across multiple matches
- **THEN** fatigue metrics increase with more recent matches
- **THEN** form metrics reflect recent win/loss record
- **THEN** H2H features consistent across matches between same players

### Pipeline Execution Verification

**First Run:**
- **WHEN** running pipeline for first time (no last_sync_timestamp)
- **THEN** pipeline fetches matches from 7 days ago
- **THEN** last_sync_timestamp set to most recent match completion time
- **THEN** all matches stored without duplicates

**Subsequent Runs:**
- **WHEN** running pipeline again after successful first run
- **THEN** pipeline fetches only matches after last_sync_timestamp
- **THEN** no duplicate matches inserted
- **THEN** last_sync_timestamp updated to new most recent match

**No New Data:**
- **WHEN** running pipeline with no new matches since last_sync_timestamp
- **THEN** pipeline completes successfully
- **THEN** logs "No new matches since last sync"
- **THEN** last_sync_timestamp unchanged

**Failure Recovery:**
- **WHEN** pipeline fails during execution (e.g., API error)
- **THEN** last_sync_timestamp not updated
- **THEN** partial data may be stored (matches before failure)
- **WHEN** re-running pipeline after fixing issue
- **THEN** pipeline resumes from last_sync_timestamp
- **THEN** no data loss or duplication

### Monitoring and Alerting Verification

**Logging:**
- **WHEN** pipeline completes successfully
- **THEN** logs show: completion time, matches processed, last_sync_timestamp
- **WHEN** pipeline fails
- **THEN** logs show: error message, stack trace, failed task name

**Prefect UI:**
- **WHEN** accessing http://localhost:4200
- **THEN** Prefect UI displays pipeline runs
- **THEN** each run shows: status, duration, tasks executed, logs
- **THEN** failed runs show error details

**Alerts:**
- **WHEN** pipeline fails 3 consecutive times
- **THEN** alert sent (email/Slack) with failure details
- **WHEN** API usage exceeds 80% of monthly limit
- **THEN** warning logged with current usage count

### Performance Verification

**Query Performance:**
- **WHEN** querying matches by date: `SELECT * FROM matches WHERE match_date = '2026-01-28'`
- **THEN** query completes in <100ms
- **WHEN** querying player ratings: `SELECT * FROM player_ratings WHERE player_id = 123 AND rating_date = '2026-01-28'`
- **THEN** query completes in <100ms

**Pipeline Performance:**
- **WHEN** processing 50 matches
- **THEN** pipeline completes in <60 seconds
- **WHEN** processing 500 matches (monthly batch)
- **THEN** pipeline completes in <10 minutes

**Database Size:**
- **WHEN** checking database size after 1 year of operation
- **THEN** database size is approximately 100MB
- **WHEN** checking table sizes
- **THEN** matches table is largest (~50MB), player_ratings next (~30MB)
