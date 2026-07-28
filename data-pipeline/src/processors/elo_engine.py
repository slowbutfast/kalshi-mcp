"""ELO Rating Engine for tennis match processing.

Calculates surface-specific ELO ratings with dynamic K-factors,
returning player detection, and sequential match processing.
"""

import os
import logging
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load environment
env_path = Path(__file__).parent.parent.parent / '.env'
load_dotenv(env_path)

logger = logging.getLogger(__name__)

# Constants
INITIAL_ELO = 1500.0
MIN_K_FACTOR = 12.0
BASE_K_FACTOR = 32.0
RETURNING_PLAYER_DAYS = 150
RETURNING_PLAYER_MULTIPLIER = 1.5
K_DECAY_RATE = 0.005

# Overall ELO weights
OVERALL_HARD_WEIGHT = 0.50
OVERALL_CLAY_WEIGHT = 0.25
OVERALL_GRASS_WEIGHT = 0.25


class EloEngine:
    """ELO rating engine for tennis match processing."""

    def __init__(self, database_url: Optional[str] = None):
        """
        Initialize the ELO engine.

        Args:
            database_url: Database connection URL (defaults to DATABASE_URL env var)
        """
        load_dotenv()
        self.database_url = database_url or os.getenv('DATABASE_URL')

        if not self.database_url:
            raise ValueError("DATABASE_URL not found in environment variables")

        self.engine = create_engine(self.database_url)

        # In-memory state for active players
        self._player_ratings: Dict[int, Dict] = {}

    # -------------------------------------------------------------------------
    # Player rating initialization
    # -------------------------------------------------------------------------

    def get_or_initialize_ratings(self, player_id: int, match_date: date) -> Dict:
        """
        Get or initialize player ratings.

        If the player has existing ratings for or before match_date, return
        the most recent ones. Otherwise, initialize with default values.

        Args:
            player_id: Player ID
            match_date: Current match date

        Returns:
            Dictionary with: overall_elo, hard_elo, clay_elo, grass_elo, matches_played, last_match_date
        """
        # Check in-memory cache first
        if player_id in self._player_ratings:
            return self._player_ratings[player_id]

        # Load from database - most recent rating before or on match_date
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT overall_elo, hard_elo, clay_elo, grass_elo, matches_played, rating_date
                        FROM player_ratings
                        WHERE player_id = :player_id AND rating_date <= :match_date
                        ORDER BY rating_date DESC
                        LIMIT 1
                    """),
                    {"player_id": player_id, "match_date": match_date}
                )
                row = result.fetchone()
        except Exception:
            row = None

        if row:
            ratings = {
                'overall_elo': float(row[0]),
                'hard_elo': float(row[1]),
                'clay_elo': float(row[2]),
                'grass_elo': float(row[3]),
                'matches_played': int(row[4]),
                'last_match_date': row[5] if isinstance(row[5], date) else datetime.strptime(row[5], '%Y-%m-%d').date()
            }
        else:
            ratings = self._default_ratings()

        self._player_ratings[player_id] = ratings
        return ratings

    def _default_ratings(self) -> Dict:
        """Return default initial ratings for a new player."""
        return {
            'overall_elo': INITIAL_ELO,
            'hard_elo': INITIAL_ELO,
            'clay_elo': INITIAL_ELO,
            'grass_elo': INITIAL_ELO,
            'matches_played': 0,
            'last_match_date': None,
        }

    # -------------------------------------------------------------------------
    # Expected win probability
    # -------------------------------------------------------------------------

    def expected_score(self, rating_a: float, rating_b: float) -> float:
        """
        Calculate expected win probability for Player A against Player B.

        Uses the standard ELO formula: E_A = 1 / (1 + 10^((R_B - R_A) / 400))

        Args:
            rating_a: ELO rating of Player A
            rating_b: ELO rating of Player B

        Returns:
            Expected probability (0.0 to 1.0) that Player A wins
        """
        return 1.0 / (1.0 + 10.0 ** ((rating_b - rating_a) / 400.0))

    # -------------------------------------------------------------------------
    # Dynamic K-factor
    # -------------------------------------------------------------------------

    def calculate_k_factor(self, matches_played: int, days_since_last_match: Optional[int] = None) -> float:
        """
        Calculate dynamic K-factor based on player experience.

        K = 32.0 / (1.0 + 0.005 * matches_played), floored at 12.0.
        If returning after >150 days, multiply by 1.5.

        Args:
            matches_played: Number of matches the player has played
            days_since_last_match: Days since player's last match (None if no matches)

        Returns:
            K-factor value
        """
        k = BASE_K_FACTOR / (1.0 + K_DECAY_RATE * matches_played)

        # Apply minimum floor
        k = max(k, MIN_K_FACTOR)

        # Apply returning player multiplier if applicable
        if days_since_last_match is not None and days_since_last_match > RETURNING_PLAYER_DAYS:
            k *= RETURNING_PLAYER_MULTIPLIER

        return k

    def _get_days_since_last_match(self, last_match_date: Optional[date], current_match_date: date) -> Optional[int]:
        """
        Calculate days since a player's last match.

        Args:
            last_match_date: Date of player's last match (None if no matches)
            current_match_date: Date of current match

        Returns:
            Number of days since last match, or None if player has no matches
        """
        if last_match_date is None:
            return None
        return (current_match_date - last_match_date).days

    # -------------------------------------------------------------------------
    # Surface-specific ELO update
    # -------------------------------------------------------------------------

    def update_ratings(
        self,
        winner_id: int,
        loser_id: int,
        match_date: date,
        surface: Optional[str] = None,
    ) -> Tuple[Dict, Dict]:
        """
        Update ELO ratings for both players after a match.

        Args:
            winner_id: Player ID of the winner
            loser_id: Player ID of the loser
            match_date: Date of the match
            surface: Surface type ('Hard', 'Clay', 'Grass', or None for unknown)

        Returns:
            Tuple of (winner_ratings, loser_ratings) dictionaries after update
        """
        # Get current ratings
        winner_ratings = self.get_or_initialize_ratings(winner_id, match_date)
        loser_ratings = self.get_or_initialize_ratings(loser_id, match_date)

        # Determine which ELO rating to use for expectation calculation
        surface_lower = surface.lower() if surface else ''

        if surface_lower == 'hard':
            winner_rating = winner_ratings['hard_elo']
            loser_rating = loser_ratings['hard_elo']
        elif surface_lower == 'clay':
            winner_rating = winner_ratings['clay_elo']
            loser_rating = loser_ratings['clay_elo']
        elif surface_lower == 'grass':
            winner_rating = winner_ratings['grass_elo']
            loser_rating = loser_ratings['grass_elo']
        else:
            # Unknown surface - use overall ELO
            winner_rating = winner_ratings['overall_elo']
            loser_rating = loser_ratings['overall_elo']

        # Calculate expected scores
        expected_winner = self.expected_score(winner_rating, loser_rating)
        expected_loser = 1.0 - expected_winner

        # Calculate K-factors
        winner_days = self._get_days_since_last_match(
            winner_ratings['last_match_date'], match_date
        )
        loser_days = self._get_days_since_last_match(
            loser_ratings['last_match_date'], match_date
        )

        winner_k = self.calculate_k_factor(winner_ratings['matches_played'], winner_days)
        loser_k = self.calculate_k_factor(loser_ratings['matches_played'], loser_days)

        # Rating changes (winner gets 1.0, loser gets 0.0)
        winner_delta = winner_k * (1.0 - expected_winner)
        loser_delta = loser_k * (0.0 - expected_loser)

        # Update surface-specific ratings
        if surface_lower == 'hard':
            winner_ratings['hard_elo'] += winner_delta
            loser_ratings['hard_elo'] += loser_delta
        elif surface_lower == 'clay':
            winner_ratings['clay_elo'] += winner_delta
            loser_ratings['clay_elo'] += loser_delta
        elif surface_lower == 'grass':
            winner_ratings['grass_elo'] += winner_delta
            loser_ratings['grass_elo'] += loser_delta
        else:
            # Unknown surface: update all surfaces
            winner_ratings['hard_elo'] += winner_delta
            loser_ratings['hard_elo'] += loser_delta
            winner_ratings['clay_elo'] += winner_delta
            loser_ratings['clay_elo'] += loser_delta
            winner_ratings['grass_elo'] += winner_delta
            loser_ratings['grass_elo'] += loser_delta

        # Recalculate overall ELO as weighted average
        winner_ratings['overall_elo'] = self.calculate_overall_elo(
            winner_ratings['hard_elo'],
            winner_ratings['clay_elo'],
            winner_ratings['grass_elo']
        )
        loser_ratings['overall_elo'] = self.calculate_overall_elo(
            loser_ratings['hard_elo'],
            loser_ratings['clay_elo'],
            loser_ratings['grass_elo']
        )

        # Update match counts and last match dates
        winner_ratings['matches_played'] += 1
        loser_ratings['matches_played'] += 1
        winner_ratings['last_match_date'] = match_date
        loser_ratings['last_match_date'] = match_date

        # Update in-memory cache
        self._player_ratings[winner_id] = winner_ratings
        self._player_ratings[loser_id] = loser_ratings

        return winner_ratings, loser_ratings

    # -------------------------------------------------------------------------
    # Overall ELO calculation
    # -------------------------------------------------------------------------

    def calculate_overall_elo(self, hard_elo: float, clay_elo: float, grass_elo: float) -> float:
        """
        Calculate overall ELO as weighted average of surface ratings.

        Weights: 50% hard, 25% clay, 25% grass

        Args:
            hard_elo: Hard court ELO rating
            clay_elo: Clay court ELO rating
            grass_elo: Grass court ELO rating

        Returns:
            Weighted average ELO rating
        """
        return (
            OVERALL_HARD_WEIGHT * hard_elo
            + OVERALL_CLAY_WEIGHT * clay_elo
            + OVERALL_GRASS_WEIGHT * grass_elo
        )

    # -------------------------------------------------------------------------
    # Sequential match processing
    # -------------------------------------------------------------------------

    def process_matches(self, matches: List[Dict]) -> int:
        """
        Process a list of matches in chronological order.

        Args:
            matches: List of match dictionaries with keys:
                match_id, match_date, winner_id, loser_id, surface

        Returns:
            Number of matches processed
        """
        # Sort by match_date to ensure chronological order
        sorted_matches = sorted(matches, key=lambda m: m.get('match_date', ''))

        count = 0
        for match in sorted_matches:
            winner_id = match.get('winner_id')
            loser_id = match.get('loser_id')
            match_date_str = match.get('match_date', '')

            if not winner_id or not loser_id or not match_date_str:
                logger.warning(f"Skipping match {match.get('match_id', 'unknown')}: missing required fields")
                continue

            # Parse date
            if isinstance(match_date_str, str):
                match_date = datetime.strptime(match_date_str, '%Y-%m-%d').date()
            elif isinstance(match_date_str, date):
                match_date = match_date_str
            else:
                logger.warning(f"Skipping match {match.get('match_id')}: invalid date format")
                continue

            surface = match.get('surface')
            self.update_ratings(winner_id, loser_id, match_date, surface)
            count += 1

        return count

    # -------------------------------------------------------------------------
    # Rating persistence
    # -------------------------------------------------------------------------

    def persist_ratings(self, match_date: date):
        """
        Save current ratings for all active players to the player_ratings table.

        Args:
            match_date: The date to associate with the rating snapshot
        """
        if not self._player_ratings:
            logger.info("No player ratings to persist")
            return

        count = 0
        with self.engine.connect() as conn:
            for player_id, ratings in self._player_ratings.items():
                try:
                    conn.execute(
                        text("""
                            INSERT INTO player_ratings (
                                player_id, rating_date, overall_elo, hard_elo,
                                clay_elo, grass_elo, matches_played
                            ) VALUES (
                                :player_id, :rating_date, :overall_elo, :hard_elo,
                                :clay_elo, :grass_elo, :matches_played
                            )
                            ON CONFLICT (player_id, rating_date) DO UPDATE SET
                                overall_elo = EXCLUDED.overall_elo,
                                hard_elo = EXCLUDED.hard_elo,
                                clay_elo = EXCLUDED.clay_elo,
                                grass_elo = EXCLUDED.grass_elo,
                                matches_played = EXCLUDED.matches_played
                        """),
                        {
                            "player_id": player_id,
                            "rating_date": match_date,
                            "overall_elo": ratings['overall_elo'],
                            "hard_elo": ratings['hard_elo'],
                            "clay_elo": ratings['clay_elo'],
                            "grass_elo": ratings['grass_elo'],
                            "matches_played": ratings['matches_played'],
                        }
                    )
                    count += 1
                except Exception as e:
                    logger.error(f"Failed to persist rating for player {player_id}: {e}")

            conn.commit()

        logger.info(f"Persisted {count} player ratings for {match_date}")

    # -------------------------------------------------------------------------
    # Blended rating for predictions
    # -------------------------------------------------------------------------

    def get_blended_rating(self, player_id: int, match_date: date, surface: Optional[str] = None) -> float:
        """
        Get a blended rating for prediction purposes.

        Blended = 50% overall_elo + 50% surface_elo

        Args:
            player_id: Player ID
            match_date: Date of the match
            surface: Surface type ('Hard', 'Clay', 'Grass')

        Returns:
            Blended rating value
        """
        ratings = self.get_or_initialize_ratings(player_id, match_date)
        surface_lower = surface.lower() if surface else ''

        if surface_lower == 'hard':
            surface_elo = ratings['hard_elo']
        elif surface_lower == 'clay':
            surface_elo = ratings['clay_elo']
        elif surface_lower == 'grass':
            surface_elo = ratings['grass_elo']
        else:
            # Unknown surface: return overall ELO
            return ratings['overall_elo']

        return 0.5 * ratings['overall_elo'] + 0.5 * surface_elo

    # -------------------------------------------------------------------------
    # Reset state
    # -------------------------------------------------------------------------

    def reset(self):
        """Reset in-memory player ratings state."""
        self._player_ratings = {}
