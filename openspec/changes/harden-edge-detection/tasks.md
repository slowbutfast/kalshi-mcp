## 1. Test Scaffolding (TDD)

- [x] 1.1 Confirm the baseline before touching anything: run `PYTHONPATH=. ./venv/bin/python -m unittest discover tests` and record that 26 tests run with exactly one failure (`test_carlos_alcaraz_stats`, dataset-dependent, unrelated)
- [x] 1.2 Write failing tests for "Evaluate both contract sides": YES selected when the model sits above the implied price, NO selected when below, and the two signed edges are exact negations
- [x] 1.3 Write failing tests for "Decline trades that do not clear the minimum net edge": exact model/market agreement, gross edge below the fee, and net edge positive but under the minimum, each returning `NO_TRADE` with a distinguishable reason
- [x] 1.4 Write a failing test asserting `NO_TRADE` is a normal return value and does not raise
- [x] 1.5 Write failing tests for the threshold boundary: a net edge exactly equal to the minimum resolves as `TRADE`; raising the minimum above it flips to `NO_TRADE`; lowering it flips back
- [x] 1.6 Write failing tests for "Account for exchange fees": fee priced against the recommended side's entry price (NO at a 80c YES price prices against 20c), 50c estimate exceeding 10c and 90c, fractional cents rounding up, and a caller-supplied coefficient changing the net edge
- [x] 1.7 Write failing tests for "Expose a caller-configurable minimum edge": default applied when unspecified, caller override honoured, and the minimum in force echoed in the payload
- [x] 1.8 Write failing tests for "Report the derivation behind every decision": gross edge, estimated fee, net edge, and minimum applied all present for both `TRADE` and `NO_TRADE`
- [x] 1.9 Write failing tests for "State the trade rationale without misattribution", including the specific 70c regression where Player A was credited with Player B's probability, and the backed-player-versus-referenced-market distinction on a NO recommendation
- [x] 1.10 Write a failing test asserting no emoji, graphic, or pictorial icon appears in any emitted string
- [x] 1.11 Write failing tests for "Preserve the established payload contract": all existing top-level keys present, output parses as JSON for both decisions
- [x] 1.12 Write a failing test for "Evaluate edges without a trained model present", stubbing `model` and `player_states` and restoring them in a `finally`, following `tests/test_mcp_server.py:44-51` and `:75-77`
- [x] 1.13 Run the new tests and confirm they fail for the expected reason rather than on import or setup error

## 2. Fee Estimation

- [x] 2.1 Add the fee coefficient and default minimum edge as named module-level constants in `src/tools/historical_analysis.py`, each commented with its provenance and the fact that the coefficient is unverified against Kalshi's published schedule
- [x] 2.2 Implement the fee estimation helper: takes an entry price in cents and a coefficient, clamps the price into the valid range, rounds up to whole cents
- [x] 2.3 Import `math` at the top of the module alongside the existing imports
- [x] 2.4 Confirm the fee tests from 1.6 now pass

## 3. Two-Sided Edge Evaluation

- [x] 3.1 Replace the `prob_a > implied_a` branch in `get_tennis_edge` with parallel signed `edge_yes` and `edge_no` computations
- [x] 3.2 Select the side with the greater edge, resolving the tie deterministically, and derive from that selection: side, gross edge, entry price, backed player, and the model and implied probabilities belonging to that side
- [x] 3.3 Confirm the side-selection tests from 1.2 now pass

## 4. Cost-Adjusted Decision

- [x] 4.1 Add the minimum-edge parameter to the `get_tennis_edge` signature with the conservative default
- [x] 4.2 Estimate the fee against the selected side's entry price and compute net edge as gross edge minus fee in probability units
- [x] 4.3 Decide `TRADE` or `NO_TRADE` on net edge against the minimum, using an inclusive comparison at the boundary
- [x] 4.4 Derive the abstention reason, distinguishing no disagreement, fee-consumed edge, and below-minimum edge
- [x] 4.5 Confirm the abstention and threshold tests from 1.3, 1.4, 1.5, and 1.7 now pass

## 5. Payload and Rationale

- [x] 5.1 Add the derivation block to the returned payload: gross edge, estimated fee in cents, net edge, and minimum applied
- [x] 5.2 Add the decision field to `trade_recommendation`, keeping `side`, `contract_on`, and `price_cents` at their existing semantics with `contract_on` still referencing Player A's market
- [x] 5.3 Keep `calculated_edge` reporting the gross edge of the selected side so the existing contract holds
- [x] 5.4 Rewrite the rationale so each probability is attributed to the player it belongs to, and a NO recommendation states which player the position backs as distinct from the market it references
- [x] 5.5 Write a distinct rationale for declined trades that explains the abstention rather than describing a trade
- [x] 5.6 Confirm the derivation, rationale, payload-contract, and output-constraint tests from 1.8 through 1.11 now pass

## 6. MCP Tool Surface

- [x] 6.1 Add the minimum-edge parameter to the `get_tennis_edge` tool signature in `src/mcp_server.py` and thread it through to the controller
- [x] 6.2 Extend the tool docstring to document the new parameter and the possibility of a `NO_TRADE` decision, since FastMCP derives the client-visible schema from the signature and docstring
- [x] 6.3 Load the server and confirm all 4 tools still register and the new parameter appears in the generated schema

## 7. Verification and Close-Out

- [x] 7.1 Run the full suite and confirm `test_get_tennis_edge_tool` passes **unmodified** — if it required editing, the payload contract was broken and the change has overreached
- [x] 7.2 Confirm the only remaining failure across the suite is the pre-existing dataset-dependent `test_carlos_alcaraz_stats`
- [x] 7.3 Grep `src/query_mcp.py` and `notebooks/` for any consumer that parses the `rationale` string, resolving the unverified assumption recorded in research.md; record the finding there
- [~] 7.4 Walk the manual verification steps in tests.md against the running MCP server (all five scenarios verified behaviorally through `mcp.call_tool` and the `query_mcp.py` direct client in-process: declined trade at 50c, fee-driven abstention at 51c, caller override, NO rationale at 70c, emoji-free terminal rendering; the remaining half — literally launching the server as a subprocess via `.mcp.json` and driving it with an interactive MCP client session — needs a human with a desktop client)
- [x] 7.5 Update research.md with anything settled during implementation, particularly the Kalshi fee coefficient if it was confirmed; move any corrected belief into "Superseded claims" rather than deleting it
- [x] 7.6 Confirm `dry_run=True` remains the `KalshiClient` default and that no execution path was widened by this change
