# NFL Edge Analyzer MCP Server Implementation Summary

This document breaks down the technical details, tool schemas, and server architecture of the **NFL Edge Analyzer** Model Context Protocol (MCP) server as described in the reference article.

---

## 1. Architectural Design

The server is named `edge-analyzer` and is built as a standard Python MCP server using the low-level `mcp` SDK (`mcp.server.Server`). It communicates over standard input/output (`stdio`) to interact with an AI assistant like Claude or Gemini.

The backend is structured into three main capabilities:

```
┌─────────────────────────────────────────────────────────────┐
│                    Edge Analyzer MCP                        │
├─────────────────────────────────────────────────────────────┤
│  1. KALSHI HISTORICAL ANALYSIS                              │
│     └── Queries parquet files with DuckDB                   │
│     └── Win rates, calibration, edge by price bucket        │
│                                                             │
│  2. ESPN PLAYER STATS                                       │
│     └── Game logs, season totals, 2+ TD history             │
│     └── Research players before betting                     │
│                                                             │
│  3. IN-GAME ANALYZER (nfl_data_py)                          │
│     └── P(2+ TD | 1+ TD) conditional probability            │
│     └── Mid-game position analysis                          │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Server Structure

The server exposes 14 tools using the standard low-level SDK handlers:
* `@server.list_tools()`: Registers the schemas, parameters, and descriptions for all 14 tools.
* `@server.call_tool()`: Intercepts tool calls, executes the corresponding Python logic, and returns the result wrapped inside `TextContent(type="text", text=...)`.

```python
from mcp.server import Server
from mcp.types import Tool, TextContent

server = Server("edge-analyzer")

@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        # Historical Analysis
        Tool(name="get_calibration", ...),
        Tool(name="get_edge", ...),
        Tool(name="analyze_bet", ...),
        Tool(name="batch_analyze", ...),
        Tool(name="get_longshot_bias", ...),

        # Live Kalshi Integration
        Tool(name="search_kalshi_markets", ...),
        Tool(name="get_td_props", ...),
        Tool(name="analyze_live_props", ...),
        Tool(name="get_orderbook", ...),
        Tool(name="get_stink_bids", ...),
        Tool(name="get_trades", ...),

        # ESPN Stats
        Tool(name="get_player_stats", ...),

        # NFL Play-by-Play Analysis
        Tool(name="get_conditional_td_probability", ...),
        Tool(name="analyze_mid_game_position", ...),
    ]
```

---

## 3. Core Tool Specifications

### A. Kalshi Historical Analysis (`get_calibration`)
* **Purpose**: Compares market-implied probabilities (contract prices in cents) against actual historical win resolutions to detect mispricings (specifically the favorite-longshot bias).
* **Data Layer**: Executes DuckDB queries over a local dataset of Kalshi market and trade history (72 million trades, 7.6 million markets from June 2021 to November 2025) stored as Parquet files.
* **Schema**:
  * `prop_type` (string, optional): The target prop (e.g. `'First TD'`, `'2+ TD'`, `'Anytime TD'`).
  * `price_min` (integer, default: 1): Minimum implied YES price in cents.
  * `price_max` (integer, default: 99): Maximum implied YES price in cents.
* **Return Payload**: Historical trades grouped into price buckets showing average YES price, resolution count, and calculated positive/negative edges.

### B. ESPN Player Stats (`get_player_stats`)
* **Purpose**: Provides detailed seasonal averages and high-touchdown game frequencies to audit player performance before committing to a trade.
* **Data Layer**: Leverages ESPN's public, unauthenticated APIs (`apis/common/v3/search` and athletes' `gamelog`).
* **Schema**:
  * `player_name` (string, required): Full name of the NFL player.
  * `season` (integer, default: 2025): Target NFL season.
* **Return Payload**: Player metadata, season yards and touchdown totals, a list of games with 2+ TDs (with rates and opponents), and a full game-by-game log.

### C. In-Game Play-by-Play Analyzer (`get_conditional_td_probability`)
* **Purpose**: Performs real-time conditional probability calculation ($P(\text{2+ TDs} \mid \text{1+ TDs})$) to guide hedging decisions during live games if a player has already scored once.
* **Data Layer**: Loads and filters play-by-play datasets via `nfl_data_py` for recent NFL seasons.
* **Schema**:
  * `quarter` (integer, optional): The game quarter when the first TD was scored.
  * `half` (integer, optional): The half when the first TD was scored.
* **Return Payload**: Overall and quarter-specific probabilities, sample sizes, and a calculated historical "fair" price for the NO contract (e.g., $100 - P(\text{2+ TDs} \mid \text{1+ TDs})$).

---

## 4. Operational Execution

The MCP server is ran over the standard output stream:
```python
from mcp.server.stdio import stdio_server

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )
```

By connecting this stdin/stdout pipe to an external LLM interface:
1. The assistant queries available capability structures by invoking the `list_tools` command.
2. The user types natural language queries (e.g., *"What is the conditional probability JSN scores a second touchdown after scoring in Q2?"*).
3. The LLM parses the request, determines that the prompt matches the `get_conditional_td_probability` schema, calls the tool with arguments `{"quarter": 2}`, receives JSON-formatted statistics from the DuckDB/Python engine, and translates the data into an actionable betting recommendation.
