import json
import logging
import math
import traceback

logger = logging.getLogger("tools.historical_analysis")

# Kalshi per-contract trading fee coefficient in the formula
# ceil(coefficient * P * (1 - P)) where P is the contract price in dollars.
# UNVERIFIED against Kalshi's published fee schedule (see research.md, "The
# Kalshi fee formula ... NOT confirmed"). Callers may override it per call.
KALSHI_FEE_COEFFICIENT = 0.07

# Conservative default minimum net edge, in percentage points, below which the
# tool abstains. A round-number placeholder above rating noise, not derived from
# a backtest (see research.md). Callers may override it per call.
DEFAULT_MINIMUM_EDGE = 2.0

# Tolerance, in probability units, absorbed at the decision boundary so that a
# net edge landing exactly on the configured minimum resolves as TRADE
# regardless of binary floating-point representation (see architecture.md,
# "Floating-point comparison at the threshold boundary"). 1e-9 probability is
# 0.0000001 percentage points — far below any meaningful threshold.
MINIMUM_EDGE_TOLERANCE = 1e-9


def estimate_fee_cents(entry_price_cents: int, coefficient: float = KALSHI_FEE_COEFFICIENT) -> int:
    """Estimate the Kalshi per-contract trading fee in whole cents.

    The price is clamped into the valid 1-99 cent range and the fee rounds up
    to whole cents, as the exchange does.
    """
    price = min(max(int(entry_price_cents), 1), 99) / 100.0
    return math.ceil(100.0 * coefficient * price * (1.0 - price))


class HistoricalAnalysis:
    def __init__(self):
        logger.info("Initializing HistoricalAnalysis controller...")

    def get_tennis_edge(self, player_a: str, player_b: str, market_yes_price_cents: int, surface: str = "hard", minimum_edge: float = DEFAULT_MINIMUM_EDGE, fee_coefficient: float = KALSHI_FEE_COEFFICIENT) -> str:
        logger.info(f"HistoricalAnalysis get_tennis_edge with player_a={player_a}, player_b={player_b}, price={market_yes_price_cents}, surface={surface}, minimum_edge={minimum_edge}, fee_coefficient={fee_coefficient}")
        try:
            # Lazily load inference engine
            from src.engines import get_inference_engine
            inference_engine = get_inference_engine()

            yes_price = int(market_yes_price_cents)
            
            # Run machine learning/ELO inference
            res = inference_engine.predict_match_probability(player_a, player_b, surface=surface)
            prob_a = res['prob_winner']
            prob_b = res['prob_loser']
            
            implied_a = yes_price / 100.0
            implied_b = 1.0 - implied_a
            
            # Evaluate both contract sides as parallel signed quantities
            edge_yes = prob_a - implied_a
            edge_no = prob_b - implied_b

            # Select the side with the greater edge; a tie resolves
            # deterministically to YES (e.g. both edges zero at a 50c price).
            if edge_yes >= edge_no:
                side = "YES"
                gross_edge = edge_yes
                entry_price_cents = yes_price
                backed_player = player_a
            else:
                side = "NO"
                gross_edge = edge_no
                entry_price_cents = 100 - yes_price
                backed_player = player_b

            # Account for exchange fees against the entry price of the side
            # actually recommended, then decide on the net edge.
            fee_cents = estimate_fee_cents(entry_price_cents, fee_coefficient)
            net_edge = gross_edge - fee_cents / 100.0

            minimum = float(minimum_edge) / 100.0

            # Inclusive comparison at the boundary: a net edge equal to the
            # minimum trades, with float noise absorbed by the tolerance.
            if net_edge >= minimum - MINIMUM_EDGE_TOLERANCE:
                decision = "TRADE"
            else:
                decision = "NO_TRADE"
                if abs(gross_edge) <= MINIMUM_EDGE_TOLERANCE:
                    reason = "no exploitable disagreement between model and market"
                elif net_edge <= 0:
                    reason = "edge does not survive estimated exchange fees"
                else:
                    reason = "net edge below configured minimum"

            if decision == "TRADE":
                if side == "YES":
                    rationale = (
                        f"{player_a}'s model win probability of {prob_a:.2%} exceeds the "
                        f"YES contract's implied probability of {implied_a:.2%} by {gross_edge:.2%}. "
                        f"The YES contract references {player_a}'s market and the position backs "
                        f"{player_a} winning."
                    )
                else:
                    rationale = (
                        f"{player_b}'s model win probability of {prob_b:.2%} exceeds the "
                        f"NO contract's implied probability of {implied_b:.2%} by {gross_edge:.2%}. "
                        f"The NO contract references {player_a}'s market but the position backs "
                        f"{player_b} winning."
                    )
                trade_recommendation = {
                    'decision': decision,
                    'side': side,
                    'contract_on': player_a,  # contract references Player A's market
                    'price_cents': entry_price_cents,
                    'rationale': rationale,
                }
            else:
                rationale = (
                    f"No position is recommended: {reason}. The selected side's gross edge is "
                    f"{gross_edge:.2%}, the estimated fee is {fee_cents} cents, the net edge is "
                    f"{net_edge:.2%}, and the minimum applied is {float(minimum_edge):.2f}%."
                )
                # Nothing is recommended, so every field describing a position is
                # null rather than partly populated. The side that was evaluated
                # remains visible in `derivation` via edge_yes / edge_no.
                trade_recommendation = {
                    'decision': decision,
                    'reason': reason,
                    'side': None,
                    'contract_on': None,
                    'price_cents': None,
                    'rationale': rationale,
                }

            result = {
                'players': f"{player_a} vs {player_b}",
                'surface': surface,
                'model_probabilities': {
                    player_a: f"{prob_a:.2%}",
                    player_b: f"{prob_b:.2%}"
                },
                'market_implied_probabilities': {
                    player_a: f"{implied_a:.2%} (Price: {yes_price}c)",
                    player_b: f"{implied_b:.2%} (Price: {100 - yes_price}c)"
                },
                'calculated_edge': f"{gross_edge:.2%}",
                'trade_recommendation': trade_recommendation,
                'derivation': {
                    'edge_yes': f"{edge_yes:.2%}",
                    'edge_no': f"{edge_no:.2%}",
                    'gross_edge': f"{gross_edge:.2%}",
                    'estimated_fee_cents': fee_cents,
                    'net_edge': f"{net_edge:.2%}",
                    'minimum_edge': f"{float(minimum_edge):.2f}%",
                }
            }
            return json.dumps(result, indent=2)
        except Exception as e:
            tb = traceback.format_exc()
            logger.error(f"Error executing get_tennis_edge: {e}\n{tb}")
            raise e

    def get_calibration(self, min_price_cents: int = 1, max_price_cents: int = 99, min_date: str = None) -> str:
        logger.info(f"HistoricalAnalysis get_calibration with min_price={min_price_cents}, max_price={max_price_cents}, min_date={min_date}")
        try:
            # Lazily load DuckDB calibration engine
            from src.engines import get_calibration_engine
            calibration_engine = get_calibration_engine()

            min_p = int(min_price_cents)
            max_p = int(max_price_cents)
            
            # Fetch statistics from DuckDB engine
            df_stats = calibration_engine.get_calibration_stats(min_price_cents=min_p, max_price_cents=max_p, min_date=min_date)
            analysis_text = calibration_engine.check_favorite_longshot_bias()
            
            result = {
                'parameters': {
                    'min_price_cents': min_p,
                    'max_price_cents': max_p,
                    'min_date': min_date
                },
                'bias_analysis': analysis_text,
                'raw_buckets': df_stats.to_dict(orient="records") if not df_stats.empty else []
            }
            return json.dumps(result, indent=2)
        except Exception as e:
            tb = traceback.format_exc()
            logger.error(f"Error executing get_calibration: {e}\n{tb}")
            raise e
