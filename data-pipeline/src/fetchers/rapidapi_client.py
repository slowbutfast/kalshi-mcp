"""RapidAPI fetcher implementation."""

import os
import time
from datetime import datetime
from typing import List, Dict, Optional
import requests
from dotenv import load_dotenv

from .base import BaseFetcher


class RapidAPIClient(BaseFetcher):
    """RapidAPI client for tennis data."""
    
    def __init__(self, api_key: Optional[str] = None, api_host: Optional[str] = None):
        """
        Initialize RapidAPI client.
        
        Args:
            api_key: RapidAPI key (defaults to RAPIDAPI_KEY env var)
            api_host: RapidAPI host (defaults to RAPIDAPI_HOST env var)
        """
        load_dotenv()
        self.api_key = api_key or os.getenv('RAPIDAPI_KEY')
        self.api_host = api_host or os.getenv('RAPIDAPI_HOST', 'tennisapi1.p.rapidapi.com')
        self.base_url = f"https://{self.api_host}"
        self.request_count = 0
        self.monthly_limit = 100  # Free tier limit
        
        if not self.api_key:
            raise ValueError("RAPIDAPI_KEY not found in environment variables")
    
    def _get_headers(self) -> Dict[str, str]:
        """Get request headers."""
        return {
            'X-RapidAPI-Key': self.api_key,
            'X-RapidAPI-Host': self.api_host
        }
    
    def _check_rate_limit(self):
        """Check if we're approaching rate limit."""
        if self.request_count >= self.monthly_limit * 0.8:
            print(f"WARNING: Approaching rate limit ({self.request_count}/{self.monthly_limit})")
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None, max_retries: int = 3) -> Dict:
        """
        Make API request with retry logic.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            max_retries: Maximum number of retries
            
        Returns:
            Response JSON
        """
        self._check_rate_limit()
        
        for attempt in range(max_retries):
            try:
                response = requests.get(
                    f"{self.base_url}/{endpoint}",
                    headers=self._get_headers(),
                    params=params,
                    timeout=30
                )
                
                self.request_count += 1
                
                if response.status_code == 429:
                    # Rate limited, wait and retry
                    retry_after = int(response.headers.get('Retry-After', 60))
                    print(f"Rate limited. Waiting {retry_after} seconds...")
                    time.sleep(retry_after)
                    continue
                
                response.raise_for_status()
                return response.json()
                
            except requests.exceptions.RequestException as e:
                print(f"Request failed (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(60)  # Wait 60 seconds before retry
                else:
                    raise
    
    def fetch_matches(self, start_date: str, end_date: str) -> List[Dict]:
        """
        Fetch match data for a date range.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            
        Returns:
            List of match dictionaries
        """
        params = {
            'from': start_date,
            'to': end_date
        }
        
        response = self._make_request('matches', params)
        matches = response.get('matches', [])
        
        # Validate and filter matches
        valid_matches = [m for m in matches if self.validate_match_data(m)]
        
        return valid_matches
    
    def fetch_player_stats(self, player_id: str) -> Dict:
        """
        Fetch player statistics.
        
        Args:
            player_id: Player identifier
            
        Returns:
            Player statistics dictionary
        """
        response = self._make_request(f'players/{player_id}')
        return response
    
    def fetch_matches_since(self, timestamp: datetime) -> List[Dict]:
        """
        Fetch matches completed after a timestamp.
        
        Args:
            timestamp: Fetch matches after this timestamp
            
        Returns:
            List of match dictionaries
        """
        # Convert timestamp to date range
        start_date = timestamp.strftime('%Y-%m-%d')
        end_date = datetime.now().strftime('%Y-%m-%d')
        
        return self.fetch_matches(start_date, end_date)
