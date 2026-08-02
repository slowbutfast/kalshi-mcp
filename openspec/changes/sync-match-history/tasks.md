## 1. Test Scaffolding (TDD)

- [ ] 1.1 Record the baseline: run `cd data-pipeline && ./venv/bin/python -m pytest tests/` and write down the actual pass/fail state. This package has never executed in this environment, so do not assume green — every pre-existing failure must be recorded so new ones are attributable
- [ ] 1.2 Record the `src/` baseline: `PYTHONPATH=. ./venv/bin/python -m unittest discover tests` from the repository root, which must stay unaffected by this change
- [ ] 1.3 Write failing tests for seeding from stored history: with a populated store and no watermark, the first run's requested window starts at the maximum stored match date and leaves no interval unfetched
- [ ] 1.4 Write failing tests for seeding from the bootstrap manifest, including tier precedence: a populated store wins over a present but older manifest
- [ ] 1.5 Write a failing test for the cold-start fallback: no stored matches and no high-water mark yields a bounded default lookback AND logs that it is falling back
- [ ] 1.6 Write a failing test for full replay: seed stored ratings with deliberately wrong values and assert a replay corrects them, which an incremental fold cannot
- [ ] 1.7 Write a failing test for replay idempotence over an unchanged store
- [ ] 1.8 Write a failing test for back-dated absorption: a match dated behind the watermark is incorporated on the next replay with no rewind step
- [ ] 1.9 Write failing tests that the watermark is unchanged when a run fails during fetching, during storage, and during replay — three separate cases
- [ ] 1.10 Write a failing test that re-covering a window leaves the match count unchanged and replayed ratings identical, exercising the idempotent-storage dependency
- [ ] 1.11 Write failing tests for match-centric fetching: one date-range request for a many-player window, not one per player, and returned records identify both participants. Use a stubbed client with a request counter; no network, no API key
- [ ] 1.12 Write failing tests for the maximum stored match date query, including that an empty store returns an absent value rather than an epoch or default
- [ ] 1.13 Write failing tests for derived per-player recency: player with matches, player appearing in the second participant position, player with none, and reflection of a newly stored match with no separate update step
- [ ] 1.14 Write a failing test that no per-player synchronisation cursor is persisted
- [ ] 1.15 Run the new tests and confirm they fail for the expected reason rather than on import, fixture, or database-connection error

## 2. Storage Queries

- [ ] 2.1 Add a maximum-stored-match-date query to `data-pipeline/src/db/storage.py`, returning an absent value for an empty store
- [ ] 2.2 Add a per-player recency query considering matches in either participant position, derived on demand with no stored cursor
- [ ] 2.3 Confirm the storage tests from 1.12 through 1.14 now pass

## 3. Watermark Seeding

- [ ] 3.1 Replace the fixed seven-day seeding at `data-pipeline/src/pipeline.py:88` with tiered resolution: stored history first, then the bootstrap manifest's high-water mark, then a bounded fallback
- [ ] 3.2 Read the manifest through the path anchoring introduced by `harden-dataset-sourcing` rather than a relative path, and tolerate its absence
- [ ] 3.3 Log which tier was used, and log the fallback distinctly so a silent wrong seed is distinguishable from a deliberate one
- [ ] 3.4 Confirm the seeding tests from 1.3 through 1.5 now pass

## 4. Rating Replay

- [ ] 4.1 Change `update_elo_ratings` to recompute from the complete stored match history in chronological order rather than folding the run's new matches onto stored ratings
- [ ] 4.2 Keep the existing skip-when-no-new-matches behaviour, which the archived scenario preserves
- [ ] 4.3 Do NOT adjudicate between the two ELO implementations or the archived spec matching neither; replay through whichever engine the pipeline already calls
- [ ] 4.4 Confirm the replay tests from 1.6 through 1.8 now pass

## 5. Watermark Advance

- [ ] 5.1 Verify the watermark advances only after a run completes successfully, and only to a point a successful fetch covered
- [ ] 5.2 Confirm a failure at any stage leaves it unchanged so the next run re-covers the window
- [ ] 5.3 Confirm the advance and re-cover tests from 1.9 and 1.10 now pass

## 6. Match-Centric Fetching

- [ ] 6.1 Confirm `fetch_new_matches` issues one date-range request per window and add an assertion guarding against regression to per-player fetching
- [ ] 6.2 Remove the fixed lookback from `fetch_matches_since` so the starting point comes from the caller, per the modified requirement
- [ ] 6.3 Confirm the fetching tests from 1.11 now pass

## 7. Verification and Close-Out

- [ ] 7.1 Run the `data-pipeline` suite and confirm no new failures against the 1.1 baseline
- [ ] 7.2 Run the `src/` suite and confirm it is unaffected against the 1.2 baseline
- [ ] 7.3 Make ONE real `fetch_matches` call for a past window whose results are independently known from a published draw; reconcile count and participants, and inspect the response for pagination metadata. This resolves two unverified assumptions in research.md and MUST happen before the timer is enabled
- [ ] 7.4 Store one real sync window and reconcile the resulting player set against bootstrapped players for duplicate records under differing name forms; record near-miss pairs
- [ ] 7.5 Measure one full replay against the populated store and record its wall-clock duration, resolving the replay-cost assumption
- [ ] 7.6 Update research.md with everything settled in 7.3 through 7.5, moving corrected beliefs into "Superseded claims" rather than deleting them
- [ ] 7.7 Do NOT implement live or in-play discovery, and do NOT implement the already-specified `Fetch today's schedule` requirement. Both are deferred by the free-tier decision
- [ ] 7.8 Confirm request consumption projects to comfortably under 100 per month before enabling the systemd timer
