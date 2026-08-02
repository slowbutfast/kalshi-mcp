# pipeline-orchestration Specification

## MODIFIED Requirements

### Requirement: Timestamp-based pipeline execution
The system SHALL maintain a last_sync_timestamp and fetch only matches completed after that timestamp on each run.

On a first run with no stored last_sync_timestamp, the system SHALL seed it from the high-water mark of history already ingested — the maximum match date present in stored matches, or where the store is empty, the maximum match date published by the most recent bootstrap run. The system SHALL NOT seed from a fixed lookback window when a high-water mark is available, because the interval between the end of bootstrapped history and that window would never be fetched.

A bounded default lookback SHALL be used only when no stored matches and no published high-water mark exist, and the system SHALL log that it is falling back rather than seeding from real history.

#### Scenario: First run seeded from ingested history
- **WHEN** the pipeline runs for the first time and stored matches exist
- **THEN** the system seeds last_sync_timestamp from the maximum stored match date
- **AND** no interval between that date and the current run is left unfetched

#### Scenario: First run seeded from a bootstrap manifest
- **WHEN** the pipeline runs for the first time, the match store is empty, and a bootstrap run has published a maximum ingested match date
- **THEN** the system seeds last_sync_timestamp from that published date

#### Scenario: First run with no history at all
- **WHEN** the pipeline runs for the first time, the match store is empty, and no high-water mark has been published
- **THEN** the system falls back to a bounded default lookback
- **AND** logs that it is falling back rather than seeding from ingested history

#### Scenario: Subsequent run with existing timestamp
- **WHEN** the pipeline runs and last_sync_timestamp exists
- **THEN** the system fetches only matches completed after last_sync_timestamp

#### Scenario: Manual pipeline execution
- **WHEN** the pipeline is triggered manually (e.g., python src/pipeline.py)
- **THEN** the system executes the full pipeline once, fetching only new data since last sync

#### Scenario: Pipeline run with no new data
- **WHEN** the pipeline runs and no matches have been completed since last_sync_timestamp
- **THEN** the system logs "No new matches since last sync" and completes successfully

### Requirement: Update ELO ratings task
The system SHALL include a task that updates player ELO ratings after matches are stored.

Ratings SHALL be recomputed by full replay over the complete stored match history in chronological order, not by folding only the current run's new matches onto previously stored ratings. Ratings are a derived projection of the match table and SHALL be reproducible from it alone.

Replay SHALL be idempotent: running it repeatedly over an unchanged match store SHALL produce identical ratings.

Because replay recomputes from history rather than advancing from stored state, a match that arrives or is amended with a date earlier than the current watermark SHALL be incorporated on the next run without any rewind or correction step.

#### Scenario: Successful rating update
- **WHEN** the update_elo_ratings task executes after new matches are stored
- **THEN** the system recomputes ratings from the complete stored match history in chronological order

#### Scenario: Replay is idempotent
- **WHEN** the task executes twice with no change to the match store between runs
- **THEN** the resulting ratings are identical after both runs

#### Scenario: Back-dated match is absorbed
- **WHEN** a match dated earlier than the current watermark is stored or amended
- **THEN** the next replay incorporates it and every rating derived from it is corrected
- **AND** no rewind or manual correction step is required

#### Scenario: No new matches
- **WHEN** no new matches were added in the current pipeline run
- **THEN** the system skips the rating update and logs "No new matches to process"

## ADDED Requirements

### Requirement: Advance the watermark only over successfully fetched ground
The system SHALL advance last_sync_timestamp only after a run completes successfully, and only to a point covered by a fetch that succeeded.

Where a run fails at any stage, the watermark SHALL remain unchanged so the next run re-covers the same window. Re-covering a window SHALL be safe, relying on idempotent match storage.

#### Scenario: Failed run leaves the watermark untouched
- **WHEN** a pipeline run fails during fetching, storage, or rating replay
- **THEN** last_sync_timestamp retains its previous value
- **AND** the next run re-fetches the same window

#### Scenario: Re-covering a window does not duplicate matches
- **WHEN** a window containing already-stored matches is fetched again
- **THEN** storage recognises them as duplicates and the match count is unchanged
- **AND** replayed ratings are identical to those before the re-fetch
