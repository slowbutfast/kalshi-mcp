# Tennis Feature Engineering Guide

## Overview

Feature engineering is the most critical component of the tennis prediction system. This guide details how to transform raw match data into predictive features that capture player form, fatigue, surface preferences, and historical matchups.

---

## Feature Categories

### 1. ELO-Based Features

**Purpose:** Capture player skill levels and surface-specific performance

```python
def elo_features(player_a_id, player_b_id, surface, match_date):
    """Generate ELO-based features"""
    
    # Get current ratings
    ratings_a = get_player_ratings(player_a_id, match_date)
    ratings_b = get_player_ratings(player_b_id, match_date)
    
    # Surface-specific ELO
    surface_elo_a = get_surface_elo(ratings_a, surface)
    surface_elo_b = get_surface_elo(ratings_b, surface)
    
    features = {
        # Overall ELO difference
        'elo_diff': ratings_a.overall_elo - ratings_b.overall_elo,
        
        # Surface-specific ELO difference
        'surface_elo_diff': surface_elo_a - surface_elo_b,
        
        # ELO ratio (normalized)
        'elo_ratio': ratings_a.overall_elo / ratings_b.overall_elo,
        
        # Experience difference
        'matches_played_diff': ratings_a.matches_played - ratings_b.matches_played,
        
        # Individual ratings (for model to learn interactions)
        'elo_a': ratings_a.overall_elo,
        'elo_b': ratings_b.overall_elo,
        'surface_elo_a': surface_elo_a,
        'surface_elo_b': surface_elo_b,
        
        # Rating uncertainty (fewer matches = less certain)
        'confidence_a': min(ratings_a.matches_played / 50, 1.0),
        'confidence_b': min(ratings_b.matches_played / 50, 1.0)
    }
    
    return features
```

**Key Insights:**
- `surface_elo_diff` is often more predictive than `elo_diff`
- Players with high `matches_played` have more stable ratings
- Large ELO gaps (>200 points) indicate clear favorites

---

### 2. Fatigue & Workload Metrics

**Purpose:** Capture physical fatigue and recent match load

```python
def fatigue_features(player_id, match_date):
    """Generate fatigue and workload features"""
    
    # Court time in last 7 days
    court_time_7d = get_court_time(player_id, match_date, days=7)
    
    # Court time in last 14 days
    court_time_14d = get_court_time(player_id, match_date, days=14)
    
    # Matches played in last 7 days
    matches_7d = get_matches_played(player_id, match_date, days=7)
    
    # Matches played in last 14 days
    matches_14d = get_matches_played(player_id, match_date, days=14)
    
    # Sets played in current tournament
    sets_current_tourney = get_sets_in_tournament(player_id, match_date)
    
    # Days since last match
    days_since_last = get_days_since_last_match(player_id, match_date)
    
    features = {
        # Absolute fatigue metrics
        'court_time_7d': court_time_7d,
        'court_time_14d': court_time_14d,
        'matches_7d': matches_7d,
        'matches_14d': matches_14d,
        'sets_current_tourney': sets_current_tourney,
        'days_since_last': days_since_last,
        
        # Fatigue indicators
        'is_fatigued': 1 if court_time_7d > 300 else 0,  # 5+ hours
        'is_resting': 1 if days_since_last > 7 else 0,
        'is_back_to_back': 1 if days_since_last <= 1 else 0
    }
    
    return features

def get_court_time(player_id, match_date, days):
    """Get total court time in minutes over last N days"""
    query = """
        SELECT COALESCE(SUM(duration_minutes), 0) as total_time
        FROM matches
        WHERE (winner_id = %s OR loser_id = %s)
          AND match_date >= %s - INTERVAL '%s days'
          AND match_date < %s
    """
    result = db.execute(query, (player_id, player_id, match_date, days, match_date))
    return result[0]['total_time']
```

**Key Insights:**
- Players with >300 minutes court time in 7 days show performance decline
- Back-to-back matches (days_since_last <= 1) increase injury risk
- Tournament fatigue compounds (sets_current_tourney > 10)

---

### 3. Recent Form Metrics

**Purpose:** Capture current performance level

```python
def form_features(player_id, match_date, surface=None):
    """Generate recent form features"""
    
    # Last 10 matches win rate (overall)
    form_10 = get_recent_win_rate(player_id, match_date, n=10)
    
    # Last 5 matches win rate (overall)
    form_5 = get_recent_win_rate(player_id, match_date, n=5)
    
    # Last 5 matches on specific surface
    if surface:
        form_5_surface = get_recent_win_rate(player_id, match_date, n=5, surface=surface)
    else:
        form_5_surface = form_5
    
    # Win rate last 30 days
    form_30d = get_win_rate_period(player_id, match_date, days=30)
    
    # Win rate last 90 days
    form_90d = get_win_rate_period(player_id, match_date, days=90)
    
    features = {
        # Recent form
        'form_10': form_10,
        'form_5': form_5,
        'form_5_surface': form_5_surface,
        'form_30d': form_30d,
        'form_90d': form_90d,
        
        # Form momentum
        'form_momentum': form_5 - form_90d,  # Recent vs longer-term
        
        # Streak indicators
        'current_streak': get_current_streak(player_id, match_date),
        'is_hot': 1 if form_5 >= 0.8 else 0,
        'is_cold': 1 if form_5 <= 0.2 else 0
    }
    
    return features

def get_recent_win_rate(player_id, match_date, n=10, surface=None):
    """Get win rate over last N matches"""
    query = """
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN winner_id = %s THEN 1 ELSE 0 END) as wins
        FROM (
            SELECT match_id, winner_id, match_date, surface
            FROM matches
            WHERE (winner_id = %s OR loser_id = %s)
              AND match_date < %s
            ORDER BY match_date DESC
            LIMIT %s
        ) recent_matches
    """
    
    if surface:
        query += " WHERE surface = %s"
        result = db.execute(query, (player_id, player_id, player_id, match_date, n, surface))
    else:
        result = db.execute(query, (player_id, player_id, player_id, match_date, n))
    
    if result[0]['total'] == 0:
        return 0.5  # Default for no data
    
    return result[0]['wins'] / result[0]['total']
```

**Key Insights:**
- `form_5` is more responsive to current performance than `form_10`
- `form_momentum` captures improving/declining players
- Surface-specific form is crucial for clay/grass specialists

---

### 4. Surface Transition Features

**Purpose:** Capture performance changes when switching surfaces

```python
def surface_transition_features(player_id, surface, match_date):
    """Generate surface transition features"""
    
    # Days since last match on this surface
    days_since_surface = get_days_since_surface(player_id, surface, match_date)
    
    # Surface win rate (career)
    surface_winrate = get_surface_win_rate(player_id, surface, match_date)
    
    # Overall win rate (career)
    overall_winrate = get_overall_win_rate(player_id, match_date)
    
    # Surface win rate delta
    surface_delta = surface_winrate - overall_winrate
    
    # Last 5 matches on different surfaces
    recent_surfaces = get_recent_surfaces(player_id, match_date, n=5)
    surface_changes = count_surface_changes(recent_surfaces)
    
    features = {
        # Transition metrics
        'days_since_surface': days_since_surface,
        'is_surface_transition': 1 if days_since_surface > 30 else 0,
        
        # Surface preference
        'surface_winrate': surface_winrate,
        'overall_winrate': overall_winrate,
        'surface_delta': surface_delta,
        
        # Surface specialist indicators
        'is_clay_specialist': 1 if surface == 'clay' and surface_delta > 0.1 else 0,
        'is_grass_specialist': 1 if surface == 'grass' and surface_delta > 0.1 else 0,
        
        # Recent surface volatility
        'surface_changes_5': surface_changes,
        'is_surface_stable': 1 if surface_changes <= 1 else 0
    }
    
    return features

def get_days_since_surface(player_id, surface, match_date):
    """Get days since last match on specific surface"""
    query = """
        SELECT match_date
        FROM matches
        WHERE (winner_id = %s OR loser_id = %s)
          AND surface = %s
          AND match_date < %s
        ORDER BY match_date DESC
        LIMIT 1
    """
    result = db.execute(query, (player_id, player_id, surface, match_date))
    
    if not result:
        return 365  # Default: no recent matches on surface
    
    last_match_date = result[0]['match_date']
    return (match_date - last_match_date).days
```

**Key Insights:**
- Players returning to a surface after >30 days show performance drop
- Clay specialists (surface_delta > 0.1) dominate on clay
- Frequent surface changes (surface_changes > 2) hurt performance

---

### 5. Head-to-Head Features

**Purpose:** Capture historical matchup dynamics

```python
def h2h_features(player_a_id, player_b_id, match_date):
    """Generate head-to-head features"""
    
    # Get all H2H matches
    h2h_matches = get_h2h_matches(player_a_id, player_b_id, match_date)
    
    if not h2h_matches:
        return {
            'h2h_win_rate_a': 0.5,
            'h2h_matches': 0,
            'h2h_decayed_a': 0.5,
            'h2h_surface_a': 0.5,
            'h2h_recent_a': 0.5
        }
    
    # Raw H2H win rate
    wins_a = sum(1 for m in h2h_matches if m.winner_id == player_a_id)
    h2h_win_rate_a = wins_a / len(h2h_matches)
    
    # Time-decayed H2H (recent matches weighted more)
    h2h_decayed_a = calculate_decayed_h2h(h2h_matches, player_a_id, match_date)
    
    # H2H on current surface
    current_surface = get_match_surface(match_date)
    h2h_surface_matches = [m for m in h2h_matches if m.surface == current_surface]
    
    if h2h_surface_matches:
        wins_surface_a = sum(1 for m in h2h_surface_matches if m.winner_id == player_a_id)
        h2h_surface_a = wins_surface_a / len(h2h_surface_matches)
    else:
        h2h_surface_a = 0.5
    
    # Recent H2H (last 3 matches)
    recent_h2h = h2h_matches[-3:]
    if recent_h2h:
        wins_recent_a = sum(1 for m in recent_h2h if m.winner_id == player_a_id)
        h2h_recent_a = wins_recent_a / len(recent_h2h)
    else:
        h2h_recent_a = 0.5
    
    # Last match winner
    last_match = h2h_matches[-1]
    last_winner_a = 1 if last_match.winner_id == player_a_id else 0
    
    features = {
        # H2H metrics
        'h2h_win_rate_a': h2h_win_rate_a,
        'h2h_matches': len(h2h_matches),
        'h2h_decayed_a': h2h_decayed_a,
        'h2h_surface_a': h2h_surface_a,
        'h2h_recent_a': h2h_recent_a,
        
        # H2H indicators
        'h2h_dominance_a': 1 if h2h_win_rate_a >= 0.75 else 0,
        'h2h_dominance_b': 1 if h2h_win_rate_a <= 0.25 else 0,
        'last_winner_a': last_winner_a,
        
        # H2H confidence (more matches = more confident)
        'h2h_confidence': min(len(h2h_matches) / 5, 1.0)
    }
    
    return features

def calculate_decayed_h2h(matches, player_id, current_date, lambda_decay=0.5):
    """Calculate time-decayed H2H win rate"""
    total_weight = 0
    weighted_wins = 0
    
    for match in matches:
        # Calculate years since match
        years_ago = (current_date - match.match_date).days / 365.25
        
        # Exponential decay: weight = e^(-λt)
        weight = math.exp(-lambda_decay * years_ago)
        
        total_weight += weight
        if match.winner_id == player_id:
            weighted_wins += weight
    
    return weighted_wins / total_weight if total_weight > 0 else 0.5
```

**Key Insights:**
- Time-decayed H2H weights recent matches more heavily
- Surface-specific H2H is crucial (clay court specialists)
- `h2h_dominance` (>=75% win rate) is a strong predictor
- First-time meetings default to 0.5 (no H2H advantage)

---

### 6. Ranking & Tournament Context

**Purpose:** Capture ranking pressure and tournament importance

```python
def ranking_features(player_a_id, player_b_id, match_date):
    """Generate ranking and tournament context features"""
    
    # Current rankings
    rank_a = get_player_ranking(player_a_id, match_date)
    rank_b = get_player_ranking(player_b_id, match_date)
    
    # Ranking difference
    rank_diff = rank_a - rank_b  # Positive = player_b ranked higher
    
    # Ranking points
    points_a = get_ranking_points(player_a_id, match_date)
    points_b = get_ranking_points(player_b_id, match_date)
    
    # Points defending this week
    defending_a = get_defending_points(player_a_id, match_date)
    defending_b = get_defending_points(player_b_id, match_date)
    
    # Tournament level
    tourney_level = get_tournament_level(match_date)
    
    # Career high ranking
    career_high_a = get_career_high_ranking(player_a_id)
    career_high_b = get_career_high_ranking(player_b_id)
    
    features = {
        # Ranking metrics
        'rank_diff': rank_diff,
        'rank_ratio': rank_a / rank_b if rank_b > 0 else 1.0,
        'points_diff': points_a - points_b,
        
        # Ranking pressure
        'defending_diff': defending_a - defending_b,
        'is_defending_champion_a': 1 if defending_a > 1000 else 0,
        'is_defending_champion_b': 1 if defending_b > 1000 else 0,
        
        # Tournament context
        'tourney_level': tourney_level,  # G=Grand Slam, M=Masters, A=ATP
        'is_grand_slam': 1 if tourney_level == 'G' else 0,
        'is_masters': 1 if tourney_level == 'M' else 0,
        
        # Career trajectory
        'career_high_diff': career_high_a - career_high_b,
        'is_ranking_a': 1 if rank_a <= 10 else 0,
        'is_ranking_b': 1 if rank_b <= 10 else 0
    }
    
    return features
```

**Key Insights:**
- Players defending champion points (>1000) face pressure
- Grand Slams and Masters 1000 have different dynamics
- Top 10 players perform better in high-pressure matches

---

## Feature Importance Analysis

After training the model, analyze feature importance:

```python
def analyze_feature_importance(model, feature_names):
    """Analyze and visualize feature importance"""
    
    importance = model.feature_importances_
    
    # Create DataFrame
    importance_df = pd.DataFrame({
        'feature': feature_names,
        'importance': importance
    }).sort_values('importance', ascending=False)
    
    # Print top features
    print("Top 20 Features:")
    for i, row in importance_df.head(20).iterrows():
        print(f"{row['feature']}: {row['importance']:.4f}")
    
    # Visualize
    plt.figure(figsize=(10, 8))
    plt.barh(importance_df['feature'][:20], importance_df['importance'][:20])
    plt.xlabel('Importance')
    plt.title('Top 20 Feature Importance')
    plt.tight_layout()
    plt.savefig('feature_importance.png')
    
    return importance_df
```

**Expected Top Features:**
1. `surface_elo_diff` - Surface-specific skill gap
2. `elo_diff` - Overall skill gap
3. `h2h_decayed_a` - Historical matchup
4. `form_5` - Recent performance
5. `court_time_7d` - Fatigue indicator

---

## Feature Engineering Pipeline

```python
class FeaturePipeline:
    def __init__(self):
        self.feature_functions = [
            elo_features,
            fatigue_features,
            form_features,
            surface_transition_features,
            h2h_features,
            ranking_features
        ]
    
    def generate_features(self, player_a_id, player_b_id, surface, match_date):
        """Generate all features for a match"""
        
        all_features = {}
        
        for func in self.feature_functions:
            try:
                if func in [fatigue_features, form_features, surface_transition_features, h2h_features, ranking_features]:
                    # Functions that need both players
                    if func == fatigue_features:
                        features_a = func(player_a_id, match_date)
                        features_b = func(player_b_id, match_date)
                        
                        # Create difference features
                        for key in features_a:
                            all_features[f'{key}_diff'] = features_a[key] - features_b[key]
                            all_features[f'{key}_a'] = features_a[key]
                            all_features[f'{key}_b'] = features_b[key]
                    
                    elif func == form_features:
                        features_a = func(player_a_id, match_date, surface)
                        features_b = func(player_b_id, match_date, surface)
                        
                        for key in features_a:
                            all_features[f'{key}_diff'] = features_a[key] - features_b[key]
                            all_features[f'{key}_a'] = features_a[key]
                            all_features[f'{key}_b'] = features_b[key]
                    
                    elif func == surface_transition_features:
                        features_a = func(player_a_id, surface, match_date)
                        features_b = func(player_b_id, surface, match_date)
                        
                        for key in features_a:
                            all_features[f'{key}_diff'] = features_a[key] - features_b[key]
                            all_features[f'{key}_a'] = features_a[key]
                            all_features[f'{key}_b'] = features_b[key]
                    
                    elif func == h2h_features:
                        features = func(player_a_id, player_b_id, match_date)
                        all_features.update(features)
                    
                    elif func == ranking_features:
                        features = func(player_a_id, player_b_id, match_date)
                        all_features.update(features)
                
                elif func == elo_features:
                    features = func(player_a_id, player_b_id, surface, match_date)
                    all_features.update(features)
            
            except Exception as e:
                print(f"Error in {func.__name__}: {e}")
                continue
        
        return all_features
```

---

## Handling Missing Data

```python
def handle_missing_data(features):
    """Handle missing or null feature values"""
    
    # Default values for missing data
    defaults = {
        'h2h_win_rate_a': 0.5,
        'h2h_matches': 0,
        'form_5': 0.5,
        'form_10': 0.5,
        'court_time_7d': 0,
        'days_since_surface': 365,
        'rank_diff': 0
    }
    
    # Fill missing values
    for key, default in defaults.items():
        if key not in features or features[key] is None:
            features[key] = default
    
    # Fill remaining NaN with 0
    for key in features:
        if features[key] is None or (isinstance(features[key], float) and math.isnan(features[key])):
            features[key] = 0
    
    return features
```

---

## Feature Scaling

```python
from sklearn.preprocessing import StandardScaler

class FeatureScaler:
    def __init__(self):
        self.scaler = StandardScaler()
        self.is_fitted = False
    
    def fit(self, X):
        """Fit scaler on training data"""
        self.scaler.fit(X)
        self.is_fitted = True
    
    def transform(self, X):
        """Transform features"""
        if not self.is_fitted:
            raise ValueError("Scaler not fitted. Call fit() first.")
        
        return self.scaler.transform(X)
    
    def fit_transform(self, X):
        """Fit and transform"""
        self.fit(X)
        return self.transform(X)
```

---

## Next Steps

1. **Implement feature functions** - Start with ELO and form features
2. **Test on historical data** - Validate feature calculations
3. **Analyze feature importance** - Identify most predictive features
4. **Iterate** - Add/remove features based on model performance
5. **Document** - Keep track of feature engineering decisions

