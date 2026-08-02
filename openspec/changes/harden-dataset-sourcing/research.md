## Source material

**2026-08-02 — repository owner (@slowbutfast), working session**

On the goal, verbatim:

> "can we work on this feature, and figure out how to download the sackman dataset, and
> then figure out an api to continually keep our match database up to date?"

Quoted back from the prior review, as the problem statement:

> "No live match discovery at all. Nothing enumerates upcoming or in-progress matches.
> `src/scraper.py` opens with `import random` and a `PLAYER_PROFILES` dict of hardcoded
> serve rates; `get_mid_tournament_stats` returns seeded noise around them. The
> 'mid-tournament form' feeding trade narratives is fabricated."

Two scoping decisions taken in that session:

- API tier: **"Stay on free tier for now"** — 100 requests/month. Explicitly understood as
  "enough to prove the sync pipeline works end-to-end against real data, not enough for
  live discovery."
- First build: **"Source resilience + manifest"** — chosen over connecting the pipeline to
  the model, live match discovery, and standing up the sync flow.

Standing project constraints, from `.claude/CLAUDE.md` (checked into the repository):

> "Do not use or output any emojis, graphics, or pictorial icons under any circumstances."

### Raised but not acted on

- **Live match discovery.** The feature the session opened on. Deferred by the free-tier
  decision: `RapidAPIClient.monthly_limit = 100`, and minute-level fixture polling needs
  thousands of requests. Additionally `fetch_matches_since` clamps `end_date` to
  `datetime.now()`, so the client structurally cannot request future fixtures. Both the
  tier and that method need to change before discovery is buildable.

- **Kalshi ticker to match resolution.** Discovery is only useful if a fixture can be
  joined to a tradeable market. Nothing maps a ticker to two player names and a surface.
  Separate change, blocked behind discovery.

- **Connecting `data-pipeline/` to the model.** `data-pipeline` writes PostgreSQL;
  `src/train.py` reads flat CSVs from `data/raw/`. Nothing in `src/` imports the package.
  This is the precondition for ingestion mattering at all, and is the natural next change
  after this one — but it is a larger integration and is kept out so this change stays a
  self-contained reliability fix.

- **Replacing `src/scraper.py`'s fabricated form statistics.** Real problem, named in the
  source material, but it is a separate capability (`get_player_stats`) and does not
  share code with dataset sourcing.

- **Retiring the duplicate ELO implementation.** `src/data_pipeline.py` and
  `data-pipeline/src/processors/elo_engine.py` both compute ratings, and the archived
  `elo-rating-engine` spec describes a third K-factor scheme matching neither. Out of
  scope; recorded so it is not rediscovered as new.

## Glossary

| Term | Means | Does NOT mean |
| :--- | :--- | :--- |
| Source | A named, configurable origin for one family of raw match CSVs, with a base URL and filename pattern | A single URL; a hardcoded constant; the RapidAPI live feed |
| Ingest manifest | A JSON record written per bootstrap run describing every raw file the run touched, its status, size, row count, and checksum | A log file; a lockfile; a cache index |
| Bootstrap | The one-time or refresh run of `src/train.py` that downloads raw CSVs, computes ratings, and fits the model | The incremental RapidAPI sync in `data-pipeline/` |
| Repo-root anchoring | Resolving data and model paths relative to the repository root, derived from the module's own location | Resolving relative to the current working directory; absolute paths baked into source |
| Status `cached` | The target file already existed on disk and was not re-fetched | The fetch succeeded; the file is valid; the content is current |
| Status `failed` | The fetch did not produce a file | The whole run failed; the year has no matches |
| Unreachable | A source returned a non-success response from this environment | The source does not exist upstream |

## External research

| Source | What it establishes | Licence | Accessed |
| :--- | :--- | :--- | :--- |
| `github.com` (root) | General GitHub connectivity from this sandbox is working (HTTP 200) | N/A | 2026-08-01 |
| `github.com/JeffSackmann/tennis_atp` via `git ls-remote` | Reports "Repository not found" over the authenticated git protocol | N/A | 2026-08-02 |
| GitHub REST API `repos/JeffSackmann/tennis_atp` via `gh` | Returns HTTP 404 | N/A | 2026-08-01 |
| `raw.githubusercontent.com/JeffSackmann/tennis_atp/master/*` | Returns HTTP 404 for every path attempted | N/A | 2026-08-01 |

Failed lookups, recorded so they are not re-run blind from this environment:

- All three GitHub routes to the Sackmann data return not-found while `github.com` itself
  answers 200. The probe that would discriminate between "sandbox allowlists repos" and
  "repo moved upstream" — fetching an unrelated public repo — was refused by this
  environment's permission settings, as was direct `curl` to that host. This is
  **unresolved from here** and needs one command from an unrestricted machine.
- `kalshi.com/docs/kalshi-fee-schedule.pdf` returns HTTP 429 (recorded during the
  preceding change; unrelated to this one but the same class of sandbox limitation).

## Candidate tech

| Option | Decision | Reason | Date |
| :--- | :--- | :--- | :--- |
| `pathlib.Path(__file__).resolve().parents[1]` for repo-root anchoring | Adopted | Stdlib, no configuration, correct regardless of the caller's working directory. `src/` is a flat package one level below the root | 2026-08-02 |
| Environment variables for data and model roots | Adopted as an override only | Needed so a deployment can relocate storage, but the default must work with zero configuration or the bootstrap stops being one command | 2026-08-02 |
| A config file (YAML/TOML) for source definitions | Rejected | Adds a parser and a file-discovery problem to a list of two sources. A module-level dict is inspectable, diffable, and importable by tests | 2026-08-02 |
| `hashlib.sha256` streaming for checksums | Adopted | Stdlib. Raw CSVs run to tens of MB, so read in chunks rather than loading whole files | 2026-08-02 |
| `requests` for downloads, replacing `urllib.request` | Rejected | `requests` is already a dependency, but `urllib.request.urlretrieve` works and swapping it is unrelated churn inside a change about failure reporting | 2026-08-02 |
| Retry/backoff on failed downloads | Rejected for this change | The observed failure is a uniform 404 across every file, which no retry policy fixes. Retries would slow the failure without changing it | 2026-08-02 |

## Patterns adopted

- **Manifest-on-write, from `wip/kalshi-mcp-paths-and-manifest`.** That branch already
  implements `_sha256`, `_count_data_rows`, and `write_manifest`, restructuring
  `download_sackmann_data` to build a target list, record an entry per file, and emit a
  failure summary. Approach and code are the repository's own, carried forward here
  rather than rewritten. The branch is unlandable as-is because four modules import a
  `src.paths` that was never committed.

- **Fail loud on total failure, warn on partial.** A run where every source fails is a
  configuration or connectivity fault and must terminate with a message naming the
  sources tried. A run where some years are missing is normal — the current year is
  partial, early years may not exist — and must warn without aborting.

- **The producer publishes its own high-water mark.** The bootstrap is the only component
  that knows how far its history extends, so it records that date rather than leaving a
  downstream consumer to infer it. The incremental sync currently seeds its first run
  from `now() - 7 days`, which after a bootstrap loading history through some earlier
  date leaves a silent gap of however long separates the two. Publishing the maximum
  ingested match date in the manifest turns that handoff into a value the sync can read
  instead of a guess. This change only produces the value; consuming it belongs to the
  sync change.

## Verified facts

| Claim | Value | How verified | Date | Volatility |
| :--- | :--- | :--- | :--- | :--- |
| `src/paths.py` does not exist anywhere in the repository | Absent on `main`, on `master`, and in the stash commit itself | `ls src/paths.py`; `git ls-tree -r --name-only` across all three refs | 2026-08-02 | stable until created |
| Four modules on the WIP branch import `src.paths` | `calibration.py`, `engines.py`, `inference.py`, `train.py` | Read `git diff 64f8c5a^ 64f8c5a` | 2026-08-01 | stable |
| Source URLs are hardcoded module constants | `ATP_BASE_URL` and `CHALLENGER_BASE_URL` at `src/data_pipeline.py:20-21` | Read the source | 2026-08-02 | stable until changed |
| Path resolution is working-directory dependent | `src/engines.py:58-60` tries `"data/processed_features.csv"` then falls back to `"../data/processed_features.csv"` | Read the source | 2026-08-02 | stable until changed |
| Default paths are bare relative strings in three more places | `calibration.py:9` `parquet_glob="data/trades/*.parquet"`; `inference.py:17` `models_dir="models"`; `train.py:20,118` `"data"` / `"models"` | Read the sources | 2026-08-02 | stable until changed |
| Download failures are individually logged and then swallowed | `download_file` logs and returns `False`; `load_and_clean_data` skips absent files without comment | Read `src/data_pipeline.py:23-37` and `:55-80` | 2026-08-02 | stable until changed |
| A fully failed bootstrap surfaces as one unhelpful line | 54 consecutive 404s ended in `No matches loaded!` then `Exiting.` | Executed `PYTHONPATH=. ./venv/bin/python src/train.py` | 2026-08-01 | stable until changed |
| The bootstrap attempts 54 files | Years 2000-2026 inclusive, for both ATP and Challenger | Read the loops in `download_sackmann_data`; corroborated by the run output | 2026-08-02 | stable until changed |
| The RapidAPI free tier is 100 requests/month | `self.monthly_limit = 100` | Read `data-pipeline/src/fetchers/rapidapi_client.py:29` | 2026-08-02 | decays — tier is a purchasing decision |
| The incremental sync seeds its first run from a fixed 7-day lookback | `pipeline.py:88` computes `now() - timedelta(days=7)`; `openspec/specs/pipeline-orchestration/spec.md` states it normatively: "the system sets last_sync_timestamp to 7 days ago" | Read the source and the spec | 2026-08-02 | stable until changed |
| Nothing records how far the bootstrap's history extends | No max-date output from `load_and_clean_data` or `train.py`; no metadata written | Read both modules | 2026-08-02 | stable until changed |

## Unverified assumptions

- **Challenger data is not at `JeffSackmann/tennis_challenger`.** `CHALLENGER_BASE_URL`
  targets that repository with a `challenger_matches_YYYY.csv` filename pattern. Belief
  from prior knowledge is that no such repository exists and that challenger and
  qualifying matches ship inside `tennis_atp` as `atp_matches_qual_chall_YYYY.csv`. NOT
  confirmed: every GitHub route 404s from here, so a wrong path and an unreachable host
  are indistinguishable. Cost to verify: one `git ls-remote` from an unrestricted
  machine. This change makes the pattern configurable so correcting it is a one-line
  edit rather than a code change.

- **The Sackmann repository is reachable from outside this sandbox.** Assumed because the
  repository has been a stable public dataset and `01ac3a2` in this project's own history
  committed 29 years of `atp_matches_*.csv` files that had to come from somewhere. If it
  is genuinely gone, this change does not fix ingestion — but it does convert a silent
  failure into a report naming every URL tried, which is what makes that diagnosis
  possible. Cost to verify: one command elsewhere.

- **No consumer depends on the current working-directory fallback in `engines.py`.** The
  `"../data/..."` branch suggests something once ran from a subdirectory. Cost to verify:
  grep for invocations and check the notebooks.

## Superseded claims

- **Believed at the start of the session:** the bootstrap failure was a network
  restriction on `raw.githubusercontent.com` specifically. **Refined by:** `git
  ls-remote` and the GitHub REST API both reporting the same repository as not found,
  while `github.com` itself answers 200. **Replaced by:** the accurate statement that
  three independent protocols agree the repository is not visible from here, and that the
  cause — sandbox allowlisting versus upstream removal — is undetermined and cannot be
  determined from this environment. The distinction matters: the first is an environment
  problem and the second is a data-source problem requiring a different URL.

## Links out

- `wip/kalshi-mcp-paths-and-manifest` — branch carrying the manifest implementation and
  the `src.paths` imports this change unblocks. Pushed to `origin`.
- `docs/STORAGE_DIAGNOSIS.md` — disk pressure on this machine; relevant because a full
  bootstrap writes several hundred MB of raw CSVs.
- `README.md` section 2 — documents `python3 src/train.py` as the single bootstrap
  command, the contract this change must preserve.
- `openspec/specs/data-ingestion/spec.md` — the RapidAPI ingestion capability, distinct
  from this one. This change covers bootstrap sourcing, not incremental sync.
