## Automated Tests

Tests for this change live in `data-pipeline/tests/` and run with that package's own venv
from the package root, per the project convention that each package is installed and run
independently with no shared environment.

- `cd data-pipeline && ./venv/bin/python -m pytest tests/`: the package suite. Establish the
  pass/fail baseline before any change; every pre-existing failure must be recorded so new
  failures are attributable. This package has never been executed in this environment, so
  the baseline may not be green — record what it actually is rather than assuming.

- `PYTHONPATH=. ./venv/bin/python -m unittest discover tests` from the repository root: the
  `src/` suite must remain unaffected. This change does not touch `src/`, so any movement
  there is an unintended coupling.

- Seeding from stored history: verifies that with a populated match store and no stored
  watermark, the first run seeds from the maximum stored match date, and that no interval
  between that date and the run is left unfetched. The gap is the defect being fixed, so it
  is asserted directly by checking the requested window's start.

- Seeding from the bootstrap manifest: verifies that with an empty store and a published
  high-water mark, seeding uses that value. Verifies tier precedence — a populated store
  wins over the manifest even when the manifest is present and older.

- Cold-start fallback: verifies that with no stored matches and no published high-water
  mark, a bounded default lookback applies and the run logs that it is falling back rather
  than seeding from ingested history. The log distinction matters: a silent fallback is
  indistinguishable from a correct seed.

- Full replay: verifies ratings are recomputed from the complete stored match history rather
  than folded from stored ratings over the run's new matches. Asserted by seeding stored
  ratings with deliberately wrong values and confirming a replay corrects them, which an
  incremental fold cannot do.

- Replay idempotence: verifies two consecutive replays over an unchanged store produce
  identical ratings.

- Back-dated absorption: verifies that storing or amending a match dated earlier than the
  current watermark causes the next replay to incorporate it and correct every rating
  derived from it, with no rewind step. This is the scenario incremental folding cannot
  handle and is the main justification for replay.

- Watermark advance on success only: verifies the watermark is unchanged when a run fails
  during fetching, during storage, and during replay — three separate cases, since a failure
  late in the flow is the one most likely to advance it incorrectly.

- Re-covering a window is safe: verifies that fetching a window containing already-stored
  matches does not change the stored match count and that replayed ratings are identical
  before and after, exercising the idempotent-storage dependency that replay relies on.

- Match-centric fetching: verifies a window in which many distinct players competed produces
  exactly one date-range request rather than one per player, and that returned records
  identify both participants. Asserted against a stubbed client with a request counter, so
  no API key or network is needed.

- Maximum stored match date query: verifies the most recent date is returned for a populated
  store and that an absent value — not an epoch or default date — is returned for an empty
  one. The absent case is what lets seeding distinguish an empty store from one beginning at
  the epoch.

- Derived per-player recency: verifies the most recent date is returned for a player with
  matches, that a match in which the player appears in the second participant position still
  counts, that an absent value is returned for a player with no matches, and that storing a
  new match is reflected on the next query with no separate update step.

- Recency is not stored state: verifies no per-player synchronisation cursor is written, so
  recency cannot drift from the match table and cannot be mistaken for a fetch cursor.

## Manual Verification

Every step below requires a real `RAPIDAPI_KEY` and a reachable PostgreSQL instance, and
consumes from a 100-request monthly budget. Run them deliberately, in order, and stop at the
first failure rather than continuing.

- **Provider semantics, before trusting anything else**:
  - **WHEN** a single `fetch_matches` call is made for a past date range whose results are independently known from a published tournament draw
  - **THEN** the returned matches reconcile against that draw in count and participants
  - **AND** the response is inspected for pagination metadata, resolving the unverified assumption that one request returns a complete window

- **Seeding closes the bootstrap gap**:
  - **WHEN** the pipeline is run manually for the first time after a bootstrap, with no stored watermark
  - **THEN** the logged fetch window begins at the maximum ingested match date, not seven days ago
  - **AND** the window covers the entire interval between bootstrapped history and now

- **Name normalisation reconciliation**:
  - **WHEN** one real sync window is stored and the resulting player set is compared against players already known from bootstrapped history
  - **THEN** no duplicate player records exist for the same human under differing name forms
  - **AND** any near-miss pairs are recorded before the daily schedule is enabled

- **Replay cost measurement**:
  - **WHEN** a full replay runs against the populated PostgreSQL store
  - **THEN** its wall-clock duration is recorded and judged acceptable for a daily run, resolving the unverified assumption that replay stays cheap at this volume

- **Failed run leaves the watermark intact**:
  - **WHEN** a run is interrupted partway through storage
  - **THEN** the stored watermark is unchanged and the subsequent run re-covers the same window without duplicating matches

- **Scheduled execution**:
  - **WHEN** the systemd timer is enabled and a scheduled run fires
  - **THEN** the run completes, the watermark advances, and request consumption over a week projects to comfortably under the monthly budget
