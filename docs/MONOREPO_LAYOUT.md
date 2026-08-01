# Tennis Betting & Analytics Engine - Monorepo Layout

> Restored from the root `README.md` of the `master` branch. It describes the
> two-package monorepo layout used on `master`. The `main` branch flattens the
> `kalshi-mcp/` package to the repository root, so the paths below apply to
> `master` only. Kept here for reference alongside the `data-pipeline`
> documentation and the OpenSpec specs, which were authored against this layout.

Automated tennis market modeling, data collection pipeline, and Kalshi integration.

## Repository Structure

```text
tennis-betting/
├── kalshi-mcp/      # Kalshi MCP server & ML prediction model
├── data-pipeline/   # Tennis match data ingester & feature engineering
├── docs/            # Architecture & API documentation
├── openspec/        # OpenSpec change tracking and specs
└── .agent/          # Agent workflows and skill configurations
```

## Quick Start

### 1. Data Pipeline
```bash
cd data-pipeline
# Follow setup instructions in data-pipeline/README.md
```

### 2. Kalshi MCP Server
```bash
cd kalshi-mcp
# Follow setup instructions in kalshi-mcp/README.md
```

## Reference Architecture
This project utilizes patterns referenced from `TradingAgents`.
