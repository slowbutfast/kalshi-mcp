# Tennis Data Sources - Research & Integration Guide

## Overview

This document details the data sources for the tennis prediction system, including APIs, datasets, and scraping strategies. Each source is evaluated on cost, update frequency, data quality, and integration complexity.

---

## Historical Data Sources

### 1. Jeff Sackmann Tennis Data (Primary)

**Repository:** https://github.com/JeffSackmann/tennis_atp

**What You Get:**
- 80,000+ ATP matches (1968-present)
- Match results, scores, rankings
- Serve statistics (aces, double faults, first serve %)
- Break point statistics (break points saved/faced)
- Player metadata (hand, height, country)
- Challenger tour data (secondary circuit)

**Data Format:**
```csv
# atp_matches_2024.csv
tourney_id,tourney_name,surface,draw_size,tourney_level,tourney_date,match_num,winner_id,winner_name,winner_hand,winner_ioc,winner_age,loser_id,loser_name,loser_hand,loser_ioc,loser_age,score,best_of,round,minutes,w_rank,l_rank,wpnts,lpnts,...
```

**Update Frequency:** Monthly (manual updates)

**Cost:** Free (CC BY-NC-SA 4.0 license)

**Integration:**
```python
import pandas as pd
from pathlib import Path

def load_sackmann_data(year=2024):
    """Load Sackmann ATP match data"""
    data_dir = Path('data/raw/atp')
    file_path = data_dir / f'atp_matches_{year}.csv'
    
    df = pd.read_csv(file_path)
    
    # Standardize column names
    df = df.rename(columns={
        'tourney_date': 'match_date',
        'winner_name': 'winner',
        'loser_name': 'loser',
        'surface': 'surface'
    })
    
    # Parse date
    df['match_date'] = pd.to_datetime(df['match_date'], format='%Y%m%d')
    
    return df

# Load all years
all_matches = []
for year in range(2000, 2025):
    df = load_sackmann_data(year)
    all_matches.append(df)

historical_data = pd.concat(all_matches, ignore_index=True)
```

**Strengths:**
- Industry standard dataset
- Highly standardized structure
- Includes detailed match statistics
- Free and well-maintained
- 50+ years of historical data

**Weaknesses:**
- Not real-time (weekly/monthly updates)
- No in-play data
- Manual download required
- Player name format may differ from APIs

**Use Case:**
- Train initial XGBoost model
- Calculate baseline ELO ratings
- Validate live data pipeline
- Backtest strategies

---

## Live Data Sources

### 2. RapidAPI TennisApi1 (Recommended)

**Endpoint:** https://rapidapi.com/fluis.lacasse/api/tennisapi1

**Pricing:**
- Free tier: 50-100 requests/month
- Basic: $8/month (10,000 requests)
- Pro: $15/month (50,000 requests)

**What You Get:**
- Live match results (updated within minutes)
- Current scores and match status
- Head-to-head records
- Tournament schedules
- Player rankings
- Match statistics

**API Endpoints:**

```python
# Get matches by date
GET /api/matches?date=2026-01-28

# Get player info
GET /api/players/{player_id}

# Get tournament info
GET /api/tournaments/{tournament_id}

# Get H2H record
GET /api/h2h?player1={id1}&player2={id2}
```

**Example Response:**
```json
{
  "matches": [
    {
      "match_id": "12345",
      "tournament": "Australian Open",
      "surface": "Hard",
      "round": "Final",
      "date": "2026-01-28",
      "player1": {
        "id": 1001,
        "name": "Carlos Alcaraz",
        "ranking": 2,
        "seed": 2
      },
      "player2": {
        "id": 1002,
        "name": "Jannik Sinner",
        "ranking": 1,
        "seed": 1
      },
      "status": "completed",
      "score": "6-4, 3-6, 7-6, 6-3",
      "winner": "player1",
      "duration_minutes": 195,
      "stats": {
        "player1": {
          "aces": 12,
          "double_faults": 3,
          "first_serve_pct": 65,
          "break_points_saved": 8
        },
        "player2": {
          "aces": 8,
          "double_faults": 5,
          "first_serve_pct": 62,
          "break_points_saved": 6
        }
      }
    }
  ]
}
```

**Integration:**
```python
import requests
import os
from dotenv import load_dotenv

load_dotenv()

class RapidAPITennisClient:
    def __init__(self):
        self.api_key = os.getenv('RAPIDAPI_KEY')
        self.base_url = "https://tennisapi1.p.rapidapi.com/api"
        
    def get_headers(self):
        return {
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": "tennisapi1.p.rapidapi.com"
        }
    
    def get_matches_by_date(self, date_str):
        """Fetch matches for a specific date"""
        url = f"{self.base_url}/matches"
        params = {"date": date_str}
        
        response = requests.get(
            url,
            headers=self.get_headers(),
            params=params
        )
        
        response.raise_for_status()
        return response.json()
    
    def get_yesterday_matches(self):
        """Fetch yesterday's completed matches"""
        from datetime import datetime, timedelta
        yesterday = datetime.now() - timedelta(days=1)
        return self.get_matches_by_date(yesterday.strftime('%Y-%m-%d'))

# Usage
client = RapidAPITennisClient()
matches = client.get_yesterday_matches()
```

**Strengths:**
- Real-time updates (within minutes)
- Comprehensive match statistics
- Low cost ($8-15/month)
- Well-documented API
- JSON format (easy to parse)

**Weaknesses:**
- Player name format differs from Sackmann
- Rate limits on free tier
- Requires API key management
- Name normalization needed

**Use Case:**
- Daily match result ingestion
- Live ELO rating updates
- Feature engineering (fatigue, form)
- Real-time prediction generation

---

### 3. SportsData.io (Enterprise)

**Endpoint:** https://sportsdata.io/apis/tennis

**Pricing:**
- Free trial (no credit card)
- Developer: $99/month
- Professional: $299+/month

**What You Get:**
- Live point-by-point tracking
- Detailed match statistics
- Player rankings and ratings
- Injury reports
- Historical data

**Integration:**
```python
import requests

class SportsDataTennisClient:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.sportsdata.io/v3/tennis"
    
    def get_daily_matches(self, date_str):
        url = f"{self.base_url}/scores/{date_str}/matches.json"
        params = {"key": self.api_key}
        
        response = requests.get(url, params=params)
        return response.json()
```

**Strengths:**
- Professional-grade uptime
- Live point-by-point data
- Official injury tracking
- Comprehensive coverage

**Weaknesses:**
- Prohibitive cost for personal projects
- Overkill for learning project
- Complex API structure

**Use Case:**
- Production systems with budget
- Live betting with in-play data
- Professional analytics

**Verdict:** Skip for now - too expensive for learning project

---

### 4. Flashscore Scraping (Backup)

**URL:** https://www.flashscore.com

**What You Get:**
- Complete match statistics
- Live scores
- Surface-specific records
- Tournament draws
- Player profiles

**Scraping Approach:**
```python
from playwright.sync_api import sync_playwright
import time

class FlashscoreScraper:
    def __init__(self):
        self.base_url = "https://www.flashscore.com"
    
    def get_tennis_results(self, date_str):
        """Scrape tennis results for a date"""
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            
            # Navigate to tennis results
            url = f"{self.base_url}/tennis/atp-singles/results/"
            page.goto(url)
            
            # Wait for content to load
            time.sleep(3)
            
            # Extract match data
            matches = []
            match_elements = page.query_selector_all(".event__match")
            
            for element in match_elements:
                match_data = self._parse_match(element)
                matches.append(match_data)
            
            browser.close()
            return matches
    
    def _parse_match(self, element):
        """Parse individual match element"""
        # Extract player names, scores, etc.
        # This is fragile and may break with DOM changes
        pass
```

**Strengths:**
- Free (no API costs)
- Near real-time updates
- Comprehensive statistics
- No rate limits (with proxy)

**Weaknesses:**
- Fragile (DOM changes break scraper)
- IP blocking (need proxy rotation)
- Maintenance burden
- Slow (browser automation)

**Use Case:**
- Backup when API quotas exceeded
- Data not available via API
- Redundancy/failover

**Verdict:** Use as backup only - too fragile for primary source

---

## Data Source Comparison Matrix

| Feature | Sackmann | RapidAPI | SportsData | Flashscore |
|---------|----------|----------|------------|------------|
| **Cost** | Free | $8-15/mo | $99-299/mo | Free |
| **Update Frequency** | Monthly | Real-time | Real-time | Near real-time |
| **Historical Data** | 80K+ matches | Limited | Extensive | Limited |
| **Match Statistics** | Yes | Yes | Yes | Yes |
| **Player Rankings** | Yes | Yes | Yes | Yes |
| **Injury Reports** | No | Limited | Yes | Yes |
| **API Stability** | N/A (files) | High | High | Low (scraping) |
| **Maintenance** | Low | Low | Low | High |
| **Integration Effort** | Low | Medium | Medium | High |
| **Maintenance** | Low | Low | Low | High |

---

## Recommended Strategy

### Primary: RapidAPI + Sackmann Hybrid

**Historical Foundation:**
1. Download Sackmann data (2000-2024)
2. Train initial XGBoost model
3. Calculate baseline ELO ratings

**Live Updates:**
1. Use RapidAPI for daily match results
2. Update ELO ratings after each match
3. Generate predictions with live features

**Backup:**
1. Flashscore scraping if RapidAPI quota exceeded
2. Manual data entry for critical matches

### Implementation Priority

**Phase 1: Sackmann Integration**
```python
# Download and load historical data
python kalshi-mcp/src/train.py

# This handles:
# - Downloading Sackmann data
# - Calculating ELO ratings
# - Training XGBoost model
```

**Phase 2: RapidAPI Integration**
```python
# Set up RapidAPI client
# Fetch daily matches
# Upsert to PostgreSQL
# Update ELO ratings
```

**Phase 3: Feature Engineering**
```python
# Add live features:
# - Fatigue metrics
# - Surface transitions
# - Recent form
# - Time-decayed H2H
```

---

## Name Normalization Challenge

### Problem

Player names differ across sources:
- Sackmann: "Roger Federer"
- RapidAPI: "Roger Federer SUI"
- Flashscore: "Federer R."

### Solution: Player ID Mapping

```python
# Create player mapping table
CREATE TABLE player_aliases (
    alias_id SERIAL PRIMARY KEY,
    player_id INT REFERENCES players(player_id),
    alias_name VARCHAR(100) UNIQUE,
    source VARCHAR(50)
);

# Insert known aliases
INSERT INTO player_aliases (player_id, alias_name, source) VALUES
(1001, 'Roger Federer', 'sackmann'),
(1001, 'Roger Federer SUI', 'rapidapi'),
(1001, 'Federer R.', 'flashscore');

# Lookup function
def get_player_id(name, source):
    """Map any name variant to canonical player_id"""
    query = """
        SELECT player_id FROM player_aliases
        WHERE alias_name = %s OR alias_name LIKE %s
    """
    # Try exact match first
    result = db.execute(query, (name, f"%{name}%"))
    
    if result:
        return result[0]['player_id']
    
    # Fuzzy match if no exact match
    # Use fuzzywuzzy or similar
    from fuzzywuzzy import fuzz
    
    all_players = db.execute("SELECT * FROM player_aliases")
    best_match = max(
        all_players,
        key=lambda p: fuzz.ratio(name, p['alias_name'])
    )
    
    if fuzz.ratio(name, best_match['alias_name']) > 80:
        return best_match['player_id']
    
    return None  # Unknown player
```

---

## Data Pipeline Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    DATA SOURCES                          │
├─────────────────────────────────────────────────────────┤
│  Sackmann (Historical) ──┐                              │
│  RapidAPI (Live) ────────┼──> Fetchers                  │
│  Flashscore (Backup) ────┘        │                     │
└───────────────────────────────────┼─────────────────────┘
                                    │
                                    v
┌─────────────────────────────────────────────────────────┐
│              NAME NORMALIZATION LAYER                    │
├─────────────────────────────────────────────────────────┤
│  Raw Data ──> Alias Lookup ──> Canonical Player ID      │
│                  │                                      │
│                  └──> Fuzzy Matching (fallback)         │
└─────────────────────────────────────────────────────────┘
                                    │
                                    v
┌─────────────────────────────────────────────────────────┐
│              DATABASE UPSERT LAYER                       │
├─────────────────────────────────────────────────────────┤
│  Normalized Data ──> INSERT ON CONFLICT DO UPDATE       │
│                          │                              │
│                          ├──> players                   │
│                          ├──> tournaments               │
│                          ├──> matches                   │
│                          └──> player_ratings            │
└─────────────────────────────────────────────────────────┘
                                    │
                                    v
┌─────────────────────────────────────────────────────────┐
│              ELO UPDATE LAYER                            │
├─────────────────────────────────────────────────────────┤
│  New Matches ──> Sequential ELO Calculation             │
│                          │                              │
│                          ├──> Overall ELO               │
│                          ├──> Hard Court ELO            │
│                          ├──> Clay Court ELO            │
│                          └──> Grass Court ELO           │
└─────────────────────────────────────────────────────────┘
```

---

## Cost Analysis

### Monthly Costs (Learning Project)

| Item | Cost | Notes |
|------|------|-------|
| RapidAPI | $8-15 | Basic tier (10K requests) |
| PostgreSQL | Free | Self-hosted |
| Prefect | Free | Open-source |
| Hosting | $0-20 | Local machine or cheap VPS |
| **Total** | **$8-35** | |

### Scaling Costs (Production)

| Item | Cost | Notes |
|------|------|-------|
| RapidAPI | $15-50 | Pro tier (50K+ requests) |
| PostgreSQL | $50-200 | Managed database |
| Prefect Cloud | $0-50 | Managed orchestration |
| Hosting | $50-200 | VPS or cloud |
| **Total** | **$115-500** | |

---

## API Rate Limiting Strategy

### RapidAPI Free Tier (50-100 requests/month)

**Daily Budget:** ~3 requests/day

**Strategy:**
1. Fetch yesterday's results (1 request)
2. Fetch today's schedule (1 request)
3. Fetch specific match details (1 request)

**Optimization:**
- Cache responses locally
- Batch requests when possible
- Use free tier for testing only

### RapidAPI Basic Tier (10,000 requests/month)

**Daily Budget:** ~333 requests/day

**Strategy:**
1. Fetch daily results (1 request)
2. Fetch player stats for top 50 players (50 requests)
3. Fetch tournament schedules (10 requests)
4. Fetch H2H records for upcoming matches (20 requests)
5. Buffer for retries and testing

**Optimization:**
- Prioritize critical requests
- Cache aggressively
- Monitor usage dashboard

---

## Data Quality Checks

### Validation Rules

```python
def validate_match_data(match):
    """Validate match data before upsert"""
    
    # Required fields
    required = ['match_id', 'date', 'winner', 'loser', 'surface']
    for field in required:
        if field not in match:
            raise ValueError(f"Missing required field: {field}")
    
    # Date validation
    try:
        match_date = datetime.strptime(match['date'], '%Y-%m-%d')
        if match_date > datetime.now():
            raise ValueError("Match date is in the future")
    except ValueError as e:
        raise ValueError(f"Invalid date format: {e}")
    
    # Score validation
    if 'score' in match:
        # Check score format (e.g., "6-4, 3-6, 7-6")
        import re
        if not re.match(r'^\d+-\d+(, \d+-\d+)*$', match['score']):
            raise ValueError(f"Invalid score format: {match['score']}")
    
    # Surface validation
    valid_surfaces = ['Hard', 'Clay', 'Grass', 'Carpet']
    if match['surface'] not in valid_surfaces:
        raise ValueError(f"Invalid surface: {match['surface']}")
    
    return True
```

### Anomaly Detection

```python
def detect_anomalies(matches):
    """Detect suspicious match data"""
    
    anomalies = []
    
    for match in matches:
        # Upset detection (low-ranked player beats high-ranked)
        if match['winner_rank'] > match['loser_rank'] + 100:
            anomalies.append({
                'match_id': match['match_id'],
                'type': 'major_upset',
                'details': f"Rank {match['winner_rank']} beat rank {match['loser_rank']}"
            })
        
        # Duration anomaly (match too short or too long)
        if 'duration_minutes' in match:
            if match['duration_minutes'] < 30:
                anomalies.append({
                    'match_id': match['match_id'],
                    'type': 'too_short',
                    'details': f"Duration: {match['duration_minutes']} minutes"
                })
            elif match['duration_minutes'] > 360:
                anomalies.append({
                    'match_id': match['match_id'],
                    'type': 'too_long',
                    'details': f"Duration: {match['duration_minutes']} minutes"
                })
    
    return anomalies
```

---

## Next Steps

1. **Sign up for RapidAPI** - Get API key, test free tier
2. **Download Sackmann data** - Run kalshi-mcp training script
3. **Build RapidAPI client** - Fetch and parse match data
4. **Implement name normalization** - Create player alias mapping
5. **Set up database upserts** - Handle incremental updates
6. **Add data validation** - Catch anomalies early
7. **Test with real data** - Verify pipeline end-to-end

---

## Resources

- RapidAPI Tennis API: https://rapidapi.com/fluis.lacasse/api/tennisapi1
- Jeff Sackmann GitHub: https://github.com/JeffSackmann/tennis_atp
- SportsData.io: https://sportsdata.io/apis/tennis
- Flashscore: https://www.flashscore.com
- Playwright (scraping): https://playwright.dev/python/
- FuzzyWuzzy (name matching): https://github.com/seatgeek/fuzzywuzzy
