## Context

`data-pipeline/` contains a complete incremental sync that has never executed:
`RapidAPIClient` with rate limiting and 429 backoff, a Prefect `sync_pipeline` chaining
fetch, store, rate, and advance, PostgreSQL storage with duplicate prevention, and a
`tennis-pipeline.timer` running daily with `Persistent=true` for catch-up.

The pipeline already fetches match-centrically — `fetch_new_matches` reads one watermark
and issues a single `fetch_matches(start, end)`. That is the correct shape and this change
keeps it, promoting it from an implementation detail to a stated requirement so nobody
"optimises" it into per-player fetching later.

Two seams are wrong. `pipeline.py:88` seeds a first run from `now() - 7 days`, which after
a bootstrap loading history to some earlier date leaves everything in between unfetched,
silently. And the archived spec has ratings folding forward over "all new matches", which
cannot absorb a result amended behind the watermark.

The binding operational constraint is the free tier: `monthly_limit = 100`. Daily
match-centric sync costs about 30 requests a month. Per-player sync would cost one request
per player per run and exhaust the budget in a single execution — which is why the cost
argument and the correctness argument point the same way.

## System Architecture Diagram

```mermaid
flowchart TD
    BOOT[bootstrap: src/train.py] -->|publishes max match date| MJ[(manifest.json)]

    T[systemd timer<br/>OnCalendar=daily] --> FLOW[Prefect sync_pipeline]

    FLOW --> F[fetch_new_matches]
    F --> W{stored watermark?}
    W -->|yes| USE[use stored watermark]
    W -->|no| S1{matches in store?}
    S1 -->|yes| MAXDB[seed from MAX stored match_date]
    S1 -->|no| S2{manifest high-water mark?}
    S2 -->|yes| MAXMJ[seed from manifest]
    S2 -->|no| FB[bounded default lookback<br/>+ log the fallback]

    MJ -.-> MAXMJ
    USE --> REQ
    MAXDB --> REQ
    MAXMJ --> REQ
    FB --> REQ

    REQ[single date-range request<br/>covers ALL players in window] --> API[(RapidAPI)]
    API --> V[validate_and_store]
    V --> NORM[name normalization]
    NORM --> DB[(PostgreSQL matches<br/>idempotent upsert)]

    DB --> REPLAY[update_elo_ratings<br/>FULL REPLAY over all stored matches]
    REPLAY --> RAT[(ratings: derived projection)]

    REPLAY --> OK{run succeeded?}
    OK -->|yes| ADV[advance watermark]
    OK -->|no| KEEP[leave watermark unchanged<br/>next run re-covers window]

    DB -.->|derived on demand| REC[per-player recency<br/>MAX match_date WHERE player]
```

## Goals / Non-Goals

**Goals:**

- Close the seeding gap between bootstrapped history and the first sync.
- Make ratings reproducible from the match table alone and absorb back-dated corrections.
- Give per-player recency as a derived read, satisfying the original request without
  per-player fetching.
- State match-centric fetching normatively so the cost and correctness reasoning survives.
- Keep the watermark honest: advance only over ground a successful fetch covered.

**Non-Goals:**

- Live or in-play discovery. Deferred by the free-tier decision. The already-specified
  `Fetch today's schedule` requirement stays unimplemented.
- Pagination handling. Recorded as an unverified assumption; if the provider paginates this
  needs its own change.
- Connecting the store to model training. `src/` still reads flat CSVs; that is the next
  change.
- Adjudicating between the two ELO implementations, or the archived spec matching neither.
  Replay runs through whichever engine the pipeline already calls.
- Changing storage schema. Both new queries are reads.

## Decisions

**Match-centric fetching, stated as a requirement rather than left implicit.**
The implementation is already right; the risk is that the reasoning is invisible, so a
later reader sees per-player sync as an obvious improvement. Encoding both arguments —
one request per window regardless of player count, and partial coverage yielding incorrect
rather than stale ratings — into the spec text is the durable fix. *Alternative
considered:* leaving it as-is. Rejected because the source material shows per-player is
exactly what a reasonable person proposes first.

**Seed from stored history, then the manifest, then a bounded fallback.**
Three tiers because the store is authoritative once populated, the manifest covers the
window between bootstrap and the first sync, and something must exist for a genuinely
cold start. The fallback logs that it is a fallback, so a silently-wrong seed is
distinguishable from a deliberate one. *Alternative considered:* seed only from the
manifest. Rejected — after the first successful sync the store is ahead of the manifest,
and re-reading a stale file would re-fetch a window unnecessarily.

**Full replay over incremental folding.**
Ratings are a pure fold over an ordered match stream, so treating them as a derived
projection recomputed from the source of truth is both simpler and strictly more correct.
It absorbs back-dated amendments with no rewind path, and it self-heals any defect in a
prior run. The cost is compute per run, which buys no API calls and is bounded by the
match count. *Alternative considered:* incremental fold with a rewind window. Rejected —
rewind logic is where this class of system rots, and it introduces a tuning knob (how far
back to rewind) with no principled value.

**Replay depends on idempotent storage, which already exists.**
`database-storage` already specifies "Prevent duplicate matches". Replay makes that
load-bearing: re-covering a window after a failed run must not duplicate matches, because
a duplicated match would be folded twice and corrupt every subsequent rating. Called out
explicitly so it is not weakened later as an optimisation.

**Per-player recency as a derived query, never stored.**
Storing it would create a second source of truth that can drift from the matches it
describes, and — more dangerously — would look exactly like a per-player fetch cursor to
the next person reading the schema. Deriving it makes drift impossible and the intent
unambiguous. *Alternative considered:* a materialised column updated on insert. Rejected;
premature at this volume and it reintroduces the failure mode the design exists to avoid.

**Advance the watermark only on success.**
A partially completed run that advanced its watermark would permanently skip whatever it
failed to store. Leaving it unchanged makes the next run re-cover the window, which is safe
precisely because storage is idempotent.

## Risks / Trade-offs

- **Name normalisation misses create duplicate players and split ratings** → The highest-
  consequence risk here, and it fails silently. Mitigation: `name-normalization` exists as
  a specified capability; the verification plan reconciles the player set after a real sync
  rather than assuming. This change increases dependence on that capability without
  changing it.

- **The provider may filter by last-modified rather than match date, or paginate** → Both
  recorded as unverified assumptions; neither is checkable without an API key. If either
  holds, the sync silently under-fetches. Mitigation: the first real sync compares fetched
  counts against a known draw before the pipeline is trusted.

- **Full replay may be slow against PostgreSQL-backed storage** → Assumed cheap from the
  ~79k-match bootstrap volume, but not measured with per-match round trips. Mitigation:
  measure one replay after the store is populated; if slow, batch the reads rather than
  abandoning replay.

- **Replay masks storage defects by recomputing over them** → If bad matches are stored,
  replay faithfully reproduces bad ratings, consistently. Mitigation: validation happens at
  the storage boundary, which is already specified; replay is not a correctness check.

- **Seeding from a stale manifest after the store is populated** → Prevented by tier
  ordering: stored history is consulted before the manifest.

- **A long first sync window after a gap** → Seeding from real history may request a much
  wider window than seven days. One request either way, but a large response could hit
  pagination. Same mitigation as the pagination assumption.

## Migration Plan

No schema migration; both new storage operations are reads. Deployment is whatever ships
`data-pipeline/`.

Ordering matters. `harden-dataset-sourcing` must land first — it publishes the high-water
mark this change seeds from. Landing this first would leave the manifest tier with nothing
to read and force a fallback on every cold start.

First production run should be executed manually rather than waiting for the timer, with
the fetched match count reconciled against a known tournament draw before the daily
schedule is enabled. Rollback is a revert; because ratings are recomputed by replay,
reverting to the incremental fold does not require repairing stored ratings — the next run
under either scheme rewrites them.

## Open Questions

- Does the provider return matches by completion date within the window, and does it
  paginate? Both are unverified and both would cause silent under-fetching. One call with a
  real key answers them together, and that call should happen before the timer is enabled.
- What is a sensible bounded fallback lookback for a genuinely cold start with no history
  at all? Seven days is the current value and is arbitrary; it only ever applies when
  nothing has been bootstrapped, so it matters little.
- Should replay be skippable when a run stores zero new matches? The archived scenario says
  skip, and this change keeps it — but a skipped replay means a back-dated amendment stored
  by an earlier run waits for the next run that happens to store something. Worth revisiting
  if amendments prove common.
