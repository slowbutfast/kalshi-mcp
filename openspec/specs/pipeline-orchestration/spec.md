# pipeline-orchestration Specification

## Purpose
Coordinate the end-to-end sync as a Prefect flow: fetch new matches since the last sync, validate and store them, then update ELO ratings. Owns the `last_sync_timestamp` so runs are incremental and resumable, advancing it only after a successful run, with retries and failure logging around each task.

## Requirements
### Requirement: Timestamp-based pipeline execution
The system SHALL maintain a last_sync_timestamp and fetch only matches completed after that timestamp on each run.

#### Scenario: First run with no previous sync
- **WHEN** the pipeline runs for the first time (no last_sync_timestamp exists)
- **THEN** the system sets last_sync_timestamp to 7 days ago and fetches all matches since then

#### Scenario: Subsequent run with existing timestamp
- **WHEN** the pipeline runs and last_sync_timestamp exists
- **THEN** the system fetches only matches completed after last_sync_timestamp

#### Scenario: Manual pipeline execution
- **WHEN** the pipeline is triggered manually (e.g., python src/pipeline.py)
- **THEN** the system executes the full pipeline once, fetching only new data since last sync

#### Scenario: Pipeline run with no new data
- **WHEN** the pipeline runs and no matches have been completed since last_sync_timestamp
- **THEN** the system logs "No new matches since last sync" and completes successfully

### Requirement: Timestamp management
The system SHALL persist last_sync_timestamp in a database metadata table and update it after each successful sync.

#### Scenario: Timestamp persistence
- **WHEN** the pipeline completes successfully
- **THEN** the system updates last_sync_timestamp to the completion timestamp of the most recent match processed

#### Scenario: Timestamp stored in metadata table
- **WHEN** the database is initialized
- **THEN** the system creates a pipeline_metadata table with key-value pairs for last_sync_timestamp and other pipeline state

#### Scenario: Timestamp update atomicity
- **WHEN** the pipeline updates last_sync_timestamp
- **THEN** the update occurs within the same transaction as the match upserts to ensure consistency

### Requirement: Fetch new matches task
The system SHALL include a task that fetches match results from RapidAPI for the period between last_sync_timestamp and now.

#### Scenario: Successful fetch
- **WHEN** the fetch_new_matches task executes
- **THEN** the system reads last_sync_timestamp, calls RapidAPI for matches since that timestamp, and returns a list of match dictionaries

#### Scenario: Fetch with date range
- **WHEN** the fetch_new_matches task executes with last_sync_timestamp = 2026-01-25 and current time = 2026-01-28
- **THEN** the system fetches matches from 2026-01-25 to 2026-01-28

#### Scenario: API failure with retry
- **WHEN** the RapidAPI request fails
- **THEN** the system retries up to 3 times with 60-second delays between attempts

#### Scenario: All retries fail
- **WHEN** all 3 retry attempts fail
- **THEN** the system logs the error and returns an empty list without updating last_sync_timestamp

### Requirement: Validate and store matches task
The system SHALL include a task that validates match data and stores it in the database.

#### Scenario: Successful validation and storage
- **WHEN** the validate_and_store task receives a list of matches
- **THEN** the system validates each match and upserts valid matches into the database

#### Scenario: Invalid match data
- **WHEN** a match fails validation (missing required fields, invalid date format)
- **THEN** the system logs the validation error and skips that match without failing the task

#### Scenario: Empty match list
- **WHEN** the validate_and_store task receives an empty list
- **THEN** the system logs "No matches to process" and completes successfully

### Requirement: Update ELO ratings task
The system SHALL include a task that updates player ELO ratings after matches are stored.

#### Scenario: Successful ELO update
- **WHEN** the update_elo_ratings task executes
- **THEN** the system processes all new matches in chronological order and updates player ratings

#### Scenario: No new matches
- **WHEN** no new matches were added in the current pipeline run
- **THEN** the system skips ELO updates and logs "No new matches to process"

### Requirement: Pipeline orchestration
The system SHALL orchestrate all tasks in the correct dependency order.

#### Scenario: Sequential task execution
- **WHEN** the pipeline flow executes
- **THEN** the system runs tasks in order: fetch_new_matches → validate_and_store → update_elo_ratings → update_timestamp

#### Scenario: Task failure handling
- **WHEN** a task fails after all retries
- **THEN** the system logs the failure and stops the pipeline without updating last_sync_timestamp

#### Scenario: Timestamp update only on success
- **WHEN** all tasks complete successfully
- **THEN** the system updates last_sync_timestamp to the most recent match completion time

### Requirement: Pipeline monitoring
The system SHALL provide visibility into pipeline execution status.

#### Scenario: Successful execution logging
- **WHEN** the pipeline completes successfully
- **THEN** the system logs completion time, number of matches processed, and last_sync_timestamp

#### Scenario: Failure alerting
- **WHEN** the pipeline fails
- **THEN** the system logs the error with full stack trace and task name

#### Scenario: Prefect UI access
- **WHEN** the pipeline is running with Prefect
- **THEN** the system provides a web UI at http://localhost:4200 for monitoring execution

### Requirement: Environment configuration
The system SHALL load configuration from environment variables.

#### Scenario: Database URL configuration
- **WHEN** the pipeline starts
- **THEN** the system loads DATABASE_URL from environment variables

#### Scenario: API key configuration
- **WHEN** the pipeline starts
- **THEN** the system loads RAPIDAPI_KEY from environment variables

#### Scenario: Missing required configuration
- **WHEN** a required environment variable is missing
- **THEN** the system logs an error and exits with a non-zero status code

### Requirement: Error handling and retries
The system SHALL handle transient errors with automatic retries.

#### Scenario: Network error retry
- **WHEN** a network request fails (timeout, connection error)
- **THEN** the system retries up to 3 times with exponential backoff

#### Scenario: Database connection retry
- **WHEN** a database connection fails
- **THEN** the system retries up to 3 times with 60-second delays

#### Scenario: Permanent failure
- **WHEN** all retries are exhausted
- **THEN** the system logs the error and fails the task

