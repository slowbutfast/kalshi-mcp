## Source material

**2026-08-02 — repository owner (@slowbutfast), working session**

The design question, verbatim:

> "the goal with the api is to sync up previous matches for a specific player from the
> last time their match history was updated until the current time, although all players
> would have to be updated if we wanted to keep elo updated. what do you suggest we do"

Scoping decision from the same session, verbatim from the presented choice:

> "Stay on free tier for now — 100 requests/month. Enough to prove the sync pipeline works
> end-to-end against real data, not enough for live discovery. I'd scope to getting the
> existing Prefect flow running and connected to training, and defer discovery entirely."

Instruction on schema, verbatim:

> "spec the new change, making sure you're on the tdd-rnd schema"

Standing project constraints, from `.claude/CLAUDE.md` (checked into the repository):

> "Do not use or output any emojis, graphics, or pictorial icons under any circumstances."

### Raised but not acted on

- **Per-player sync as the fetch primitive.** The framing in the source material. Not
  adopted, for two independent reasons recorded under "Superseded claims" and "Verified
  facts": it costs one request per player against a 100-request monthly budget, and it
  cannot produce correct ratings because matches between two unsynced players are invisible
  yet still move ratings that later feed players who are tracked. Per-player recency is
  retained as a derived read, which is what the question actually wanted.

- **Live and in-play match discovery.** Deferred by the free-tier decision. Note that
  `openspec/specs/data-ingestion/spec.md` already carries `Requirement: Fetch today's
  schedule`, which `RapidAPIClient` does not implement — so the discovery hook is
  specified and simply unbuilt. That requirement is the starting point when the tier
  changes, not a new one.

- **Kalshi ticker to match resolution.** Discovery is only useful joined to a tradeable
  market. Nothing maps a ticker to two players and a surface. Blocked behind discovery.

- **Incremental ELO folding.** Considered and rejected in favour of full replay; see
  "Candidate tech" and "Patterns adopted".

- **Retiring the duplicate ELO implementation.** `src/data_pipeline.py` and
  `data-pipeline/src/processors/elo_engine.py` both compute ratings, and the archived
  `elo-rating-engine` spec describes a third K-factor scheme matching neither. This change
  replays through whichever engine the pipeline already calls and does not adjudicate.
  Recorded so it is not rediscovered as new.

- **Connecting ingested matches to model training.** `data-pipeline` writes PostgreSQL;
  `src/train.py` reads flat CSVs. Nothing in `src/` imports the package. This change makes
  the store current and correct; making the model read from it is the next change.

## Glossary

| Term | Means | Does NOT mean |
| :--- | :--- | :--- |
| Watermark | A single global timestamp recording how current the match table is | How far ratings have been computed; a per-player cursor |
| Match-centric sync | Fetching all matches in a date window in one request, regardless of who played | Fetching each tracked player's matches separately |
| Full replay | Recomputing every rating from the complete stored match history on each run | Recomputing only new matches; patching stored ratings in place |
| Incremental fold | Advancing ratings from their stored state using only newly arrived matches | Full replay |
| Back-dated match | A match whose date precedes the current watermark but which arrives or is amended afterwards | A duplicate; an out-of-order API response |
| Player recency | The most recent match date for a player, computed from the match table on demand | A stored per-player sync cursor; an input to fetching |
| Seeding | Establishing the watermark's initial value on a first run | Every subsequent watermark advance |
| Natural key | The match attributes that identify a match uniquely regardless of source | A database surrogate id; the provider's own match id |

## External research

| Source | What it establishes | Licence | Accessed |
| :--- | :--- | :--- | :--- |
| RapidAPI tennis provider (`tennisapi1.p.rapidapi.com`) | The configured default host and the endpoints the client calls | N/A (service, no code) | NOT ACCESSED — no API key available in this environment |

Failed lookups, recorded so they are not re-run blind from this environment:

- The provider's endpoint catalogue, response shapes, and whether a fixtures/schedule
  endpoint exists could not be checked: `RAPIDAPIClient.__init__` raises without
  `RAPIDAPI_KEY`, and no key is present. Every claim below about provider behaviour is
  therefore drawn from this repository's own client code, not from the provider.

## Candidate tech

| Option | Decision | Reason | Date |
| :--- | :--- | :--- | :--- |
| Match-centric global watermark | Adopted | One request per sync window regardless of player count; a match record already names both participants, so dedup is structural rather than logic | 2026-08-02 |
| Per-player cursors | Rejected | One request per player against a 100/month budget, and partial player coverage yields silently wrong ratings | 2026-08-02 |
| Full replay of ratings after each sync | Adopted | Immune to back-dated corrections, self-healing across prior bugs, and cheap at this data volume | 2026-08-02 |
| Incremental rating fold | Rejected | Requires rewind logic the moment a match arrives or is amended behind the watermark, which is where this class of system typically breaks | 2026-08-02 |
| Prefect for orchestration | Adopted (already in place) | `sync_pipeline` and its tasks exist with retries and caching; no reason to replace | 2026-08-02 |
| systemd timer for scheduling | Adopted (already in place) | `tennis-pipeline.timer` is `OnCalendar=daily` with `Persistent=true`, so a missed run catches up. Daily fits the free-tier budget | 2026-08-02 |
| Celery / APScheduler | Rejected | Replaces working scheduling with new infrastructure for no gain at one run per day | 2026-08-02 |

## Patterns adopted

- **Sync the stream, derive the cursors.** The watermark tracks the match table, not any
  player. Per-player recency becomes `MAX(match_date)` filtered by player — an output of
  the store rather than an input to fetching. This preserves exactly the visibility the
  source material asked for while removing the fan-out that makes it unaffordable and the
  partial coverage that makes it incorrect.

- **Derived state is recomputed, never patched.** Ratings are a pure fold over an ordered
  match stream, so the store holds matches as the source of truth and ratings as a
  reproducible projection. Any run can be repeated without divergence, and a defect in a
  previous run corrects itself on the next.

- **The producer publishes its high-water mark; the consumer reads it.** The bootstrap
  records the maximum ingested match date in its manifest (specified in the
  `harden-dataset-sourcing` change). This change consumes that value to seed the watermark
  rather than guessing a lookback window.

## Verified facts

| Claim | Value | How verified | Date | Volatility |
| :--- | :--- | :--- | :--- | :--- |
| The pipeline already syncs match-centrically, not per player | `fetch_new_matches` reads one `last_sync_timestamp`, computes a date range, and issues a single `fetch_matches(start, end)` | Read `data-pipeline/src/pipeline.py:80-101` | 2026-08-02 | stable until changed |
| First-run seeding uses a fixed 7-day lookback | `start_date = (datetime.now() - timedelta(days=7))` when no timestamp exists | Read `data-pipeline/src/pipeline.py:88` | 2026-08-02 | stable until changed |
| The 7-day lookback is normative, not incidental | `openspec/specs/pipeline-orchestration/spec.md`, scenario "First run with no previous sync": "the system sets last_sync_timestamp to 7 days ago and fetches all matches since then" | Read the archived spec | 2026-08-02 | stable until changed |
| The rating task is specified as incremental | `openspec/specs/pipeline-orchestration/spec.md`, "Update ELO ratings task": "processes all new matches in chronological order" | Read the archived spec | 2026-08-02 | stable until changed |
| The free tier is 100 requests/month | `self.monthly_limit = 100` | Read `data-pipeline/src/fetchers/rapidapi_client.py:29` | 2026-08-02 | decays — purchasing decision |
| The client cannot request future fixtures | `fetch_matches_since` sets `end_date = datetime.now()`, clamping the window to today | Read `data-pipeline/src/fetchers/rapidapi_client.py:137` | 2026-08-02 | stable until changed |
| The client exposes no schedule method | Only `fetch_matches`, `fetch_player_stats`, `fetch_matches_since` beyond internals | Enumerated definitions in the module | 2026-08-02 | stable until changed |
| A schedule requirement is nonetheless already specified | `Requirement: Fetch today's schedule` with a scenario, in the archived `data-ingestion` spec | Read the archived spec | 2026-08-02 | stable until changed |
| Duplicate prevention is already specified | `database-storage`, "Store match records", scenario "Prevent duplicate matches" | Read the archived spec | 2026-08-02 | stable |
| Scheduling exists and catches up after downtime | `tennis-pipeline.timer` is `OnCalendar=daily` with `Persistent=true` | Read the unit file | 2026-08-02 | stable |
| Nothing in `src/` imports the ingestion package | Only `src/train.py` importing the flat `src.data_pipeline` module matches | Grepped `src/` for the package | 2026-08-02 | stable until changed |
| A name normalizer exists with its own specified capability | `data-pipeline/src/processors/name_normalizer.py` plus `openspec/specs/name-normalization/spec.md` | Read both | 2026-08-02 | stable |

## Unverified assumptions

- **The provider returns matches by completion within the requested date window, and a
  match appears in every window covering its date.** The whole watermark design rests on
  this. NOT confirmed — no API key in this environment, so the provider's semantics come
  from this repository's client code rather than from the provider. If the API instead
  filters by a last-modified timestamp, or paginates without the client following pages,
  the sync will silently under-fetch. Cost to verify: one call with a real key against a
  window containing known matches, comparing the count to a published draw.

- **The provider emits back-dated corrections.** Assumed because sports feeds generally
  amend records — walkovers reclassified, retirements scored, results corrected. This
  assumption is the main argument for full replay over incremental folding. If it is false,
  replay is merely simpler rather than necessary; the decision does not reverse either way,
  so verification is low priority.

- **Full replay stays cheap enough to run on every sync.** The bootstrap dataset is roughly
  79,000 matches and `calculate_elo_ratings` is a single ordered pass. Assumed to complete
  in seconds. NOT measured against PostgreSQL-backed storage, where per-match round trips
  could dominate. Cost to verify: time one replay after the store is populated. If it is
  slow, the fix is batching reads, not abandoning replay.

- **Provider player names normalise onto Sackmann names reliably enough to avoid duplicate
  player records.** The highest-consequence assumption in this change: a normalisation miss
  creates two rows for one human and splits their rating across both, with nothing failing
  loudly. Cost to verify: sync one real window and reconcile the resulting player set
  against existing records.

- **A single date-range request per run is sufficient — no pagination handling is needed.**
  `fetch_matches` reads `response.get('matches', [])` with no page following. If the
  provider paginates, a busy window is silently truncated. Cost to verify: same call as the
  first assumption, checking for pagination metadata in the response.

## Superseded claims

- **Believed in the source material:** the sync should fetch "previous matches for a
  specific player from the last time their match history was updated." **Wrong because:**
  ratings are a fold over a globally ordered match stream, not per-player state. Every
  match mutates two ratings at once, and a match between two players outside the synced set
  is invisible while still moving ratings that later feed tracked players — so partial
  coverage produces silently wrong ratings rather than merely stale ones. Independently, at
  one request per player it exhausts a 100-request monthly budget within a single run.
  **Replaced by:** match-centric fetching on a single global watermark, with per-player
  recency retained as a derived query over the match table. The visibility the question
  wanted is preserved; only the fetch axis changes.

- **Believed initially:** the sync needed building. **Wrong because:** `sync_pipeline`,
  `RapidAPIClient`, storage with duplicate prevention, and a daily systemd timer all exist
  in `data-pipeline/`. **Replaced by:** this change is predominantly correction and wiring
  — seeding, replay semantics, and derived recency — not construction.

## Links out

- `openspec/specs/data-ingestion/spec.md` — the fetching capability this change amends.
- `openspec/specs/pipeline-orchestration/spec.md` — the orchestration capability carrying
  both the 7-day seeding scenario and the incremental rating task.
- `openspec/specs/database-storage/spec.md` — duplicate prevention and metadata storage,
  relied on and unchanged.
- `openspec/specs/name-normalization/spec.md` — the capability guarding the highest-risk
  assumption above.
- `openspec/changes/harden-dataset-sourcing/` — publishes the high-water mark this change
  consumes. Must land first.
