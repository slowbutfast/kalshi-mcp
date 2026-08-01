import unittest
import json
from src.engines import get_inference_engine
from src.tools.historical_analysis import HistoricalAnalysis

# Ranges that cover the common emoji, pictograph, dingbat, and arrow blocks.
# The project constraint in `.claude/CLAUDE.md` forbids emojis, graphics, and
# pictorial icons in any emitted string.
_PICTOGRAPH_RANGES = (
    (0x1F000, 0x1FAFF),  # supplemental symbols and pictographs (emoji)
    (0x2600, 0x27BF),    # misc symbols + dingbats
    (0x2190, 0x21FF),    # arrows
    (0x2B00, 0x2BFF),    # misc symbols and arrows
)


def _is_pictographic(ch):
    code = ord(ch)
    return any(lo <= code <= hi for lo, hi in _PICTOGRAPH_RANGES)


def _iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for value in obj.values():
            yield from _iter_strings(value)
    elif isinstance(obj, (list, tuple)):
        for value in obj:
            yield from _iter_strings(value)


def _parse_pct(s):
    return float(s.strip("%")) / 100.0


class TestMarketEdgeDetection(unittest.TestCase):
    """Controller-level tests for the hardened edge evaluation.

    The tests stub the inference engine's `model` and `player_states` and
    restore them afterwards, following the pattern in
    tests/test_mcp_server.py:44-51 and :75-77, so they never depend on
    artifacts on disk. With empty player states both unknown players default
    to 1500 ELO and the model reports exactly 50/50.
    """

    def setUp(self):
        self.controller = HistoricalAnalysis()
        engine = get_inference_engine()
        self._old_model = engine.model
        self._old_states = engine.player_states
        engine.model = None
        engine.player_states = {}

    def tearDown(self):
        engine = get_inference_engine()
        engine.model = self._old_model
        engine.player_states = self._old_states

    def _evaluate(self, price_cents, **kwargs):
        result = self.controller.get_tennis_edge("Player A", "Player B", price_cents, **kwargs)
        return json.loads(result)

    # --- Evaluate both contract sides (task 1.2) ---

    def test_yes_selected_when_model_sits_above_implied_price(self):
        """Model at 50% against a 40c YES price: the YES side carries the edge."""
        payload = self._evaluate(40)
        rec = payload['trade_recommendation']
        self.assertEqual(rec['decision'], 'TRADE')
        self.assertEqual(rec['side'], 'YES')
        self.assertEqual(payload['calculated_edge'], "10.00%")

    def test_no_selected_when_model_sits_below_implied_price(self):
        """Model at 50% against a 60c YES price: the NO side carries the edge."""
        payload = self._evaluate(60)
        rec = payload['trade_recommendation']
        self.assertEqual(rec['decision'], 'TRADE')
        self.assertEqual(rec['side'], 'NO')
        self.assertEqual(payload['calculated_edge'], "10.00%")

    def test_two_signed_edges_are_exact_negations(self):
        """edge_yes and edge_no must be signed quantities summing to zero."""
        payload = self._evaluate(40)
        edge_yes = _parse_pct(payload['derivation']['edge_yes'])
        edge_no = _parse_pct(payload['derivation']['edge_no'])
        self.assertAlmostEqual(edge_yes + edge_no, 0.0, places=10)
        self.assertGreater(edge_yes, 0.0)
        self.assertLess(edge_no, 0.0)

    def test_model_favours_player_a_scenario(self):
        """Spec scenario: model 60% vs 40c YES -> YES edge +20%, NO edge -20%."""
        engine = get_inference_engine()
        old_model, old_states = engine.model, engine.player_states
        try:
            engine.model = None
            engine.player_states = {
                'Player A': {'elo': 1570.436},
                'Player B': {'elo': 1500.0},
            }
            payload = json.loads(self.controller.get_tennis_edge("Player A", "Player B", 40))
        finally:
            engine.model = old_model
            engine.player_states = old_states
        self.assertEqual(payload['derivation']['edge_yes'], "20.00%")
        self.assertEqual(payload['derivation']['edge_no'], "-20.00%")
        self.assertEqual(payload['trade_recommendation']['side'], 'YES')
        self.assertEqual(payload['calculated_edge'], "20.00%")

    def test_model_favours_player_b_scenario(self):
        """Spec scenario: model 40% vs 60c YES -> NO edge +20%, YES edge -20%."""
        engine = get_inference_engine()
        old_model, old_states = engine.model, engine.player_states
        try:
            engine.model = None
            engine.player_states = {
                'Player A': {'elo': 1429.564},
                'Player B': {'elo': 1500.0},
            }
            payload = json.loads(self.controller.get_tennis_edge("Player A", "Player B", 60))
        finally:
            engine.model = old_model
            engine.player_states = old_states
        self.assertEqual(payload['derivation']['edge_yes'], "-20.00%")
        self.assertEqual(payload['derivation']['edge_no'], "20.00%")
        self.assertEqual(payload['trade_recommendation']['side'], 'NO')
        self.assertEqual(payload['calculated_edge'], "20.00%")

    def test_tie_resolves_deterministically(self):
        """Both edges at zero (50c vs 50%): a side is still selected, without error."""
        payload = self._evaluate(50)
        self.assertEqual(payload['derivation']['edge_yes'], "0.00%")
        self.assertEqual(payload['derivation']['edge_no'], "0.00%")
        self.assertEqual(payload['trade_recommendation']['decision'], 'NO_TRADE')

    # --- Decline trades below the minimum net edge (tasks 1.3, 1.4) ---

    def test_exact_agreement_abstains(self):
        """Model and market agree exactly (50c, 50%): NO_TRADE, no disagreement."""
        payload = self._evaluate(50)
        rec = payload['trade_recommendation']
        self.assertEqual(rec['decision'], 'NO_TRADE')
        self.assertIn('no exploitable disagreement', rec['reason'])
        self.assertIsNone(rec['side'])

    def test_gross_edge_below_fee_abstains(self):
        """Gross edge of 1.00% against a 2 cent fee: NO_TRADE, fees are the cause."""
        payload = self._evaluate(51)
        rec = payload['trade_recommendation']
        self.assertEqual(rec['decision'], 'NO_TRADE')
        self.assertIn('fees', rec['reason'])
        self.assertNotIn('no exploitable disagreement', rec['reason'])
        self.assertNotIn('below configured minimum', rec['reason'])

    def test_net_edge_below_minimum_abstains(self):
        """Net edge of 3.00% against a 4.00% minimum: NO_TRADE, below the minimum."""
        payload = self._evaluate(45, minimum_edge=4.0)
        rec = payload['trade_recommendation']
        self.assertEqual(rec['decision'], 'NO_TRADE')
        self.assertIn('below configured minimum', rec['reason'])
        self.assertNotIn('no exploitable disagreement', rec['reason'])
        self.assertNotIn('fees', rec['reason'])

    def test_no_trade_is_a_normal_return_value(self):
        """A fairly priced market returns NO_TRADE as a result, without raising."""
        result = self.controller.get_tennis_edge("Player A", "Player B", 50)
        payload = json.loads(result)
        self.assertEqual(payload['trade_recommendation']['decision'], 'NO_TRADE')
        self.assertIn('derivation', payload)

    # --- Threshold boundary (task 1.5) ---

    def test_net_edge_exactly_at_minimum_is_trade(self):
        """A net edge landing exactly on the minimum resolves as TRADE (inclusive >=)."""
        # 46c against a 50% model: gross edge 4.00%, fee 2c -> net exactly 2.00%.
        payload = self._evaluate(46, minimum_edge=2.0)
        self.assertEqual(payload['trade_recommendation']['decision'], 'TRADE')

    def test_raising_minimum_flips_to_no_trade(self):
        """Raising the minimum above the net edge flips the decision to NO_TRADE."""
        payload = self._evaluate(46, minimum_edge=2.5)
        self.assertEqual(payload['trade_recommendation']['decision'], 'NO_TRADE')

    def test_lowering_minimum_flips_back_to_trade(self):
        """Lowering the minimum below the net edge flips the decision back to TRADE."""
        payload = self._evaluate(46, minimum_edge=1.5)
        self.assertEqual(payload['trade_recommendation']['decision'], 'TRADE')

    # --- Account for exchange fees (task 1.6) ---

    def test_fee_priced_against_no_entry_price(self):
        """A NO recommendation at an 80c YES price must be priced against 20c."""
        payload = self._evaluate(80)
        rec = payload['trade_recommendation']
        self.assertEqual(rec['decision'], 'TRADE')
        self.assertEqual(rec['side'], 'NO')
        self.assertEqual(rec['price_cents'], 20)
        # estimate_fee_cents(20) is what the derivation must report.
        from src.tools.historical_analysis import estimate_fee_cents
        self.assertEqual(payload['derivation']['estimated_fee_cents'], estimate_fee_cents(20))

    def test_fee_peak_at_midpoint(self):
        """At a fixed coefficient the estimate at 50c exceeds 10c and 90c."""
        from src.tools.historical_analysis import estimate_fee_cents
        fee_10 = estimate_fee_cents(10)
        fee_50 = estimate_fee_cents(50)
        fee_90 = estimate_fee_cents(90)
        self.assertGreater(fee_50, fee_10)
        self.assertGreater(fee_50, fee_90)

    def test_fee_rounds_up_to_whole_cents(self):
        """1.75 cents at 50c rounds up to 2 whole cents, not down."""
        from src.tools.historical_analysis import estimate_fee_cents
        self.assertEqual(estimate_fee_cents(50), 2)
        self.assertNotEqual(estimate_fee_cents(50), 1)

    def test_caller_supplied_coefficient_changes_net_edge(self):
        """A caller-supplied coefficient overrides the default and moves the net edge."""
        payload = self._evaluate(40, fee_coefficient=0.5)
        # gross edge 10.00%, entry 40c, fee = ceil(100 * 0.5 * 0.4 * 0.6) = 12c
        self.assertEqual(payload['derivation']['estimated_fee_cents'], 12)
        self.assertEqual(payload['derivation']['net_edge'], "-2.00%")

    # --- Caller-configurable minimum edge (task 1.7) ---

    def test_default_minimum_applied_when_unspecified(self):
        """Without a minimum_edge argument the documented default is applied."""
        payload = self._evaluate(40)
        self.assertEqual(payload['derivation']['minimum_edge'], "2.00%")

    def test_caller_minimum_override_honoured_and_echoed(self):
        """A caller-supplied minimum is used and echoed in the payload."""
        payload = self._evaluate(40, minimum_edge=10.0)
        self.assertEqual(payload['derivation']['minimum_edge'], "10.00%")
        self.assertEqual(payload['trade_recommendation']['decision'], 'NO_TRADE')

    def test_caller_raises_the_bar(self):
        """Spec scenario: minimum 10.00% vs net edge 8.00% -> NO_TRADE."""
        payload = self._evaluate(40, minimum_edge=10.0)
        self.assertEqual(payload['trade_recommendation']['decision'], 'NO_TRADE')
        self.assertEqual(payload['derivation']['minimum_edge'], "10.00%")

    # --- Report the derivation behind every decision (task 1.8) ---

    def test_derivation_present_on_trade(self):
        """A TRADE decision carries gross edge, fee, net edge, and minimum applied."""
        payload = self._evaluate(40)
        derivation = payload['derivation']
        for key in ('gross_edge', 'estimated_fee_cents', 'net_edge', 'minimum_edge'):
            self.assertIn(key, derivation)
        self.assertEqual(derivation['gross_edge'], "10.00%")
        self.assertEqual(derivation['estimated_fee_cents'], 2)
        self.assertEqual(derivation['net_edge'], "8.00%")
        self.assertEqual(derivation['minimum_edge'], "2.00%")

    def test_derivation_present_on_no_trade(self):
        """A NO_TRADE decision still reports the arithmetic that produced it."""
        payload = self._evaluate(50)
        derivation = payload['derivation']
        for key in ('gross_edge', 'estimated_fee_cents', 'net_edge', 'minimum_edge'):
            self.assertIn(key, derivation)
        self.assertEqual(derivation['gross_edge'], "0.00%")

    # --- Rationale without misattribution (task 1.9) ---

    def test_no_recommendation_attributes_probability_to_player_b(self):
        """The 70c regression: Player A must not be credited with Player B's figures."""
        payload = self._evaluate(70)
        rec = payload['trade_recommendation']
        self.assertEqual(rec['decision'], 'TRADE')
        self.assertEqual(rec['side'], 'NO')
        rationale = rec['rationale']
        # Player B's own model probability and implied probability are quoted.
        self.assertIn("Player B's model win probability", rationale)
        self.assertIn("50.00%", rationale)
        self.assertIn("30.00%", rationale)
        # The old bug credited Player A with a 30.00% implied figure; Player A's
        # implied figure at a 70c price is 70.00%.
        self.assertNotIn("Player A's model win probability", rationale)
        # Backed player is distinct from the referenced market.
        self.assertIn("backs Player B winning", rationale)
        self.assertIn("Player A's market", rationale)

    def test_yes_recommendation_attributes_probability_to_player_a(self):
        """Every probability attributed to Player A in the rationale is Player A's."""
        payload = self._evaluate(40)
        rec = payload['trade_recommendation']
        self.assertEqual(rec['side'], 'YES')
        rationale = rec['rationale']
        self.assertIn("Player A's model win probability", rationale)
        self.assertIn("50.00%", rationale)
        self.assertIn("40.00%", rationale)

    def test_declined_trade_rationale_explains_abstention(self):
        """A NO_TRADE rationale explains the abstention rather than describing a trade."""
        payload = self._evaluate(50)
        rationale = payload['trade_recommendation']['rationale']
        self.assertIn("No position is recommended", rationale)
        self.assertNotIn("exceeds", rationale)
        self.assertNotIn("backs", rationale)

    # --- Output constraints (task 1.10) ---

    def test_no_emoji_or_pictograph_in_emitted_strings(self):
        """No emoji, graphic, or pictorial icon in any emitted string."""
        for price in (40, 46, 50, 70):
            payload = self._evaluate(price)
            for value in _iter_strings(payload):
                for ch in value:
                    self.assertFalse(
                        _is_pictographic(ch),
                        "pictograph U+{:04X} found in {!r}".format(ord(ch), value),
                    )

    # --- Preserve the established payload contract (task 1.11) ---

    def test_existing_top_level_keys_present(self):
        """All established top-level keys remain present for both decisions."""
        for price in (40, 50, 70):
            payload = self._evaluate(price)
            for key in ('players', 'surface', 'model_probabilities',
                        'market_implied_probabilities', 'calculated_edge',
                        'trade_recommendation'):
                self.assertIn(key, payload)

    def test_output_parses_as_json_for_both_decisions(self):
        """The returned string parses as JSON whether the decision is TRADE or NO_TRADE."""
        for price in (40, 50):
            result = self.controller.get_tennis_edge("Player A", "Player B", price)
            payload = json.loads(result)
            self.assertIsInstance(payload, dict)

    # --- Cold environment (task 1.12) ---

    def test_cold_environment_without_artifacts(self):
        """A complete evaluation runs with no trained model and no player states."""
        engine = get_inference_engine()
        old_model = engine.model
        old_states = engine.player_states
        try:
            engine.model = None
            engine.player_states = {}
            payload = json.loads(
                self.controller.get_tennis_edge("Nobody A", "Nobody B", 50)
            )
            self.assertEqual(payload['trade_recommendation']['decision'], 'NO_TRADE')
            self.assertIn('derivation', payload)
        finally:
            engine.model = old_model
            engine.player_states = old_states


if __name__ == '__main__':
    unittest.main()
