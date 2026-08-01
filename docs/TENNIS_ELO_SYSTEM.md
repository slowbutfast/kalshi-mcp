# Tennis ELO Rating System

## Overview

The ELO rating system is the foundation of tennis match prediction. This document details the implementation of surface-specific ELO ratings with dynamic K-factors, inspired by chess ELO but adapted for tennis.

---

## ELO Formula

### Expected Win Probability

The expected probability of Player A winning against Player B:

```
E_A = 1 / (1 + 10^((R_B - R_A) / 400))
```

Where:
- `R_A` = Player A's rating
- `R_B` = Player B's rating
- `E_A` = Expected probability of A winning (0 to 1)

### Rating Update

After a match, update ratings:

```
R_A' = R_A + K * (S_A - E_A)
```

Where:
- `R_A'` = New rating for Player A
- `K` = Dynamic K-factor (learning rate)
- `S_A` = Actual outcome (1 if A won, 0 if lost)
- `E_A` = Expected probability

---

## Surface-Specific ELO

### Why Surface Matters

Tennis is unique among sports because performance varies dramatically by surface:
- **Hard courts**: Most common, balanced game
- **Clay**: Favors baseline players, slower pace, higher bounce
- **Grass**: Favors serve-and-volley, faster pace, lower bounce

### Implementation

Maintain four separate ELO ratings per player:

```python
class PlayerRatings:
    def __init__(self, player_id):
        self.player_id = player_id
        self.overall_elo = 1500.0
        self.hard_elo = 1500.0
        self.clay_elo = 1500.0
        self.grass_elo = 1500.0
        self.matches_played = 0
        self.last_match_date = None
```

### Blended Rating

For prediction, blend surface-specific ELO with overall ELO:

```python
def get_blended_rating(player_ratings, surface, weight=0.5):
    """
    Blend surface-specific ELO with overall ELO
    
    weight=0.5: 50% surface, 50% overall
    weight=0.7: 70% surface, 30% overall (more surface-focused)
    """
    surface_elo = getattr(player_ratings, f'{surface}_elo')
    overall_elo = player_ratings.overall_elo
    
    return (1 - weight) * overall_elo + weight * surface_elo
```

---

## Dynamic K-Factor

### Why Dynamic K?

- **New players**: Need faster rating adjustments (high K)
- **Veterans**: Ratings more stable (low K)
- **Returning from injury**: Need faster recalibration (medium-high K)

### Implementation

```python
def calculate_dynamic_k(matches_played, is_returning=False, base_k=32.0, min_k=12.0):
    """
    Calculate dynamic K-factor based on experience
    
    Args:
        matches_played: Total career matches
        is_returning: Player returning from long break
        base_k: Starting K-factor (default 32)
        min_k: Minimum K-factor (default 12)
    
    Returns:
        Dynamic K-factor
    """
    # K decays with experience
    k = base_k / (1.0 + 0.005 * matches_played)
    
    # Floor at minimum K
    k = max(k, min_k)
    
    # Increase K for returning players
    if is_returning:
        k *= 1.5
    
    return k
```

### K-Factor Examples

| Matches Played | K-Factor | Interpretation |
|----------------|----------|----------------|
| 0 | 32.0 | New player, fast adjustment |
| 50 | 25.6 | Early career, moderate adjustment |
| 100 | 21.3 | Mid-career, stable rating |
| 200 | 16.0 | Veteran, slow adjustment |
| 500 | 12.8 | Elite veteran, very stable |
| 1000+ | 12.0 | Minimum K, maximum stability |

---

## ELO Update Algorithm

### Sequential Update

Process matches in chronological order:

```python
class ELORatingEngine:
    def __init__(self):
        self.player_ratings = {}  # player_id -> PlayerRatings
    
    def get_or_create_ratings(self, player_id):
        """Get existing ratings or create new"""
        if player_id not in self.player_ratings:
            self.player_ratings[player_id] = PlayerRatings(player_id)
        return self.player_ratings[player_id]
    
    def process_match(self, match):
        """Process a single match and update ratings"""
        
        winner_id = match.winner_id
        loser_id = match.loser_id
        surface = match.surface.lower()
        match_date = match.match_date
        
        # Get player ratings
        winner_ratings = self.get_or_create_ratings(winner_id)
        loser_ratings = self.get_or_create_ratings(loser_id)
        
        # Get surface-specific ELO
        winner_elo = getattr(winner_ratings, f'{surface}_elo')
        loser_elo = getattr(loser_ratings, f'{surface}_elo')
        
        # Check if returning from injury (>150 days inactive)
        winner_returning = self._is_returning(winner_ratings, match_date)
        loser_returning = self._is_returning(loser_ratings, match_date)
        
        # Calculate K-factors
        winner_k = calculate_dynamic_k(winner_ratings.matches_played, winner_returning)
        loser_k = calculate_dynamic_k(loser_ratings.matches_played, loser_returning)
        
        # Calculate expected probabilities
        winner_expected = 1.0 / (1.0 + 10.0 ** ((loser_elo - winner_elo) / 400.0))
        loser_expected = 1.0 - winner_expected
        
        # Update surface-specific ELO
        new_winner_elo = winner_elo + winner_k * (1.0 - winner_expected)
        new_loser_elo = loser_elo + loser_k * (0.0 - loser_expected)
        
        setattr(winner_ratings, f'{surface}_elo', new_winner_elo)
        setattr(loser_ratings, f'{surface}_elo', new_loser_elo)
        
        # Update overall ELO (weighted average of surface ELOs)
        winner_ratings.overall_elo = self._calculate_overall_elo(winner_ratings)
        loser_ratings.overall_elo = self._calculate_overall_elo(loser_ratings)
        
        # Increment match count
        winner_ratings.matches_played += 1
        loser_ratings.matches_played += 1
        
        # Update last match date
        winner_ratings.last_match_date = match_date
        loser_ratings.last_match_date = match_date
        
        return winner_ratings, loser_ratings
    
    def _is_returning(self, ratings, current_date, threshold_days=150):
        """Check if player is returning from long break"""
        if ratings.last_match_date is None:
            return False
        
        days_since = (current_date - ratings.last_match_date).days
        return days_since > threshold_days
    
    def _calculate_overall_elo(self, ratings, weights=None):
        """Calculate overall ELO as weighted average of surface ELOs"""
        if weights is None:
            weights = {'hard': 0.5, 'clay': 0.25, 'grass': 0.25}
        
        weighted_sum = (
            weights['hard'] * ratings.hard_elo +
            weights['clay'] * ratings.clay_elo +
            weights['grass'] * ratings.grass_elo
        )
        
        return weighted_sum
    
    def process_all_matches(self, matches):
        """Process all matches in chronological order"""
        # Sort by date
        sorted_matches = sorted(matches, key=lambda m: m.match_date)
        
        for match in sorted_matches:
            self.process_match(match)
        
        return self.player_ratings
```

---

## Initialization

### Starting Ratings

All new players start at 1500 ELO (average rating):

```python
def initialize_ratings():
    """Initialize all players at 1500 ELO"""
    ratings = {}
    
    for player_id in all_players:
        ratings[player_id] = PlayerRatings(player_id)
    
    return ratings
```

### Pre-trained Ratings

For faster convergence, initialize with known ratings:

```python
def load_pretrained_ratings(filepath='models/player_states.pkl'):
    """Load pre-trained ratings from file"""
    import pickle
    
    with open(filepath, 'rb') as f:
        ratings = pickle.load(f)
    
    return ratings
```

---

## Rating Storage

### Database Schema

```sql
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

-- Index for fast lookups
CREATE INDEX idx_player_ratings_player_date ON player_ratings(player_id, rating_date);
```

### Upsert Pattern

```python
def upsert_rating(player_id, rating_date, ratings):
    """Upsert rating to database"""
    query = """
        INSERT INTO player_ratings 
        (player_id, rating_date, overall_elo, hard_elo, clay_elo, grass_elo, matches_played)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (player_id, rating_date) 
        DO UPDATE SET
            overall_elo = EXCLUDED.overall_elo,
            hard_elo = EXCLUDED.hard_elo,
            clay_elo = EXCLUDED.clay_elo,
            grass_elo = EXCLUDED.grass_elo,
            matches_played = EXCLUDED.matches_played,
            updated_at = NOW()
    """
    
    db.execute(query, (
        player_id,
        rating_date,
        ratings.overall_elo,
        ratings.hard_elo,
        ratings.clay_elo,
        ratings.grass_elo,
        ratings.matches_played
    ))
```

---

## ELO Expectation Formula

### Mathematical Derivation

The ELO expectation formula comes from logistic regression:

```
E_A = 1 / (1 + 10^(-DR/400))
```

Where `DR = R_A - R_B` (rating difference)

### Examples

| Rating Diff (R_A - R_B) | E_A (Prob A Wins) | Interpretation |
|-------------------------|-------------------|----------------|
| -400 | 0.09 | Heavy underdog |
| -200 | 0.24 | Clear underdog |
| -100 | 0.36 | Slight underdog |
| 0 | 0.50 | Even match |
| +100 | 0.64 | Slight favorite |
| +200 | 0.76 | Clear favorite |
| +400 | 0.91 | Heavy favorite |

### Python Implementation

```python
def expected_probability(rating_a, rating_b):
    """Calculate expected win probability"""
    rating_diff = rating_a - rating_b
    return 1.0 / (1.0 + 10.0 ** (-rating_diff / 400.0))
```

---

## Validation & Calibration

### Check ELO Calibration

Verify that ELO predictions match actual outcomes:

```python
def validate_elo_calibration(matches, ratings):
    """Validate ELO predictions vs actual outcomes"""
    
    predictions = []
    actuals = []
    
    for match in matches:
        winner_ratings = ratings[match.winner_id]
        loser_ratings = ratings[match.loser_id]
        
        surface = match.surface.lower()
        winner_elo = getattr(winner_ratings, f'{surface}_elo')
        loser_elo = getattr(loser_ratings, f'{surface}_elo')
        
        # Expected probability
        expected = expected_probability(winner_elo, loser_elo)
        
        predictions.append(expected)
        actuals.append(1.0)  # Winner always wins (1.0)
    
    # Calculate calibration
    predictions = np.array(predictions)
    actuals = np.array(actuals)
    
    # Bin predictions into deciles
    bins = np.linspace(0, 1, 11)
    bin_indices = np.digitize(predictions, bins)
    
    calibration = []
    for i in range(1, 11):
        mask = bin_indices == i
        if mask.sum() > 0:
            avg_pred = predictions[mask].mean()
            avg_actual = actuals[mask].mean()
            calibration.append({
                'bin': i,
                'avg_predicted': avg_pred,
                'avg_actual': avg_actual,
                'count': mask.sum()
            })
    
    return pd.DataFrame(calibration)
```

### Expected Calibration

Well-calibrated ELO should show:
- Predicted 60% winners actually win ~60%
- Predicted 70% winners actually win ~70%
- Predicted 80% winners actually win ~80%

---

## Advanced Features

### In-Play ELO Updates

Update ELO during match (set-by-set):

```python
def update_inplay_elo(ratings, surface, set_score):
    """Update ELO based on in-play set score"""
    
    # Convert set score to win probability
    # e.g., 6-4, 3-2 -> estimate match win probability
    
    # This is complex and requires match simulation
    # Simplified: adjust ELO based on set performance
    
    pass
```

### Opponent-Adjusted ELO

Weight wins/losses by opponent strength:

```python
def opponent_adjusted_elo(ratings, match):
    """Calculate opponent-adjusted performance"""
    
    winner_elo = ratings[match.winner_id].overall_elo
    loser_elo = ratings[match.loser_id].overall_elo
    
    # Quality of win/loss
    winner_quality = loser_elo / 1500  # Normalized
    loser_quality = winner_elo / 1500
    
    # Adjust K-factor based on opponent quality
    # Beating strong opponents worth more
    # Losing to weak opponents penalized more
    
    pass
```

### Fatigue-Adjusted ELO

Account for fatigue in ELO updates:

```python
def fatigue_adjusted_elo(ratings, match, fatigue_factor):
    """Adjust ELO update based on fatigue"""
    
    # Fatigued players may underperform
    # Reduce K-factor for fatigued players
    
    if fatigue_factor > 0.5:  # High fatigue
        k_adjustment = 0.7  # Reduce rating change
    else:
        k_adjustment = 1.0
    
    return k_adjustment
```

---

## Performance Metrics

### Track ELO Accuracy

```python
def calculate_elo_accuracy(matches, ratings):
    """Calculate ELO prediction accuracy"""
    
    correct = 0
    total = 0
    
    for match in matches:
        winner_elo = ratings[match.winner_id].overall_elo
        loser_elo = ratings[match.loser_id].overall_elo
        
        # ELO predicts winner if higher rating
        if winner_elo > loser_elo:
            correct += 1
        
        total += 1
    
    accuracy = correct / total if total > 0 else 0
    return accuracy
```

### Expected Accuracy

- **Baseline (random)**: 50%
- **ELO-only**: ~60-65%
- **ELO + features (XGBoost)**: ~65-70%

---

## Common Pitfalls

### 1. Not Updating Sequentially

**Problem:** Processing matches out of order
**Solution:** Always sort by date before updating

### 2. Ignoring Surface

**Problem:** Using only overall ELO
**Solution:** Maintain surface-specific ratings

### 3. Fixed K-Factor

**Problem:** Same K for all players
**Solution:** Dynamic K based on experience

### 4. Not Handling Returns

**Problem:** Returning players have stale ratings
**Solution:** Increase K for returning players

### 5. Data Leakage

**Problem:** Using post-match data for features
**Solution:** Only use pre-match data

---

## Next Steps

1. **Implement ELO engine** - Start with basic surface-specific ELO
2. **Test on historical data** - Validate against known outcomes
3. **Tune K-factors** - Optimize for tennis-specific dynamics
4. **Add advanced features** - Fatigue, opponent adjustment
5. **Monitor calibration** - Ensure predictions match reality

