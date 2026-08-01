## Context

The tennis prediction system currently relies on historical data (Jeff Sackmann's 80K+ match dataset) for training an XGBoost model with ELO-based features. The baseline ML model lacks live data ingestion. This design covers building a data pipeline that fetches match results from RapidAPI, stores them in PostgreSQL, updates ELO ratings, and generates features for the ML model.

The system must handle:
- Timestamp-based incremental sync (fetch only new matches since last sync)
- Name normalization across data sources
- Surface-specific ELO calculations
- Feature generation for ML inference
- Automated execution with error handling

## Goals / Non-Goals

**Goals:**
- Fetch match results from RapidAPI with timestamp-based incremental sync
- Store all match data in PostgreSQL with zero duplicates on re-runs
- Update surface-specific ELO ratings (hard/clay/grass) after each match
- Generate 20+ predictive features for ML model (fatigue, form, H2H, surface transitions)
- Run pipeline automatically without manual intervention, fetching only new data
- Handle API failures gracefully with retries and alerting

**Non-Goals:**
- In-play/live match updates (only completed matches)
- Multi-source data fusion (RapidAPI only; Sackmann is historical baseline)
- Real-time prediction serving (batch generation is sufficient)
- Model retraining (monthly retraining is separate workflow)
- Dashboard or visualization (pipeline outputs to database only)

## Decisions

### 1. PostgreSQL over SQLite
**Decision**: Use PostgreSQL for all data storage.
**Rationale**: PostgreSQL handles concurrent writes (important if multiple fetchers run), supports JSONB for flexible API response logging, and provides better time-series query performance for ELO history. SQLite would require file locking and lacks advanced features.
**Alternatives Considered**: 
- SQLite: Simpler but limited for concurrent access and JSONB
- TimescaleDB: Overkill for current data volume (~100MB/year)

### 2. RapidAPI as primary data source
**Decision**: Use RapidAPI TennisApi1 ($8-15/month) for live match data.
**Rationale**: Low cost, real-time updates (within minutes), comprehensive match statistics, and JSON format. Free tier (50-100 requests/month) is sufficient for daily updates.
**Alternatives Considered**:
- SportsData.io: Professional-grade but $99+/month (too expensive)
- Flashscore scraping: Free but fragile (DOM changes break scrapers) and legally gray

### 3. Prefect over cron/Airflow
**Decision**: Use Prefect 3.0 for pipeline orchestration.
**Rationale**: Python-native decorators (@task, @flow), built-in retries, scheduling, and local UI. Lighter than Airflow but more robust than raw cron. Free tier sufficient for this use case.
**Alternatives Considered**:
- Cron + bash scripts: Zero overhead but no retries, monitoring, or dependency graphs
- Airflow: Enterprise-grade but heavy setup and resource usage

### 4. Sequential ELO updates
**Decision**: Update ELO ratings sequentially in chronological order after each day's matches.
**Rationale**: ELO ratings must be calculated in match order to maintain accuracy. Processing 80K historical matches takes ~5 seconds in Python, so daily updates of 10-50 matches are trivial.
**Alternatives Considered**:
- Batch updates at end of day: Simpler but loses chronological accuracy
- Real-time updates after each match: Overkill for daily prediction use case

### 5. Fuzzy matching for name normalization
**Decision**: Use exact match lookup with fuzzy matching fallback (fuzzywuzzy library).
**Rationale**: RapidAPI player names differ from Sackmann format (e.g., "Roger Federer SUI" vs "Roger Federer"). Exact match covers 90%+ of cases; fuzzy matching handles edge cases. Threshold of 80% similarity prevents false positives.
**Alternatives Considered**:
- Manual mapping table: Accurate but doesn't scale to new players
- Pure fuzzy matching: Risk of false positives (different players with similar names)

### 6. Feature generation in pipeline
**Decision**: Generate all ML features in the data pipeline, not in the model inference code.
**Rationale**: Separation of concerns - pipeline handles data transformation, model handles prediction. Features are cached in database for reuse. Easier to test and debug.
**Alternatives Considered**:
- Generate features on-demand during inference: Slower and harder to test
- Store raw data only, generate features in model: Tight coupling between pipeline and model

### 7. Timestamp-based incremental sync
**Decision**: Maintain a last_sync_timestamp and fetch only matches completed after that timestamp.
**Rationale**: More efficient than daily batch fetches. Allows flexible scheduling (can run hourly, daily, or on-demand). Reduces API calls and ensures no data is missed even if pipeline is delayed. Timestamp stored in database metadata table for persistence across runs.
**Alternatives Considered**:
- Daily batch fetch at fixed time: Simpler but wastes API calls if run multiple times per day
- Change data capture (CDC): More complex, overkill for this use case
- Polling with date range: Similar approach but less precise than timestamp

## Risks / Trade-offs

**[RapidAPI rate limits]** → Mitigation: Free tier (50-100 requests/month) is sufficient for daily updates. Monitor usage dashboard. Upgrade to paid tier ($8-15/month) if needed.

**[Player name mismatches]** → Mitigation: Fuzzy matching with 80% threshold. Log low-confidence matches for manual review. Build player_aliases table incrementally.

**[API downtime]** → Mitigation: Prefect retries (3 attempts, 60-second delays). Alert on 3 consecutive failures. Fallback to Flashscore scraping if API down >24 hours.

**[Data quality issues]** → Mitigation: Validate all match data before upsert (required fields, date format, score format). Log anomalies for review.

**[Database growth]** → Mitigation: Estimated ~100MB/year for match data and ratings. Archive old data (>5 years) to cold storage. Monitor disk usage.

**[ELO calculation errors]** → Mitigation: Validate ELO ratings against known baselines (top players should be 2000-2700). Recalculate all historical ELOs monthly as validation check.

**[Feature engineering bugs]** → Mitigation: Unit tests for each feature function. Compare generated features against manual calculations for sample matches.

## Migration Plan

**Phase 1: Setup (Week 1)**
1. Install PostgreSQL and create database
2. Set up Python environment with dependencies
3. Create database schema (players, tournaments, matches, player_ratings)
4. Test RapidAPI connection and fetch sample data

**Phase 2: Core Pipeline (Week 2)**
1. Implement RapidAPI fetcher with error handling
2. Build name normalization with player_aliases table
3. Implement database upsert logic
4. Create ELO rating engine
5. Test end-to-end with 1 week of historical data

**Phase 3: Features & Orchestration (Week 3)**
1. Implement feature engineering (fatigue, form, H2H, surface transitions)
2. Set up Prefect pipeline with timestamp-based incremental sync
3. Add monitoring and alerting
4. Test with 1 month of data

**Phase 4: Production (Week 4)**
1. Deploy to VPS or cloud
2. Run pipeline daily for 1 week
3. Validate ELO ratings and features
4. Hand off to model training phase

**Rollback Strategy**: Pipeline writes to database only. If issues detected, stop pipeline, fix bugs, and re-run. No external systems affected.

## Open Questions

**Q1: How to handle player retirements/walkovers?**
- Impact: Should these count for ELO updates?
- Decision needed: Exclude retirements before 1 set completed?

**Q2: What to do when RapidAPI returns incomplete data?**
- Impact: Missing match statistics affect feature generation
- Decision needed: Skip match or use default values?

**Q3: How to handle Challenger tour data?**
- Impact: Challenger matches affect ELO ratings but may have different data quality
- Decision needed: Include Challenger data or ATP only?

**Q4: Should we cache API responses?**
- Impact: Reduces API calls but adds storage complexity
- Decision needed: Cache raw API responses in JSONB column?

**Q5: How to handle duplicate matches from different sources?**
- Impact: If we add Flashscore backup, may get duplicate match data
- Decision needed: Use match_id as primary key, deduplicate on upsert?
