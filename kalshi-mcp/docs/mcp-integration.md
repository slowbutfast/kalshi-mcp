# Model Context Protocol (MCP) Integration Guide

This guide explains how to connect this tennis prediction FastMCP server directly to standard third-party MCP clients, such as **Claude Code (CLI)**, **Claude Desktop**, and general **Gemini/MCP CLI** tools. 

Connecting directly to these clients allows the LLM (Claude or Gemini) to discover and call our ELO and calibration tools natively during your chat sessions, bypassing the custom REPL query client and query limit constraints.

---

## 1. Claude Desktop Integration

Claude Desktop on macOS reads its server configurations from `claude_desktop_config.json`.

### Setup Steps:
1. Open the configuration file (create it if it does not exist):
   ```bash
   nano ~/Library/Application\ Support/Claude/claude_desktop_config.json
   ```
2. Insert the following JSON block inside the `mcpServers` object, replacing `/path/to/project` with your absolute project root path:
   ```json
   {
     "mcpServers": {
       "tennis-prediction-mcp-server": {
         "command": "python3",
         "args": [
           "/Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/src/mcp_server.py"
         ],
         "env": {
           "PYTHONPATH": "/Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp"
         }
       }
     }
   }
   ```
3. Restart your **Claude Desktop** application. You will see a plug icon appear in the chat text field, confirming that the server is successfully mounted and the tools (`get_tennis_edge`, `get_calibration`, `get_player_stats`, `place_stink_bids`) are ready to use.

---

## 2. Claude Code (CLI) Integration

**Claude Code** is Anthropic's interactive command-line developer agent. You can permanently register this local MCP server directly using the official `claude mcp add` configuration utility.

### Setup Steps:
To register the server for this project specifically, execute the following command in your terminal:
```bash
claude mcp add tennis-prediction --scope project --env PYTHONPATH=/Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp -- python3 /Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/src/mcp_server.py
```

### Alternative Setup (One-off execution):
If you only want to launch a temporary one-off session without saving the configuration, run:
```bash
claude --mcp "PYTHONPATH=/Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp python3 /Users/gregorylazatin/Documents/Dev/projects/kalshi-mcp/src/mcp_server.py"
```

---

## 3. General MCP CLI Client (e.g. `mcp-cli`)

For a lightweight, terminal-based generic test client that bypasses conversational orchestrators altogether:
1. Install the global Node-based MCP CLI tester:
   ```bash
   npm install -g @modelcontextprotocol/inspector
   ```
2. Launch the developer inspector panel in your browser, pointing it to our python server:
   ```bash
   npx @modelcontextprotocol/inspector python3 /path/to/project/src/mcp_server.py
   ```
This launches a local web interface on port `3000` where you can inspect, test, and trigger all tools interactively in-browser without calling any LLMs or spending any API tokens.
