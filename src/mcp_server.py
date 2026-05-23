import sys
import json
import logging
import traceback
import os
from datetime import datetime
import pandas as pd

# Load environment variables from .env if available, with manual fallback
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Safe manual fallback parser if python-dotenv is not installed
if not os.environ.get("ANTHROPIC_API_KEY") and not os.environ.get("GEMINI_API_KEY"):
    for env_path in [".env", "../.env"]:
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        parts = line.split("=", 1)
                        if len(parts) == 2:
                            k, v = parts[0].strip(), parts[1].strip().strip("'").strip('"')
                            os.environ[k] = v


# Configure logging to stderr so it doesn't corrupt stdout JSON-RPC stream!
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr
)
logger = logging.getLogger("mcp_server")


# Import our backend components
try:
    from src.inference import TennisInferenceEngine
    from src.calibration import CalibrationEngine
    from src.scraper import get_mid_tournament_stats, get_mock_h2h_record
    from src.kalshi_client import KalshiClient
except ImportError as e:
    logger.error(f"Import error during MCP server startup: {e}")
    # Handle local directory imports
    sys.path.append(".")
    from src.inference import TennisInferenceEngine
    from src.calibration import CalibrationEngine
    from src.scraper import get_mid_tournament_stats, get_mock_h2h_record
    from src.kalshi_client import KalshiClient

from mcp.server.fastmcp import FastMCP

# Create the official high-level FastMCP server instance
mcp = FastMCP("tennis-prediction-mcp-server")

# Initialize backend engines as module-level singletons
inference_engine = TennisInferenceEngine()
calibration_engine = CalibrationEngine()

# Load calibration DuckDB with default mock data if Parquet view cannot be created
mock_trades = []
for i in range(20):
    mock_trades.append({
        'ticker': f'TENNIS-MOCK-YES-{i}',
        'timestamp': datetime(2025, 5, i + 1),
        'price_cents': 20 if i < 10 else 75,
        'side': 'yes',
        'resolved_value': 0 if i < 8 else 1 # Low-prob overpriced, high-prob underpriced
    })
calibration_engine.initialize_db(mock_df=pd.DataFrame(mock_trades))

# Safe Dry-Run Kalshi Client
kalshi_client = KalshiClient(dry_run=True)

# Load and cache processed features for dynamic Head-to-Head calculations
features_path = "data/processed_features.csv"
if not os.path.exists(features_path):
    features_path = "../data/processed_features.csv"
    
if os.path.exists(features_path):
    try:
        logger.info(f"Caching historical features from {features_path} for H2H queries...")
        df_features = pd.read_csv(features_path)
        logger.info(f"Cached {len(df_features)} historical match features.")
    except Exception as e:
        logger.error(f"Failed to load processed features for H2H: {e}")
        df_features = None
else:
    logger.warning(f"No processed features file found at {features_path}. Dynamic H2H will be disabled.")
    df_features = None


@mcp.tool()
def get_tennis_edge(player_a: str, player_b: str, market_yes_price_cents: int, surface: str = "hard") -> str:
    """Calculates the machine learning win probability of Player A and Player B and determines the exact mathematical edge against the live market contract price.

    Args:
        player_a: Name of Player A.
        player_b: Name of Player B.
        market_yes_price_cents: Market price of YES contract on Player A in cents (1-99). e.g. 24 cents represents 24% implied probability.
        surface: Match court surface. e.g. hard, clay, grass.
    """
    logger.info(f"Calling tool: get_tennis_edge with player_a={player_a}, player_b={player_b}, price={market_yes_price_cents}, surface={surface}")
    try:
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


@mcp.tool()
def get_calibration(min_price_cents: int = 1, max_price_cents: int = 99, min_date: str = None) -> str:
    """Queries historical trades in the DuckDB Parquet database to evaluate prediction market calibration curves and favorite-longshot bias.

    Args:
        min_price_cents: Minimum implied contract price (1-99).
        max_price_cents: Maximum implied contract price (1-99).
        min_date: Minimum timestamp filter (YYYY-MM-DD).
    """
    logger.info(f"Calling tool: get_calibration with min_price={min_price_cents}, max_price={max_price_cents}, min_date={min_date}")
    try:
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


@mcp.tool()
def get_player_stats(player_name: str, opponent_name: str = None) -> str:
    """Retrieves player mid-tournament form metrics (aces, serve rates) and head-to-head records to provide narrative context before confirming a trade.

    Args:
        player_name: Name of the target player.
        opponent_name: Optional name of the opponent to pull head-to-head stats.
    """
    logger.info(f"Calling tool: get_player_stats with player={player_name}, opponent={opponent_name}")
    try:
        # 1. Query Player State Profile from ELO engine
        player_data = inference_engine.get_player_data(player_name)
        clean_p_name = str(player_name).strip().title()
        exists_in_dataset = clean_p_name in inference_engine.player_states
        
        player_profile = {
            'exists_in_dataset': exists_in_dataset,
            'overall_elo': player_data.get('elo', 1500.0),
            'elo_hard': player_data.get('elo_hard', 1500.0),
            'elo_clay': player_data.get('elo_clay', 1500.0),
            'elo_grass': player_data.get('elo_grass', 1500.0),
            'matches': player_data.get('matches', 0),
            'last_match_date': str(player_data.get('last_match_date')) if player_data.get('last_match_date') else None,
            'hand': player_data.get('hand', 'R'),
            'age': player_data.get('age', 28.0),
            'dynamic_status': "Veteran (>100 matches)" if player_data.get('matches', 0) > 100 else ("Newcomer (<=30 matches)" if player_data.get('matches', 0) <= 30 else "Active Standard")
        }
        
        # 2. Query mid-tournament mock form stats
        form_stats = get_mid_tournament_stats(clean_p_name)
        form_stats['age'] = player_profile['age']
        form_stats['hand'] = player_profile['hand']
        
        # 3. Dynamic H2H calculations on processed features
        h2h = None
        if opponent_name:
            opp_clean = str(opponent_name).strip().title()
            
            if df_features is not None and not df_features.empty:
                # Sort alphabetically to align with symmetric features schema
                if clean_p_name < opp_clean:
                    sort_a, sort_b = clean_p_name, opp_clean
                    is_flipped = False
                else:
                    sort_a, sort_b = opp_clean, clean_p_name
                    is_flipped = True
                    
                # Query matches where these two players faced each other
                df_matchup = df_features[(df_features['player_a'] == sort_a) & (df_features['player_b'] == sort_b)]
                
                if not df_matchup.empty:
                    total_matches = len(df_matchup)
                    sort_a_wins = int(df_matchup['p_a_wins'].sum())
                    sort_b_wins = total_matches - sort_a_wins
                    
                    if not is_flipped:
                        p_wins = sort_a_wins
                        opp_wins = sort_b_wins
                    else:
                        p_wins = sort_b_wins
                        opp_wins = sort_a_wins
                        
                    last_row = df_matchup.iloc[-1]
                    last_match_date = str(last_row['match_date'])
                    last_match_tourney = last_row.get('tourney_name', 'Unknown Tournament')
                    last_match_surf = last_row.get('surface', 'hard')
                    
                    if last_row['p_a_wins'] == 1:
                        last_winner = sort_a
                    else:
                        last_winner = sort_b
                        
                    h2h = {
                        'player_a': clean_p_name,
                        'player_b': opp_clean,
                        'player_a_wins': p_wins,
                        'player_b_wins': opp_wins,
                        'total_matches': total_matches,
                        'win_rate_a': p_wins / total_matches,
                        'last_match_winner': last_winner,
                        'last_match_date': last_match_date,
                        'last_match_tournament': last_match_tourney,
                        'last_match_surface': last_match_surf,
                        'summary': f"Head-to-head record is {p_wins}-{opp_wins} in favor of {'Player A' if p_wins > opp_wins else ('Player B' if opp_wins > p_wins else 'tied')}."
                    }
                else:
                    h2h = {
                        'player_a': clean_p_name,
                        'player_b': opp_clean,
                        'player_a_wins': 0,
                        'player_b_wins': 0,
                        'total_matches': 0,
                        'summary': "First career head-to-head match."
                    }
            else:
                # Fallback to mock H2H if df_features is not loaded
                h2h = get_mock_h2h_record(clean_p_name, opp_clean)
                
        result = {
            'player': clean_p_name,
            'player_profile': player_profile,
            'form_stats': form_stats,
            'head_to_head': h2h
        }
        return json.dumps(result, indent=2)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"Error executing get_player_stats: {e}\n{tb}")
        raise e


@mcp.tool()
def place_stink_bids(ticker: str, price_cents: int = 5, quantity: int = 100, side: str = "no") -> str:
    """Places exceptionally low-ball maker limit orders on a market contract (ticker) using the Kalshi client (simulated dry-run by default).

    Args:
        ticker: The target prediction market contract ticker (e.g. TENNIS-26MAY-FEDERER).
        price_cents: The low-ball price in cents (1-99) to submit the order.
        quantity: Number of contracts to buy.
        side: Contract side: buy YES or buy NO.
    """
    logger.info(f"Calling tool: place_stink_bids with ticker={ticker}, price={price_cents}, quantity={quantity}, side={side}")
    try:
        # Execute simulated stink bid
        order_res = kalshi_client.place_stink_bids(ticker=ticker, price_cents=price_cents, quantity=quantity, side=side)
        return json.dumps(order_res, indent=2)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"Error executing place_stink_bids: {e}\n{tb}")
        raise e


if __name__ == "__main__":
    mcp.run()
