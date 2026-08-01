import sys
import logging
import traceback
import os

# Configure logging to stderr so it doesn't corrupt stdout JSON-RPC stream!
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr
)
logger = logging.getLogger("mcp_server")


from mcp.server.fastmcp import FastMCP
from src.tools.historical_analysis import DEFAULT_MINIMUM_EDGE

# Create the official high-level FastMCP server instance
mcp = FastMCP("tennis-prediction-mcp-server")


@mcp.tool()
def get_tennis_edge(player_a: str, player_b: str, market_yes_price_cents: int, surface: str = "hard", minimum_edge: float = DEFAULT_MINIMUM_EDGE) -> str:
    """Calculates the machine learning win probability of Player A and Player B and determines whether a cost-adjusted edge exists against the live market contract price, returning either a TRADE recommendation or a NO_TRADE abstention with its reason.

    Args:
        player_a: Name of Player A.
        player_b: Name of Player B.
        market_yes_price_cents: Market price of YES contract on Player A in cents (1-99). e.g. 24 cents represents 24% implied probability.
        surface: Match court surface. e.g. hard, clay, grass.
        minimum_edge: Minimum net edge in percentage points that a recommendation must clear; below it the tool returns a NO_TRADE decision. Defaults to a conservative 2.0.
    """
    logger.info(f"Calling tool: get_tennis_edge with player_a={player_a}, player_b={player_b}, price={market_yes_price_cents}, surface={surface}, minimum_edge={minimum_edge}")
    try:
        from src.engines import get_historical_analysis
        return get_historical_analysis().get_tennis_edge(player_a, player_b, market_yes_price_cents, surface, minimum_edge)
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
        from src.engines import get_historical_analysis
        return get_historical_analysis().get_calibration(min_price_cents, max_price_cents, min_date)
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
        from src.engines import get_atp_dataset
        return get_atp_dataset().get_player_stats(player_name, opponent_name)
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
        from src.engines import get_kalshi_exchange
        return get_kalshi_exchange().place_stink_bids(ticker, price_cents, quantity, side)
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"Error executing place_stink_bids: {e}\n{tb}")
        raise e


if __name__ == "__main__":
    mcp.run()
