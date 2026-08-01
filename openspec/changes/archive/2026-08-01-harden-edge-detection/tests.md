## Automated Tests

All commands run from the repository root with the project virtualenv. `PYTHONPATH=.` is
required — `src` is imported as a package and there is no installed distribution.

- `PYTHONPATH=. ./venv/bin/python -m unittest discover tests`: full suite. Baseline before
  this change is 26 tests with a single known failure, `test_carlos_alcaraz_stats`, which
  requires `models/player_states.pkl` and is unrelated to the edge path. That failure
  must remain the only one; any additional failure is a regression from this change.

- `PYTHONPATH=. ./venv/bin/python -m unittest tests.test_mcp_server`: the existing
  `test_get_tennis_edge_tool` must pass **unmodified**. It pins the payload contract at a
  40c price with both players at default ratings: `calculated_edge == "10.00%"`, side
  `YES`, `contract_on == "Roger Federer"`. This is the primary regression signal while
  restructuring; if it needs editing to pass, the payload contract was broken and the
  change has overreached.

- Side selection: verifies that a model probability above the implied price selects YES,
  below selects NO, and that the two signed edges are exact negations of each other.
  Covers the case that motivated the change — a model/market agreement must not select a
  side on the strength of a zero edge.

- Abstention paths: verifies `NO_TRADE` for each distinct reason the spec requires —
  exact agreement between model and market, gross edge smaller than the fee, and net edge
  positive but under the configured minimum — and that each carries a reason
  distinguishing it from the others. Verifies `NO_TRADE` is returned as a normal result
  and does not raise.

- Threshold boundary: verifies a net edge landing exactly on the configured minimum
  resolves as `TRADE`, pinning the inclusive comparison called out as a risk in the
  architecture rather than leaving it to float incidentals. Verifies raising the minimum
  above a given net edge flips the decision to `NO_TRADE` and lowering it flips back.

- Fee estimation: verifies the estimate is computed from the entry price of the side
  actually recommended — a NO selection at a YES price of 80c must be priced against 20c
  — that the estimate at 50c exceeds the estimates at 10c and 90c, that a fractional
  cent rounds up, and that a caller-supplied coefficient overrides the default and moves
  the net edge accordingly.

- Derivation reporting: verifies gross edge, estimated fee, net edge, and the minimum
  applied are all present for both `TRADE` and `NO_TRADE` outcomes, and that the reported
  minimum reflects a caller override rather than always the default.

- Rationale attribution: verifies that on a NO recommendation the probability attributed
  to each player is that player's own figure — the specific regression is the 70c case
  emitting "Player A's win probability at 50.00% ... implied probability of 30.00%" when
  Player A's implied figure is 70% — and that the rationale identifies the backed player
  as distinct from the referenced market. Verifies the rationale for a declined trade
  explains the abstention rather than describing a trade.

- Output constraints: verifies every returned payload parses as JSON for both decisions,
  and that no emoji, graphic, or pictorial icon appears in any emitted string, per the
  project constraint in `.claude/CLAUDE.md`.

- Cold-environment behaviour: verifies a complete evaluation with no trained model and no
  player states, exercising the ELO fallback. Tests must isolate themselves from any
  artifacts present in the workspace by stubbing the inference engine's `model` and
  `player_states` and restoring them afterwards, the pattern already established in
  `tests/test_mcp_server.py:44-51` and `:75-77`.

## Manual Verification

- **Declined trade through the live MCP server**:
  - **WHEN** the server is started via `.mcp.json` and `get_tennis_edge` is called with two
    unknown players and `market_yes_price_cents` of 50
  - **THEN** the response is valid JSON with a decision of `NO_TRADE`, a reason naming the
    absence of an exploitable disagreement, and a populated derivation showing 0.00%
    gross edge; no side is presented as actionable

- **Fee-driven abstention visible in the derivation**:
  - **WHEN** `get_tennis_edge` is called at a price producing a gross edge of roughly one
    percentage point
  - **THEN** the payload shows a positive gross edge, a non-zero estimated fee, a net edge
    at or below zero, and a decision of `NO_TRADE` attributing the outcome to fees

- **Caller override reaching the tool schema**:
  - **WHEN** the MCP client inspects the `get_tennis_edge` tool definition after the change
  - **THEN** the minimum-edge parameter appears in the auto-generated schema with its
    default, and supplying it alters both the decision and the minimum reported in the
    payload

- **Rationale reads correctly for a NO recommendation**:
  - **WHEN** `get_tennis_edge` is called with a 70c price against two unknown players
  - **THEN** the rationale names Player B as the backed player, attributes 50.00% to
    Player B rather than Player A, and states that the NO contract references Player A's
    market while the position profits from Player B winning

- **Terminal presentation stays clean**:
  - **WHEN** the result of a declined trade is rendered through `src/query_mcp.py`
  - **THEN** the abstention and its reason are legible as structured text with no emojis,
    graphics, or pictorial icons in the output
