"""Name normalizer for mapping API player names to canonical player IDs."""

import os
import sys
from typing import Dict, List, Optional, Tuple
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from fuzzywuzzy import fuzz


class NameNormalizer:
    """Normalizes player names from external APIs to canonical player IDs."""
    
    def __init__(self, database_url: Optional[str] = None, fuzzy_threshold: int = 80):
        """
        Initialize name normalizer.
        
        Args:
            database_url: Database connection URL (defaults to DATABASE_URL env var)
            fuzzy_threshold: Minimum similarity score for fuzzy matching (0-100)
        """
        load_dotenv()
        self.database_url = database_url or os.getenv('DATABASE_URL')
        self.fuzzy_threshold = fuzzy_threshold
        
        if not self.database_url:
            raise ValueError("DATABASE_URL not found in environment variables")
        
        self.engine = create_engine(self.database_url)
        
        # In-memory cache: alias_name -> player_id
        self._cache: Dict[str, int] = {}
        self._load_cache()
    
    def _load_cache(self):
        """Load all aliases from database into memory cache."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text("SELECT alias_name, player_id FROM player_aliases"))
                for row in result:
                    self._cache[row[0]] = row[1]
        except Exception as e:
            print(f"Warning: Could not load cache: {e}")
            self._cache = {}
    
    def _strip_country_code(self, name: str) -> str:
        """
        Strip country code from player name.
        
        Args:
            name: Player name (e.g., "Roger Federer SUI")
            
        Returns:
            Name without country code (e.g., "Roger Federer")
        """
        # Common country codes (3 letters)
        parts = name.split()
        if len(parts) > 1 and len(parts[-1]) == 3 and parts[-1].isupper():
            # Check if it looks like a country code
            return ' '.join(parts[:-1])
        return name
    
    def _exact_match(self, name: str) -> Optional[int]:
        """
        Find player by exact name match.
        
        Args:
            name: Player name to search
            
        Returns:
            Player ID if found, None otherwise
        """
        # Check cache first
        if name in self._cache:
            return self._cache[name]
        
        # Try exact match in database
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("SELECT player_id FROM player_aliases WHERE alias_name = :name"),
                    {"name": name}
                )
                row = result.fetchone()
                if row:
                    player_id = row[0]
                    self._cache[name] = player_id
                    return player_id
        except Exception as e:
            print(f"Warning: Exact match query failed: {e}")
        
        return None
    
    def _fuzzy_match(self, name: str) -> Optional[int]:
        """
        Find player by fuzzy name matching.
        
        Args:
            name: Player name to search
            
        Returns:
            Player ID if match found above threshold, None otherwise
        """
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text("SELECT alias_name, player_id FROM player_aliases"))
                
                best_match = None
                best_score = 0
                
                for row in result:
                    alias_name = row[0]
                    player_id = row[1]
                    
                    # Calculate similarity score
                    score = fuzz.ratio(name.lower(), alias_name.lower())
                    
                    if score > best_score and score >= self.fuzzy_threshold:
                        best_score = score
                        best_match = player_id
                
                if best_match:
                    # Cache the result
                    self._cache[name] = best_match
                    return best_match
        except Exception as e:
            print(f"Warning: Fuzzy match query failed: {e}")
        
        return None
    
    def normalize(self, name: str, source: str = 'rapidapi', auto_create: bool = True) -> Optional[int]:
        """
        Normalize a player name to canonical player ID.
        
        Args:
            name: Player name from external API
            source: Source of the name (for alias creation)
            auto_create: Whether to create new player/alias if not found
            
        Returns:
            Player ID if found or created, None otherwise
        """
        # Try exact match first
        player_id = self._exact_match(name)
        if player_id:
            return player_id
        
        # Strip country code and try again
        stripped_name = self._strip_country_code(name)
        if stripped_name != name:
            player_id = self._exact_match(stripped_name)
            if player_id:
                # Add alias for the original name
                self._create_alias(name, player_id, source)
                return player_id
        
        # Try fuzzy matching
        player_id = self._fuzzy_match(name)
        if player_id:
            # Add alias for the original name
            self._create_alias(name, player_id, source)
            return player_id
        
        # Try fuzzy matching with stripped name
        if stripped_name != name:
            player_id = self._fuzzy_match(stripped_name)
            if player_id:
                self._create_alias(name, player_id, source)
                return player_id
        
        # No match found
        if auto_create:
            return self._create_player(name, source)
        
        return None
    
    def _create_alias(self, alias_name: str, player_id: int, source: str):
        """Create a new alias for an existing player."""
        try:
            with self.engine.connect() as conn:
                conn.execute(
                    text("""
                        INSERT INTO player_aliases (player_id, alias_name, source)
                        VALUES (:player_id, :alias_name, :source)
                        ON CONFLICT (alias_name) DO NOTHING
                    """),
                    {"player_id": player_id, "alias_name": alias_name, "source": source}
                )
                conn.commit()
                
            # Update cache
            self._cache[alias_name] = player_id
        except Exception as e:
            print(f"Warning: Could not create alias: {e}")
    
    def _create_player(self, name: str, source: str) -> Optional[int]:
        """Create a new player and alias."""
        try:
            with self.engine.connect() as conn:
                # Create player
                result = conn.execute(
                    text("""
                        INSERT INTO players (name)
                        VALUES (:name)
                        RETURNING player_id
                    """),
                    {"name": name}
                )
                player_id = result.fetchone()[0]
                
                # Create alias
                conn.execute(
                    text("""
                        INSERT INTO player_aliases (player_id, alias_name, source)
                        VALUES (:player_id, :alias_name, :source)
                    """),
                    {"player_id": player_id, "alias_name": name, "source": source}
                )
                
                conn.commit()
                
            # Update cache
            self._cache[name] = player_id
            
            print(f"Created new player: {name} (ID: {player_id})")
            return player_id
        except Exception as e:
            print(f"Warning: Could not create player: {e}")
            return None
    
    def normalize_batch(self, names: List[str], source: str = 'rapidapi', auto_create: bool = True) -> Dict[str, Optional[int]]:
        """
        Normalize a batch of player names.
        
        Args:
            names: List of player names
            source: Source of the names
            auto_create: Whether to create new player records for unknown names
            
        Returns:
            Dictionary mapping names to player IDs
        """
        results = {}
        for name in names:
            results[name] = self.normalize(name, source, auto_create=auto_create)
        return results
    
    def invalidate_cache(self):
        """Clear the in-memory cache and reload from database."""
        self._cache.clear()
        self._load_cache()
