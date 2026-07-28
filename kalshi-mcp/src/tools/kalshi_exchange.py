import json
import logging
import traceback

logger = logging.getLogger("tools.kalshi_exchange")

class KalshiExchange:
    def __init__(self):
        logger.info("Initializing KalshiExchange controller...")

    def place_stink_bids(self, ticker: str, price_cents: int = 5, quantity: int = 100, side: str = "no") -> str:
        logger.info(f"KalshiExchange place_stink_bids with ticker={ticker}, price={price_cents}, quantity={quantity}, side={side}")
        try:
            # Lazily load Kalshi client
            from src.engines import get_kalshi_client
            kalshi_client = get_kalshi_client()
            
            # Execute simulated stink bid
            order_res = kalshi_client.place_stink_bids(ticker=ticker, price_cents=price_cents, quantity=quantity, side=side)
            return json.dumps(order_res, indent=2)
        except Exception as e:
            tb = traceback.format_exc()
            logger.error(f"Error executing place_stink_bids: {e}\n{tb}")
            raise e
