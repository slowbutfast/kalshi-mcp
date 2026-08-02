## Why

The bootstrap fails silently. `python3 src/train.py` attempts 54 downloads, every one
returns HTTP 404, and the user sees a single line: `No matches loaded!` followed by
`Exiting.` Nothing names a URL, nothing reports how many files were tried, and nothing
distinguishes "the host is unreachable" from "this year genuinely has no data" or "the
path is wrong."

That mattered immediately. Three independent routes to the Sackmann repository — the git
protocol, the GitHub REST API, and `raw.githubusercontent.com` — all report it as not
found from this environment, while `github.com` itself answers 200. Whether that is
sandbox allowlisting or an upstream move **cannot be determined from here**, and the
current failure output provides nothing to diagnose it with. A run that printed every URL
attempted with its status would have made the question answerable in seconds instead of
requiring a manual bisect of the download loop.

The source URLs are also two hardcoded module constants, one of which is probably wrong:
`CHALLENGER_BASE_URL` targets `JeffSackmann/tennis_challenger`, a repository believed not
to exist, where the data most likely ships inside `tennis_atp` under a different filename
pattern. Correcting that today means editing source; it should mean editing a
configuration table.

Separately, path handling is working-directory dependent. `src/engines.py:58-60` tries
`"data/processed_features.csv"` and falls back to `"../data/processed_features.csv"` —
a guess about where the caller happened to be standing. Three other modules default to
bare relative strings. This also blocks `wip/kalshi-mcp-paths-and-manifest`, a pushed
branch carrying the manifest work already written for this problem, which cannot land
because four of its modules import a `src.paths` that was never committed.

## What Changes

- Add `src/paths.py` anchoring data and model locations to the repository root derived
  from the module's own file location, with environment-variable overrides. Unblocks the
  WIP branch.
- Replace the CWD-dependent path fallbacks in `engines.py` and the bare relative defaults
  in `inference.py`, `calibration.py`, and `train.py` with the anchored paths.
- Replace the two hardcoded base URLs with a configurable source table: each source named,
  with a base URL and a filename pattern, so correcting a wrong path is a data edit.
- Write an ingest manifest per bootstrap run to `data/raw/manifest.json`, recording for
  every file attempted its source, year, URL, resolved status, byte size, row count, and
  SHA-256.
- Emit a failure summary naming the sources and years that failed, and terminate with a
  diagnosable error when every source fails rather than the current bare
  `No matches loaded!`.
- Record the maximum ingested match date in the manifest so the incremental sync can seed
  its watermark from real history instead of a fixed lookback.
- **BREAKING**: none. Every public entry point keeps its signature, `python3 src/train.py`
  remains the single bootstrap command, and `processed_features.csv` keeps its schema.

## Capabilities

### New Capabilities
- `dataset-sourcing`: Acquiring the raw historical match datasets that the bootstrap
  trains from — where they come from, how failures are reported, and what provenance is
  recorded about what landed on disk. Distinct from `data-ingestion`, which covers the
  incremental RapidAPI sync of new matches into PostgreSQL. This capability owns the
  one-time and refresh bootstrap path; that one owns the steady-state feed.

### Modified Capabilities

None. `data-ingestion`, `database-storage`, `elo-rating-engine`, `feature-engineering`,
`name-normalization`, `pipeline-orchestration`, and `market-edge-detection` are all
unchanged. This change produces the maximum-match-date value in the manifest but does not
alter how any existing capability behaves; consuming that value to seed the sync watermark
is specified separately in the incremental sync change.

## Impact

**Code**

- `src/paths.py` — new module. Repository-root anchoring plus the resolved data, models,
  raw, features, trades, and manifest locations.
- `src/data_pipeline.py` — source table replaces the two URL constants;
  `download_sackmann_data` restructured to record per-file outcomes and write the
  manifest; failure summary and total-failure termination added; maximum match date
  computed in `load_and_clean_data` and surfaced for the manifest.
- `src/engines.py` — CWD fallback at lines 58-60 replaced with the anchored features path.
- `src/inference.py`, `src/calibration.py`, `src/train.py` — bare relative defaults
  replaced with anchored paths, keeping explicit caller arguments authoritative.
- `tests/` — new coverage for path anchoring, source configuration, manifest contents, and
  failure reporting.

**Not touched**

- `data-pipeline/` — the incremental sync package is untouched. This change is about the
  bootstrap.
- `src/scraper.py` — the fabricated form statistics are a separate problem in a separate
  capability.
- Model, feature, and rating logic — `calculate_elo_ratings` and `build_symmetric_features`
  are unchanged, so a bootstrap run against the same inputs produces the same outputs.

**Branch**

`wip/kalshi-mcp-paths-and-manifest` becomes landable once `src/paths.py` exists. Its
manifest implementation is the basis for this work rather than something to reimplement,
and its remaining diffs should be reconciled during implementation.

**Risk**

Low. The change adds reporting and removes ambiguity about locations; it does not alter
what is computed. The plausible failure is a path anchoring regression pointing at the
wrong directory, which surfaces immediately as a bootstrap that cannot find its own data
and is covered by tests.

**What this does not fix**

If the Sackmann repository is genuinely gone rather than blocked, this change does not
restore ingestion. It converts an undiagnosable silence into a report naming every URL
tried and its status, which is what makes the distinction determinable at all.
