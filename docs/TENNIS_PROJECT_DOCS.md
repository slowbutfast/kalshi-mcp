# Tennis Prediction Market System - Project Documentation

## Project Overview

A machine learning system for predicting tennis match outcomes and identifying value bets on prediction markets (Kalshi, Polymarket). This is a learning project combining live sports data pipelines, ML model training, and multi-agent decision frameworks.

**Primary Goals:**
1. Build a live tennis data pipeline (stream recent matches, update ratings)
2. Enhance ML predictions with live form metrics
3. Identify market inefficiencies (edge detection)
4. Experiment with multi-agent debate for sports betting
5. Learn production ML (data engineering, feature engineering, deployment)

---

## Technical Roadmap

### Phase 1: Project Setup & Data Pipeline (Weeks 1-2)

**Objective:** Get live data flowing into PostgreSQL

**Tasks:**
- [ ] Reorganize project structure (parent directory)
- [ ] Set up PostgreSQL database with schema
- [ ] Build RapidAPI fetcher for daily match results
- [ ] Implement ELO rating update logic
- [ ] Set up Prefect for daily scheduling
- [ ] Create feature engineering pipeline

**Deliverables:**
- Working data pipeline fetching daily matches
- PostgreSQL database with normalized schema
- Automated ELO updates after each match
- Prefect flow running daily at 4 AM

**Success Criteria:**
- Can fetch yesterday's match results automatically
- ELO ratings update correctly
- No data duplication on re-runs

---

### Phase 2: Model Enhancement (Weeks 3-4)

**Objective:** Integrate live features into kalshi-mcp predictions

**Tasks:**
- [ ] Add live features to kalshi-mcp inference
- [ ] Compare predictions: historical-only vs historical+live
- [ ] Implement fatigue metrics (court time last 7 days)
- [ ] Add surface transition features
- [ ] Create time-decayed H2H calculations
- [ ] Validate improvements with backtesting

**Deliverables:**
- Enhanced prediction engine with live features
- Comparison report (old vs new model accuracy)
- Feature importance analysis

**Success Criteria:**
- Live features improve prediction accuracy by >5%
- Model handles missing data gracefully
- Predictions update within 1 hour of match completion

---

### Phase 3: Paper Trading (Weeks 5-6)

**Objective:** Track predictions without risking money

**Tasks:**
- [ ] Build paper trading tracker
- [ ] Log all predictions with confidence levels
- [ ] Track calibration (are 60% predictions winning 60%?)
- [ ] Measure edge over market prices
- [ ] Implement Kelly criterion position sizing
- [ ] Create performance dashboard

**Deliverables:**
- 30-day paper trading log
- Calibration curve analysis
- ROI simulation report
- Performance metrics (accuracy, edge, Sharpe ratio)

**Success Criteria:**
- System runs autonomously for 30 days
- Clear evidence of positive edge (>3% over market)
- Calibration within 5% of predicted probabilities

---

### Phase 4: Live Betting (Weeks 7+)

**Objective:** Deploy with small stakes on Kalshi

**Tasks:**
- [ ] Set up Kalshi API integration
- [ ] Implement order placement logic
- [ ] Add risk management (max position size, daily limits)
- [ ] Create monitoring/alerting system
- [ ] Track actual vs paper trading performance
- [ ] Iterate on model based on results

**Deliverables:**
- Live trading bot (dry-run mode first)
- Risk management framework
- Performance tracking dashboard
- Weekly review reports

**Success Criteria:**
- System executes trades correctly
- Risk limits enforced
- Performance matches paper trading expectations

---

### Phase 5: Multi-Agent Debate (Optional, Weeks 8+)

**Objective:** Experiment with TradingAgents-style debate framework

**Tasks:**
- [ ] Design tennis-specific agent roles
- [ ] Implement bull/bear researcher debate
- [ ] Add risk management agent
- [ ] Create portfolio manager decision logic
- [ ] Compare single-model vs multi-agent predictions
- [ ] Track debate quality over time

**Deliverables:**
- Multi-agent debate framework for tennis
- Comparison report (single vs multi-agent)
- Debate transcript examples

**Success Criteria:**
- Multi-agent approach adds value (>2% improvement)
- Debates are coherent and actionable
- System can explain reasoning

---

## Tech Stack

### Core Infrastructure

| Component | Technology | Rationale | Cost |
|-----------|-----------|-----------|------|
| Database | PostgreSQL | Handles concurrent writes, JSONB for API logs, time-series support | Free |
| Data Pipeline | Prefect 3.0 | Python-native, retries, scheduling, UI, lightweight | Free |
| ML Model | XGBoost + ELO | Proven tennis prediction approach, interpretable | Free |
| Orchestration | Prefect Cloud (optional) | Managed scheduling, monitoring | Free tier |

### Data Sources

| Source | Use Case | Update Frequency | Cost |
|--------|----------|------------------|------|
| Jeff Sackmann (GitHub) | Historical training data (80K+ matches) | Monthly | Free |
| RapidAPI (TennisApi1) | Live match results, current scores | Real-time | $8-15/mo |
| Flashscore (scraping) | Backup data source | Near real-time | Free (requires proxy) |
| ATP Tour API | Official rankings, tournament info | Daily | Free (limited) |

### Prediction Markets

| Platform | API Access | Notes |
|----------|-----------|------------|-------|
| Kalshi | REST + WebSocket | US-friendly, good API docs |
| Polymarket | CLOB API (py-clob-client) | Requires crypto wallet |

### Development Tools

| Tool | Purpose |
|------|---------|
| Python 3.12+ | Primary language |
| SQLAlchemy | Database ORM |
| Pandas | Data manipulation |
| Scikit-learn | ML utilities |
| Streamlit | Dashboard (optional) |
| Docker | Containerization (optional) |

---

## Architecture Overview

### Data Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    DATA INGESTION LAYER                      │
├─────────────────────────────────────────────────────────────┤
│  RapidAPI ──┐                                               │
│  Sackmann ──┼──> Fetchers ──> Processors ──> PostgreSQL     │
│  Scraping ──┘        │              │                       │
│                      └──> Logs      └──> ELO Updates        │
└─────────────────────────────────────────────────────────────┘
                            │
                            v
┌─────────────────────────────────────────────────────────────┐
│                  FEATURE ENGINEERING LAYER                   │
├─────────────────────────────────────────────────────────────┤
│  Raw Data ──> Feature Extractor ──> Feature Matrix          │
│                  │                                          │
│                  ├──> Fatigue Metrics (court time 7d)       │
│                  ├──> Surface Transitions                   │
│                  ├──> Time-Decayed H2H                      │
│                  ├──> Recent Form (last 10 matches)         │
│                  └──> Ranking Pressure                      │
└─────────────────────────────────────────────────────────────┘
                            │
                            v
┌─────────────────────────────────────────────────────────────┐
│                    PREDICTION LAYER                          │
├─────────────────────────────────────────────────────────────┤
│  Features ──> XGBoost Model ──> Probability (p)             │
│                  │                                          │
│                  └──> ELO Baseline (fallback)               │
└─────────────────────────────────────────────────────────────┘
                            │
                            v
┌─────────────────────────────────────────────────────────────┐
│                     EDGE DETECTION                           │
├─────────────────────────────────────────────────────────────┤
│  Model Prob (p) ──┐                                         │
│                   ├──> Edge = p - q                          │
│  Market Price (q) ─┘        │                               │
│                             v                               │
│                    Kelly Criterion ──> Position Size          │
└─────────────────────────────────────────────────────────────┘
                            │
                            v
┌─────────────────────────────────────────────────────────────┐
│                   EXECUTION LAYER                            │
├─────────────────────────────────────────────────────────────┤
│  Position Size ──> Kalshi API ──> Order Placement           │
│                      │                                      │
│                      └──> Trade Log ──> Performance Track   │
└─────────────────────────────────────────────────────────────┘
```

### Database Schema (PostgreSQL)

```sql
-- Players table
CREATE TABLE players (
    player_id INT PRIMARY KEY,
    atp_id VARCHAR(50) UNIQUE,
    name VARCHAR(100) NOT NULL,
    hand CHAR(1),
    height_cm INT,
    country_code VARCHAR(3)
);

-- Tournaments table
CREATE TABLE tournaments (
    tournament_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    surface VARCHAR(20) CHECK (surface IN ('Hard', 'Clay', 'Grass', 'Carpet')),
    court_type VARCHAR(10) CHECK (court_type IN ('Indoor', 'Outdoor')),
    tour_level VARCHAR(10) -- 'G' (Grand Slam), 'M' (Masters 1000), 'A' (ATP 250/500)
);

-- Matches table
CREATE TABLE matches (
    match_id VARCHAR(100) PRIMARY KEY, -- Standardized: date_player1_player2
    tournament_id INT REFERENCES tournaments(tournament_id),
    match_date DATE NOT NULL,
    winner_id INT REFERENCES players(player_id),
    loser_id INT REFERENCES players(player_id),
    score VARCHAR(50),
    best_of INT DEFAULT 3,
    round VARCHAR(10),
    duration_minutes INT,
    winner_rank INT,
    loser_rank INT,
    stats JSONB -- Raw aces, df, first_serve_pct, break_points_saved
);

-- Player ratings (ELO) table
CREATE TABLE player_ratings (
    rating_id SERIAL PRIMARY KEY,
    player_id INT REFERENCES players(player_id),
    rating_date DATE NOT NULL,
    overall_elo FLOAT NOT NULL,
    hard_elo FLOAT NOT NULL,
    clay_elo FLOAT NOT NULL,
    grass_elo FLOAT NOT NULL,
    matches_played INT NOT NULL,
    UNIQUE(player_id, rating_date)
);

-- Predictions table
CREATE TABLE predictions (
    prediction_id SERIAL PRIMARY KEY,
    match_id VARCHAR(100) REFERENCES matches(match_id),
    model_version VARCHAR(50),
    player_a_id INT REFERENCES players(player_id),
    player_b_id INT REFERENCES players(player_id),
    predicted_prob_a FLOAT NOT NULL,
    market_price_a FLOAT,
    edge FLOAT,
    kelly_stake FLOAT,
    actual_outcome INT, -- 1 if player_a won, 0 otherwise
    created_at TIMESTAMP DEFAULT NOW()
);

-- Trades table (for live betting)
CREATE TABLE trades (
    trade_id SERIAL PRIMARY KEY,
    prediction_id INT REFERENCES predictions(prediction_id),
    kalshi_ticker VARCHAR(100),
    side VARCHAR(10), -- 'yes' or 'no'
    price_cents INT,
    quantity INT,
    status VARCHAR(20), -- 'pending', 'filled', 'cancelled'
    executed_at TIMESTAMP,
    settled_at TIMESTAMP,
    profit_loss FLOAT
);
```

---

## Data Sources Deep Dive

### Jeff Sackmann Tennis Data (Historical)

**Repository:** https://github.com/JeffSackmann/tennis_atp

**What You Get:**
- 80K+ ATP matches (1968-present)
- Match results, scores, rankings
- Serve statistics (aces, double faults, first serve %)
- Break point statistics
- Player metadata (hand, height, country)

**Update Frequency:** Monthly (manual updates)

**Integration:**
```python
# Load historical data
import pandas as pd

df_atp = pd.read_csv('data/raw/atp/atp_matches_2024.csv')
df_challenger = pd.read_csv('data/raw/challenger/challenger_matches_2024.csv')

# Standardize column names
# Calculate ELO ratings chronologically
# Store in PostgreSQL
```

**Limitations:**
- Not real-time (weekly/monthly updates)
- No in-play data
- Manual download required

---

### RapidAPI TennisApi1 (Live Data)

**Endpoint:** https://rapidapi.com/fluis.lacasse/api/tennisapi1

**Pricing:**
- Free tier: 50-100 requests/month
- Paid: $8-15/month for higher limits

**What You Get:**
- Live match results (updated within minutes)
- Current scores and match status
- Head-to-head records
- Tournament schedules
- Player rankings

**API Example:**
```python
import requests

url = "https://tennisapi1.p.rapidapi.com/api/matches"
headers = {
    "X-RapidAPI-Key": "your-key",
    "X-RapidAPI-Host": "tennisapi1.p.rapidapi.com"
}

# Get today's matches
response = requests.get(url, headers=headers, params={"date": "2026-01-28"})
matches = response.json()
```

**Integration Strategy:**
1. Fetch daily match results (4 AM cron job)
2. Parse and normalize player names
3. Upsert into PostgreSQL
4. Trigger ELO updates

**Challenges:**
- Player name formatting differs from Sackmann
- Requires fuzzy matching or ID mapping
- Rate limits on free tier

---

### Flashscore Scraping (Backup)

**URL:** https://www.flashscore.com

**What You Get:**
- Complete match statistics
- Live scores
- Surface-specific records
- Tournament draws

**Scraping Approach:**
```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto("https://www.flashscore.com/tennis/atp-singles/results/")
    
    # Extract match data
    matches = page.query_selector_all(".event__match")
    # Parse and store
```

**Challenges:**
- DOM structure changes break scrapers
- IP rate limiting (need proxy rotation)

**When to Use:**
- RapidAPI quota exceeded
- Need data not available via API
- Backup/redundancy

---

## Feature Engineering

### Key Predictive Features

**1. Fatigue & Workload Metrics**
```python
# Court time in last 7 days
court_time_last_7d = sum(
    match.duration_minutes 
    for match in recent_matches 
    if match.date >= today - 7 days
)

# Sets played in current tournament
sets_current_tourney = sum(
    match.sets_played 
    for match in tournament_matches
)
```

**2. Surface Transition Performance**
```python
# Days since last match on current surface
days_since_surface_switch = (
    today - last_match_on_current_surface.date
).days

# Surface win rate delta
surface_winrate_delta = (
    surface_win_rate - overall_win_rate
)
```

**3. Time-Decayed Head-to-Head**
```python
# Exponential decay: weight = e^(-λt) where λ ≈ 0.5
def decayed_h2h(matches, lambda_decay=0.5):
    total_weight = 0
    weighted_wins = 0
    
    for match in matches:
        years_ago = (today - match.date).days / 365.25
        weight = math.exp(-lambda_decay * years_ago)
        total_weight += weight
        weighted_wins += weight * match.winner
    
    return weighted_wins / total_weight if total_weight > 0 else 0.5
```

**4. Ranking Points Pressure**
```python
# Points defending this week (earned same week last year)
points_defending = get_points_earned_same_week_last_year(player_id)

# Net ranking change after tournament
net_ranking_change = current_rank - rank_before_tournament
```

**5. Recent Form**
```python
# Last 10 matches win percentage
recent_form = sum(
    1 for match in last_10_matches if match.winner == player_id
) / 10

# Last 5 matches on current surface
surface_form = sum(
    1 for match in last_5_surface_matches if match.winner == player_id
) / 5
```

---

## ELO Rating System

### Mathematical Framework

**Expected Win Probability:**
```
E_A = 1 / (1 + 10^((R_B - R_A) / 400))
```

**Rating Update:**
```
R_A' = R_A + K * (S_A - E_A)
```

Where:
- `R_A` = Player A's rating before match
- `R_B` = Player B's rating before match
- `S_A` = Actual outcome (1 if A won, 0 if lost)
- `K` = Dynamic K-factor

### Dynamic K-Factor

```python
def calculate_dynamic_k(matches_played: int, is_returning: bool = False) -> float:
    # Base K decays with experience
    base_k = 32.0 / (1.0 + 0.005 * matches_played)
    base_k = max(base_k, 12.0)  # Floor at 12
    
    # Returning from injury: faster adjustment
    if is_returning:
        base_k *= 1.5
    
    return base_k
```

### Surface-Specific ELO

Maintain four ELO ratings per player:
- Overall ELO
- Hard court ELO
- Clay court ELO
- Grass court ELO

**Blended Rating:**
```python
def get_blended_rating(overall_elo, surface_elo, weight=0.5):
    return (1 - weight) * overall_elo + weight * surface_elo
```

### Update Frequency

- **Daily:** Update ELOs sequentially after each match
- **Monthly:** Recalculate all historical ELOs (validation check)
- **Reprocessing 80K matches:** ~5 seconds in Python

---

## Model Training & Validation

### XGBoost Configuration

```python
import xgboost as xgb

model = xgb.XGBClassifier(
    n_estimators=500,
    max_depth=6,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    objective='binary:logistic',
    eval_metric='logloss'
)
```

### Walk-Forward Time-Series Split

**Never use standard k-fold cross-validation.** Tennis data is temporal.

```python
# Correct approach: chronological splits
train_data = matches[matches.date < '2024-01-01']
val_data = matches[(matches.date >= '2024-01-01') & (matches.date < '2025-01-01')]
test_data = matches[matches.date >= '2025-01-01']

# Train on past, validate on recent past, test on future
model.fit(train_X, train_y)
val_preds = model.predict(val_X)
test_preds = model.predict(test_X)
```

### Retraining Schedule

- **Monthly:** Retrain XGBoost after Grand Slams
- **Daily:** Update ELO ratings only (not XGBoost)
- **Why not daily retraining?** Prevents overfitting to noise

### Model Blending

**Option 1: Feature stacking**
```python
# Pass ELO metrics as features to XGBoost
features = [
    'elo_diff',
    'surface_elo_diff',
    'recent_form',
    'fatigue_metrics',
    # ... other features
]
```

**Option 2: Prediction stacking**
```python
# Blend XGBoost and ELO predictions
xgb_prob = xgb_model.predict_proba(X)[:, 1]
elo_prob = calculate_elo_probability(player_a, player_b)

# Logistic regression meta-learner
blended_prob = logistic_regression([xgb_prob, elo_prob])
```

---

## Edge Detection & Position Sizing

### Edge Calculation

```python
def calculate_edge(model_prob, market_price):
    """
    model_prob: Model's estimated probability (0-1)
    market_price: Market's implied probability (0-1)
    """
    edge = model_prob - market_price
    return edge
```

### Kelly Criterion

```python
def kelly_criterion(model_prob, market_price, bankroll, kelly_fraction=0.1):
    """
    Calculate optimal bet size using fractional Kelly criterion.
    
    kelly_fraction: 0.1 = 10% Kelly (conservative)
    """
    implied_prob = market_price
    
    if model_prob <= implied_prob:
        return 0.0  # No edge
    
    # Decimal odds
    b = (1.0 - implied_prob) / implied_prob
    p = model_prob
    q = 1.0 - p
    
    # Full Kelly
    full_kelly = (b * p - q) / b
    
    # Fractional Kelly (safer)
    fractional_kelly = full_kelly * kelly_fraction
    
    # Cap at 2% of bankroll per bet
    stake = min(fractional_kelly, 0.02) * bankroll
    
    return round(stake, 2)
```

### Risk Management

```python
# Position limits
MAX_BET_SIZE = 0.02  # 2% of bankroll per match
MAX_DAILY_EXPOSURE = 0.10  # 10% of bankroll per day
MIN_EDGE_THRESHOLD = 0.03  # 3% edge required

# Check before placing bet
if edge < MIN_EDGE_THRESHOLD:
    skip_bet()

if daily_exposure + new_bet > MAX_DAILY_EXPOSURE:
    skip_bet()
```

---

## Prediction Market Integration

### Kalshi API

**Documentation:** https://docs.kalshi.com/welcome

**Key Endpoints:**
```python
# Get market data
GET /markets/{ticker}

# Get order book
GET /markets/{ticker}/orderbook

# Place order
POST /portfolio/orders
{
    "ticker": "TENNIS-26MAY-FEDERER",
    "side": "yes",
    "count": 100,
    "type": "limit",
    "yes_price": 65
}
```

**Python SDK:**
```python
from kalshi_python import KalshiApiClient

client = KalshiApiClient(
    api_key="your-key",
    api_secret="your-secret"
)

# Get market
market = client.markets_api.get_market("TENNIS-26MAY-FEDERER")

# Place order
order = client.portfolio_api.create_order(
    ticker="TENNIS-26MAY-FEDERER",
    side="yes",
    count=100,
    yes_price=65
)
```

### Polymarket API

**Documentation:** https://github.com/Polymarket/py-clob-client

**Key Features:**
- Central Limit Order Book (CLOB)
- Polygon L2 transactions
- Web3 wallet signing

**Python Client:**
```python
from py_clob_client.client import ClobClient

client = ClobClient(
    host="https://clob.polymarket.com",
    key="your-private-key",
    chain_id=137  # Polygon
)

# Get market
market = client.get_market(condition_id)

# Place order
order = client.create_order({
    "token_id": token_id,
    "price": 0.65,
    "size": 100,
    "side": "BUY"
})
```

---

## Multi-Agent Debate Framework (Experimental)

### Agent Roles

**1. Form Analyst**
- Analyzes recent match results
- Evaluates fatigue and workload
- Assesses surface-specific performance

**2. Statistical Analyst**
- Runs ELO and XGBoost models
- Calculates probabilities
- Identifies historical patterns

**3. Market Analyst**
- Analyzes market prices
- Calculates edge
- Identifies favorite-longshot bias

**4. Bull Researcher**
- Argues for betting YES
- Highlights positive signals
- Challenges bear's concerns

**5. Bear Researcher**
- Argues for betting NO
- Highlights negative signals
- Challenges bull's assumptions

**6. Risk Manager**
- Evaluates position sizing
- Assesses portfolio exposure
- Recommends Kelly fraction

**7. Portfolio Manager**
- Makes final decision
- Approves/rejects trades
- Balances risk/reward

### Debate Flow

```
1. Form Analyst → Report on recent performance
2. Statistical Analyst → Report on model predictions
3. Market Analyst → Report on market prices and edge
4. Bull Researcher → Argue for bet
5. Bear Researcher → Argue against bet
6. Bull Researcher → Rebuttal
7. Bear Researcher → Rebuttal
8. Risk Manager → Assess risk
9. Portfolio Manager → Final decision
```

### Implementation Sketch

```python
class TennisBettingAgents:
    def __init__(self, prediction_engine, market_client):
        self.form_analyst = FormAnalyst()
        self.stat_analyst = StatisticalAnalyst(prediction_engine)
        self.market_analyst = MarketAnalyst(market_client)
        self.bull = BullResearcher()
        self.bear = BearResearcher()
        self.risk_mgr = RiskManager()
        self.portfolio_mgr = PortfolioManager()
    
    def analyze_match(self, player_a, player_b, surface):
        # Gather data
        form_report = self.form_analyst.analyze(player_a, player_b)
        stat_report = self.stat_analyst.analyze(player_a, player_b, surface)
        market_report = self.market_analyst.analyze(player_a, player_b)
        
        # Debate
        bull_case = self.bull.argue(form_report, stat_report, market_report)
        bear_case = self.bear.argue(form_report, stat_report, market_report)
        
        bull_rebuttal = self.bull.rebut(bear_case)
        bear_rebuttal = self.bear.rebut(bull_case)
        
        # Risk assessment
        risk_assessment = self.risk_mgr.evaluate(
            bull_case, bear_case, market_report
        )
        
        # Final decision
        decision = self.portfolio_mgr.decide(
            bull_case, bear_case, risk_assessment
        )
        
        return decision
```

---

## Deployment & Monitoring

### Prefect Pipeline

```python
from prefect import flow, task
from prefect.schedules import CronSchedule

@task(retries=3, retry_delay_seconds=60)
def fetch_daily_matches():
    """Fetch yesterday's match results from RapidAPI"""
    pass

@task
def update_database(matches):
    """Upsert matches into PostgreSQL"""
    pass

@task
def update_elo_ratings():
    """Recalculate ELO ratings sequentially"""
    pass

@task
def generate_predictions():
    """Generate predictions for today's matches"""
    pass

@task
def check_edge_and_execute():
    """Calculate edge, apply Kelly, place orders if edge > threshold"""
    pass

@flow(name="Daily Tennis Pipeline")
def daily_pipeline():
    matches = fetch_daily_matches()
    update_database(matches)
    update_elo_ratings()
    predictions = generate_predictions()
    check_edge_and_execute(predictions)

# Schedule to run daily at 4 AM
daily_pipeline.serve(
    name="daily-tennis-cron",
    schedules=[CronSchedule(cron="0 4 * * *")]
)
```

### Monitoring & Alerting

**What to Monitor:**
- Data pipeline failures (API down, rate limits)
- Model drift (edge disappearing over time)
- Database growth (storage limits)
- Prediction accuracy (calibration)

**Alerting:**
```python
from prefect.automations import Automation

# Alert if pipeline fails
automation = Automation(
    name="Pipeline Failure Alert",
    trigger={"match": {"flow_run_state": "Failed"}},
    actions=[
        # Send Slack/email notification
    ]
)
```

---


### Technical Metrics

- **Data Pipeline:**
  - Uptime: >99% (pipeline runs successfully)
  - Latency: <1 hour from match completion to database update
  - Accuracy: 100% match results captured

- **Model Performance:**
  - Accuracy: >60% (baseline is ~55% for ELO-only)
  - Calibration: Within 5% of predicted probabilities
  - Edge: >3% over market prices

- **Trading Performance:**
  - ROI: Positive after 100+ bets
  - Sharpe Ratio: >1.0
  - Max Drawdown: <20%

### Learning Metrics

- **Skills Developed:**
  - Data engineering (APIs, databases, ETL)
  - ML in production (model updates, drift detection)
  - Feature engineering (domain-specific features)
  - Multi-agent systems (debate frameworks)
  - API integration (prediction markets)

- **Portfolio Pieces:**
  - Live tennis data pipeline
  - ML model with real-time updates
  - Multi-agent betting system
  - Performance tracking dashboard

---

## Next Steps

**Immediate (This Week):**
1. Reorganize project structure (parent directory)
2. Set up PostgreSQL database
3. Create data-pipeline directory with initial structure
4. Research RapidAPI signup and pricing

**Short-term (Week 1-2):**
1. Build RapidAPI fetcher
2. Implement database schema
3. Create ELO update logic
4. Set up Prefect scheduling

**Medium-term (Week 3-4):**
1. Integrate live features into kalshi-mcp
2. Compare predictions (old vs new)
3. Validate improvements

**Long-term (Week 5+):**
1. Paper trading for 30 days
2. Evaluate performance
3. Decide on live betting

---

## Resources

### APIs & Data
- Jeff Sackmann: https://github.com/JeffSackmann/tennis_atp
- RapidAPI Tennis: https://rapidapi.com/fluis.lacasse/api/tennisapi1
- Kalshi API: https://docs.kalshi.com/welcome
- Polymarket: https://github.com/Polymarket/py-clob-client

### Tools
- Prefect: https://github.com/PrefectHQ/prefect
- XGBoost: https://xgboost.readthedocs.io/
- SQLAlchemy: https://www.sqlalchemy.org/
- Streamlit: https://streamlit.io/

### Reference Projects
- buildoak/tennis-xgboost-autoresearch: https://github.com/buildoak/tennis-xgboost-autoresearch
- Kayrakalkan/ml_tennis_matchs_predict: https://github.com/Kayrakalkan/ml_tennis_matchs_predict


## Contact & Support

This is a personal learning project. For questions or collaboration:
- GitHub Issues: [your-repo-url]
- Email: [your-email]

---

**Last Updated:** 2026-01-28
**Version:** 1.0.0
