## Why

The incremental sync exists and has never run. `sync_pipeline` chains fetching, storage,
rating updates, and watermark advance; `RapidAPIClient` handles rate limits and 429
backoff; `tennis-pipeline.timer` schedules it daily with catch-up. What is missing is
correctness at two seams and a decision about a third.

**Seeding is wrong for the way the system is actually bootstrapped.** On a first run with
no stored watermark, `pipeline.py:88` starts from `now() - 7 days`, and the archived spec
makes that normative: *"the system sets last_sync_timestamp to 7 days ago."* But the
history arrives from a bootstrap that loads years of matches ending at whatever date that
dataset reaches. Every match between the dataset's end and seven days ago is silently never
fetched. The gap does not announce itself — the pipeline reports success, the store looks
populated, and the ratings are quietly computed over incomplete history.

**Rating updates are specified incrementally, which cannot absorb amended results.** The
archived spec has the rating task *"process all new matches in chronological order"* —
folding forward from stored state. Sports feeds amend records after the fact: walkovers
reclassified, retirements scored, results corrected days later. A fold that has already
advanced past that date has no way to incorporate it without rewind logic, and ratings
computed from a partly-wrong fold stay wrong indefinitely because nothing ever recomputes
them.

**And the natural framing of the problem is the wrong one.** Syncing each player from when
their history was last updated reads as the obvious design, but ratings are a fold over a
globally ordered match stream, not per-player state. Every match moves two ratings at once,
and a match between two players outside the synced set is invisible while still moving
ratings that later feed players who are tracked — so partial coverage yields silently wrong
ratings, not merely stale ones. Independently, at one request per player it exhausts the
100-request monthly free-tier budget inside a single run. The existing pipeline already
fetches match-centrically; this change makes that explicit and keeps it.

## What Changes

- Seed the watermark on first run from the maximum match date already present in ingested
  history, falling back to a bounded default only when no history exists, replacing the
  fixed seven-day lookback.
- Recompute ratings by full replay over the complete stored match history after each sync,
  replacing the incremental fold, so back-dated and amended matches are absorbed and any
  prior defect self-corrects.
- Establish per-player recency as a derived query over the match table rather than a stored
  cursor, giving the per-player visibility the request asked for without driving fetching
  from it.
- State match-centric fetching as a requirement rather than an accident of implementation,
  including that a single date-range request covers all players in the window.
- Keep the watermark advancing only on successful completion, and only to a point covered
  by a successful fetch.
- **BREAKING**: none at any code interface. Two archived scenarios change meaning — first-run
  seeding and the rating task — which is why both are delta-specified rather than added.

## Capabilities

### New Capabilities

None. Everything here amends behaviour already specified.

### Modified Capabilities
- `pipeline-orchestration`: `Requirement: Timestamp-based pipeline execution` changes its
  first-run seeding from a fixed seven-day lookback to the high-water mark of ingested
  history. `Requirement: Update ELO ratings task` changes from an incremental fold over new
  matches to a full replay over stored history.
- `data-ingestion`: `Requirement: Fetch matches since timestamp` gains the normative
  statement that fetching is match-centric — one date-range request covering every player
  in the window — and that a returned match is complete in itself rather than requiring a
  per-player follow-up.
- `database-storage`: gains a requirement for per-player recency as a derived query over
  stored matches, and for exposing the maximum stored match date that seeding reads.

## Impact

**Code**

- `data-pipeline/src/pipeline.py` — `fetch_new_matches` seeding logic; `update_elo_ratings`
  becomes a replay over stored history rather than over the run's new matches;
  `update_timestamp` unchanged in intent but must be verified to advance only on success.
- `data-pipeline/src/db/storage.py` — a query for the maximum match date, and a derived
  per-player recency query. Both reads; no schema change.
- `data-pipeline/tests/` — coverage for seeding, replay idempotence, back-dated absorption,
  and derived recency.

**Depends on**

`openspec/changes/harden-dataset-sourcing/` must land first. It publishes the maximum
ingested match date in the bootstrap manifest, which is the value this change seeds from.
Without it, seeding has nothing authoritative to read and would have to re-derive the bound
by scanning raw CSVs.

**Not touched**

- `src/` — the prediction and serving side is untouched. Connecting the store to model
  training is the next change, not this one.
- `RapidAPIClient` — no new endpoints. Live and in-play discovery is deferred by the
  free-tier decision, and the already-specified but unimplemented `Fetch today's schedule`
  requirement stays unimplemented.
- `database-storage` — duplicate prevention on match records already exists and is relied
  on unchanged. Replay depends on it: without idempotent upsert, re-fetching an overlapping
  window would duplicate matches and corrupt every rating.
- Rating mathematics — replay runs through whichever engine the pipeline already calls. The
  duplicate ELO implementations and the archived spec that matches neither are a known
  problem left untouched here.

**Operational**

Daily scheduling under the free tier costs roughly 30 of 100 monthly requests, leaving
headroom. Full replay adds compute per run but no API calls.

**Risk**

The correctness risk is name normalisation, not sync mechanics: a normalisation miss
creates two player records for one human and splits the rating across both with nothing
failing loudly. That capability already exists and is specified; this change increases how
much depends on it.
