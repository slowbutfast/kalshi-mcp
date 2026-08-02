# dataset-sourcing Specification

## Purpose
Acquire the raw historical match datasets the bootstrap trains from: where they are
fetched from, how those fetches are configured, how failures are reported, and what
provenance is recorded about what reached disk. Covers the one-time and refresh bootstrap
path only; the steady-state incremental feed belongs to `data-ingestion`.

## ADDED Requirements

### Requirement: Anchor data and model paths to the repository root
The system SHALL resolve the locations of raw data, processed features, model artifacts,
trade records, and the ingest manifest relative to the repository root, derived from the
resolving module's own location on disk.

Resolution SHALL NOT depend on the current working directory, and SHALL NOT rely on
trying a relative path and falling back to a parent-directory variant.

Each location SHALL be overridable by environment variable so a deployment can relocate
storage, with the unconfigured default resolving correctly.

An explicit path supplied by a caller SHALL take precedence over both the environment
override and the default.

#### Scenario: Resolution from a different working directory
- **WHEN** a consumer resolves the processed-features location while the process working directory is somewhere other than the repository root
- **THEN** the resolved path is the same as when run from the repository root

#### Scenario: Environment override
- **WHEN** the data-root environment variable names a different directory
- **THEN** the resolved data locations fall under that directory

#### Scenario: Caller argument wins
- **WHEN** a caller passes an explicit models directory to the inference engine
- **THEN** that directory is used regardless of the environment override or default

### Requirement: Configure dataset sources rather than hardcoding them
The system SHALL define its raw match dataset sources as a configurable collection, each
entry naming the source, its base URL, and the filename pattern used to build a per-year
target.

Adding, removing, or correcting a source SHALL be an edit to that collection and SHALL NOT
require changing download or loading logic.

Every source SHALL be identified by a stable identifier that appears in the manifest and
in failure reporting.

#### Scenario: Correcting a source path
- **WHEN** a source's base URL or filename pattern is changed in the collection
- **THEN** subsequent runs fetch from the corrected location with no other code change

#### Scenario: Source identifier appears in reporting
- **WHEN** a file is fetched or fails to fetch
- **THEN** the recorded entry names the source identifier it came from

### Requirement: Record an ingest manifest for every bootstrap run
The system SHALL write a manifest describing every raw file the run attempted, to a
location resolved by the anchored paths.

Each entry SHALL record the source identifier, the year, the URL attempted, the path
relative to the raw data root, and a status distinguishing a newly downloaded file, a file
already present and not re-fetched, and a failed fetch.

For every file present on disk the entry SHALL additionally record its size in bytes, its
data row count excluding the header, and its SHA-256 checksum.

The manifest SHALL record run-level totals: the number of files attempted, how many
succeeded, how many failed, and the total bytes on disk.

Checksums SHALL be computed by streaming the file rather than reading it wholly into
memory.

#### Scenario: Successful run records provenance
- **WHEN** a bootstrap run downloads files successfully
- **THEN** the manifest records size, row count, and SHA-256 for each of them

#### Scenario: Pre-existing file is not re-fetched
- **WHEN** a target file already exists on disk
- **THEN** its entry is recorded with a status distinguishing it from a fresh download
- **AND** its size, row count, and checksum are still recorded

#### Scenario: Failed fetch is recorded
- **WHEN** a file cannot be downloaded
- **THEN** the manifest records the entry with a failed status and the URL that was attempted
- **AND** size, row count, and checksum are absent rather than zero

#### Scenario: Manifest is machine-readable
- **WHEN** a bootstrap run completes for any mixture of outcomes
- **THEN** the manifest parses as JSON

### Requirement: Report download failures rather than swallowing them
The system SHALL emit a summary at the end of the download phase naming the sources and
years that failed and how many files failed out of how many attempted.

A run in which some files fail but at least one succeeds SHALL warn and continue, because
partial coverage is normal: the current year is incomplete and early years may not exist
for every source.

A run in which every attempted file fails SHALL terminate with an error that names the
sources attempted and their base URLs, and SHALL NOT report only that no matches were
loaded.

#### Scenario: Partial failure continues
- **WHEN** some years fail to download but others succeed
- **THEN** the system warns, names the failures, and continues to the loading phase

#### Scenario: Total failure is diagnosable
- **WHEN** every attempted download fails
- **THEN** the system terminates with an error naming each source attempted and its base URL
- **AND** the message is distinguishable from a run that downloaded successfully but parsed no rows

#### Scenario: Failure list stays readable
- **WHEN** a large number of files fail in one run
- **THEN** the summary reports the total count and does not require printing every individual failure

### Requirement: Publish the high-water mark of ingested history
The system SHALL record, in the manifest, the maximum match date present in the loaded
dataset.

This value SHALL be recorded in a form directly usable as a synchronisation watermark by a
downstream incremental feed, so that the feed can begin from real ingested history rather
than a fixed lookback.

Where no matches were loaded, the value SHALL be recorded as absent rather than as a
default or placeholder date.

#### Scenario: History bound is published
- **WHEN** a bootstrap run loads matches
- **THEN** the manifest records the maximum match date across the loaded dataset

#### Scenario: No data yields no bound
- **WHEN** a bootstrap run loads no matches
- **THEN** the maximum match date is recorded as absent

### Requirement: Preserve the bootstrap contract
The system SHALL keep a single documented bootstrap command that downloads sources,
computes ratings, builds features, and fits the model.

The schema of the processed features file SHALL be unchanged by this capability, and a run
over identical inputs SHALL produce identical ratings and features.

#### Scenario: Single-command bootstrap still works
- **WHEN** the documented bootstrap command is run in an environment where sources are reachable
- **THEN** it downloads sources, computes ratings, builds features, and fits the model as before

#### Scenario: Outputs are unchanged
- **WHEN** the bootstrap runs over an identical set of raw inputs
- **THEN** the resulting features and ratings are identical to those produced before this capability existed
