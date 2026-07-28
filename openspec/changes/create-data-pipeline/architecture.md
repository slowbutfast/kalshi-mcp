## Context

The tennis prediction system currently relies on historical data (Jeff Sackmann's 80K+ match dataset) for training an XGBoost model with ELO-based features. The baseline ML model lacks live data ingestion. This architecture covers building a data pipeline that fetches match results from RapidAPI, stores them in PostgreSQL, updates ELO ratings, and generates features for the ML model.

**Current State:**
- Historical data exists in kalshi-mcp repository (Sackmann dataset)
- No live data ingestion capability
- Features generated on-the-fly during model inference
- No persistent storage of match data or ratings

**Constraints:**
- RapidAPI free tier: 50-100 requests/month
- Must handle name normalization across data sources
- ELO ratings must be calculated sequentially
- Features must be deterministic and reproducible

**Stakeholders:**
- Data engineers: Pipeline maintenance and monitoring
- ML engineers: Feature consumption and model training
- End users: Prediction accuracy and reliability

## System Architecture Diagram

```mermaid
flowchart TB
    subgraph "Data Ingestion Layer"
        A[RapidAPI Tennis API] -->|JSON| B[Fetch Service]
        B -->|Raw matches| C[Data Validator]
    end
    
    subgraph "Processing Layer"
        C -->|Validated matches| D[Name Normalizer]
        D -->|Canonical IDs| E[Match Upsert]
        E -->|New matches| F[ELO Engine]
        F -->|Updated ratings| G[Feature Engineer]
        G -->|Feature vectors| H[(PostgreSQL)]
    end
    
    subgraph "Storage Layer"
        H --> I[(players)]
        H --> J[(player_aliases)]
        H --> K[(tournaments)]
        H --> L[(matches)]
        H --> M[(player_ratings)]
        H --> N[(pipeline_metadata)]
    end
    
    subgraph "Orchestration Layer"
        O[Prefect Flow] -->|Trigger| B
        O -->|Track| N
        O -->|Retry logic| B
    end
    
    subgraph "Consumer Layer"
        P[ML Model] -->|Query features| H
        Q[Analytics] -->|Query ratings| H
    end
    
    style H fill:#e1f5ff
    style O fill:#fff4e1
```

## Goals / Non-Goals

**Goals:**
- Build a reliable, incremental data pipeline that fetches only new matches since last sync
- Store all match data with zero duplicates using upsert logic
- Calculate surface-specific ELO ratings with dynamic K-factors
- Generate 20+ predictive features from raw match data
- Provide a clean API for ML model to consume features
- Enable easy addition of new features without pipeline changes
- Maintain full audit trail of all match data and rating changes

**Non-Goals:**
- Real-time streaming (batch processing is sufficient)
- Multi-source data fusion (RapidAPI only for now)
- Model training or inference (pipeline only provides data)
- Dashboard or visualization (out of scope)
- Betting/trading infrastructure (separate concern)

## Decisions

### 1. Timestamp-Based Incremental Sync
**Decision:** Use `last_sync_timestamp` stored in `pipeline_metadata` table to track the most recent match completion time processed.

**Rationale:**
- More efficient than daily batch fetches (only fetch new data)
- Flexible scheduling (can run hourly, daily, or on-demand)
- Reduces API calls and ensures no data is missed
- Simpler than CDC (Change Data Capture) for this use case

**Alternatives Considered:**
- Daily batch at fixed time: Wastes API calls if run multiple times
- CDC with logical replication: Overkill for this data volume
- Polling with date range: Similar but less precise than timestamp

### 2. Raw Data Storage with JSONB
**Decision:** Store raw API responses in `matches.stats` JSONB column alongside normalized fields.

**Rationale:**
- Preserves all original data for future feature engineering
- Allows adding new features without re-fetching data
- JSONB provides flexible schema for varying API responses
- Enables retroactive feature calculation if needed

**Alternatives Considered:**
- Store only normalized fields: Loses original data, can't add features later
- Separate raw data table: More complex queries, harder to maintain consistency

### 3. Sequential ELO Processing
**Decision:** Process matches in chronological order and update ELO ratings sequentially.

**Rationale:**
- ELO ratings depend on previous ratings (stateful calculation)
- Chronological order ensures accuracy
- Processing 80K matches takes ~5 seconds, so performance is not a concern

**Alternatives Considered:**
- Parallel processing: Breaks ELO calculation logic
- Batch updates at end of day: Loses intra-day accuracy

### 4. Feature Generation in Pipeline
**Decision:** Generate all ML features in the data pipeline and store in database.

**Rationale:**
- Separation of concerns: pipeline handles data, model handles prediction
- Features are cached and reusable across multiple model runs
- Easier to test and debug than on-the-fly generation
- Enables feature versioning and A/B testing

**Alternatives Considered:**
- Generate features on-demand: Slower, harder to test, tight coupling
- Store raw data only: Model must handle all feature engineering

### 5. Name Normalization with Fuzzy Matching
**Decision:** Use exact match lookup with fuzzy matching fallback (80% threshold).

**Rationale:**
- RapidAPI names differ from Sackmann format (e.g., "Roger Federer SUI" vs "Roger Federer")
- Exact match covers 90%+ of cases efficiently
- Fuzzy matching handles edge cases without manual intervention
- 80% threshold prevents false positives

**Alternatives Considered:**
- Manual mapping table: Doesn't scale, requires constant maintenance
- Pure fuzzy matching: Risk of false positives, slower
- Machine learning name resolution: Overkill for this problem

### 6. PostgreSQL over SQLite
**Decision:** Use PostgreSQL for all data storage.

**Rationale:**
- Handles concurrent writes (important if multiple fetchers run)
- JSONB support for flexible API response storage
- Better time-series query performance for ELO history
- More robust for production use

**Alternatives Considered:**
- SQLite: Simpler but limited for concurrent access and JSONB
- TimescaleDB: Overkill for current data volume (~100MB/year)

## Risks / Trade-offs

**[RapidAPI Rate Limits]**
- **Risk:** Free tier (50-100 requests/month) may be insufficient for frequent syncs
- **Mitigation:** Timestamp-based sync minimizes API calls. Monitor usage. Upgrade to paid tier ($8-15/month) if needed.

**[Name Normalization Errors]**
- **Risk:** Fuzzy matching may incorrectly map players with similar names
- **Mitigation:** 80% threshold is conservative. Log low-confidence matches for manual review. Build player_aliases table incrementally.

**[API Downtime]**
- **Risk:** RapidAPI may be unavailable, blocking pipeline execution
- **Mitigation:** Prefect retries (3 attempts, 60-second delays). Alert on 3 consecutive failures. Pipeline can resume from last_sync_timestamp when API recovers.

**[Data Quality Issues]**
- **Risk:** RapidAPI may return incomplete or malformed data
- **Mitigation:** Validate all match data before upsert. Log anomalies for review. Skip invalid matches without failing pipeline.

**[ELO Calculation Drift]**
- **Risk:** ELO ratings may diverge from expected values over time
- **Mitigation:** Validate ratings against known baselines (top players 2000-2700). Recalculate all historical ELOs monthly as validation check.

**[Feature Engineering Bugs]**
- **Risk:** Feature calculations may have subtle bugs affecting model accuracy
- **Mitigation:** Unit tests for each feature function. Compare generated features against manual calculations for sample matches. Version features for reproducibility.

**[Database Growth]**
- **Risk:** Database may grow larger than expected
- **Mitigation:** Estimated ~100MB/year for match data and ratings. Monitor disk usage. Archive old data (>5 years) to cold storage if needed.

## Migration Plan

**Phase 1: Setup (Week 1)**
1. Install PostgreSQL and create database
2. Set up Python environment with dependencies
3. Create database schema (players, tournaments, matches, player_ratings, pipeline_metadata)
4. Test RapidAPI connection and fetch sample data

**Phase 2: Core Pipeline (Week 2)**
1. Implement RapidAPI fetcher with error handling
2. Build name normalization with player_aliases table
3. Implement database upsert logic
4. Create ELO rating engine
5. Test end-to-end with 1 week of historical data

**Phase 3: Features & Orchestration (Week 3)**
1. Implement feature engineering (fatigue, form, H2H, surface transitions)
2. Set up Prefect pipeline with timestamp-based sync
3. Add monitoring and alerting
4. Test with 1 month of data

**Phase 4: Production (Week 4)**
1. Deploy to VPS or cloud
2. Run pipeline for 1 week with monitoring
3. Validate ELO ratings and features
4. Hand off to model training phase

**Rollback Strategy:**
- Pipeline writes to database only, no external dependencies
- If issues detected, stop pipeline and fix bugs
- Can re-run from any last_sync_timestamp
- No data loss on rollback (all data persisted)
