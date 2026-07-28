#!/usr/bin/env python3
"""Test database connection."""

import os
import sys
from pathlib import Path

# Add parent directory to path to import from src
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load environment variables
env_path = Path(__file__).parent / '.env'
load_dotenv(env_path)

def test_connection():
    """Test database connection."""
    database_url = os.getenv('DATABASE_URL')
    
    assert database_url is not None, "DATABASE_URL not found in .env file"
    
    print(f"Connecting to database...")
    
    # Create engine
    engine = create_engine(database_url)
    
    # Test connection
    with engine.connect() as conn:
        result = conn.execute(text("SELECT version();"))
        version = result.fetchone()[0]
        print(f"✓ Successfully connected to database")
        print(f"PostgreSQL version: {version}")
        assert version is not None

if __name__ == "__main__":
    success = test_connection()
    sys.exit(0 if success else 1)
