# market-edge-detection Specification

## Purpose
Compare model-derived win probabilities against prediction-market contract prices to
determine whether a tradeable edge exists after costs, and return an auditable
trade-or-abstain decision. Owns the boundary between prediction and execution: it is the
last component that can decline before capital is committed.

## ADDED Requirements

### Requirement: Evaluate both contract sides
The system SHALL compute a signed edge for both the YES and NO contract and select the
side with the greater edge, rather than deriving a single magnitude from a comparison.

Edge for a side SHALL be that side's model probability minus that side's market-implied
probability. Implied probability SHALL be `market_yes_price_cents / 100` for YES and its
complement for NO.

#### Scenario: Model favours Player A above the market price
- **WHEN** the model gives Player A 60% and the YES contract is priced at 40 cents
- **THEN** the YES edge is +20.00% and the NO edge is -20.00%
- **AND** the system selects the YES side

#### Scenario: Model favours Player B above the market price
- **WHEN** the model gives Player A 40% and the YES contract is priced at 60 cents
- **THEN** the NO edge is +20.00% and the YES edge is -20.00%
- **AND** the system selects the NO side

#### Scenario: Both sides carry the same edge
- **WHEN** the model probability equals the market-implied probability exactly
- **THEN** both sides carry an edge of 0.00%
- **AND** the system selects a side deterministically without error

### Requirement: Decline trades that do not clear the minimum net edge
The system SHALL return a decision of `NO_TRADE` whenever the selected side's net edge is
below the configured minimum, and `TRADE` only when the net edge meets or exceeds it.

A `NO_TRADE` decision SHALL carry a machine-readable reason distinguishing at minimum:
no disagreement between model and market; disagreement that does not survive fees; and
disagreement above zero after fees but below the configured minimum.

A `NO_TRADE` decision SHALL NOT be an error, an exception, or an empty response. It is a
successful evaluation whose answer is to stay out.

On a `NO_TRADE` the fields describing a position — side, referenced market, and entry
price — SHALL all be null rather than partly populated, since no position is
recommended. The side that was evaluated SHALL remain visible in the reported
derivation.

#### Scenario: Market and model agree exactly
- **WHEN** the model gives Player A 50% and the YES contract is priced at 50 cents
- **THEN** the decision is `NO_TRADE`
- **AND** the reason identifies that no exploitable disagreement exists
- **AND** no side is recommended for execution

#### Scenario: Edge is real but immaterial
- **WHEN** the selected side's net edge is 1.00% and the configured minimum is 2.00%
- **THEN** the decision is `NO_TRADE`
- **AND** the reason identifies the net edge as below the configured minimum
- **AND** the payload still reports the gross edge, fee, and net edge that produced the decision

#### Scenario: Edge is consumed entirely by fees
- **WHEN** the gross edge is smaller than the estimated per-contract fee
- **THEN** the net edge is negative
- **AND** the decision is `NO_TRADE`
- **AND** the reason identifies fees as the cause

#### Scenario: Edge clears the minimum
- **WHEN** the selected side's net edge is 8.00% and the configured minimum is 2.00%
- **THEN** the decision is `TRADE`
- **AND** the recommended side, backed player, and entry price are populated

### Requirement: Account for exchange fees before deciding
The system SHALL deduct an estimated per-contract exchange fee from the gross edge and
SHALL base the trade-or-abstain decision on the resulting net edge.

The fee estimate SHALL be a function of the entry price of the side being recommended,
SHALL round up to whole cents as the exchange does, and SHALL be driven by a named
coefficient that callers can override rather than a literal embedded in the calculation.

The entry price used for the fee SHALL be the price of the contract actually being
bought: `market_yes_price_cents` for a YES recommendation, and its complement for a NO
recommendation.

The coefficient override SHALL be available to in-process callers of the evaluation
method. It SHALL NOT be exposed on the MCP tool surface: an orchestrator able to lower
its own assumed cost of trading could manufacture a qualifying edge, which is a wider
grant than the minimum-edge override and is deliberately withheld.

#### Scenario: Fee is computed against the NO entry price
- **WHEN** the YES contract is priced at 80 cents and the system selects the NO side
- **THEN** the fee is estimated against an entry price of 20 cents, not 80 cents

#### Scenario: Fee is highest near the midpoint
- **WHEN** fees are estimated for entry prices of 10, 50, and 90 cents at a fixed coefficient
- **THEN** the estimate at 50 cents is greater than the estimates at both 10 and 90 cents

#### Scenario: Fee rounds up to whole cents
- **WHEN** the computed fee for a contract falls between two whole cents
- **THEN** the estimate is the higher whole cent

#### Scenario: Caller overrides the coefficient
- **WHEN** a caller supplies a fee coefficient different from the default
- **THEN** the supplied coefficient is used and the resulting fee is reflected in the net edge

### Requirement: Expose a caller-configurable minimum edge
The system SHALL accept a minimum net edge, expressed in percentage points, as a
parameter of the edge evaluation, and SHALL apply a conservative default when the caller
supplies none.

The minimum in force SHALL appear in the returned payload so that a decision can be
audited without knowing the caller's arguments.

#### Scenario: Default applies when unspecified
- **WHEN** an edge evaluation is requested without a minimum edge argument
- **THEN** the documented default minimum is applied
- **AND** the payload reports the minimum that was used

#### Scenario: Caller raises the bar
- **WHEN** a caller specifies a minimum edge of 10.00% and the net edge is 8.00%
- **THEN** the decision is `NO_TRADE`
- **AND** the payload reports 10.00% as the minimum in force

#### Scenario: Caller lowers the bar
- **WHEN** a caller specifies a minimum edge of 0.50% and the net edge is 1.00%
- **THEN** the decision is `TRADE`

### Requirement: Report the derivation behind every decision
The system SHALL include the gross edge, the estimated per-contract fee, the net edge,
and the minimum edge applied in every returned evaluation, for both `TRADE` and
`NO_TRADE` outcomes.

The system SHALL continue to report model probabilities and market-implied probabilities
for both players.

#### Scenario: Declined trade still shows its arithmetic
- **WHEN** the decision is `NO_TRADE`
- **THEN** gross edge, estimated fee, net edge, and minimum applied are all present in the payload

#### Scenario: Accepted trade shows its arithmetic
- **WHEN** the decision is `TRADE`
- **THEN** gross edge, estimated fee, net edge, and minimum applied are all present in the payload

### Requirement: State the trade rationale without misattribution
The system SHALL produce a rationale in which every probability quoted belongs to the
player named alongside it.

Where a recommendation is a NO contract, the rationale SHALL make explicit that the
position profits from the opposing player winning, distinguishing the player the
contract references from the player the position backs.

The rationale SHALL be plain structured text containing no emojis, graphics, or
pictorial icons, per the project's standing output constraints.

#### Scenario: NO recommendation names the backed player correctly
- **WHEN** the model gives Player A 50%, the YES contract is priced at 70 cents, and the system recommends NO
- **THEN** the rationale attributes 50% to Player B, not to Player A
- **AND** the rationale states that the position backs Player B despite referencing Player A's market

#### Scenario: YES recommendation attributes probabilities to Player A
- **WHEN** the system recommends YES on Player A
- **THEN** every probability in the rationale that is attributed to Player A is Player A's figure

#### Scenario: Declined trade explains itself
- **WHEN** the decision is `NO_TRADE`
- **THEN** the rationale states why no position is recommended rather than describing a trade

### Requirement: Preserve the established payload contract
The system SHALL continue to return `players`, `surface`, `model_probabilities`,
`market_implied_probabilities`, `calculated_edge`, and `trade_recommendation` at their
existing positions in the payload.

`calculated_edge` SHALL report the gross edge of the selected side, preserving its
current meaning and formatting.

`trade_recommendation` SHALL gain a decision field, and its `side`, `contract_on`, and
`price_cents` fields SHALL retain their current semantics, with `contract_on` continuing
to reference Player A's market.

#### Scenario: Existing consumer contract holds
- **WHEN** both players sit at default ratings and the YES contract is priced at 40 cents
- **THEN** `calculated_edge` is "10.00%"
- **AND** the recommended side is YES
- **AND** `contract_on` is Player A

#### Scenario: Output remains valid JSON
- **WHEN** any edge evaluation completes, whether `TRADE` or `NO_TRADE`
- **THEN** the returned string parses as JSON

### Requirement: Evaluate edges without a trained model present
The system SHALL produce a complete edge evaluation when no trained XGBoost model or
player-state file is available, relying on the inference engine's ELO baseline.

#### Scenario: Cold environment with no artifacts on disk
- **WHEN** an edge evaluation runs with no trained model and no player states available
- **THEN** the evaluation completes and returns a decision rather than raising
