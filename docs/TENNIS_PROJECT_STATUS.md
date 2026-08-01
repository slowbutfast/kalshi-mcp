# Tennis Prediction System - Project Status

## Documentation Index

| Document | Description | Status |
|----------|-------------|--------|
| [TENNIS_PROJECT_DOCS.md](TENNIS_PROJECT_DOCS.md) | Main project documentation, roadmap, tech stack | ✓ Complete |
| [TENNIS_QUICKSTART.md](TENNIS_QUICKSTART.md) | Step-by-step setup guide | ✓ Complete |
| [TENNIS_DATA_SOURCES.md](TENNIS_DATA_SOURCES.md) | Data source research & integration guide | ✓ Complete |
| [TENNIS_ARCHITECTURE.md](TENNIS_ARCHITECTURE.md) | Technical architecture & system design | ✓ Complete |
| [TENNIS_FEATURE_ENGINEERING.md](TENNIS_FEATURE_ENGINEERING.md) | Feature engineering guide | ✓ Complete |
| [TENNIS_ELO_SYSTEM.md](TENNIS_ELO_SYSTEM.md) | ELO rating system implementation | ✓ Complete |
| [TENNIS_MODEL_TRAINING.md](TENNIS_MODEL_TRAINING.md) | Model training strategy | ✓ Complete |
| [TENNIS_PROJECT_STATUS.md](TENNIS_PROJECT_STATUS.md) | This file - project status tracker | ✓ Complete |

---

## Phase 1: Planning & Documentation ✓

### Completed
- [x] Research data sources (Sackmann, RapidAPI, Flashscore)
- [x] Design database schema (PostgreSQL)
- [x] Plan feature engineering (ELO, fatigue, form, H2H, surface)
- [x] Design system architecture (data → storage → processing → prediction → execution)
- [x] Document ELO rating system (surface-specific, dynamic K)
- [x] Document model training strategy (walk-forward validation)
- [x] Create quickstart guide
- [x] Evaluate kalshi-mcp and TradingAgents repos

### Key Decisions
- **Database:** PostgreSQL (handles concurrent writes, JSONB for API logs)
- **Live Data:** RapidAPI ($8-15/mo, real-time updates)
- **Historical Data:** Jeff Sackmann (free, 80K+ matches)
- **ML Model:** XGBoost + ELO baseline
- **Orchestration:** Prefect (Python-native, lightweight)
- **Prediction Markets:** Kalshi (CFTC-regulated, US-friendly)
- **Project Structure:** Parent directory (tennis-betting/) with separate repos

---

## Phase 2: Project Setup (Next)

### Tasks
- [ ] Reorganize project structure
  ```bash
  cd /home/node/global-sandbox/projects
  mkdir tennis-betting
  mv TradingAgents tennis-betting/
  mv tennis-betting/TradingAgents/kalshi-mcp tennis-betting/
  cd tennis-betting
  ```

- [ ] Create project directories
  ```bash
  mkdir -p data-pipeline/src/{fetchers,processors,models,db}
  mkdir -p data-pipeline/tests
  mkdir -p data/{raw,processed,live}
  mkdir -p models
  mkdir -p docs/research
  ```

- [ ] Set up PostgreSQL database
  ```bash
  sudo apt install postgresql postgresql-contrib
  createdb tennis_predictions
  ```

- [ ] Initialize Python environment
  ```bash
  python -m venv venv
  source venv/bin/activate
  pip install pandas numpy scikit-learn xgboost sqlalchemy psycopg2-binary prefect requests python-dotenv
  ```

- [ ] Create .env file with API keys
  ```bash
  cp .env.example .env
  # Add RAPIDAPI_KEY, DATABASE_URL, etc.
  ```

### Success Criteria
- Project structure reorganized
- PostgreSQL running with schema created
- Python environment set up with dependencies
- .env file configured

---

## Phase 3: Data Pipeline (Weeks 1-2)

### Tasks
- [ ] Build RapidAPI fetcher
  - Fetch matches since last_sync_timestamp
  - Parse JSON response
  - Handle rate limits and errors

- [ ] Implement name normalization
  - Map RapidAPI names to Sackmann names
  - Create player_aliases table
  - Fuzzy matching fallback

- [ ] Set up database upserts
  - INSERT ON CONFLICT DO UPDATE
  - Handle duplicate matches
  - Validate data before insert

- [ ] Implement ELO update logic
  - Sequential processing
  - Surface-specific ratings
  - Dynamic K-factors

- [ ] Create feature engineering pipeline
  - ELO features
  - Fatigue metrics
  - Recent form
  - Surface transitions
  - H2H calculations

- [ ] Set up Prefect orchestration
  - Timestamp-based incremental sync
  - Maintain last_sync_timestamp in pipeline_metadata table
  - Retry logic
  - Error handling

### Success Criteria
- Can fetch new matches since last sync automatically
- Matches stored in PostgreSQL without duplicates
- ELO ratings update correctly
- Features generated for each match
- Pipeline runs on-demand or on any schedule without manual intervention
- last_sync_timestamp updated after each successful sync

---

## Phase 4: Model Enhancement (Weeks 3-4)

### Tasks
- [ ] Integrate live features into kalshi-mcp
  - Add fatigue metrics to inference
  - Add surface transition features
  - Add time-decayed H2H

- [ ] Compare predictions
  - Historical-only (baseline)
  - Historical + live features (enhanced)
  - Measure accuracy improvement

- [ ] Validate improvements
  - Backtest on 2024 data
  - Calculate calibration
  - Analyze feature importance

- [ ] Tune hyperparameters
  - Grid search for optimal settings
  - Walk-forward validation
  - Prevent overfitting

### Success Criteria
- Live features improve accuracy by >5%
- Model calibration within 5% of predictions
- Clear feature importance analysis
- Model versioned and saved

---

## Phase 5: Paper Trading (Weeks 5-6)

### Tasks
- [ ] Build paper trading tracker
  - Log all predictions
  - Track confidence levels
  - Record market prices

- [ ] Implement edge calculation
  - Compare model vs market probability
  - Calculate Kelly criterion stake
  - Apply risk management rules

- [ ] Track performance
  - Calibration curve
  - ROI simulation
  - Sharpe ratio

- [ ] Create monitoring dashboard
  - Daily predictions
  - Edge opportunities
  - Performance metrics

### Success Criteria
- System runs autonomously for 30 days
- Clear evidence of positive edge (>3%)
- Calibration within 5% of predictions
- Performance metrics tracked

---

## Phase 6: Live Betting (Weeks 7+)

### Tasks
- [ ] Set up Kalshi API integration
  - Order placement
  - Position tracking
  - Settlement monitoring

- [ ] Implement risk management
  - Max position size (2% bankroll)
  - Daily loss limits (10% bankroll)
  - Min edge threshold (3%)

- [ ] Create monitoring & alerting
  - Pipeline failures
  - Model drift
  - Edge disappearing

- [ ] Track actual vs paper trading
  - Compare performance
  - Identify discrepancies
  - Iterate on model

### Success Criteria
- Live trading bot executes correctly
- Risk limits enforced
- Performance matches paper trading
- System runs reliably for 30+ days

---

## Phase 7: Multi-Agent Debate (Optional, Weeks 8+)

### Tasks
- [ ] Design tennis-specific agents
  - Form Analyst
  - Statistical Analyst
  - Market Analyst
  - Bull/Bear Researchers
  - Risk Manager
  - Portfolio Manager

- [ ] Implement debate framework
  - Structured debate flow
  - Rebuttal rounds
  - Final decision logic

- [ ] Compare single vs multi-agent
  - Accuracy comparison
  - Computational cost
  - Interpretability

### Success Criteria
- Multi-agent approach adds value (>2% improvement)
- Debates are coherent and actionable
- System can explain reasoning

---

## Current Status

**Phase:** 1 (Planning & Documentation) - ✓ Complete

**Next Action:** Phase 2 (Project Setup)

**Blockers:** None

**Notes:**
- Documentation is comprehensive and ready
- Tech stack selected and validated
- Ready to start implementation
- OpenSpec change `create-data-pipeline` created with timestamp-based sync approach (no cron, no betting infrastructure)

**TODO After OpenSpec Implementation:**
- [ ] Update TENNIS_PROJECT_DOCS.md to reflect timestamp-based sync (remove "daily at 4 AM" references)
- [ ] Update TENNIS_QUICKSTART.md to remove betting/trading setup steps
- [ ] Update TENNIS_ARCHITECTURE.md to remove prediction/trade tables and betting flow
- [ ] Update TENNIS_PROJECT_STATUS.md Phase 3 to reflect timestamp-based sync
- [ ] Review all docs for consistency with data-pipeline-only scope (no betting infrastructure)

---

## Quick Reference

### Key Files
```
tennis-betting/
├── TradingAgents/              # Multi-agent framework (reference)
├── kalshi-mcp/                 # Base tennis ML model
├── data-pipeline/              # YOUR CODE (to be created)
│   ├── src/
│   │   ├── fetchers/          # API clients
│   │   ├── processors/        # ELO, features
│   │   ├── models/            # Database models
│   │   └── db/                # Schema, migrations
│   └── requirements.txt
├── data/                       # Data directory
├── models/                     # ML models
└── docs/                       # Documentation
```

### Key Commands
```bash
# Setup
cd /home/node/global-sandbox/projects/tennis-betting
source venv/bin/activate

# Run pipeline
python data-pipeline/src/pipeline.py

# Train model
python kalshi-mcp/src/train.py

# Test MCP server
python kalshi-mcp/src/mcp_server.py
```

### Key URLs
- Jeff Sackmann: https://github.com/JeffSackmann/tennis_atp
- RapidAPI Tennis: https://rapidapi.com/fluis.lacasse/api/tennisapi1
- Kalshi API: https://docs.kalshi.com/welcome
- Prefect: https://docs.prefect.io/

---

## Decision Log

### 2026-01-28: Project Initiation
- **Decision:** Create tennis prediction system for learning
- **Rationale:** Combine data engineering, ML, and multi-agent systems
- **Alternatives Considered:**
  - Pure stock trading (less interesting)
  - Pure kalshi-mcp (no live data pipeline)
  - Pure TradingAgents (no sports data)
- **Outcome:** Hybrid approach combining best of all three

### 2026-01-28: Tech Stack Selection
- **Decision:** PostgreSQL + RapidAPI + XGBoost + Prefect
- **Rationale:**
  - PostgreSQL: Handles concurrent writes, JSONB
  - RapidAPI: Low-cost, real-time
  - XGBoost: Proven for tennis prediction
  - Prefect: Python-native, lightweight
- **Alternatives Considered:**
  - SQLite (too limited)
  - SportsData.io (too expensive)
  - Airflow (too heavy)
- **Outcome:** Balanced stack for learning project

### 2026-01-28: Project Structure
- **Decision:** Parent directory with separate repos
- **Rationale:**
  - Keep upstream repos clean
  - Easy to pull updates
  - Clear project boundaries
- **Alternatives Considered:**
  - Git submodules (confusing)
  - Monorepo (hard to maintain)
- **Outcome:** Clean separation

---

## Resources

### Documentation
- [Main Docs](TENNIS_PROJECT_DOCS.md)
- [Quickstart](TENNIS_QUICKSTART.md)
- [Data Sources](TENNIS_DATA_SOURCES.md)
- [Architecture](TENNIS_ARCHITECTURE.md)
- [Feature Engineering](TENNIS_FEATURE_ENGINEERING.md)
- [ELO System](TENNIS_ELO_SYSTEM.md)
- [Model Training](TENNIS_MODEL_TRAINING.md)

### External
- kalshi-mcp: `kalshi-mcp/README.md`
- TradingAgents: `TradingAgents/README.md`
- Jeff Sackmann: https://github.com/JeffSackmann/tennis_atp

---

**Last Updated:** 2026-01-28
**Version:** 1.0.0
**Status:** Planning Complete - Ready for Implementation

