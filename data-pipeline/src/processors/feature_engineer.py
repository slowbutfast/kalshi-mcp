"""Feature engineering for tennis match prediction.

Generates 20+ predictive features from raw match data including
ELO-based features, fatigue metrics, recent form, surface transitions,
head-to-head history, ranking context, and tournament context.
"""

import os
import math
import logging
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load environment
env_path = Path(__file__).parent.parent.parent / '.env'
load_dotenv(env_path)

logger = logging.getLogger(__name__)

# Constants
FATIGUE_THRESHOLD_MINUTES = 300      # 5 hours
BACK_TO_BACK_DAYS = 1
HOT_THRESHOLD = 0.8                    # 4+ of last 5
COLD_THRESHOLD = 0.2                   # 0-1 of last 5
SURFACE_TRANSITION_DAYS = 30
SPECIALIST_DELTA = 0.1
H2H_DOMINANCE_THRESHOLD = 0.75
TOP_RANKING_THRESHOLD = 10
DEFENDING_CHAMPION_POINTS = 1000
H2H_DECAY_LAMBDA = 0.5                # Exponential decay factor

# Default values for missing data
DEFAULT_RATE = 0.5
DEFAULT_COUNT = 0
DEFAULT_ELO = 1500.0


class FeatureEngineer:
    """Generates predictive features from match data."""

    def __init__(self, database_url: Optional[str] = None):
        """
        Initialize the feature engineer.

        Args:
            database_url: Database connection URL (defaults to DATABASE_URL env var)
        """
        load_dotenv()
        self.database_url = database_url or os.getenv('DATABASE_URL')

        if not self.database_url:
            raise ValueError("DATABASE_URL not found in environment variables")

        self.engine = create_engine(self.database_url)

    # -------------------------------------------------------------------------
    # ELO-based features (7.1-7.4)
    # -------------------------------------------------------------------------

    def get_elo_features(self, player_a_id: int, player_b_id: int, match_date: date) -> Dict[str, Any]:
        """
        Generate ELO-based features for a match.

        Args:
            player_a_id: Player A ID (considered the "home" player)
            player_b_id: Player B ID (considered the "away" player)
            match_date: Date of the match

        Returns:
            Dictionary of ELO features
        """
        # Get latest ratings for each player
        ratings_a = self._get_latest_ratings(player_a_id, match_date)
        ratings_b = self._get_latest_ratings(player_b_id, match_date)

        elo_a = ratings_a.get('overall_elo', DEFAULT_ELO)
        elo_b = ratings_b.get('overall_elo', DEFAULT_ELO)
        hard_a = ratings_a.get('hard_elo', DEFAULT_ELO)
        hard_b = ratings_b.get('hard_elo', DEFAULT_ELO)
        clay_a = ratings_a.get('clay_elo', DEFAULT_ELO)
        clay_b = ratings_b.get('clay_elo', DEFAULT_ELO)
        grass_a = ratings_a.get('grass_elo', DEFAULT_ELO)
        grass_b = ratings_b.get('grass_elo', DEFAULT_ELO)
        matches_a = ratings_a.get('matches_played', 0)
        matches_b = ratings_b.get('matches_played', 0)

        # Avoid division by zero
        elo_b_safe = elo_b if elo_b != 0 else 1.0

        return {
            'elo_diff': elo_a - elo_b,
            'surface_elo_diff_hard': hard_a - hard_b,
            'surface_elo_diff_clay': clay_a - clay_b,
            'surface_elo_diff_grass': grass_a - grass_b,
            'elo_ratio': elo_a / elo_b_safe,
            'matches_played_diff': matches_a - matches_b,
        }

    def _get_latest_ratings(self, player_id: int, match_date: date) -> Dict:
        """Get latest ELO ratings for a player before a given date."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT overall_elo, hard_elo, clay_elo, grass_elo, matches_played
                        FROM player_ratings
                        WHERE player_id = :player_id AND rating_date <= :match_date
                        ORDER BY rating_date DESC
                        LIMIT 1
                    """),
                    {"player_id": player_id, "match_date": match_date}
                )
                row = result.fetchone()
                if row:
                    return {
                        'overall_elo': float(row[0]),
                        'hard_elo': float(row[1]),
                        'clay_elo': float(row[2]),
                        'grass_elo': float(row[3]),
                        'matches_played': int(row[4]),
                    }
        except Exception as e:
            logger.warning(f"Failed to get ratings for player {player_id}: {e}")

        return {
            'overall_elo': DEFAULT_ELO,
            'hard_elo': DEFAULT_ELO,
            'clay_elo': DEFAULT_ELO,
            'grass_elo': DEFAULT_ELO,
            'matches_played': 0,
        }

    # -------------------------------------------------------------------------
    # Fatigue metrics (7.5-7.7)
    # -------------------------------------------------------------------------

    def get_fatigue_features(self, player_id: int, match_date: date) -> Dict[str, Any]:
        """
        Generate fatigue metrics for a player.

        Args:
            player_id: Player ID
            match_date: Date of the match

        Returns:
            Dictionary of fatigue features
        """
        matches_7d = self._get_matches_in_window(player_id, match_date - timedelta(days=7), match_date)
        matches_14d = self._get_matches_in_window(player_id, match_date - timedelta(days=14), match_date)

        court_time_7d = sum(m.get('duration_minutes', 0) or 0 for m in matches_7d)
        court_time_14d = sum(m.get('duration_minutes', 0) or 0 for m in matches_14d)
        num_matches_7d = len(matches_7d)

        days_since_last = self._get_days_since_last_match(player_id, match_date)

        return {
            'court_time_7d': court_time_7d,
            'court_time_14d': court_time_14d,
            'matches_7d': num_matches_7d,
            'days_since_last': days_since_last,
            'is_fatigued': 1 if court_time_7d > FATIGUE_THRESHOLD_MINUTES else 0,
            'is_back_to_back': 1 if days_since_last is not None and days_since_last <= BACK_TO_BACK_DAYS else 0,
        }

    def _get_matches_in_window(self, player_id: int, start_date: date, end_date: date) -> List[Dict]:
        """Get matches for a player in a date window."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT match_id, match_date, duration_minutes,
                               CASE WHEN winner_id = :pid THEN 1 ELSE 0 END as won
                        FROM matches
                        WHERE (winner_id = :pid OR loser_id = :pid)
                          AND match_date >= :start_date
                          AND match_date < :end_date
                        ORDER BY match_date DESC
                    """),
                    {"pid": player_id, "start_date": start_date, "end_date": end_date}
                )
                return [
                    {
                        'match_id': row[0],
                        'match_date': row[1],
                        'duration_minutes': row[2],
                        'won': row[3],
                    }
                    for row in result
                ]
        except Exception as e:
            logger.warning(f"Failed to get matches for player {player_id}: {e}")
            return []

    def _get_days_since_last_match(self, player_id: int, match_date: date) -> Optional[int]:
        """Get days since player's last match before the given date."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT match_date FROM matches
                        WHERE (winner_id = :pid OR loser_id = :pid)
                          AND match_date < :match_date
                        ORDER BY match_date DESC
                        LIMIT 1
                    """),
                    {"pid": player_id, "match_date": match_date}
                )
                row = result.fetchone()
                if row:
                    last_date = row[0]
                    if isinstance(last_date, str):
                        last_date = datetime.strptime(last_date, '%Y-%m-%d').date()
                    return (match_date - last_date).days
        except Exception as e:
            logger.warning(f"Failed to get last match date for player {player_id}: {e}")

        return None

    # -------------------------------------------------------------------------
    # Recent form features (7.8-7.10)
    # -------------------------------------------------------------------------

    def get_form_features(self, player_id: int, match_date: date, surface: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate recent form features for a player.

        Args:
            player_id: Player ID
            match_date: Date of the match
            surface: Surface type (for surface-specific form)

        Returns:
            Dictionary of form features
        """
        # Get recent matches (last 10 and last 5)
        recent_matches = self._get_recent_matches(player_id, match_date, 10)

        # Last 10 form
        wins_10 = sum(1 for m in recent_matches if m.get('won', 0) == 1)
        total_10 = len(recent_matches)
        form_10 = wins_10 / total_10 if total_10 > 0 else DEFAULT_RATE

        # Last 5 form
        last_5 = recent_matches[:5]
        wins_5 = sum(1 for m in last_5 if m.get('won', 0) == 1)
        total_5 = len(last_5)
        form_5 = wins_5 / total_5 if total_5 > 0 else DEFAULT_RATE

        # Surface-specific form (last 5 on surface)
        if surface:
            surface_matches = [m for m in recent_matches if m.get('surface', '').lower() == surface.lower()]
            surface_5 = surface_matches[:5]
            wins_surface = sum(1 for m in surface_5 if m.get('won', 0) == 1)
            total_surface = len(surface_5)
            form_5_surface = wins_surface / total_surface if total_surface > 0 else DEFAULT_RATE
        else:
            form_5_surface = DEFAULT_RATE

        # Form momentum (form_5 - form_10)
        form_momentum = form_5 - form_10

        return {
            'form_5': form_5,
            'form_10': form_10,
            'form_5_surface': form_5_surface,
            'form_momentum': form_momentum,
            'is_hot': 1 if form_5 >= HOT_THRESHOLD else 0,
            'is_cold': 1 if form_5 <= COLD_THRESHOLD else 0,
        }

    def _get_recent_matches(self, player_id: int, match_date: date, limit: int) -> List[Dict]:
        """Get recent matches for a player before a given date."""
        try:
            with self.engine.connect() as conn:
                    result = conn.execute(
                        text("""
                            SELECT m.match_id, m.match_date, m.duration_minutes,
                                   t.surface,
                                   CASE WHEN m.winner_id = :pid THEN 1 ELSE 0 END as won
                            FROM matches m
                            LEFT JOIN tournaments t ON m.tournament_id = t.tournament_id
                            WHERE (m.winner_id = :pid OR m.loser_id = :pid)
                              AND m.match_date < :match_date
                            ORDER BY m.match_date DESC
                            LIMIT :limit
                        """),
                        {"pid": player_id, "match_date": match_date, "limit": limit}
                    )
                    matches = []
                    for row in result:
                        match_dict = {
                            'match_id': row[0],
                            'match_date': row[1],
                            'duration_minutes': row[2],
                            'surface': row[3],
                            'won': row[4],
                        }
                        matches.append(match_dict)
                    return matches
        except Exception as e:
            logger.warning(f"Failed to get recent matches for player {player_id}: {e}")
            return []

    # -------------------------------------------------------------------------
    # Surface transition features (7.11-7.13)
    # -------------------------------------------------------------------------

    def get_surface_features(self, player_id: int, match_date: date, surface: str) -> Dict[str, Any]:
        """
        Generate surface transition features for a player.

        Args:
            player_id: Player ID
            match_date: Date of the match
            surface: Surface type ('Hard', 'Clay', 'Grass')

        Returns:
            Dictionary of surface features
        """
        surface_lower = surface.lower() if surface else ''

        # Days since last match on this surface
        days_since_surface = self._get_days_since_surface(player_id, match_date, surface_lower)

        # Surface win rate (career)
        surface_winrate = self._get_surface_winrate(player_id, surface_lower)

        # Overall win rate
        overall_winrate = self._get_overall_winrate(player_id)

        # Surface delta
        surface_delta = surface_winrate - overall_winrate if overall_winrate is not None else 0.0

        features = {
            'days_since_surface': days_since_surface,
            'surface_winrate': surface_winrate,
            'surface_delta': surface_delta,
            'is_surface_transition': 1 if days_since_surface is not None and days_since_surface > SURFACE_TRANSITION_DAYS else 0,
        }

        # Surface specialist indicators
        if surface_lower == 'clay':
            features['is_clay_specialist'] = 1 if surface_delta > SPECIALIST_DELTA else 0
        elif surface_lower == 'grass':
            features['is_grass_specialist'] = 1 if surface_delta > SPECIALIST_DELTA else 0

        return features

    def _get_days_since_surface(self, player_id: int, match_date: date, surface: str) -> Optional[int]:
        """Get days since player's last match on a given surface."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT m.match_date
                        FROM matches m
                        JOIN tournaments t ON m.tournament_id = t.tournament_id
                        WHERE (m.winner_id = :pid OR m.loser_id = :pid)
                          AND LOWER(t.surface) = :surface
                          AND m.match_date < :match_date
                        ORDER BY m.match_date DESC
                        LIMIT 1
                    """),
                    {"pid": player_id, "surface": surface, "match_date": match_date}
                )
                row = result.fetchone()
                if row:
                    last_date = row[0]
                    if isinstance(last_date, str):
                        last_date = datetime.strptime(last_date, '%Y-%m-%d').date()
                    return (match_date - last_date).days
        except Exception as e:
            logger.warning(f"Failed to get days since surface for player {player_id}: {e}")

        return 365  # Default: no recent matches on surface

    def _get_surface_winrate(self, player_id: int, surface: str) -> float:
        """Get career win rate on a given surface."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT
                            SUM(CASE WHEN m.winner_id = :pid THEN 1 ELSE 0 END) as wins,
                            COUNT(*) as total
                        FROM matches m
                        JOIN tournaments t ON m.tournament_id = t.tournament_id
                        WHERE (m.winner_id = :pid OR m.loser_id = :pid)
                          AND LOWER(t.surface) = :surface
                    """),
                    {"pid": player_id, "surface": surface}
                )
                row = result.fetchone()
                if row and row[1] > 0:
                    return float(row[0]) / float(row[1])
        except Exception as e:
            logger.warning(f"Failed to get surface winrate for player {player_id}: {e}")

        return DEFAULT_RATE

    def _get_overall_winrate(self, player_id: int) -> Optional[float]:
        """Get career overall win rate."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT
                            SUM(CASE WHEN winner_id = :pid THEN 1 ELSE 0 END) as wins,
                            COUNT(*) as total
                        FROM matches
                        WHERE winner_id = :pid OR loser_id = :pid
                    """),
                    {"pid": player_id}
                )
                row = result.fetchone()
                if row and row[1] > 0:
                    return float(row[0]) / float(row[1])
        except Exception as e:
            logger.warning(f"Failed to get overall winrate for player {player_id}: {e}")

        return None

    # -------------------------------------------------------------------------
    # Head-to-head features (7.14-7.17)
    # -------------------------------------------------------------------------

    def get_h2h_features(self, player_a_id: int, player_b_id: int, match_date: date,
                         surface: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate head-to-head features between two players.

        Args:
            player_a_id: Player A ID
            player_b_id: Player B ID
            match_date: Date of the match
            surface: Surface type (for surface-specific H2H)

        Returns:
            Dictionary of H2H features
        """
        # Get all H2H matches before this date
        h2h_matches_a = self._get_h2h_matches(player_a_id, player_b_id, match_date)

        if not h2h_matches_a:
            return {
                'h2h_win_rate': DEFAULT_RATE,
                'h2h_matches': 0,
                'h2h_decayed': DEFAULT_RATE,
                'h2h_surface': DEFAULT_RATE,
                'h2h_dominance': 0,
            }

        # Basic H2H win rate
        wins_a = sum(1 for m in h2h_matches_a if m.get('won', 0) == 1)
        total = len(h2h_matches_a)
        h2h_win_rate = wins_a / total if total > 0 else DEFAULT_RATE

        # Time-decayed H2H (exponential decay)
        h2h_decayed = self._calculate_decayed_h2h(h2h_matches_a, match_date)

        # Surface-specific H2H
        if surface:
            surface_matches = [
                m for m in h2h_matches_a
                if m.get('surface', '').lower() == surface.lower()
            ]
            if surface_matches:
                wins_surface = sum(1 for m in surface_matches if m.get('won', 0) == 1)
                total_surface = len(surface_matches)
                h2h_surface = wins_surface / total_surface if total_surface > 0 else DEFAULT_RATE
            else:
                h2h_surface = DEFAULT_RATE
        else:
            h2h_surface = DEFAULT_RATE

        return {
            'h2h_win_rate': h2h_win_rate,
            'h2h_matches': total,
            'h2h_decayed': h2h_decayed,
            'h2h_surface': h2h_surface,
            'h2h_dominance': 1 if h2h_win_rate >= H2H_DOMINANCE_THRESHOLD else 0,
        }

    def _get_h2h_matches(self, player_a_id: int, player_b_id: int, match_date: date) -> List[Dict]:
        """Get H2H matches between two players before a given date."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT m.match_id, m.match_date,
                               CASE WHEN m.winner_id = :pid_a THEN 1 ELSE 0 END as won_a,
                               t.surface
                        FROM matches m
                        LEFT JOIN tournaments t ON m.tournament_id = t.tournament_id
                        WHERE ((m.winner_id = :pid_a AND m.loser_id = :pid_b)
                            OR (m.winner_id = :pid_b AND m.loser_id = :pid_a))
                          AND m.match_date < :match_date
                        ORDER BY m.match_date ASC
                    """),
                    {"pid_a": player_a_id, "pid_b": player_b_id, "match_date": match_date}
                )
                return [
                    {
                        'match_id': row[0],
                        'match_date': row[1],
                        'won': row[2],
                        'surface': row[3],
                    }
                    for row in result
                ]
        except Exception as e:
            logger.warning(f"Failed to get H2H matches: {e}")
            return []

    def _calculate_decayed_h2h(self, h2h_matches: List[Dict], match_date: date) -> float:
        """
        Calculate time-decayed H2H win rate using exponential decay.

        More recent matches are weighted more heavily.
        lambda=0.5 controls the decay rate.

        Args:
            h2h_matches: List of H2H match dictionaries with 'match_date' and 'won'
            match_date: Date of the current match

        Returns:
            Decayed win rate (0.0 to 1.0)
        """
        if not h2h_matches:
            return DEFAULT_RATE

        total_weight = 0.0
        weighted_wins = 0.0

        for match in h2h_matches:
            match_dt = match.get('match_date')
            if isinstance(match_dt, str):
                match_dt = datetime.strptime(match_dt, '%Y-%m-%d').date()

            days_ago = (match_date - match_dt).days
            weight = math.exp(-H2H_DECAY_LAMBDA * days_ago / 365.0)  # Scale to years

            total_weight += weight
            if match.get('won', 0) == 1:
                weighted_wins += weight

        if total_weight > 0:
            return weighted_wins / total_weight

        return DEFAULT_RATE

    # -------------------------------------------------------------------------
    # Ranking context features (7.18-7.19)
    # -------------------------------------------------------------------------

    def get_ranking_features(self, player_a_id: int, player_b_id: int,
                             winner_rank: Optional[int], loser_rank: Optional[int],
                             match_date: date) -> Dict[str, Any]:
        """
        Generate ranking context features.

        Args:
            player_a_id: Player A ID
            player_b_id: Player B ID
            winner_rank: Winner's ranking (if available)
            loser_rank: Loser's ranking (if available)
            match_date: Date of the match

        Returns:
            Dictionary of ranking features
        """
        features = {
            'rank_diff': None,
            'is_ranking_a': 0,
            'is_ranking_b': 0,
            'is_defending_champion_a': 0,
            'is_defending_champion_b': 0,
        }

        if winner_rank is not None and loser_rank is not None:
            # Determine which player is A and B
            # In the match winner/loser context, we need to map
            # This is simplified - the caller should set rank_diff directly
            features['rank_diff'] = winner_rank - loser_rank

        # Top 10 indicator
        if winner_rank is not None and winner_rank <= TOP_RANKING_THRESHOLD:
            features['is_ranking_a'] = 1
        if loser_rank is not None and loser_rank <= TOP_RANKING_THRESHOLD:
            features['is_ranking_b'] = 1

        # Defending champion detection (simplified - would need tournament history)
        # For now, placeholder logic

        return features

    # -------------------------------------------------------------------------
    # Tournament context features (7.20-7.21)
    # -------------------------------------------------------------------------

    def get_tournament_features(self, tournament_id: Optional[int] = None,
                                 tour_level: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate tournament context features.

        Args:
            tournament_id: Tournament ID
            tour_level: Tournament level ('G' for Grand Slam, 'M' for Masters, etc.)

        Returns:
            Dictionary of tournament features
        """
        features = {
            'is_grand_slam': 0,
            'is_masters': 0,
        }

        if tour_level:
            features['is_grand_slam'] = 1 if tour_level.upper() == 'G' else 0
            features['is_masters'] = 1 if tour_level.upper() == 'M' else 0
        elif tournament_id:
            # Look up tournament level from database
            try:
                with self.engine.connect() as conn:
                    result = conn.execute(
                        text("SELECT tour_level FROM tournaments WHERE tournament_id = :tid"),
                        {"tid": tournament_id}
                    )
                    row = result.fetchone()
                    if row and row[0]:
                        level = row[0].upper()
                        features['is_grand_slam'] = 1 if level == 'G' else 0
                        features['is_masters'] = 1 if level == 'M' else 0
            except Exception as e:
                logger.warning(f"Failed to get tournament level: {e}")

        return features

    # -------------------------------------------------------------------------
    # Full feature generation
    # -------------------------------------------------------------------------

    def generate_features(self, match: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate all features for a match.

        Args:
            match: Match dictionary with keys:
                match_id, match_date, winner_id, loser_id,
                surface, tour_level, winner_rank, loser_rank,
                tournament_id

        Returns:
            Dictionary of all features for the match
        """
        match_date = match.get('match_date')
        if isinstance(match_date, str):
            match_date = datetime.strptime(match_date, '%Y-%m-%d').date()

        winner_id = match.get('winner_id')
        loser_id = match.get('loser_id')
        surface = match.get('surface')
        tour_level = match.get('tour_level')
        winner_rank = match.get('winner_rank')
        loser_rank = match.get('loser_rank')
        tournament_id = match.get('tournament_id')

        features = {'match_id': match.get('match_id')}

        # ELO features (from winner's perspective first, then swap for loser)
        elo_features = self.get_elo_features(winner_id, loser_id, match_date)
        for k, v in elo_features.items():
            features[f'winner_{k}'] = v

        # ELO features from loser's perspective
        elo_features_loser = self.get_elo_features(loser_id, winner_id, match_date)
        for k, v in elo_features_loser.items():
            features[f'loser_{k}'] = v

        # Fatigue features
        winner_fatigue = self.get_fatigue_features(winner_id, match_date)
        for k, v in winner_fatigue.items():
            features[f'winner_{k}'] = v

        loser_fatigue = self.get_fatigue_features(loser_id, match_date)
        for k, v in loser_fatigue.items():
            features[f'loser_{k}'] = v

        # Form features
        winner_form = self.get_form_features(winner_id, match_date, surface)
        for k, v in winner_form.items():
            features[f'winner_{k}'] = v

        loser_form = self.get_form_features(loser_id, match_date, surface)
        for k, v in loser_form.items():
            features[f'loser_{k}'] = v

        # Surface features (for each player)
        if surface:
            winner_surface = self.get_surface_features(winner_id, match_date, surface)
            for k, v in winner_surface.items():
                features[f'winner_{k}'] = v

            loser_surface = self.get_surface_features(loser_id, match_date, surface)
            for k, v in loser_surface.items():
                features[f'loser_{k}'] = v

        # H2H features
        h2h_features = self.get_h2h_features(winner_id, loser_id, match_date, surface)
        for k, v in h2h_features.items():
            features[f'h2h_{k}'] = v

        # Ranking features
        ranking_features = self.get_ranking_features(winner_id, loser_id, winner_rank, loser_rank, match_date)
        for k, v in ranking_features.items():
            features[k] = v

        # Tournament features
        tourney_features = self.get_tournament_features(tournament_id, tour_level)
        for k, v in tourney_features.items():
            features[k] = v

        # Handle missing data
        features = self._handle_missing_data(features)

        return features

    def _handle_missing_data(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Replace missing values with defaults.

        - Missing counts -> 0
        - Missing rates -> 0.5
        - Missing ELO -> 1500.0
        """
        cleaned = {}
        for k, v in features.items():
            if v is None or (isinstance(v, float) and math.isnan(v)):
                # Determine default based on key
                if any(suffix in k for suffix in ('_rate', 'winrate', 'form_', 'momentum', 'h2h_')):
                    cleaned[k] = DEFAULT_RATE
                elif k == 'overall_elo' or k.endswith('_elo') or 'rating' in k:
                    cleaned[k] = DEFAULT_ELO
                else:
                    cleaned[k] = DEFAULT_COUNT
            else:
                cleaned[k] = v
        return cleaned
