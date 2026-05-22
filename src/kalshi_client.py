import os
import requests
import json
import logging

logger = logging.getLogger(__name__)

class KalshiClient:
    def __init__(self, api_key=None, api_secret=None, use_demo=True, dry_run=True):
        """
        Initializes the Kalshi API wrapper client.
        Strictly defaults to dry_run = True to prevent accidental live execution.
        """
        self.api_key = api_key or os.environ.get("KALSHI_API_KEY")
        self.api_secret = api_secret or os.environ.get("KALSHI_API_SECRET")
        self.use_demo = use_demo
        self.dry_run = dry_run
        
        # Base URLs for Kalshi API
        if use_demo:
            self.base_url = "https://demo.api.kalshi.co/v2"
        else:
            self.base_url = "https://api.kalshi.co/v2"
            
        logger.info(f"KalshiClient initialized. Base URL: {self.base_url} | Dry Run: {self.dry_run}")
        if self.dry_run:
            logger.warning("SAFE MODE: Dry-run is enabled by default. Orders will only be logged, not executed.")

    def get_market_price(self, ticker):
        """
        Fetches current bid/ask/mid price for a market contract ticker.
        Returns a mock spread if API is unavailable or in dry-run mode.
        """
        clean_ticker = str(ticker).strip().upper()
        
        # Real exchange query block
        if not self.dry_run and self.api_key:
            try:
                url = f"{self.base_url}/markets/{clean_ticker}"
                headers = {"Authorization": f"Bearer {self.api_key}"}
                r = requests.get(url, headers=headers)
                if r.status_code == 200:
                    data = r.json()
                    market = data.get("market", {})
                    return {
                        'ticker': clean_ticker,
                        'yes_bid': market.get("yes_bid", 48),
                        'yes_ask': market.get("yes_ask", 50),
                        'no_bid': market.get("no_bid", 50),
                        'no_ask': market.get("no_ask", 52),
                        'mid_price': (market.get("yes_bid", 48) + market.get("yes_ask", 50)) / 2
                    }
            except Exception as e:
                logger.error(f"Failed to fetch market price from Kalshi API: {e}")
                
        # Dry-run or fallback simulation
        logger.info(f"[Simulation] Fetching market price for ticker: {clean_ticker}")
        import random
        random.seed(clean_ticker) # Consistent mock price per ticker
        yes_bid = random.randint(20, 75)
        yes_ask = yes_bid + 2
        return {
            'ticker': clean_ticker,
            'yes_bid': yes_bid,
            'yes_ask': yes_ask,
            'no_bid': 100 - yes_ask,
            'no_ask': 100 - yes_bid,
            'mid_price': (yes_bid + yes_ask) / 2
        }

    def place_limit_order(self, ticker, price_cents, quantity, side):
        """
        Submits a limit order to the exchange.
        In dry-run, logs order metadata and returns simulated transaction details.
        """
        clean_ticker = str(ticker).strip().upper()
        clean_side = str(side).lower().strip()
        
        if clean_side not in ['yes', 'no']:
            raise ValueError("Side must be 'yes' or 'no'")
            
        if not (1 <= price_cents <= 99):
            raise ValueError("Price cents must be between 1 and 99")
            
        order_payload = {
            'ticker': clean_ticker,
            'price': price_cents,
            'count': int(quantity),
            'side': clean_side,
            'action': 'buy',
            'type': 'limit'
        }
        
        # Dry run simulation block
        if self.dry_run:
            logger.info(f"=== DRY-RUN ORDER PLACEMENT ===")
            logger.info(f"Action: LIMIT BUY | Ticker: {clean_ticker} | Side: {clean_side.upper()} | Price: {price_cents}c | Quantity: {quantity}")
            logger.info(f"Simulating limit order submission to {self.base_url}...")
            import uuid
            return {
                'status': 'submitted',
                'order_id': str(uuid.uuid4()),
                'ticker': clean_ticker,
                'price_cents': price_cents,
                'quantity': quantity,
                'side': clean_side,
                'dry_run': True,
                'message': "Dry-run order successfully simulated."
            }
            
        # Live exchange API block
        if not self.api_key or not self.api_secret:
            raise ValueError("API Credentials are required to place live orders on Kalshi.")
            
        try:
            url = f"{self.base_url}/portfolio/orders"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            r = requests.post(url, headers=headers, json=order_payload)
            if r.status_code == 201:
                res_data = r.json()
                logger.info(f"Successfully placed order {res_data.get('order_id')} on Kalshi.")
                return res_data
            else:
                logger.error(f"Failed to place order. Status: {r.status_code} | Response: {r.text}")
                return {'status': 'failed', 'error': r.text}
        except Exception as e:
            logger.error(f"Exception while placing live order: {e}")
            return {'status': 'failed', 'error': str(e)}

    def place_stink_bids(self, ticker, price_cents=5, quantity=100, side="no"):
        """
        Executes a stink bid routine, placing an extremely low-price maker order 
        to catch panic selling swings.
        """
        logger.info(f"Executing STINK BID routine for {ticker} at {price_cents}c (Qty: {quantity})")
        return self.place_limit_order(
            ticker=ticker,
            price_cents=price_cents,
            quantity=quantity,
            side=side
        )
