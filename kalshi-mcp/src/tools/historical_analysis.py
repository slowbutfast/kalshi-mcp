import json
import logging
import traceback

logger = logging.getLogger("tools.historical_analysis")

class HistoricalAnalysis:
    def __init__(self):
        logger.info("Initializing HistoricalAnalysis controller...")

    def get_tennis_edge(self, player_a: str, player_b: str, market_yes_price_cents: int, surface: str = "hard") -> str:
        logger.info(f"HistoricalAnalysis get_tennis_edge with player_a={player_a}, player_b={player_b}, price={market_yes_price_cents}, surface={surface}")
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
            
            # Calculate exact mathematical edge
            if prob_a > implied_a:
                edge = prob_a - implied_a
                recommended_side = "YES"
                recommended_player = player_a
                recommended_price_cents = yes_price
            else:
                edge = prob_b - implied_b
                recommended_side = "NO"
                recommended_player = player_a # NO contract on Player A winning
                recommended_price_cents = 100 - yes_price
                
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
                'calculated_edge': f"{edge:.2%}",
                'trade_recommendation': {
                    'side': recommended_side,
                    'contract_on': recommended_player,
                    'price_cents': recommended_price_cents,
                    'rationale': f"The machine learning model estimates {recommended_player}'s win probability at {prob_a if recommended_side == 'YES' else prob_b:.2%}, which exceeds the prediction market's implied probability of {implied_a if recommended_side == 'YES' else implied_b:.2%} by {edge:.2%}."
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
