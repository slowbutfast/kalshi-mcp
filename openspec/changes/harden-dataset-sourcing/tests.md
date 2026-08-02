## Automated Tests

All commands run from the repository root with the project virtualenv. `PYTHONPATH=.` is
required — `src` is imported as a package and there is no installed distribution.

- `PYTHONPATH=. ./venv/bin/python -m unittest discover tests`: full suite. Baseline before
  this change is 57 tests with a single known failure, `test_carlos_alcaraz_stats`, which
  needs `models/player_states.pkl` and is unrelated to this work. That must remain the only
  failure; anything else is a regression.

- Path anchoring: verifies the resolved repository root is the directory containing a known
  marker rather than whatever the process working directory happens to be. Runs resolution
  from a temporary directory and from the repository root and asserts both agree. Verifies
  every anchored location falls under the resolved root.

- Path precedence: verifies an explicit caller argument beats the environment override,
  which beats the anchored default. Exercises the inference engine's models directory and
  the calibration engine's parquet glob, since both already accept explicit arguments in
  the existing suite and must keep honouring them.

- Working-directory independence in consumers: verifies the features path used by the
  engines registry resolves identically regardless of working directory, replacing the
  `"data/..."` then `"../data/..."` fallback. This is the regression that motivated
  anchoring, so it is asserted directly rather than inferred.

- Source configuration: verifies the source collection drives fetching, that changing a
  base URL or filename pattern changes the URLs attempted with no other code change, and
  that each source's identifier propagates into recorded entries. Uses a stubbed downloader
  so no network is touched.

- Manifest contents on success: verifies an entry exists per attempted file recording
  source identifier, year, URL, relative path, and status, and that size, row count, and
  SHA-256 are populated for files present on disk. Row count must exclude the header —
  asserted against a fixture whose row count is known and differs from its line count.

- Manifest status distinctions: verifies a freshly downloaded file, a pre-existing file
  that was not re-fetched, and a failed fetch each carry a distinguishable status, and that
  a pre-existing file still records size, row count, and checksum while a failed one records
  none of them rather than recording zeros.

- Manifest run totals: verifies attempted, succeeded, and failed counts and total bytes
  agree with the entries, and that the manifest parses as JSON across every mixture of
  outcomes including all-failed.

- Checksum correctness and streaming: verifies the recorded SHA-256 matches an
  independently computed digest of the same fixture, and that hashing does not read the
  whole file into memory in a single call.

- Partial failure behaviour: verifies a run where some years fail and at least one succeeds
  warns, names the failures, and proceeds to the loading phase rather than aborting.

- Total failure behaviour: verifies a run where every fetch fails terminates with an error
  naming each source attempted and its base URL, and that the message is distinguishable
  from a run that downloaded files successfully but parsed zero rows. This is the exact
  scenario observed in practice — 54 consecutive 404s reported as `No matches loaded!` —
  so it is pinned explicitly.

- Failure summary bounding: verifies a run with many failures reports totals without
  requiring every individual failure to be printed, while the manifest still holds the
  complete record.

- High-water mark: verifies the maximum match date across the loaded dataset is recorded in
  the manifest, that it reflects round-offset-adjusted `match_date` rather than raw
  `tourney_date`, and that a run loading no matches records it as absent rather than as a
  placeholder or epoch default.

- Manifest write resilience: verifies a failure writing the manifest warns rather than
  discarding an otherwise successful bootstrap run.

- Output invariance: verifies that for an identical set of raw inputs the resulting features
  and ratings are unchanged by this work, using a synthetic on-disk feed of the kind already
  established in `tests/test_data_pipeline.py`. This is the guard that reporting changes did
  not alter computation.

## Manual Verification

- **Diagnosable total failure**:
  - **WHEN** `PYTHONPATH=. ./venv/bin/python src/train.py` is run in an environment where the sources are unreachable
  - **THEN** the run terminates naming every source and base URL attempted, `data/raw/manifest.json` exists and records all attempted files with failed status and their URLs, and the cause is identifiable without reading the source

- **Successful bootstrap from an unrestricted machine**:
  - **WHEN** the same command is run where the sources are reachable
  - **THEN** raw CSVs land under the anchored raw data root, the manifest records size, row count, and checksum for each, the run proceeds through ratings, features, and model fitting, and the maximum match date in the manifest matches the newest match in the data

- **Correcting a source is a data edit**:
  - **WHEN** a source's base URL or filename pattern in the source table is changed and the bootstrap re-run
  - **THEN** the newly attempted URLs appear in the manifest with no other code modified

- **Working-directory independence**:
  - **WHEN** the MCP server is started over stdio by a client whose working directory is not the repository root, and a tool requiring the features cache is called
  - **THEN** the features file resolves and loads, where previously it depended on the `"../data/..."` fallback happening to match

- **Re-run uses the cache**:
  - **WHEN** the bootstrap is run a second time with raw files already on disk
  - **THEN** entries are recorded with the pre-existing status, no re-download occurs, and checksums are unchanged between the two manifests
