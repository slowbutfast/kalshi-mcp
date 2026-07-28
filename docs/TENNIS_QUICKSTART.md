# Tennis Prediction System - Quick Start Guide

## Prerequisites

- Python 3.12+
- PostgreSQL 14+
- Git
- RapidAPI account (free tier available)

## Step 1: Reorganize Project Structure

```bash
# Navigate to projects directory
cd /home/node/global-sandbox/projects

# Create parent directory
mkdir tennis-betting

# Move repos
mv TradingAgents tennis-betting/
mv tennis-betting/TradingAgents/kalshi-mcp tennis-betting/

# Navigate to new location
cd tennis-betting

# Verify structure
ls -la
# Should show: TradingAgents/  kalshi-mcp/
```

## Step 2: Set Up PostgreSQL

```bash
# Install PostgreSQL (Ubuntu/Debian)
sudo apt update
sudo apt install postgresql postgresql-contrib

# Start PostgreSQL service
sudo service postgresql start

# Create database and user
sudo -u postgres psql

# In psql prompt:
CREATE DATABASE tennis_predictions;
CREATE USER tennis_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE tennis_predictions TO tennis_user;
\q
```

## Step 3: Create Project Directories

```bash
# Create your custom code directories
mkdir -p data-pipeline/src/{fetchers,processors,models,db}
mkdir -p data-pipeline/tests
mkdir -p data/{raw,processed,live}
mkdir -p models
mkdir -p docs/research

# Create initial files
touch data-pipeline/requirements.txt
touch data-pipeline/README.md
touch data-pipeline/src/__init__.py
touch data-pipeline/src/fetchers/__init__.py
touch data-pipeline/src/processors/__init__.py
touch data-pipeline/src/models/__init__.py
touch data-pipeline/src/db/__init__.py
```

## Step 4: Install Python Dependencies

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install core dependencies
pip install \
    pandas \
    numpy \
    scikit-learn \
    xgboost \
    sqlalchemy \
    psycopg2-binary \
    prefect \
    requests \
    python-dotenv

# Save requirements
pip freeze > data-pipeline/requirements.txt
```

## Step 5: Set Up Environment Variables

```bash
# Create .env file
cat > .env << 'ENV'
# Database
DATABASE_URL=postgresql://tennis_user:your_password@localhost:5432/tennis_predictions

# RapidAPI
RAPIDAPI_KEY=your_rapidapi_key_here
RAPIDAPI_HOST=tennisapi1.p.rapidapi.com

# Kalshi (for later)
KALSHI_API_KEY=your_kalshi_key
KALSHI_API_SECRET=your_kalshi_secret

# Prefect (optional)
PREFECT_API_KEY=your_prefect_key
ENV

# Add to .gitignore
echo ".env" >> .gitignore
```

## Step 6: Initialize Database Schema

```bash
# Create schema setup script
cat > data-pipeline/src/db/setup_schema.py << 'PYEOF'
import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

def setup_database():
    engine = create_engine(os.getenv('DATABASE_URL'))
    
    schema_sql = """
    -- Players table
    CREATE TABLE IF NOT EXISTS players (
        player_id INT PRIMARY KEY,
        atp_id VARCHAR(50) UNIQUE,
        name VARCHAR(100) NOT NULL,
        hand CHAR(1),
        height_cm INT,
        country_code VARCHAR(3)
    );

    -- Tournaments table
    CREATE TABLE IF NOT EXISTS tournaments (
        tournament_id SERIAL PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        surface VARCHAR(20) CHECK (surface IN ('Hard', 'Clay', 'Grass', 'Carpet')),
        court_type VARCHAR(10) CHECK (court_type IN ('Indoor', 'Outdoor')),
        tour_level VARCHAR(10)
    );

    -- Matches table
    CREATE TABLE IF NOT EXISTS matches (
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
        stats JSONB
    );

    -- Player ratings (ELO) table
    CREATE TABLE IF NOT EXISTS player_ratings (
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
    CREATE TABLE IF NOT EXISTS predictions (
        prediction_id SERIAL PRIMARY KEY,
        match_id VARCHAR(100) REFERENCES matches(match_id),
        model_version VARCHAR(50),
        player_a_id INT REFERENCES players(player_id),
        player_b_id INT REFERENCES players(player_id),
        predicted_prob_a FLOAT NOT NULL,
        market_price_a FLOAT,
        edge FLOAT,
        kelly_stake FLOAT,
        actual_outcome INT,
        created_at TIMESTAMP DEFAULT NOW()
    );
    """
    
    with engine.connect() as conn:
        conn.execute(text(schema_sql))
        conn.commit()
    
    print("Database schema created successfully!")

if __name__ == "__main__":
    setup_database()
PYEOF

# Run schema setup
python data-pipeline/src/db/setup_schema.py
```

## Step 7: Test kalshi-mcp Baseline

```bash
# Navigate to kalshi-mcp
cd kalshi-mcp

# Download historical data and train model
python src/train.py

# This will:
# 1. Download Jeff Sackmann ATP data (2000-2026)
# 2. Calculate ELO ratings
# 3. Build feature matrix
# 4. Train XGBoost model
# 5. Save to models/

# Test MCP server
python src/mcp_server.py
```

## Step 8: Create Your First Data Fetcher

```bash
# Create RapidAPI fetcher
cat > data-pipeline/src/fetchers/rapidapi_client.py << 'PYEOF'
import os
import requests
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

class RapidAPITennisClient:
    def __init__(self):
        self.api_key = os.getenv('RAPIDAPI_KEY')
        self.api_host = os.getenv('RAPIDAPI_HOST', 'tennisapi1.p.rapidapi.com')
        self.base_url = f"https://{self.api_host}/api"
        
    def get_headers(self):
        return {
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": self.api_host
        }
    
    def get_matches_by_date(self, date_str):
        """Fetch matches for a specific date (YYYY-MM-DD)"""
        url = f"{self.base_url}/matches"
        params = {"date": date_str}
        
        response = requests.get(
            url,
            headers=self.get_headers(),
            params=params
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"Error: {response.status_code}")
            print(response.text)
            return None
    
    def get_yesterday_matches(self):
        """Fetch yesterday's match results"""
        yesterday = datetime.now() - timedelta(days=1)
        date_str = yesterday.strftime('%Y-%m-%d')
        return self.get_matches_by_date(date_str)

if __name__ == "__main__":
    client = RapidAPITennisClient()
    matches = client.get_yesterday_matches()
    
    if matches:
        print(f"Found {len(matches)} matches")
        print(json.dumps(matches[:2], indent=2))  # Print first 2 matches
PYEOF

# Test fetcher
python data-pipeline/src/fetchers/rapidapi_client.py
```

## Step 9: Set Up Prefect Pipeline

```bash
# Create main pipeline
cat > data-pipeline/src/pipeline.py << 'PYEOF'
from prefect import flow, task
from datetime import datetime, timedelta
import sys
sys.path.append('..')

from src.fetchers.rapidapi_client import RapidAPITennisClient

@task(retries=3, retry_delay_seconds=60)
def fetch_daily_matches():
    """Fetch yesterday's match results"""
    client = RapidAPITennisClient()
    matches = client.get_yesterday_matches()
    print(f"Fetched {len(matches) if matches else 0} matches")
    return matches

@task
def process_matches(matches):
    """Process and store matches in database"""
    if not matches:
        print("No matches to process")
        return
    
    # TODO: Parse matches and upsert to database
    print(f"Processing {len(matches)} matches")

@task
def update_elo_ratings():
    """Update player ELO ratings"""
    # TODO: Query recent matches and update ELOs
    print("Updating ELO ratings")

@flow(name="Daily Tennis Pipeline")
def daily_pipeline():
    """Main daily pipeline"""
    print(f"Starting pipeline at {datetime.now()}")
    
    matches = fetch_daily_matches()
    process_matches(matches)
    update_elo_ratings()
    
    print("Pipeline completed!")

if __name__ == "__main__":
    # Run once
    daily_pipeline()
    
    # Or schedule to run daily at 4 AM
    # daily_pipeline.serve(
    #     name="daily-tennis-cron",
    #     cron="0 4 * * *"
    # )
PYEOF

# Test pipeline
cd data-pipeline
python src/pipeline.py
```

## Step 10: Verify Everything Works

```bash
# Check database
psql -U tennis_user -d tennis_predictions -c "\dt"

# Check kalshi-mcp model
cd ../kalshi-mcp
ls -la models/

# Run full pipeline
cd ../data-pipeline
python src/pipeline.py
```

## Next Steps

1. **Complete database integration** - Parse RapidAPI response and upsert to PostgreSQL
2. **Implement ELO updates** - Calculate and store player ratings
3. **Add feature engineering** - Create fatigue metrics, surface transitions
4. **Set up Prefect scheduling** - Automate daily runs
5. **Test with kalshi-mcp** - Compare predictions with/without live features

## Troubleshooting

**PostgreSQL connection failed:**
```bash
# Check service status
sudo service postgresql status

# Check connection
psql -U tennis_user -d tennis_predictions
```

**RapidAPI rate limit:**
```bash
# Check usage at https://rapidapi.com/developer/billing
# Free tier: 50-100 requests/month
```

**kalshi-mcp training fails:**
```bash
# Check data directory
ls -la kalshi-mcp/data/

# Re-download data
python kalshi-mcp/src/train.py
```

## Resources

- Main documentation: `TENNIS_PROJECT_DOCS.md`
- kalshi-mcp README: `kalshi-mcp/README.md`
- TradingAgents README: `TradingAgents/README.md`
- PostgreSQL docs: https://www.postgresql.org/docs/
- Prefect docs: https://docs.prefect.io/
- RapidAPI docs: https://docs.rapidapi.com/
