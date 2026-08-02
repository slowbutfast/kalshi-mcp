## 1. Test Scaffolding (TDD)

- [ ] 1.1 Record the baseline before touching anything: run `PYTHONPATH=. ./venv/bin/python -m unittest discover tests` and confirm 57 tests with exactly one failure (`test_carlos_alcaraz_stats`, dataset-dependent, unrelated)
- [ ] 1.2 Write failing tests for "Anchor data and model paths to the repository root": resolution from a temporary working directory matches resolution from the repository root, and every anchored location falls under the resolved root
- [ ] 1.3 Write a failing test asserting the resolved root contains a known repository marker, so a future layout change fails loudly instead of writing to the wrong place
- [ ] 1.4 Write failing tests for path precedence: explicit caller argument beats environment override beats anchored default, exercised through the inference engine's models directory and the calibration engine's parquet glob
- [ ] 1.5 Write a failing test that the engines registry resolves the features path identically regardless of working directory, replacing the `"data/..."` then `"../data/..."` fallback
- [ ] 1.6 Write failing tests for "Configure dataset sources rather than hardcoding them": the source collection drives the URLs attempted, changing a base URL or filename pattern changes them with no other code change, and each source identifier propagates into recorded entries. Stub the downloader; touch no network
- [ ] 1.7 Write failing tests for manifest contents on success: one entry per attempted file with source identifier, year, URL, relative path, status, size, row count, and SHA-256. Assert row count excludes the header using a fixture whose row and line counts differ
- [ ] 1.8 Write failing tests for the three status distinctions: freshly downloaded, pre-existing and not re-fetched, and failed. A pre-existing file still records size, rows, and checksum; a failed one records none of them rather than zeros
- [ ] 1.9 Write failing tests for run-level totals: attempted, succeeded, failed, and total bytes agree with the entries, and the manifest parses as JSON for every mixture of outcomes including all-failed
- [ ] 1.10 Write a failing test that the recorded SHA-256 matches an independently computed digest, and that hashing streams rather than reading the whole file in one call
- [ ] 1.11 Write failing tests for partial failure: some years fail, at least one succeeds, the run warns, names the failures, and proceeds to loading
- [ ] 1.12 Write failing tests for total failure: every fetch fails, the run terminates naming each source and base URL, and the message is distinguishable from a run that downloaded successfully but parsed zero rows
- [ ] 1.13 Write a failing test that a run with many failures reports totals without printing every individual failure, while the manifest holds the complete record
- [ ] 1.14 Write failing tests for "Publish the high-water mark of ingested history": the maximum match date is recorded, reflects round-offset-adjusted `match_date` rather than raw `tourney_date`, and is absent rather than a placeholder when no matches load
- [ ] 1.15 Write a failing test that a manifest write failure warns rather than discarding an otherwise successful run
- [ ] 1.16 Write a failing test that ratings and features are unchanged for identical raw inputs, using a synthetic on-disk feed as in `tests/test_data_pipeline.py`
- [ ] 1.17 Run the new tests and confirm they fail for the expected reason rather than on import or setup error

## 2. Path Anchoring

- [ ] 2.1 Create `src/paths.py` deriving the repository root from the module's own location, exposing the data root, raw data root, processed features path, models directory, trades glob, and manifest path
- [ ] 2.2 Add environment-variable overrides for the roots, with the unconfigured default resolving correctly and requiring no configuration
- [ ] 2.3 Reconcile against `wip/kalshi-mcp-paths-and-manifest`: that branch's four modules import `src.paths`, so match the names they expect rather than inventing new ones
- [ ] 2.4 Confirm the anchoring and precedence tests from 1.2 through 1.4 now pass

## 3. Consumer Migration

- [ ] 3.1 Replace the `"data/..."` then `"../data/..."` fallback in `src/engines.py:58-60` with the anchored features path
- [ ] 3.2 Replace the bare relative default in `src/inference.py` with the anchored models directory, keeping an explicit caller argument authoritative
- [ ] 3.3 Replace the bare relative default in `src/calibration.py` with the anchored trades glob, keeping an explicit caller argument authoritative
- [ ] 3.4 Replace the `"data"` and `"models"` defaults in `src/train.py`, including the argparse defaults
- [ ] 3.5 Grep the repository and `notebooks/` for any consumer relying on the old working-directory fallback, resolving the unverified assumption recorded in research.md; record the finding there
- [ ] 3.6 Confirm the working-directory test from 1.5 now passes

## 4. Source Configuration

- [ ] 4.1 Replace `ATP_BASE_URL` and `CHALLENGER_BASE_URL` at `src/data_pipeline.py:20-21` with a source collection of identifier, base URL, and filename pattern
- [ ] 4.2 Rework `download_sackmann_data` to build its target list from the collection rather than two hardcoded loops
- [ ] 4.3 Rework `load_and_clean_data` to read per-source rather than per-hardcoded-directory, preserving the existing `tourney_level` defaulting behaviour per source
- [ ] 4.4 Confirm the source-configuration tests from 1.6 now pass

## 5. Manifest

- [ ] 5.1 Port `_sha256`, `_count_data_rows`, and `write_manifest` from `wip/kalshi-mcp-paths-and-manifest` rather than reimplementing them
- [ ] 5.2 Record a per-file entry with source identifier, year, URL, relative path, and status distinguishing downloaded, cached, and failed
- [ ] 5.3 Populate size, row count, and checksum for files present on disk; leave them absent for failures
- [ ] 5.4 Record run-level totals and write the manifest to the anchored manifest path, unconditionally, including on total failure
- [ ] 5.5 Make a manifest write failure warn rather than abort the run
- [ ] 5.6 Confirm the manifest tests from 1.7 through 1.10 and 1.15 now pass

## 6. Failure Reporting

- [ ] 6.1 Emit an end-of-download summary naming failed sources and years with counts of failed versus attempted, bounding the enumerated list
- [ ] 6.2 Warn and continue when at least one file succeeded
- [ ] 6.3 Terminate with an error naming every source and base URL when every attempted file failed, replacing the bare `No matches loaded!` path
- [ ] 6.4 Keep the zero-rows-after-successful-download case distinguishable from the total-download-failure case
- [ ] 6.5 Confirm the failure-reporting tests from 1.11 through 1.13 now pass

## 7. High-Water Mark

- [ ] 7.1 Compute the maximum `match_date` across the loaded dataset in `load_and_clean_data`, after round offsets are applied
- [ ] 7.2 Record it in the manifest in a form directly usable as a synchronisation watermark, absent when no matches loaded
- [ ] 7.3 Confirm the high-water-mark tests from 1.14 now pass
- [ ] 7.4 Do NOT wire this into `data-pipeline/`. Consuming it is specified in the incremental sync change; this change only publishes it

## 8. Verification and Close-Out

- [ ] 8.1 Run the full suite and confirm the only failure is the pre-existing `test_carlos_alcaraz_stats`
- [ ] 8.2 Confirm the output-invariance test from 1.16 passes, proving reporting changes did not alter computation
- [ ] 8.3 Run the bootstrap end to end and confirm it now terminates with a diagnosable error naming sources and URLs, and that `data/raw/manifest.json` is written recording all attempted files
- [ ] 8.4 Load the MCP server and confirm all 4 tools still register and no path regression was introduced
- [ ] 8.5 Reconcile `wip/kalshi-mcp-paths-and-manifest`: confirm `src/paths.py` satisfies its imports and check its remaining diffs for anything not already applied on `main`; record the outcome in research.md
- [ ] 8.6 Update research.md with anything settled during implementation, moving corrected beliefs into "Superseded claims" rather than deleting them
- [ ] 8.7 Walk the manual verification steps in tests.md
