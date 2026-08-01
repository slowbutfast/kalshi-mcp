# Tennis Prediction & Betting Market MCP Server

An automated, conversational tennis prediction and betting market auditing system. It calculates true machine learning probabilities utilizing a dynamic ELO rating engine and trained XGBoost models to identify inefficiencies (specifically, the favorite-longshot bias) in prediction market contracts.

Capabilities are exposed via a high-performance **Model Context Protocol (MCP)** server built on the high-level **`FastMCP`** framework, completely decoupled using a modular, lazy-loading domain controller architecture to achieve millisecond-level startup.

---

## 1. Modular FastMCP Architecture

To ensure instantaneous startup over standard input/output (stdio) streams (spawning in under 50ms), the server completely decouples package imports and database loadings:
*   **Lazy Singleton Registry (`src/engines.py`)**: Heavy dependencies (`pandas`, `duckdb`, `xgboost`) and massive files (ELO profiles pickle, 79,000 matches CSV) are loaded on-demand only upon the first tool execution requiring them. Singletons are cached in memory for the duration of the stdio session.
*   **Domain capability Controllers (`src/tools/`)**: Exposes highly structured domain classes organizing capabilities by scope:
    *   `ATPDataset` (`src/tools/atp_dataset.py`): ELO profiles and Dynamic Head-to-Head calculations.
    *   `HistoricalAnalysis` (`src/tools/historical_analysis.py`): ELO/XGBoost predictions, edge checks, and DuckDB calibration curves.
    *   `KalshiExchange` (`src/tools/kalshi_exchange.py`): Limit order placements and simulated stink bids.

---

## 2. Bootstrapping & Loading Datasets & Weights

To keep the GitHub repository lean and lightweight, all heavy raw tennis datasets, ELO profile caches, symmetric pre-match CSV feature maps, and trained model weights are untracked in Git.

### Prerequisites

Create the virtual environment and install dependencies first. All commands are run from `kalshi-mcp/`:

```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

Note: `xgboost` declares `nvidia-nccl-cu12` (~300 MB) for multi-GPU training. This project trains on CPU, so on space-constrained machines install it with `./venv/bin/pip install --no-deps xgboost` instead.

Run the test suite to confirm the environment is sound:

```bash
./venv/bin/python -m pytest tests/ -q
```

### Bootstrapping

You can completely bootstrap and regenerate all ELO data, processed features, and trained XGBoost weights with a single self-contained command:

```bash
./venv/bin/python src/train.py
```

Artifacts are written to `kalshi-mcp/models/` and `kalshi-mcp/data/` regardless of the directory you invoke the script from. Until this has been run at least once, the inference engine falls back to a plain ELO formula and logs a warning naming the missing files.

### What this script automates:
1.  **Sourcing Raw Matches**: Downloads raw Jeff Sackmann ATP match datasets from **2000 to 2026** directly from GitHub and stores them locally inside `data/raw/atp/`.
2.  **ELO Rating Generation**: Loads and cleans match CSV records, executing a chronological ELO rating calculations pass (Overall, Hard, Clay, Grass, and Dynamic K-Factor), saving the latest ratings profile to `models/player_states.pkl` (Carlos Alcaraz is fully tracked with real age and right-hand metadata).
3.  **Building Symmetric Features**: Generates symmetric alphabetical pre-match pairings and stores the feature cache at `data/processed_features.csv` for Head-to-Head lookup queries.
4.  **Fitting XGBoost Classification Model**: Splits features chronologically (Train: 2000-2024, Val: 2025, Test: 2026) to prevent future data target leakages, fits an XGBoost model, and serializes weights to `models/xgboost_tennis_model.json`.

---

## 3. Integrating with Client Applications

You can mount this local MCP server directly to standard third-party LLM clients. See our comprehensive [MCP Integration Guide](docs/mcp-integration.md) for full instructions:

### Claude Code (CLI)
To register the server for this project specifically using Claude CLI, execute:
```bash
claude mcp add tennis-prediction --scope project --env PYTHONPATH=. -- python3 src/mcp_server.py
```


---

## 4. Running the Test Suite

A comprehensive regression test suite verifies ELO calculations, ELO expectations, DuckDB calibrations, and FastMCP tool registrations. Run tests using:

```bash
python3 -m unittest discover tests
```
