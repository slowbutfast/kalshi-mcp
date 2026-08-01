## Why

`get_tennis_edge` is the tool that decides whether real money should move, and it
recommends a trade on every input it has ever been given. Executed at a 50c market
price against a 50% model probability, it returns `edge: 0.00%` and still emits a
`trade_recommendation` of `NO_TRADE`'s opposite — a live `NO` position. This is not an
edge case: the two branches at `src/tools/historical_analysis.py:29-38` compute
algebraically identical magnitudes, so the returned edge is `abs(prob_a - implied_a)`
and is non-negative by construction. There is no code path that declines.

Two consequences follow directly. A one-point disagreement, well inside the noise of a
rating-derived probability, is returned in a payload structurally indistinguishable from
a twenty-point one. And because nothing in the edge path accounts for exchange fees, a
small positive edge is reported as opportunity when it is negative expected value once
the fee is paid.

Separately, the `NO`-side `rationale` string misattributes its numbers: at a 70c price
it states "Novak Djokovic's win probability at 50.00%, which exceeds the prediction
market's implied probability of 30.00%", where 30% is his opponent's implied figure and
Djokovic's is 70%. The structured fields beside it are correct; the prose an LLM
orchestrator actually reasons over is not.

Now, because the surrounding work is landing: `data-pipeline/` and the OpenSpec specs are
finally on one branch, dependencies are pinned with a green suite, and match dates now
resolve by round. The rating inputs are getting trustworthy, which makes the arithmetic
consuming them the next thing that has to be.

## What Changes

- Evaluate both contract sides as parallel signed quantities and select between them,
  replacing the branch-and-compute-a-different-quantity shape that makes abstention
  unrepresentable.
- Introduce an explicit `NO_TRADE` decision carrying a machine-readable reason, so an
  orchestrator can distinguish "no exploitable disagreement", "edge does not survive
  fees", and "edge below the configured floor".
- Deduct an estimated per-contract exchange fee from gross edge and decide on the net
  figure. The fee coefficient is a named, caller-overridable parameter, not a literal.
- Add a caller-configurable minimum net edge, defaulting to a conservative floor, below
  which the tool abstains.
- Correct the `rationale` string so the player named and the probabilities quoted refer
  to the same side, and state plainly which player a `NO` position backs.
- Surface the full derivation in the payload — gross edge, estimated fee, net edge, and
  the threshold applied — so a recommendation can be audited without re-running it.
- **BREAKING**: `trade_recommendation` gains a `decision` field and may now describe a
  declined trade. Consumers that assume a recommendation is always actionable must
  branch on `decision`. On a `NO_TRADE` the position-describing fields (`side`,
  `contract_on`, `price_cents`) are all null, since nothing is recommended; the side
  that was evaluated stays visible in `derivation`. Existing keys (`side`,
  `contract_on`, `price_cents`, `rationale`,
  `calculated_edge`) retain their meaning, and `calculated_edge` continues to report the
  gross figure so `tests/test_mcp_server.py:72` holds unchanged.

## Capabilities

### New Capabilities
- `market-edge-detection`: Comparing model win probabilities against prediction-market
  contract prices to determine whether a tradeable, cost-adjusted edge exists, and
  producing an auditable trade-or-abstain decision. Nothing under `openspec/specs/`
  covers the trading side today — the six existing capabilities all describe the
  ingestion pipeline — so this is the first spec for the decision layer.

### Modified Capabilities

None. No existing spec's requirements change. The six current capabilities
(`data-ingestion`, `database-storage`, `elo-rating-engine`, `feature-engineering`,
`name-normalization`, `pipeline-orchestration`) all describe ingestion and rating
behaviour upstream of this decision, and none of them constrain how edge is computed.

## Impact

**Code**

- `src/tools/historical_analysis.py` — `HistoricalAnalysis.get_tennis_edge` rewritten;
  module gains a fee helper and two named constants. Primary site of the change.
- `src/mcp_server.py` — the `get_tennis_edge` tool signature gains the minimum-edge
  parameter and its docstring is extended. FastMCP derives the tool schema from the
  signature, so the parameter reaches clients automatically.
- `tests/test_mcp_server.py` — existing `test_get_tennis_edge_tool` must keep passing
  unmodified; new cases added alongside it.

**Not touched**

- `src/inference.py` — probabilities are consumed as-is. This change does not alter how
  they are produced, only what is done with them.
- `src/kalshi_client.py` — no execution path changes. `dry_run=True` remains the default
  and this change neither widens nor narrows live-trade access.
- `src/calibration.py` — untouched. Feeding calibration back into probability is the
  separate favorite-longshot-bias change noted in research.

**Payload consumers**

Any client reading `trade_recommendation` sees a new `decision` field and must handle
`NO_TRADE`. `src/query_mcp.py` renders tool output as text and needs no change to remain
correct, though GitHub issue #3's presentation layer should render a declined trade
distinctly from an actionable one when it is built.

**Dependencies**

None added. The arithmetic uses `math` from the standard library.

**Risk**

This is the money path. The change makes the tool strictly more conservative — it can
only ever decline trades it previously recommended, never the reverse — so the failure
mode of a bug here is a missed opportunity rather than an unintended position.
