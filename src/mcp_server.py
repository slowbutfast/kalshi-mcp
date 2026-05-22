import sys
import json
import logging
import traceback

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

class TennisMCPServer:
    def __init__(self):
        # Initialize engines
        self.inference_engine = TennisInferenceEngine()
        self.calibration_engine = CalibrationEngine()
        
        # Load calibration DuckDB with default mock data if Parquet view cannot be created
        import pandas as pd
        from datetime import datetime
        mock_trades = []
        for i in range(20):
            mock_trades.append({
                'ticker': f'TENNIS-MOCK-YES-{i}',
                'timestamp': datetime(2025, 5, i + 1),
                'price_cents': 20 if i < 10 else 75,
                'side': 'yes',
                'resolved_value': 0 if i < 8 else 1 # Low-prob overpriced, high-prob underpriced
            })
        self.calibration_engine.initialize_db(mock_df=pd.DataFrame(mock_trades))
        
        # Safe Dry-Run Kalshi Client
        self.kalshi_client = KalshiClient(dry_run=True)

    def list_tools(self):
        """Returns the list of custom Python tools exposed to Claude."""
        return [
            {
                "name": "get_tennis_edge",
                "description": "Calculates the machine learning win probability of Player A and Player B and determines the exact mathematical edge against the live market contract price.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "player_a": {"type": "string", "description": "Name of Player A"},
                        "player_b": {"type": "string", "description": "Name of Player B"},
                        "market_yes_price_cents": {"type": "integer", "description": "Market price of YES contract on Player A in cents (1-99). e.g. 24 cents represents 24% implied probability."},
                        "surface": {"type": "string", "enum": ["hard", "clay", "grass"], "default": "hard", "description": "Match court surface."}
                    },
                    "required": ["player_a", "player_b", "market_yes_price_cents"]
                }
            },
            {
                "name": "get_calibration",
                "description": "Queries historical trades in the DuckDB Parquet database to evaluate prediction market calibration curves and favorite-longshot bias.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "min_price_cents": {"type": "integer", "default": 1, "description": "Minimum implied contract price (1-99)."},
                        "max_price_cents": {"type": "integer", "default": 99, "description": "Maximum implied contract price (1-99)."},
                        "min_date": {"type": "string", "description": "Minimum timestamp filter (YYYY-MM-DD)."}
                    }
                }
            },
            {
                "name": "get_player_stats",
                "description": "Retrieves player mid-tournament form metrics (aces, serve rates) and head-to-head records to provide narrative context before confirming a trade.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "player_name": {"type": "string", "description": "Name of the target player."},
                        "opponent_name": {"type": "string", "description": "Optional name of the opponent to pull head-to-head stats."}
                    },
                    "required": ["player_name"]
                }
            },
            {
                "name": "place_stink_bids",
                "description": "Places exceptionally low-ball maker limit orders on a market contract (ticker) using the Kalshi client (simulated dry-run by default).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "ticker": {"type": "string", "description": "The target prediction market contract ticker (e.g. TENNIS-26MAY-FEDERER)."},
                        "price_cents": {"type": "integer", "default": 5, "description": "The low-ball price in cents (1-99) to submit the order."},
                        "quantity": {"type": "integer", "default": 100, "description": "Number of contracts to buy."},
                        "side": {"type": "string", "enum": ["yes", "no"], "default": "no", "description": "Contract side: buy YES or buy NO."}
                    },
                    "required": ["ticker"]
                }
            }
        ]

    def call_tool(self, name, arguments):
        """Dispatches tool calls to their respective python handlers."""
        logger.info(f"Calling tool: {name} with args: {arguments}")
        
        try:
            if name == "get_tennis_edge":
                p_a = arguments.get("player_a")
                p_b = arguments.get("player_b")
                yes_price = int(arguments.get("market_yes_price_cents"))
                surf = arguments.get("surface", "hard")
                
                # Run machine learning/ELO inference
                res = self.inference_engine.predict_match_probability(p_a, p_b, surface=surf)
                prob_a = res['prob_winner']
                prob_b = res['prob_loser']
                
                implied_a = yes_price / 100.0
                implied_b = 1.0 - implied_a
                
                # Calculate exact mathematical edge
                if prob_a > implied_a:
                    edge = prob_a - implied_a
                    recommended_side = "YES"
                    recommended_player = p_a
                    recommended_price_cents = yes_price
                else:
                    edge = prob_b - implied_b
                    recommended_side = "NO"
                    recommended_player = p_a # NO contract on Player A winning
                    recommended_price_cents = 100 - yes_price
                    
                result = {
                    'players': f"{p_a} vs {p_b}",
                    'surface': surf,
                    'model_probabilities': {
                        p_a: f"{prob_a:.2%}",
                        p_b: f"{prob_b:.2%}"
                    },
                    'market_implied_probabilities': {
                        p_a: f"{implied_a:.2%} (Price: {yes_price}c)",
                        p_b: f"{implied_b:.2%} (Price: {100 - yes_price}c)"
                    },
                    'calculated_edge': f"{edge:.2%}",
                    'trade_recommendation': {
                        'side': recommended_side,
                        'contract_on': recommended_player,
                        'price_cents': recommended_price_cents,
                        'rationale': f"The machine learning model estimates {recommended_player}'s win probability at {prob_a if recommended_side == 'YES' else prob_b:.2%}, which exceeds the prediction market's implied probability of {implied_a if recommended_side == 'YES' else implied_b:.2%} by {edge:.2%}."
                    }
                }
                return [{"type": "text", "text": json.dumps(result, indent=2)}]

            elif name == "get_calibration":
                min_p = int(arguments.get("min_price_cents", 1))
                max_p = int(arguments.get("max_price_cents", 99))
                min_date = arguments.get("min_date")
                
                # Fetch statistics from DuckDB engine
                df_stats = self.calibration_engine.get_calibration_stats(min_price_cents=min_p, max_price_cents=max_p, min_date=min_date)
                analysis_text = self.calibration_engine.check_favorite_longshot_bias()
                
                result = {
                    'parameters': {
                        'min_price_cents': min_p,
                        'max_price_cents': max_p,
                        'min_date': min_date
                    },
                    'bias_analysis': analysis_text,
                    'raw_buckets': df_stats.to_dict(orient="records") if not df_stats.empty else []
                }
                return [{"type": "text", "text": json.dumps(result, indent=2)}]

            elif name == "get_player_stats":
                p_name = arguments.get("player_name")
                opp_name = arguments.get("opponent_name")
                
                stats = get_mid_tournament_stats(p_name)
                h2h = get_mock_h2h_record(p_name, opp_name) if opp_name else None
                
                result = {
                    'player': p_name,
                    'form_stats': stats,
                    'head_to_head': h2h
                }
                return [{"type": "text", "text": json.dumps(result, indent=2)}]

            elif name == "place_stink_bids":
                ticker = arguments.get("ticker")
                price = int(arguments.get("price_cents", 5))
                qty = int(arguments.get("quantity", 100))
                side = arguments.get("side", "no")
                
                # Execute simulated stink bid
                order_res = self.kalshi_client.place_stink_bids(ticker=ticker, price_cents=price, quantity=qty, side=side)
                return [{"type": "text", "text": json.dumps(order_res, indent=2)}]
                
            else:
                return [{"type": "text", "text": f"Error: Unknown tool {name}", "isError": True}]
                
        except Exception as e:
            tb = traceback.format_exc()
            logger.error(f"Error executing tool {name}: {e}\n{tb}")
            return [{"type": "text", "text": f"Tool Execution Error: {str(e)}", "isError": True}]

    def serve(self):
        """Runs the JSON-RPC message loop over stdin/stdout."""
        logger.info("Tennis MCP Server starting up standard input/output loop...")
        
        while True:
            try:
                line = sys.stdin.readline()
                if not line:
                    break
                    
                message = json.loads(line)
                logger.debug(f"Received JSON-RPC message: {message}")
                
                # Extract details
                msg_id = message.get("id")
                method = message.get("method")
                params = message.get("params", {})
                
                # Respond according to method
                if method == "initialize":
                    response = {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": {
                            "protocolVersion": "2024-11-05",
                            "capabilities": {
                                "tools": {}
                            },
                            "serverInfo": {
                                "name": "tennis-prediction-mcp-server",
                                "version": "1.0.0"
                            }
                        }
                    }
                elif method == "tools/list":
                    response = {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": {
                            "tools": self.list_tools()
                        }
                    }
                elif method == "tools/call":
                    tool_name = params.get("name")
                    tool_args = params.get("arguments", {})
                    
                    content = self.call_tool(tool_name, tool_args)
                    
                    response = {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": {
                            "content": content
                        }
                    }
                elif method == "notifications/initialized" or method == "initialized":
                    # Initialized is a notification, no response required
                    continue
                else:
                    response = {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "error": {
                            "code": -32601,
                            "message": f"Method not found: {method}"
                        }
                    }
                    
                # Write back response to stdout
                sys.stdout.write(json.dumps(response) + "\n")
                sys.stdout.flush()
                
            except json.JSONDecodeError:
                logger.error("Failed to parse standard input line as valid JSON-RPC.")
            except Exception as e:
                logger.error(f"Error in JSON-RPC serve loop: {e}")

if __name__ == "__main__":
    server = TennisMCPServer()
    server.serve()
