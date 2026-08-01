## Context

`HistoricalAnalysis.get_tennis_edge` sits at the boundary between prediction and
execution. It takes a model probability from `TennisInferenceEngine`, compares it to a
market price supplied by the caller, and returns a recommendation that an LLM
orchestrator acts on — potentially by calling `place_stink_bids`, which reaches
`KalshiClient`.

Its current shape branches on `prob_a > implied_a` and computes a *different quantity* in
each branch. Because `prob_b = 1 - prob_a` and `implied_b = 1 - implied_a`, the else
branch's `prob_b - implied_b` expands to `implied_a - prob_a` — the exact negation of the
if branch. The function therefore returns `abs(prob_a - implied_a)` regardless of input,
and no argument can produce a declining answer.

The constraint that shapes this design: the edge path must keep working with no trained
model and no dataset on disk. `TennisInferenceEngine` degrades to an ELO logistic with
both unknown players at 1500, and the whole test suite depends on that fallback. Nothing
here may introduce a hard dependency on `models/` or `data/`.

## System Architecture Diagram

```mermaid
flowchart TD
    A[MCP tool get_tennis_edge] --> B[HistoricalAnalysis.get_tennis_edge]
    B --> C[TennisInferenceEngine.predict_match_probability]
    C -->|prob_a, prob_b| D[Compute signed edges for both sides]

    D --> E["edge_yes = prob_a - implied_a"]
    D --> F["edge_no = prob_b - implied_b"]

    E --> G{Select greater edge}
    F --> G

    G -->|selected side + entry price| H[estimate_fee_cents]
    H -->|fee| I["net_edge = gross_edge - fee/100"]

    I --> J{net_edge >= minimum?}
    J -->|yes| K[action = TRADE]
    J -->|no| L[action = NO_TRADE + reason]

    K --> M[Assemble payload: derivation + rationale]
    L --> M
    M --> N[JSON to orchestrator]

    N -.->|only when TRADE| O[place_stink_bids -> KalshiClient]
    O -.->|dry_run=True default| P[Simulated fill]
```

## Goals / Non-Goals

**Goals:**

- Make abstention representable. The function must be able to answer "stay out".
- Decide on net edge, after an estimated exchange fee, not on gross disagreement.
- Put a materiality floor between a rating's noise and a trade instruction.
- Make every decision auditable from its own payload, without re-running it.
- Correct the rationale so an LLM reading prose gets the same answer as one reading the
  structured fields.
- Keep the existing payload contract intact so `tests/test_mcp_server.py:72-74` passes
  unmodified.

**Non-Goals:**

- Bid-ask spread and slippage. The tool receives a single price and has no view of the
  book. Modelling the spread needs a quote-fetching change in `KalshiClient` and belongs
  to a separate change.
- Favorite-longshot bias correction. `check_favorite_longshot_bias()` exists and feeds
  nothing; wiring calibration into probability adjustment is the natural next change and
  is deliberately excluded here.
- Position sizing. Kelly or otherwise, sizing belongs to the execution capability once a
  trustworthy net edge exists.
- Changing how probabilities are produced. `src/inference.py` is untouched.
- Any widening of live-trade access. `dry_run=True` stays the default.

## Decisions

**Compute both sides, then select — rather than branch and compute.**
The defect is structural, not a typo: computing a different expression per branch is what
makes the "neither side qualifies" state unrepresentable. Calculating `edge_yes` and
`edge_no` as parallel signed quantities and selecting the larger costs one extra
subtraction and makes every subsequent requirement expressible. *Alternative considered:*
keep the branch and add a threshold check inside each arm. Rejected — it duplicates the
threshold logic across two paths and preserves the shape that caused the bug.

**Decide on net edge, with fees estimated from the entry price of the side actually
bought.** A NO recommendation buys at `100 - market_yes_price_cents`, and since the fee
curve peaks at the midpoint and tapers toward the tails, using the wrong price
materially misprices the fee near either extreme. *Alternative considered:* a flat
per-contract fee. Rejected — it is wrong in the tails, which is exactly where
favorite-longshot opportunities are expected to appear, making it wrong precisely where
the project's thesis operates.

**Fee coefficient as a named, overridable parameter rather than a literal.**
The coefficient is an unverified assumption (see research.md) that this environment
cannot confirm against Kalshi's published schedule. Naming it and echoing the resulting
fee in the payload makes a wrong value cheap to correct and visible at the point of
decision. *Alternative considered:* environment variable or config file. Rejected — a
trading parameter that does not appear in the payload justifying the trade is not
auditable.

**Threshold in percentage points, defaulting conservatively.**
Percentage points match how the existing payload formats edges (`"10.00%"`), so the
argument and the output speak the same units. The default is conservative because the
safe outcome should be what happens when nobody passes an argument — the same principle
already applied by `dry_run=True` in `KalshiClient`. *Alternative considered:* deriving
the floor from model calibration. Rejected for now: it requires `data/trades/*.parquet`,
which does not exist, and it would couple this change to the bias-correction work.

**`NO_TRADE` as a decision value, not an exception.**
Abstaining is a successful evaluation with an answer. Raising would force every caller
into try/except for the *normal* case of a fairly priced market, and would lose the
derivation that justifies staying out. *Alternative considered:* returning `None` or an
empty recommendation. Rejected — it discards the arithmetic and gives an orchestrator
nothing to explain.

**Additive payload change, preserving `calculated_edge` as the gross figure.**
`tests/test_mcp_server.py:72` pins `calculated_edge == "10.00%"` at a 40c price. Keeping
that field as gross edge means the existing contract holds and the test needs no edit,
which is exactly the regression signal wanted while restructuring the money path.
*Alternative considered:* redefining `calculated_edge` as net. Rejected — it silently
changes the meaning of a field consumers already read.

## Risks / Trade-offs

- **The fee coefficient default may be wrong** → It is an unverified assumption. Mitigation:
  named constant, caller-overridable, fee echoed in every payload, and flagged in
  research.md as requiring confirmation before live execution. A wrong coefficient
  changes the threshold's strictness, not the correctness of the structure.

- **The 2.0-point default floor is a judgement call, not a backtested figure** →
  Mitigation: documented as a placeholder in research.md, configurable per call, and
  conservative in the direction that costs opportunity rather than money. Revisit once
  calibration data exists.

- **The tool becomes strictly more conservative, so trades previously recommended will now
  be declined** → This is the intent, but anyone comparing behaviour against historical
  output will see fewer recommendations. Mitigation: every declined trade reports the
  gross edge, fee, net edge, and threshold that produced the decision, so the change in
  behaviour is explainable case by case rather than mysterious.

- **A client that regexes the `rationale` string breaks when the sentence changes** →
  Listed as an unverified assumption. Mitigation: grep `src/query_mcp.py` and the
  notebooks during implementation; the structured fields exist precisely so prose does
  not have to be parsed.

- **`NO_TRADE` payloads reaching a consumer that assumes actionability** → Marked
  **BREAKING** in the proposal. Mitigation: the decision field is explicit and required;
  issue #3's presentation layer should render declined trades distinctly when built.

- **Floating-point comparison at the threshold boundary** → An edge landing exactly on the
  minimum is decided by a float comparison. Mitigation: specify the boundary as
  inclusive (`>=`) and cover it directly in the test plan so the behaviour is pinned
  rather than incidental.

## Migration Plan

Single-commit change, no data migration, no persisted state involved. Deployment is
whatever ships `src/`.

Rollback is `git revert` of the one commit — nothing is written to disk, no schema
changes, and no artifact is regenerated. The MCP tool signature gains an optional
parameter, so a client calling it with the old argument list continues to work against
the new code.

Sequencing note: land after issue #1's date-offset work, already committed, so that
regressions in the edge path are attributable to this change alone.

## Open Questions

- What is the current Kalshi fee coefficient and formula? Blocking for live execution,
  not for implementation — the structure is correct regardless of the constant's value.
- Should the minimum-edge parameter be exposed on the MCP tool signature, or fixed
  server-side? Exposing it lets an orchestrator lower the bar on its own initiative,
  which is a control question as much as a technical one. Default assumption for
  implementation: expose it, since the value is echoed in the payload and therefore
  auditable.
- Once favorite-longshot bias correction lands, does the minimum edge stay a flat floor
  or become price-dependent? Bias is not uniform across the price range, so a flat floor
  may be the wrong shape. Out of scope here; worth revisiting with that change.
