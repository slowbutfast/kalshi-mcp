# Tennis Prediction System - Architecture & Technical Design

## System Overview

The tennis prediction system is a multi-layered machine learning pipeline that ingests live sports data, calculates player ratings, generates predictions, and identifies value bets on prediction markets.

```
┌─────────────────────────────────────────────────────────────────┐
│                         DATA LAYER                               │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │  Sackmann    │  │  RapidAPI    │  │  Flashscore  │          │
│  │  (Historical)│  │  (Live)      │  │  (Backup)    │          │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘          │
│         └─────────────────┼─────────────────┘                   │
│                           v                                     │
│              ┌────────────────────────┐                        │
│              │  Name Normalization    │                        │
│              │  & Data Validation     │                        │
│              └───────────┬────────────┘                        │
└──────────────────────────┼──────────────────────────────────────┘
                           │
                           v
┌─────────────────────────────────────────────────────────────────┐
│                      STORAGE LAYER                               │
├─────────────────────────────────────────────────────────────────┤
│                    ┌──────────────────┐                         │
│                    │   PostgreSQL     │                         │
│                    │                  │                         │
│                    │  • players       │                         │
│                    │  • tournaments   │                         │
│                    │  • matches       │                         │
│                    │  • player_ratings│                         │
│                    │  • predictions   │                         │
│                    │  • trades        │                         │
│                    └────────┬─────────┘                         │
└─────────────────────────────┼───────────────────────────────────┘
                              │
                              v
┌─────────────────────────────────────────────────────────────────┐
│                  PROCESSING LAYER                                │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              ELO Rating Engine                            │  │
│  │  • Surface-specific ratings (hard/clay/grass)            │  │
│  │  • Dynamic K-factors                                     │  │
│  │  • Sequential updates                                    │  │
│  └─────────────────────────┬────────────────────────────────┘  │
│                            │                                    │
│  ┌─────────────────────────v────────────────────────────────┐  │
│  │           Feature Engineering Engine                      │  │
│  │  • Fatigue metrics (court time 7d/14d)                   │  │
│  │  • Surface transition performance                        │  │
│  │  • Time-decayed H2H                                      │  │
│  │  • Recent form (last 10 matches)                         │  │
│  │  • Ranking pressure                                      │  │
│  └─────────────────────────┬────────────────────────────────┘  │
└─────────────────────────────┼───────────────────────────────────┘
                              │
                              v
┌─────────────────────────────────────────────────────────────────┐
│                   PREDICTION LAYER                               │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              XGBoost Model                                │  │
│  │  • Trained on 80K+ historical matches                    │  │
│  │  • Monthly retraining with walk-forward validation       │  │
│  │  • Features: ELO diffs, fatigue, surface, H2H            │  │
│  └─────────────────────────┬────────────────────────────────┘  │
│                            │                                    │
│  ┌─────────────────────────v────────────────────────────────┐  │
│  │              ELO Baseline (Fallback)                      │  │
│  │  • Mathematical expectation formula                      │  │
│  │  • Used when XGBoost unavailable                         │  │
│  └─────────────────────────┬────────────────────────────────┘  │
│                            │                                    │
│  ┌─────────────────────────v────────────────────────────────┐  │
│  │           Model Blending (Optional)                       │  │
│  │  • Logistic regression meta-learner                      │  │
│  │  • Combines XGBoost + ELO predictions                    │  │
│  └─────────────────────────┬────────────────────────────────┘  │
└─────────────────────────────┼───────────────────────────────────┘
                              │
                              v
┌─────────────────────────────────────────────────────────────────┐
│                    EDGE DETECTION                                │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Model Probability (p) ───┐                              │  │
│  │                           ├──> Edge = p - q              │  │
│  │  Market Price (q) ────────┘                              │  │
│  └─────────────────────────┬────────────────────────────────┘  │
│                            │                                    │
│  ┌─────────────────────────v────────────────────────────────┐  │
│  │           Kelly Criterion Position Sizing                 │  │
│  │  • Optimal bet size based on edge                        │  │
│  │  • Fractional Kelly (10% = conservative)                 │  │
│  │  • Max 2% bankroll per bet                               │  │
│  └─────────────────────────┬────────────────────────────────┘  │
└─────────────────────────────┼───────────────────────────────────┘
                              │
                              v
┌─────────────────────────────────────────────────────────────────┐
│                   EXECUTION LAYER                                │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Risk Management                              │  │
│  │  • Max daily exposure (10% bankroll)                     │  │
│  │  • Min edge threshold (3%)                               │  │
│  │  • Position limits                                       │  │
│  └─────────────────────────┬────────────────────────────────┘  │
│                            │                                    │
│  ┌─────────────────────────v────────────────────────────────┐  │
│  │              Kalshi/Polymarket API                        │  │
│  │  • Order placement                                       │  │
│  │  • Position tracking                                     │  │
│  │  • Settlement monitoring                                 │  │
│  └─────────────────────────┬────────────────────────────────┘  │
│                            │                                    │
│  ┌─────────────────────────v────────────────────────────────┐  │
│  │              Performance Tracking                         │  │
│  │  • Trade log                                             │  │
│  │  • ROI calculation                                       │  │
│  │  • Calibration analysis                                  │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Component Design

### 1. Data Ingestion Layer

**Responsibility:** Fetch match data from multiple sources, normalize, validate

**Key Classes:**

```python
# Base fetcher interface
class BaseTennisFetcher:
    def fetch_matches(self, date: str) -> List[Match]:
        raise NotImplementedError
    
    def fetch_player_stats(self, player_id: str) -> PlayerStats:
        raise NotImplementedError

# Implementations
class SackmannFetcher(BaseTennisFetcher):
    """Loads historical CSV data"""
    pass

class RapidAPIFetcher(BaseTennisFetcher):
    """Fetches live data via REST API"""
    pass

class FlashscoreScraper(BaseTennisFetcher):
    """Scrapes data as backup"""
    pass
```

**Data Flow:**
1. Fetcher retrieves raw data
2. Parser converts to internal format
3. Validator checks for anomalies
4. Normalizer maps player names to IDs
5. Upsert to PostgreSQL

---

### 2. Storage Layer (PostgreSQL)

**Schema Design Principles:**
- Normalized tables for players, tournaments, matches
- JSONB columns for flexible statistics storage
- Indexes on frequently queried columns
- Foreign key constraints for referential integrity

**Key Tables:**

```sql
-- Players (canonical player records)
CREATE TABLE players (
    player_id INT PRIMARY KEY,
    atp_id VARCHAR(50) UNIQUE,
    name VARCHAR(100) NOT NULL,
    hand CHAR(1),
    height_cm INT,
    country_code VARCHAR(3),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Player aliases (name normalization)
CREATE TABLE player_aliases (
    alias_id SERIAL PRIMARY KEY,
    player_id INT REFERENCES players(player_id),
    alias_name VARCHAR(100) UNIQUE NOT NULL,
    source VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Tournaments
CREATE TABLE tournaments (
    tournament_id SERIAL PRIMARY KEY,
    atp_id VARCHAR(50) UNIQUE,
    name VARCHAR(100) NOT NULL,
    surface VARCHAR(20) CHECK (surface IN ('Hard', 'Clay', 'Grass', 'Carpet')),
    court_type VARCHAR(10) CHECK (court_type IN ('Indoor', 'Outdoor')),
    tour_level VARCHAR(10),
    start_date DATE,
    end_date DATE
);

-- Matches (core data)
CREATE TABLE matches (
    match_id VARCHAR(100) PRIMARY KEY,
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
    winner_elo_pre FLOAT,
    loser_elo_pre FLOAT,
    stats JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Player ratings (ELO time series)
CREATE TABLE player_ratings (
    rating_id SERIAL PRIMARY KEY,
    player_id INT REFERENCES players(player_id),
    rating_date DATE NOT NULL,
    overall_elo FLOAT NOT NULL,
    hard_elo FLOAT NOT NULL,
    clay_elo FLOAT NOT NULL,
    grass_elo FLOAT NOT NULL,
    matches_played INT NOT NULL,
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(player_id, rating_date)
);

-- Predictions
CREATE TABLE predictions (
    prediction_id SERIAL PRIMARY KEY,
    match_id VARCHAR(100) REFERENCES matches(match_id),
    model_version VARCHAR(50) NOT NULL,
    player_a_id INT REFERENCES players(player_id),
    player_b_id INT REFERENCES players(player_id),
    surface VARCHAR(20),
    predicted_prob_a FLOAT NOT NULL,
    predicted_prob_b FLOAT NOT NULL,
    market_price_a FLOAT,
    market_price_b FLOAT,
    edge_a FLOAT,
    edge_b FLOAT,
    kelly_stake_a FLOAT,
    kelly_stake_b FLOAT,
    features JSONB,
    actual_outcome INT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Trades
CREATE TABLE trades (
    trade_id SERIAL PRIMARY KEY,
    prediction_id INT REFERENCES predictions(prediction_id),
    platform VARCHAR(20) NOT NULL,
    ticker VARCHAR(100) NOT NULL,
    side VARCHAR(10) NOT NULL,
    price_cents INT NOT NULL,
    quantity INT NOT NULL,
    status VARCHAR(20) NOT NULL,
    executed_at TIMESTAMP,
    settled_at TIMESTAMP,
    profit_loss FLOAT,
    created_at TIMESTAMP DEFAULT NOW()
);
```

**Indexes:**
```sql
-- Speed up common queries
CREATE INDEX idx_matches_date ON matches(match_date);
CREATE INDEX idx_matches_winner ON matches(winner_id);
CREATE INDEX idx_matches_loser ON matches(loser_id);
CREATE INDEX idx_player_ratings_player_date ON player_ratings(player_id, rating_date);
CREATE INDEX idx_predictions_match ON predictions(match_id);
CREATE INDEX idx_predictions_created ON predictions(created_at);
```

---

### 3. ELO Rating Engine

**Responsibility:** Calculate and update player ratings after each match

**Algorithm:**

```python
class ELORatingEngine:
    def __init__(self, base_k=32.0, min_k=12.0):
        self.base_k = base_k
        self.min_k = min_k
    
    def calculate_dynamic_k(self, matches_played: int, is_returning: bool = False) -> float:
        """Dynamic K-factor based on experience"""
        k = self.base_k / (1.0 + 0.005 * matches_played)
        k = max(k, self.min_k)
        
        if is_returning:
            k *= 1.5
        
        return k
    
    def expected_probability(self, rating_a: float, rating_b: float) -> float:
        """ELO expectation formula"""
        return 1.0 / (1.0 + 10.0 ** ((rating_b - rating_a) / 400.0))
    
    def update_rating(
        self,
        rating: float,
        expected: float,
        actual: float,
        k_factor: float
    ) -> float:
        """Update rating after match"""
        return rating + k_factor * (actual - expected)
    
    def process_match(self, match: Match, ratings: Dict[int, PlayerRatings]):
        """Process a single match and update ratings"""
        winner = match.winner_id
        loser = match.loser_id
        surface = match.surface.lower()
        
        # Get current ratings
        winner_ratings = ratings[winner]
        loser_ratings = ratings[loser]
        
        # Get surface-specific ELO
        winner_elo = getattr(winner_ratings, f'{surface}_elo')
        loser_elo = getattr(loser_ratings, f'{surface}_elo')
        
        # Calculate K-factors
        winner_k = self.calculate_dynamic_k(winner_ratings.matches_played)
        loser_k = self.calculate_dynamic_k(loser_ratings.matches_played)
        
        # Calculate expected probabilities
        winner_expected = self.expected_probability(winner_elo, loser_elo)
        loser_expected = 1.0 - winner_expected
        
        # Update ratings (winner actual=1, loser actual=0)
        new_winner_elo = self.update_rating(winner_elo, winner_expected, 1.0, winner_k)
        new_loser_elo = self.update_rating(loser_elo, loser_expected, 0.0, loser_k)
        
        # Update rating objects
        setattr(winner_ratings, f'{surface}_elo', new_winner_elo)
        setattr(loser_ratings, f'{surface}_elo', new_loser_elo)
        
        # Update overall ELO (weighted average)
        winner_ratings.overall_elo = self._blend_ratings(winner_ratings)
        loser_ratings.overall_elo = self._blend_ratings(loser_ratings)
        
        # Increment match count
        winner_ratings.matches_played += 1
        loser_ratings.matches_played += 1
        
        return winner_ratings, loser_ratings
    
    def _blend_ratings(self, ratings: PlayerRatings, surface_weight: float = 0.5) -> float:
        """Blend surface-specific ELO with overall ELO"""
        return (1 - surface_weight) * ratings.overall_elo + surface_weight * ratings.hard_elo
```

**Update Strategy:**
- **Sequential:** Process matches in chronological order
- **Daily:** Update after each day's matches
- **Historical:** Recalculate all ratings when new data added (validation)

---

### 4. Feature Engineering Engine

**Responsibility:** Transform raw match data into predictive features

**Feature Categories:**

```python
class FeatureEngineer:
    def __init__(self, db_connection):
        self.db = db_connection
    
    def engineer_features(self, player_a_id: int, player_b_id: int, 
                         surface: str, match_date: str) -> Dict:
        """Generate all features for a match"""
        
        features = {}
        
        # 1. ELO-based features
        features.update(self._elo_features(player_a_id, player_b_id, surface, match_date))
        
        # 2. Fatigue metrics
        features.update(self._fatigue_features(player_a_id, player_b_id, match_date))
        
        # 3. Recent form
        features.update(self._form_features(player_a_id, player_b_id, surface, match_date))
        
        # 4. Surface transition
        features.update(self._surface_transition_features(player_a_id, player_b_id, 
                                                         surface, match_date))
        
        # 5. Head-to-head
        features.update(self._h2h_features(player_a_id, player_b_id, match_date))
        
        # 6. Ranking pressure
        features.update(self._ranking_pressure_features(player_a_id, player_b_id, match_date))
        
        return features
    
    def _elo_features(self, player_a_id, player_b_id, surface, match_date) -> Dict:
        """ELO-based features"""
        ratings_a = self._get_ratings(player_a_id, match_date)
        ratings_b = self._get_ratings(player_b_id, match_date)
        
        surface_elo_a = getattr(ratings_a, f'{surface}_elo')
        surface_elo_b = getattr(ratings_b, f'{surface}_elo')
        
        return {
            'elo_diff': ratings_a.overall_elo - ratings_b.overall_elo,
            'surface_elo_diff': surface_elo_a - surface_elo_b,
            'elo_ratio': ratings_a.overall_elo / ratings_b.overall_elo,
            'matches_played_diff': ratings_a.matches_played - ratings_b.matches_played
        }
    
    def _fatigue_features(self, player_a_id, player_b_id, match_date) -> Dict:
        """Fatigue and workload metrics"""
        
        # Court time in last 7 days
        court_time_7d_a = self._get_court_time(player_a_id, match_date, days=7)
        court_time_7d_b = self._get_court_time(player_b_id, match_date, days=7)
        
        # Court time in last 14 days
        court_time_14d_a = self._get_court_time(player_a_id, match_date, days=14)
        court_time_14d_b = self._get_court_time(player_b_id, match_date, days=14)
        
        # Matches played in last 7 days
        matches_7d_a = self._get_matches_played(player_a_id, match_date, days=7)
        matches_7d_b = self._get_matches_played(player_b_id, match_date, days=7)
        
        return {
            'court_time_7d_diff': court_time_7d_a - court_time_7d_b,
            'court_time_14d_diff': court_time_14d_a - court_time_14d_b,
            'matches_7d_diff': matches_7d_a - matches_7d_b,
            'court_time_7d_a': court_time_7d_a,
            'court_time_7d_b': court_time_7d_b
        }
    
    def _form_features(self, player_a_id, player_b_id, surface, match_date) -> Dict:
        """Recent form metrics"""
        
        # Last 10 matches win rate
        form_10_a = self._get_recent_win_rate(player_a_id, match_date, n=10)
        form_10_b = self._get_recent_win_rate(player_b_id, match_date, n=10)
        
        # Last 5 matches on surface
        form_5_surface_a = self._get_recent_win_rate(player_a_id, match_date, n=5, surface=surface)
        form_5_surface_b = self._get_recent_win_rate(player_b_id, match_date, n=5, surface=surface)
        
        return {
            'form_10_diff': form_10_a - form_10_b,
            'form_5_surface_diff': form_5_surface_a - form_5_surface_b,
            'form_10_a': form_10_a,
            'form_10_b': form_10_b
        }
    
    def _surface_transition_features(self, player_a_id, player_b_id, 
                                    surface, match_date) -> Dict:
        """Surface transition performance"""
        
        # Days since last match on this surface
        days_since_a = self._get_days_since_surface(player_a_id, surface, match_date)
        days_since_b = self._get_days_since_surface(player_b_id, surface, match_date)
        
        # Surface win rate delta
        surface_winrate_a = self._get_surface_win_rate(player_a_id, surface, match_date)
        overall_winrate_a = self._get_overall_win_rate(player_a_id, match_date)
        surface_winrate_b = self._get_surface_win_rate(player_b_id, surface, match_date)
        overall_winrate_b = self._get_overall_win_rate(player_b_id, match_date)
        
        return {
            'days_since_surface_diff': days_since_a - days_since_b,
            'surface_winrate_delta_a': surface_winrate_a - overall_winrate_a,
            'surface_winrate_delta_b': surface_winrate_b - overall_winrate_b
        }
    
    def _h2h_features(self, player_a_id, player_b_id, match_date) -> Dict:
        """Head-to-head features with time decay"""
        
        h2h_matches = self._get_h2h_matches(player_a_id, player_b_id, match_date)
        
        if not h2h_matches:
            return {
                'h2h_win_rate_a': 0.5,
                'h2h_matches': 0,
                'h2h_decayed_a': 0.5
            }
        
        # Raw H2H
        wins_a = sum(1 for m in h2h_matches if m.winner_id == player_a_id)
        h2h_win_rate_a = wins_a / len(h2h_matches)
        
        # Time-decayed H2H
        decayed_a = self._calculate_decayed_h2h(h2h_matches, player_a_id, match_date)
        
        return {
            'h2h_win_rate_a': h2h_win_rate_a,
            'h2h_matches': len(h2h_matches),
            'h2h_decayed_a': decayed_a
        }
    
    def _calculate_decayed_h2h(self, matches, player_id, current_date, 
                               lambda_decay=0.5) -> float:
        """Calculate time-decayed H2H win rate"""
        total_weight = 0
        weighted_wins = 0
        
        for match in matches:
            years_ago = (current_date - match.match_date).days / 365.25
            weight = math.exp(-lambda_decay * years_ago)
            total_weight += weight
            
            if match.winner_id == player_id:
                weighted_wins += weight
        
        return weighted_wins / total_weight if total_weight > 0 else 0.5
```

---

### 5. Prediction Layer

**XGBoost Model:**

```python
import xgboost as xgb
import joblib

class TennisPredictor:
    def __init__(self, model_path='models/xgboost_tennis_model.json'):
        self.model = xgb.XGBClassifier()
        
        if os.path.exists(model_path):
            self.model.load_model(model_path)
        else:
            raise FileNotFoundError(f"Model not found at {model_path}")
    
    def predict(self, features: Dict) -> Tuple[float, float]:
        """Predict match probabilities"""
        
        # Convert features to DataFrame
        X = pd.DataFrame([features])
        
        # Get probability
        prob_a = self.model.predict_proba(X)[0, 1]
        prob_b = 1.0 - prob_a
        
        return prob_a, prob_b
    
    def predict_with_confidence(self, features: Dict) -> Dict:
        """Predict with confidence interval"""
        
        prob_a, prob_b = self.predict(features)
        
        # Simple confidence based on feature quality
        confidence = self._calculate_confidence(features)
        
        return {
            'prob_a': prob_a,
            'prob_b': prob_b,
            'confidence': confidence
        }
    
    def _calculate_confidence(self, features: Dict) -> float:
        """Calculate prediction confidence"""
        
        # Higher confidence if:
        # - More H2H matches
        # - More recent matches
        # - Similar ELO ratings (closer matches are harder)
        
        h2h_matches = features.get('h2h_matches', 0)
        elo_diff = abs(features.get('elo_diff', 0))
        
        # Normalize to 0-1
        h2h_confidence = min(h2h_matches / 10, 1.0)
        elo_confidence = 1.0 / (1.0 + elo_diff / 200)
        
        return 0.5 * h2h_confidence + 0.5 * elo_confidence
```

**Model Training:**

```python
def train_model(train_data, val_data, test_data):
    """Train XGBoost with walk-forward validation"""
    
    # Prepare features
    X_train = train_data[feature_columns]
    y_train = train_data['winner_label']
    
    X_val = val_data[feature_columns]
    y_val = val_data['winner_label']
    
    X_test = test_data[feature_columns]
    y_test = test_data['winner_label']
    
    # Train model
    model = xgb.XGBClassifier(
        n_estimators=500,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        objective='binary:logistic',
        eval_metric='logloss',
        early_stopping_rounds=50
    )
    
    model.fit(
        X_train, y_train,
        eval_set=[(X_val, y_val)],
        verbose=True
    )
    
    # Evaluate
    val_preds = model.predict(X_val)
    val_accuracy = accuracy_score(y_val, val_preds)
    
    test_preds = model.predict(X_test)
    test_accuracy = accuracy_score(y_test, test_preds)
    
    print(f"Validation accuracy: {val_accuracy:.3f}")
    print(f"Test accuracy: {test_accuracy:.3f}")
    
    # Feature importance
    importance = model.feature_importances_
    feature_importance = dict(zip(feature_columns, importance))
    
    return model, feature_importance
```

---

### 6. Edge Detection & Position Sizing

```python
class EdgeCalculator:
    def __init__(self, min_edge_threshold=0.03, max_position_pct=0.02):
        self.min_edge_threshold = min_edge_threshold
        self.max_position_pct = max_position_pct
    
    def calculate_edge(self, model_prob: float, market_price: float) -> float:
        """Calculate edge between model and market"""
        return model_prob - market_price
    
    def should_bet(self, edge: float) -> bool:
        """Determine if edge is sufficient"""
        return edge >= self.min_edge_threshold
    
    def calculate_kelly_stake(
        self,
        model_prob: float,
        market_price: float,
        bankroll: float,
        kelly_fraction: float = 0.1
    ) -> float:
        """Calculate optimal bet size using fractional Kelly"""
        
        if model_prob <= market_price:
            return 0.0  # No edge
        
        # Decimal odds
        b = (1.0 - market_price) / market_price
        p = model_prob
        q = 1.0 - p
        
        # Full Kelly
        full_kelly = (b * p - q) / b
        
        # Fractional Kelly (conservative)
        fractional_kelly = full_kelly * kelly_fraction
        
        # Cap at max position size
        stake = min(fractional_kelly, self.max_position_pct) * bankroll
        
        return round(stake, 2)
    
    def evaluate_opportunity(
        self,
        match_id: str,
        player_a_id: int,
        player_b_id: int,
        model_prob_a: float,
        market_price_a: float,
        bankroll: float
    ) -> Dict:
        """Evaluate betting opportunity"""
        
        # Calculate edge for both sides
        edge_a = self.calculate_edge(model_prob_a, market_price_a)
        edge_b = self.calculate_edge(1 - model_prob_a, 1 - market_price_a)
        
        # Determine best side
        if edge_a > edge_b and self.should_bet(edge_a):
            side = 'a'
            edge = edge_a
            market_price = market_price_a
            prob = model_prob_a
        elif edge_b > edge_a and self.should_bet(edge_b):
            side = 'b'
            edge = edge_b
            market_price = 1 - market_price_a
            prob = 1 - model_prob_a
        else:
            return {
                'should_bet': False,
                'reason': 'No sufficient edge'
            }
        
        # Calculate stake
        stake = self.calculate_kelly_stake(prob, market_price, bankroll)
        
        return {
            'should_bet': True,
            'side': side,
            'edge': edge,
            'market_price': market_price,
            'model_prob': prob,
            'stake': stake,
            'stake_pct': stake / bankroll
        }
```

---

## Orchestration with Prefect

```python
from prefect import flow, task
from prefect.schedules import CronSchedule
from datetime import datetime

@task(retries=3, retry_delay_seconds=60)
def fetch_daily_matches():
    """Fetch yesterday's match results"""
    fetcher = RapidAPIFetcher()
    matches = fetcher.fetch_yesterday_matches()
    return matches

@task
def validate_and_store(matches):
    """Validate and store matches in database"""
    validator = DataValidator()
    storage = MatchStorage()
    
    valid_matches = []
    for match in matches:
        if validator.validate(match):
            storage.upsert(match)
            valid_matches.append(match)
    
    return valid_matches

@task
def update_elo_ratings():
    """Update player ELO ratings"""
    engine = ELORatingEngine()
    engine.update_all_ratings()

@task
def generate_predictions():
    """Generate predictions for today's matches"""
    predictor = TennisPredictor()
    feature_engineer = FeatureEngineer()
    
    today_matches = get_todays_schedule()
    predictions = []
    
    for match in today_matches:
        features = feature_engineer.engineer_features(
            match.player_a_id,
            match.player_b_id,
            match.surface,
            match.match_date
        )
        
        prob_a, prob_b = predictor.predict(features)
        
        predictions.append({
            'match_id': match.match_id,
            'prob_a': prob_a,
            'prob_b': prob_b,
            'features': features
        })
    
    return predictions

@task
def evaluate_and_execute(predictions, bankroll):
    """Evaluate edge and execute trades"""
    edge_calc = EdgeCalculator()
    market_client = KalshiClient()
    
    for pred in predictions:
        market_price = market_client.get_market_price(pred['match_id'])
        
        opportunity = edge_calc.evaluate_opportunity(
            pred['match_id'],
            pred['player_a_id'],
            pred['player_b_id'],
            pred['prob_a'],
            market_price,
            bankroll
        )
        
        if opportunity['should_bet']:
            market_client.place_order(
                ticker=pred['match_id'],
                side=opportunity['side'],
                price=opportunity['market_price'],
                quantity=opportunity['stake']
            )

@flow(name="Daily Tennis Pipeline")
def daily_pipeline():
    """Main daily pipeline"""
    print(f"Starting pipeline at {datetime.now()}")
    
    # Fetch and store data
    matches = fetch_daily_matches()
    validate_and_store(matches)
    
    # Update ratings
    update_elo_ratings()
    
    # Generate predictions
    predictions = generate_predictions()
    
    # Execute trades
    bankroll = get_current_bankroll()
    evaluate_and_execute(predictions, bankroll)
    
    print("Pipeline completed!")

# Schedule to run daily at 4 AM
daily_pipeline.serve(
    name="daily-tennis-cron",
    schedules=[CronSchedule(cron="0 4 * * *")]
)
```

---

## Monitoring & Alerting

```python
from prefect.automations import Automation
from prefect.events import Event

# Alert on pipeline failure
failure_automation = Automation(
    name="Pipeline Failure Alert",
    trigger={"match": {"flow_run_state": "Failed"}},
    actions=[
        # Send Slack notification
        # Send email
    ]
)

# Alert on model drift
def check_model_drift():
    """Check if model performance is degrading"""
    
    # Compare recent predictions vs actual outcomes
    recent_predictions = get_recent_predictions(days=30)
    
    accuracy = calculate_accuracy(recent_predictions)
    
    if accuracy < 0.55:  # Below threshold
        send_alert("Model accuracy below threshold")

# Alert on edge disappearing
def check_edge_health():
    """Check if edge is still positive"""
    
    recent_trades = get_recent_trades(days=30)
    roi = calculate_roi(recent_trades)
    
    if roi < 0:
        send_alert("Negative ROI detected")
```

---

## Deployment Options

### Option 1: Local Machine (Development)

```bash
# Run pipeline locally
python src/pipeline.py

# Or use Prefect agent
prefect agent start -q default
```

**Pros:** Free, easy to debug
**Cons:** Requires machine to be on 24/7

### Option 2: VPS (Production)

```bash
# Deploy to DigitalOcean/AWS EC2
# $5-20/month for basic VPS

# Set up systemd service
sudo systemctl enable tennis-pipeline
sudo systemctl start tennis-pipeline
```

**Pros:** Reliable, always-on
**Cons:** Monthly cost, requires maintenance

### Option 3: Cloud Functions (Serverless)

```python
# AWS Lambda / GCP Cloud Functions
# Pay per execution

def lambda_handler(event, context):
    daily_pipeline()
    return {'status': 'success'}
```

**Pros:** No server management, scales automatically
**Cons:** Cold starts, limited execution time

---

## Next Steps

1. **Implement core classes** - Fetchers, ELO engine, feature engineer
2. **Set up database** - Create schema, test upserts
3. **Train initial model** - Use Sackmann data
4. **Test pipeline** - Run end-to-end with mock data
5. **Deploy** - Start with local, move to VPS
6. **Monitor** - Track performance, iterate

