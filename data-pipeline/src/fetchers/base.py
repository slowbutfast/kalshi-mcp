"""Base fetcher class for data ingestion."""

from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from datetime import datetime


class BaseFetcher(ABC):
    """Abstract base class for all data fetchers."""
    
    @abstractmethod
    def fetch_matches(self, start_date: str, end_date: str) -> List[Dict]:
        """
        Fetch match data for a date range.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            
        Returns:
            List of match dictionaries
        """
        pass
    
    @abstractmethod
    def fetch_player_stats(self, player_id: str) -> Dict:
        """
        Fetch player statistics.
        
        Args:
            player_id: Player identifier
            
        Returns:
            Player statistics dictionary
        """
        pass
    
    @abstractmethod
    def fetch_matches_since(self, timestamp: datetime) -> List[Dict]:
        """
        Fetch matches completed after a timestamp.
        
        Args:
            timestamp: Fetch matches after this timestamp
            
        Returns:
            List of match dictionaries
        """
        pass
    
    def validate_match_data(self, match: Dict) -> bool:
        """
        Validate match data structure.
        
        Args:
            match: Match dictionary to validate
            
        Returns:
            True if valid, False otherwise
        """
        required_fields = ['match_id', 'match_date', 'winner_id', 'loser_id']
        return all(field in match for field in required_fields)
