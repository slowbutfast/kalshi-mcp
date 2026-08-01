#!/usr/bin/env python3
"""Database schema setup script."""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load environment variables
env_path = Path(__file__).parent.parent.parent / '.env'
load_dotenv(env_path)

def setup_schema():
    """Create all database tables."""
    database_url = os.getenv('DATABASE_URL')
    
    if not database_url:
        print("ERROR: DATABASE_URL not found in .env file")
        return False
    
    print("Setting up database schema...")
    
    try:
        engine = create_engine(database_url)
        
        with engine.connect() as conn:
            # Create players table
            print("Creating players table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS players (
                    player_id SERIAL PRIMARY KEY,
                    atp_id VARCHAR(50) UNIQUE,
                    name VARCHAR(100) NOT NULL,
                    hand VARCHAR(10),
                    height_cm INTEGER,
                    country_code VARCHAR(10),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """))
            
            # Create player_aliases table
            print("Creating player_aliases table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS player_aliases (
                    alias_id SERIAL PRIMARY KEY,
                    player_id INTEGER NOT NULL REFERENCES players(player_id),
                    alias_name VARCHAR(100) NOT NULL UNIQUE,
                    source VARCHAR(50) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """))
            
            # Create tournaments table
            print("Creating tournaments table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS tournaments (
                    tournament_id SERIAL PRIMARY KEY,
                    atp_id VARCHAR(50) UNIQUE,
                    name VARCHAR(200) NOT NULL,
                    surface VARCHAR(20),
                    court_type VARCHAR(20),
                    tour_level VARCHAR(20),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """))
            
            # Create matches table
            print("Creating matches table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS matches (
                    match_id VARCHAR(100) PRIMARY KEY,
                    tournament_id INTEGER REFERENCES tournaments(tournament_id),
                    match_date DATE NOT NULL,
                    winner_id INTEGER REFERENCES players(player_id),
                    loser_id INTEGER REFERENCES players(player_id),
                    score VARCHAR(100),
                    best_of INTEGER,
                    round VARCHAR(20),
                    duration_minutes INTEGER,
                    winner_rank INTEGER,
                    loser_rank INTEGER,
                    stats JSONB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """))
            
            # Create player_ratings table
            print("Creating player_ratings table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS player_ratings (
                    rating_id SERIAL PRIMARY KEY,
                    player_id INTEGER NOT NULL REFERENCES players(player_id),
                    rating_date DATE NOT NULL,
                    overall_elo FLOAT NOT NULL,
                    hard_elo FLOAT NOT NULL,
                    clay_elo FLOAT NOT NULL,
                    grass_elo FLOAT NOT NULL,
                    matches_played INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(player_id, rating_date)
                )
            """))
            
            # Create pipeline_metadata table
            print("Creating pipeline_metadata table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS pipeline_metadata (
                    key VARCHAR(100) PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """))
            
            # Create indexes
            print("Creating indexes...")
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_matches_match_date ON matches(match_date)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_matches_winner_id ON matches(winner_id)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_matches_loser_id ON matches(loser_id)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_player_ratings_player_date ON player_ratings(player_id, rating_date)
            """))
            
            conn.commit()
            
        print("✓ Database schema created successfully")
        return True
        
    except Exception as e:
        print(f"ERROR: Failed to create schema")
        print(f"Error: {e}")
        return False

if __name__ == "__main__":
    success = setup_schema()
    sys.exit(0 if success else 1)
