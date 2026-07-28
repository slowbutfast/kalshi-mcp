## Why

The tennis prediction system needs a reliable data pipeline to ingest live match results, update player ratings, and generate features for ML predictions. Currently, the system only uses historical data (Jeff Sackmann dataset), which means predictions don't account for recent form, fatigue, or surface transitions. Building this pipeline provides the data foundation for identifying patterns and generating insights.

## What Changes

- Add RapidAPI fetcher to retrieve match results with timestamp-based incremental sync
- Implement PostgreSQL database with normalized schema for players, tournaments, matches, and ratings
- Build ELO rating engine with surface-specific ratings (hard/clay/grass) and dynamic K-factors
- Create feature engineering pipeline generating predictive features (fatigue metrics, recent form, H2H, surface transitions)
- Set up Prefect orchestration for automated execution with timestamp-based incremental sync
- Implement name normalization to map API player names to canonical player IDs
- Add database upsert logic to handle incremental updates without duplicates
- Maintain last_sync_timestamp to fetch only new matches since last sync

## Capabilities

### New Capabilities

- `data-ingestion`: Fetch match data from RapidAPI and parse into standardized format
- `database-storage`: PostgreSQL schema and upsert logic for players, tournaments, matches, and ratings
- `elo-rating-engine`: Calculate and update surface-specific ELO ratings with dynamic K-factors
- `feature-engineering`: Generate predictive features from match data (fatigue, form, H2H, surface transitions)
- `pipeline-orchestration`: Prefect workflow for timestamp-based incremental sync with retries and error handling
- `name-normalization`: Map external API player names to canonical player IDs with fuzzy matching fallback

### Modified Capabilities

None (greenfield project)

## Impact

- **Code**: New `data-pipeline/` directory with fetchers, processors, models, and db modules
- **Dependencies**: Add pandas, sqlalchemy, psycopg2-binary, prefect, requests, python-dotenv
- **Infrastructure**: Requires PostgreSQL database (local or hosted)
- **APIs**: RapidAPI subscription ($8-15/month for live tennis data)
- **Schedule**: Timestamp-based incremental sync (fetches only new matches since last sync)
- **Storage**: PostgreSQL database grows ~100MB/year for match data and ratings
