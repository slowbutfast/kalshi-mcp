## Context

`src/train.py` is documented in `README.md` as the single command that bootstraps
everything: download raw CSVs, compute ELO, build features, fit XGBoost. It currently
fails in a way that teaches nothing. Fifty-four downloads 404, each logged individually
and then discarded, and the run ends on `No matches loaded!`.

Two structural causes. Sources are two hardcoded module constants at
`src/data_pipeline.py:20-21`, so a wrong path can only be corrected by editing code. And
`download_file` returns a boolean nobody aggregates — `download_sackmann_data` ignores the
return value entirely, so by the time `load_and_clean_data` finds no files, the
information about why is gone.

Path handling has the same shape of problem. `src/engines.py:58-60` tries one relative
path and falls back to a parent-directory variant, which is a guess about the caller's
working directory. Three other modules default to bare relative strings. This is also what
blocks `wip/kalshi-mcp-paths-and-manifest`: that branch centralises these into a
`src.paths` module that was never committed, so four of its modules import something that
does not exist.

Constraint that shapes everything below: the bootstrap must keep working with no
configuration. `README.md` promises one command, and any design requiring a config file or
an environment variable before first run breaks that promise.

## System Architecture Diagram

```mermaid
flowchart TD
    A[src/train.py] --> B[download_sackmann_data]

    P[src/paths.py<br/>repo root from __file__] -.->|resolves| B
    P -.->|resolves| L
    P -.->|resolves| E
    P -.->|resolves| I
    P -.->|resolves| C

    S[SOURCES table<br/>id + base_url + pattern] --> B
    B --> D{per file: download_file}
    D -->|ok| OK[entry: downloaded or cached<br/>+ bytes, rows, sha256]
    D -->|fail| F[entry: failed<br/>+ url attempted]

    OK --> M[write_manifest]
    F --> M
    M --> MJ[(data/raw/manifest.json)]

    M --> G{any file succeeded?}
    G -->|no| X[terminate: name every source + base URL]
    G -->|some failed| W[warn with failure summary]
    G -->|all ok| L
    W --> L

    L[load_and_clean_data] --> MAX[compute max match_date]
    MAX --> MJ
    L --> R[calculate_elo_ratings]
    R --> FE[build_symmetric_features]
    FE --> T[fit XGBoost]

    MJ -.->|watermark seed, consumed by<br/>the separate sync change| SYNC[data-pipeline sync]

    E[engines.py]
    I[inference.py]
    C[calibration.py]
```

## Goals / Non-Goals

**Goals:**

- Make a failed bootstrap diagnosable from its own output.
- Make source locations a data edit rather than a code edit.
- Record provenance for everything that lands on disk.
- Remove working-directory dependence from path resolution.
- Unblock `wip/kalshi-mcp-paths-and-manifest`.
- Publish the ingested history's upper bound for the sync to seed from.

**Non-Goals:**

- Fixing reachability of the Sackmann repository. Undetermined and not determinable from
  this environment.
- Retry or backoff policies. The observed failure is a uniform 404 that no retry fixes.
- Changing rating, feature, or model logic. Identical inputs must yield identical outputs.
- Consuming the watermark. This change publishes the value; the sync change reads it.
- Touching `data-pipeline/`. Different capability, different feed.

## Decisions

**Anchor paths from `__file__`, not the working directory or an env var alone.**
`Path(__file__).resolve().parents[1]` gives the repository root because `src/` sits one
level below it. This works from any working directory, needs no configuration, and is
correct in tests, notebooks, and the MCP server alike — the server is spawned over stdio
by a client whose working directory nobody controls, which is very likely why the
`"../data/..."` fallback was written in the first place. *Alternative considered:* require
an env var. Rejected — it breaks the zero-configuration bootstrap promise. Env vars remain
as overrides layered on top.

**Precedence is explicit argument, then environment, then anchored default.**
Callers already pass `models_dir` and `parquet_glob` in tests, and those must keep
winning. *Alternative considered:* env var beats argument. Rejected — it would make tests
non-hermetic and surprise anyone debugging with an explicit path.

**Sources as a module-level table of id, base URL, and filename pattern.**
Two sources today, both needing per-year expansion, one probably pointing at a repository
that does not exist. A table makes correcting it a one-line data edit and gives the
manifest a stable identifier to attribute each file to. *Alternative considered:* a YAML
or TOML config file. Rejected — it adds a parser and a file-discovery problem to describe
two entries, and a Python dict is importable by tests without fixtures.

**Manifest written unconditionally, including on total failure.**
The failed run is precisely the one where provenance matters. Writing only on success
would have left the observed 404 storm with nothing on disk to inspect. *Alternative
considered:* log-only reporting. Rejected — logs scroll and get truncated; the 54 failures
did exactly that. A file can be diffed between runs.

**Terminate on total failure, warn on partial.**
All-fail is a configuration or connectivity fault where continuing wastes time and buries
the cause. Partial failure is the normal steady state — the current year is incomplete,
early years may not exist for every source — so aborting on it would make the bootstrap
fail most of the time for no reason. *Alternative considered:* a failure-ratio threshold.
Rejected as an unjustifiable tuning knob; zero successes is the only unambiguous signal.

**Truncate the failure list, always report the totals.**
Fifty-four failures printed in full is what made the original output unreadable. The
summary carries counts plus a bounded sample; the manifest holds the complete record.

**Carry the WIP branch's implementation forward rather than reimplementing.**
`_sha256`, `_count_data_rows`, and `write_manifest` are already written and reviewed on
`wip/kalshi-mcp-paths-and-manifest`. Reimplementing would discard work and risk diverging
from a branch that still needs to land. *Alternative considered:* land the branch first,
then build on it. Rejected — the branch cannot merge until `src/paths.py` exists, which is
part of this change, so the dependency runs the other way.

**Publish the high-water mark, do not consume it.**
The bootstrap is the only component that knows how far its history extends. Recording it
in the manifest is a few lines here; wiring it into the sync's first-run seeding touches
`pipeline.py`, the orchestration spec, and the metadata table. Splitting on that boundary
keeps this change reviewable and lets the sync change own its own migration.

## Risks / Trade-offs

- **Anchoring resolves to the wrong root if `src/` is ever nested differently** →
  `parents[1]` encodes the current layout. Mitigation: covered by a test asserting the
  resolved root contains a known repository marker, so a layout change fails loudly rather
  than silently writing to the wrong place.

- **Silent behaviour change for anything relying on the `"../data/..."` fallback** →
  Recorded as an unverified assumption in research. Mitigation: grep invocations and
  notebooks during implementation; the anchored path is a superset of the intent in every
  case examined so far.

- **Manifest write fails on a full disk, after a successful download** →
  `docs/STORAGE_DIAGNOSIS.md` records this machine at 86% capacity, and a full bootstrap
  writes several hundred MB. Mitigation: the manifest is small and written last; a failure
  writing it must not discard an otherwise successful run, so it warns rather than aborts.

- **SHA-256 over hundreds of MB adds runtime** → Streaming in chunks keeps memory flat;
  hashing is I/O bound and small relative to the download itself. Accepted.

- **The source table encodes an unverified belief about challenger data** → The current
  pattern is probably wrong. Mitigation: that is the point of the table — correcting it
  becomes a data edit — and the belief is recorded in research as unverified rather than
  asserted as fact.

- **Total-failure termination could break an automated caller that tolerated the old
  silent exit** → The old path exited non-zero anyway via `Exiting.`; this changes the
  message, not the outcome. Low.

## Migration Plan

Single change, no data migration, no persisted schema. Existing `data/` and `models/`
directories keep working: anchored defaults resolve to the same locations they already
occupy, so a populated checkout sees no difference. The manifest appears on the next
bootstrap run and is absent until then, which consumers must tolerate.

Rollback is a revert. Nothing is deleted or rewritten in place, and the manifest is
additive.

Sequencing: land this, then reconcile `wip/kalshi-mcp-paths-and-manifest` — its manifest
code is the basis for this work and its remaining diffs (`.mcp.json`, `README.md`,
`.gitignore`) should be checked for anything not already applied on `main`.

## Open Questions

- Is the Sackmann repository reachable from an unrestricted machine? One `git ls-remote`
  settles it. Not blocking: the change is about reporting, and the answer changes only
  what the source table should contain.
- Does challenger data live in `tennis_atp` as `atp_matches_qual_chall_YYYY.csv`? Same
  trip, same command. The table makes the correction trivial either way.
- Should the manifest record the tool version or a schema version for forward
  compatibility? Cheap to add now, awkward later. Defaulting to yes unless the implementer
  finds it noisy.
