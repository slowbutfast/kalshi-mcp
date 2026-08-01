## Source material

**2026-08-01 — repository owner (@slowbutfast), working session**

On the direction of the work, verbatim:

> "Alright. So can we start working on a new feature now that the project's ready to go?"

> "else can we work on?"

Selected option, verbatim from the presented choice:

> "Harden get_tennis_edge (Recommended) — Add a real no-trade path so edge can be
> negative and the tool abstains, thread a minimum-edge threshold plus Kalshi fee/spread
> cost through the EV calc, and fix the mislabeled NO-side rationale. This is the money
> path and it currently recommends a trade on every input. Fully testable offline with a
> stubbed inference engine."

On scope of this artifact set, verbatim:

> "You just make sure any corresponding open spec changes are completely filled and
> ready to go for other agents, but not handle the implementation yourself. right now."

Standing project constraints that bound this change, from `.claude/CLAUDE.md`
(checked into the repository):

> "Do not use or output any emojis, graphics, or pictorial icons under any circumstances."

> "Keep all player profiles, ELO summaries, market evaluations, and trade
> recommendations strictly text-based, structured, and professional."

### Raised but not acted on

- **Favorite-longshot bias correction.** `CONTEXT.md` and `README.md` both name
  exploiting favorite-longshot bias as the project thesis, and
  `CalibrationEngine.check_favorite_longshot_bias()` already exists, but its output
  feeds into nothing. Adjusting raw model probabilities using the calibration curve
  before edge is computed is a separate, larger change with its own validation
  story. Deliberately excluded here so that this change stays a pure
  correctness-and-guardrails fix on arithmetic that is already wrong.

- **Simulated data leaking into trade narratives.** `src/scraper.py` generates
  `get_mid_tournament_stats` and `get_mock_h2h_record` from `random.seed(name)`, and
  `ATPDataset.get_player_stats` splices those into the same payload as real ELO with
  nothing marking which is which. Real problem, different capability
  (`get_player_stats`, not `get_tennis_edge`). Not addressed here.

- **Kelly or any position sizing.** `place_stink_bids` takes a fixed `quantity`.
  Sizing off the net edge is a natural follow-on once a trustworthy net edge exists,
  but it belongs to the execution capability.

- **Bid-ask spread as distinct from fees.** The tool receives a single
  `market_yes_price_cents`, so it has no view of the book. Modelling the spread
  requires a quote-fetching change to `KalshiClient.get_market_price`. This change
  accounts for fees only and names the spread as an explicit non-goal.

## Glossary

| Term | Means | Does NOT mean |
| :--- | :--- | :--- |
| Edge | Signed difference between the model's probability for a side and that side's market-implied probability, before costs | The profit of the trade; the absolute deviation; a quantity that is always non-negative |
| Gross edge | Edge before exchange fees are deducted | Edge after fees; the tradeable signal |
| Net edge | Gross edge minus the estimated per-contract fee, expressed in probability units | Realised profit; edge after slippage or spread, neither of which is modelled here |
| Side | Which contract is bought, `YES` or `NO`, always relative to Player A's market | Which player is expected to win |
| Contract on | The player whose market the contract references, always Player A under the existing payload convention | The player the position backs. A `NO` contract on Player A is a position backing Player B |
| Backed player | The player this position profits from winning | `contract_on`; the two differ on every `NO` recommendation |
| No-trade | A returned evaluation whose action is `NO_TRADE`, carrying a reason | An error, an exception, or an empty response |
| Minimum edge | Net edge floor, in percentage points, below which the tool abstains | A confidence interval, a p-value, or a risk limit |
| Fee coefficient | Multiplier in the exchange's per-contract fee formula | A flat per-trade commission; a percentage of notional |
| Implied probability | `price_cents / 100` for the YES side, `1 - that` for NO | A de-vigged or normalised probability |

## External research

| Source | What it establishes | Licence | Accessed |
| :--- | :--- | :--- | :--- |
| Kalshi help center, "Fees" article | Fee is charged on the contract's expected earnings — corroborates the `P * (1 - P)` shape (peak at midpoint, taper at tails); does not publish the coefficient | N/A (reference only, no code) | 2026-08-01 |
| Kalshi published fee schedule (PDF) | Per-contract trading fee formula and coefficient | N/A (reference only, no code) | NOT ACCESSED — HTTP 429 from this sandbox; see Unverified assumptions |

Failed lookups, recorded so they are not re-run blind from this environment:

- `raw.githubusercontent.com` returns HTTP 404 for every path from this sandbox while
  `github.com` and `pypi.org` return 200. Any research step requiring a raw file fetch
  must run elsewhere.
- `https://kalshi.com/docs/kalshi-fee-schedule.pdf` returns HTTP 429 (rate-limited) on
  2026-08-01, retried after a 45s delay, still 429. The official schedule is behind
  aggressive rate limiting from this sandbox; `docs.kalshi.com` and `help.kalshi.com`
  are reachable but do not publish the coefficient (see the corroborated-shape note in
  "Verified facts"). Confirming the coefficient requires fetching the PDF elsewhere.

## Candidate tech

| Option | Decision | Reason | Date |
| :--- | :--- | :--- | :--- |
| Plain `math.ceil` in the existing module | Adopted | Fee arithmetic is three lines. A dependency would be pure overhead, and `src/` currently has no numeric helper module to host it | 2026-08-01 |
| New `src/fees.py` module | Rejected | Only one caller today. Extract when a second consumer (sizing, backtest) appears, not before | 2026-08-01 |
| `scipy` / `numpy` for the arithmetic | Rejected | `numpy` is already a dependency but adds nothing here; the calculation is scalar | 2026-08-01 |
| Config file or env var for the fee coefficient | Rejected | Trading parameters passed as explicit arguments are auditable at the call site. An env var makes the number invisible in the payload that justifies a trade | 2026-08-01 |

## Patterns adopted

- **Evaluate every side, then select** rather than branching on a comparison and
  computing a different quantity in each branch. The current defect is a direct
  consequence of the latter shape: the two branches compute algebraically identical
  magnitudes, which is why no input can ever produce a negative edge. Computing
  `edge_yes` and `edge_no` as parallel signed quantities and selecting the larger makes
  the "neither side qualifies" case representable. Lands in
  `HistoricalAnalysis.get_tennis_edge`.

- **Threshold at the decision boundary, not at the caller.** The tool returns a decision
  (`TRADE` / `NO_TRADE`) with the threshold that produced it echoed in the payload,
  rather than returning a bare number for an LLM orchestrator to interpret. Consistent
  with `KalshiClient`'s existing `dry_run=True` default: the safe outcome is the one
  that happens when nobody passes an argument.

- **Float noise at the boundary is absorbed by a named tolerance, not by luck.** During
  TDD the "net edge exactly at the minimum" case failed: `0.5 - 0.46` evaluates to
  `0.03999999999999998` in IEEE doubles, so a strict `>=` against the minimum declined a
  trade the spec says should clear. The implementation compares `net_edge >= minimum -
  MINIMUM_EDGE_TOLERANCE` with `MINIMUM_EDGE_TOLERANCE = 1e-9` probability units
  (0.0000001 percentage points), making the inclusive boundary deterministic instead of
  dependent on which way a subtraction rounds. This is the mechanism behind the
  architecture's "inclusive comparison at the boundary" risk note; the tests pin it at
  46c where the exact-arithmetic net edge is exactly 2.00%.

## Verified facts

| Claim | Value | How verified | Date | Volatility |
| :--- | :--- | :--- | :--- | :--- |
| `get_tennis_edge` returns a trade recommendation for every input, including a zero edge | At `market_yes_price_cents=50` against a 50% model probability it returns `edge: 0.00%`, `side: NO` | Executed the method against the live controller with an empty `player_states`, printing the parsed payload at 50c, 70c, 51c | 2026-08-01 | stable until changed |
| The two branches compute the same magnitude | `else` branch yields `prob_b - implied_b`, which expands to `implied_a - prob_a`; the `if` branch yields `prob_a - implied_a` | Read `src/tools/historical_analysis.py:29-38` and confirmed algebraically; corroborated by the run above producing non-negative edge at all three prices | 2026-08-01 | stable until changed |
| The `NO`-side rationale misattributes probabilities | At 70c it emits "Novak Djokovic's win probability at 50.00%, which exceeds the prediction market's implied probability of 30.00%" — 30% is the opponent's implied figure, Djokovic's is 70% | Same execution run; compared emitted string against `market_implied_probabilities` in the same payload | 2026-08-01 | stable until changed |
| `recommended_player` is hardcoded to Player A on both branches | `src/tools/historical_analysis.py:37` assigns `player_a` in the `NO` branch | Read the source | 2026-08-01 | stable until changed |
| No fee, cost, or threshold term exists anywhere in the edge path | No occurrence of fee/cost/threshold/minimum in `src/tools/historical_analysis.py` | Read the full file | 2026-08-01 | stable until changed |
| The existing test pins the current output contract | `tests/test_mcp_server.py:72-74` asserts `calculated_edge == "10.00%"`, `side == "YES"`, `contract_on == "Roger Federer"` at a 40c price with both players at default 1500 ELO | Read the test | 2026-08-01 | stable until changed |
| The edge path runs without any trained model or dataset | With `models/` absent, `TennisInferenceEngine` falls back to the ELO logistic and both unknown players resolve to 1500, giving `prob_a = 0.5` | The execution run above completed with `models/` not present on disk | 2026-08-01 | stable |
| `KalshiClient` defaults to non-executing | `__init__(..., use_demo=True, dry_run=True)` | Read `src/kalshi_client.py:9` | 2026-08-01 | stable |
| `get_tennis_edge` is exposed as an MCP tool and registers | One of 4 registered tools alongside `get_calibration`, `get_player_stats`, `place_stink_bids` | Loaded `src.mcp_server` and enumerated `mcp.list_tools()` | 2026-08-01 | stable |
| No consumer parses the `rationale` string | `grep -r rationale src/query_mcp.py notebooks/` matches only the definition site in `src/tools/historical_analysis.py`; `src/query_mcp.py` forwards tool output verbatim to the LLM orchestrator | Grep during implementation; resolves the previous "Unverified assumptions" entry below | 2026-08-01 | stable until a consumer is added |
| The fee formula's shape is corroborated by Kalshi's own documentation | Kalshi help center, "Fees" (2026-04-19): "Kalshi makes money by charging a transaction fee on the expected earnings on the contract" — expected earnings for a contract at price P are proportional to `P * (1 - P)`, which peaks at the midpoint and tapers toward both tails | Fetched `https://help.kalshi.com/en/articles/13823805-fees` | 2026-08-01 | stable; the coefficient itself remains unverified (see below) |
| `KalshiClient` defaults to non-executing and this change does not widen execution | `__init__(..., use_demo=True, dry_run=True)` at `src/kalshi_client.py:9` and the `engines.py` singleton constructs `KalshiClient(dry_run=True)`; `get_tennis_edge` never calls execution — only `place_stink_bids` reaches `KalshiClient`, and it is unchanged | Read `src/kalshi_client.py` and `src/engines.py` during close-out | 2026-08-01 | stable |

## Unverified assumptions

- **The Kalshi fee formula is `ceil(coefficient * contracts * P * (1 - P))` with a
  coefficient of `0.07`, where `P` is the contract price in dollars.** Believed from
  prior knowledge; NOT confirmed against the current published schedule, because this
  environment cannot reach the fee-schedule PDF (`kalshi.com` rate-limits it with HTTP
  429 — see "Failed lookups"). The formula's *shape* (cost peaking at the 50c midpoint,
  tapering toward both tails) IS corroborated by Kalshi's own help-center description of
  a fee on the contract's expected earnings; the coefficient is a single named constant
  (`KALSHI_FEE_COEFFICIENT`). Cost to verify: one page load against Kalshi's fee
  schedule, from outside this sandbox. **The implementer MUST confirm the coefficient
  before any live execution.** The change treats it as a caller-overridable parameter
  precisely so a wrong default is cheap to correct and visible in the returned payload.

- **A 2.0 percentage-point minimum net edge is an appropriate default floor.** Chosen as
  a round number comfortably above the noise in a rating-derived probability, not
  derived from a backtest. Cost to verify: a calibration study over historical trades,
  which requires `data/trades/*.parquet` that does not currently exist. Until then the
  number is a deliberately conservative placeholder, configurable per call.

## Superseded claims

- **Believed initially:** the defect was that `edge` could be negative and was being
  reported as positive. **Wrong because:** the `else` branch does not mishandle a sign;
  it computes the opposite side's edge, which is genuinely positive whenever the model
  disagrees with the market. **Replaced by:** the accurate statement that in a binary
  market *any* disagreement puts nominal value on exactly one side, so a raw
  model-versus-market comparison can never abstain. The missing pieces are a cost term
  and a materiality threshold, not a sign fix. This distinction drives the whole design:
  the fix is economic, not arithmetic.

## Links out

- `CONTEXT.md` — project vocabulary. "Edge" and "Market Contract" are defined there and
  this change's glossary refines "Edge" without contradicting it.
- `docs/TENNIS_ARCHITECTURE.md` — system layering, prediction through execution.
- `docs/TENNIS_MODEL_TRAINING.md` — how the probabilities feeding this path are produced.
- GitHub issues #1, #2, #3 — open work on the pipeline and MCP presentation layers; none
  overlap this change.
