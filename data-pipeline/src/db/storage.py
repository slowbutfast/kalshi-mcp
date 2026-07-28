"""Database storage operations with upsert logic and connection management."""

import os
import re
import time
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.pool import QueuePool

# Load environment
env_path = Path(__file__).parent.parent.parent / '.env'
load_dotenv(env_path)

VALID_SURFACES = {'Hard', 'Clay', 'Grass', 'Carpet'}
SCORE_PATTERN = re.compile(r'^\d+-\d+(,\s*\d+-\d+)*$')


class ValidationError(Exception):
    """Raised when data validation fails."""
    pass


class DatabaseStorage:
    """Handles all database storage operations with upsert logic."""

    def __init__(self, database_url: Optional[str] = None, pool_size: int = 10):
        """
        Initialize database storage.

        Args:
            database_url: Database connection URL (defaults to DATABASE_URL env var)
            pool_size: Maximum number of connections in the pool (default: 10)
        """
        load_dotenv()
        self.database_url = database_url or os.getenv('DATABASE_URL')

        if not self.database_url:
            raise ValueError("DATABASE_URL not found in environment variables")

        self.engine = create_engine(
            self.database_url,
            poolclass=QueuePool,
            pool_size=pool_size,
            max_overflow=0,
            pool_pre_ping=True
        )

    def _execute_with_retry(self, operation, *args, max_retries: int = 3, **kwargs):
        """
        Execute a database operation with retry logic.

        Args:
            operation: Callable that performs the database operation
            *args: Arguments to pass to the operation
            max_retries: Maximum number of retry attempts (default: 3)
            **kwargs: Keyword arguments to pass to the operation

        Returns:
            Result of the operation

        Raises:
            Exception: If all retries fail
        """
        last_error = None
        for attempt in range(max_retries):
            try:
                return operation(*args, **kwargs)
            except Exception as e:
                last_error = e
                if attempt < max_retries - 1:
                    time.sleep(60)  # Wait 60 seconds before retry
                else:
                    raise last_error

    # -------------------------------------------------------------------------
    # Validation helpers
    # -------------------------------------------------------------------------

    def _validate_required_fields(self, data: Dict[str, Any], required: List[str]):
        """
        Validate that all required fields are present and not None.

        Args:
            data: Dictionary of field values
            required: List of required field names

        Raises:
            ValidationError: If any required field is missing
        """
        missing = [f for f in required if f not in data or data[f] is None]
        if missing:
            raise ValidationError(f"Missing required fields: {', '.join(missing)}")

    def _validate_score_format(self, score: Optional[str]):
        """
        Validate score format (e.g., "6-4, 3-6, 7-6").

        Args:
            score: Score string to validate

        Raises:
            ValidationError: If score format is invalid
        """
        if score is None:
            return  # Score is optional
        if not SCORE_PATTERN.match(score):
            raise ValidationError(f"Invalid score format: '{score}'. Expected format: '6-4, 3-6, 7-6'")

    def _validate_surface(self, surface: Optional[str]):
        """
        Validate surface value.

        Args:
            surface: Surface string to validate

        Raises:
            ValidationError: If surface is not one of the valid values
        """
        if surface is not None and surface not in VALID_SURFACES:
            raise ValidationError(
                f"Invalid surface: '{surface}'. Must be one of: {', '.join(sorted(VALID_SURFACES))}"
            )

    def _validate_date(self, d: Any) -> date:
        """
        Validate and parse a date value.

        Args:
            d: Date value (string, date, or datetime)

        Returns:
            date object

        Raises:
            ValidationError: If date is invalid or in the future
        """
        if isinstance(d, str):
            try:
                d = datetime.strptime(d, '%Y-%m-%d').date()
            except ValueError:
                raise ValidationError(f"Invalid date format: '{d}'. Expected YYYY-MM-DD")
        elif isinstance(d, datetime):
            d = d.date()

        if not isinstance(d, date):
            raise ValidationError(f"Invalid date type: {type(d)}")

        if d > date.today():
            raise ValidationError(f"Date {d} is in the future")

        return d

    # -------------------------------------------------------------------------
    # Player upsert
    # -------------------------------------------------------------------------

    def upsert_player(self, player_data: Dict[str, Any]) -> int:
        """
        Insert or update a player record.

        Args:
            player_data: Dictionary with keys: atp_id, name, hand, height_cm, country_code

        Returns:
            player_id of the upserted player
        """
        self._validate_required_fields(player_data, ['name'])

        def _do_upsert():
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        INSERT INTO players (atp_id, name, hand, height_cm, country_code)
                        VALUES (:atp_id, :name, :hand, :height_cm, :country_code)
                        ON CONFLICT (atp_id) DO UPDATE SET
                            name = EXCLUDED.name,
                            hand = COALESCE(EXCLUDED.hand, players.hand),
                            height_cm = COALESCE(EXCLUDED.height_cm, players.height_cm),
                            country_code = COALESCE(EXCLUDED.country_code, players.country_code),
                            updated_at = CURRENT_TIMESTAMP
                        RETURNING player_id
                    """),
                    {
                        "atp_id": player_data.get('atp_id'),
                        "name": player_data['name'],
                        "hand": player_data.get('hand'),
                        "height_cm": player_data.get('height_cm'),
                        "country_code": player_data.get('country_code'),
                    }
                )
                player_id = result.fetchone()[0]
                conn.commit()
                return player_id

        return self._execute_with_retry(_do_upsert)

    # -------------------------------------------------------------------------
    # Tournament upsert
    # -------------------------------------------------------------------------

    def upsert_tournament(self, tournament_data: Dict[str, Any]) -> int:
        """
        Insert or update a tournament record.

        Args:
            tournament_data: Dictionary with keys: atp_id, name, surface, court_type, tour_level

        Returns:
            tournament_id of the upserted tournament
        """
        self._validate_required_fields(tournament_data, ['name'])

        surface = tournament_data.get('surface')
        self._validate_surface(surface)

        def _do_upsert():
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        INSERT INTO tournaments (atp_id, name, surface, court_type, tour_level)
                        VALUES (:atp_id, :name, :surface, :court_type, :tour_level)
                        ON CONFLICT (atp_id) DO UPDATE SET
                            name = EXCLUDED.name,
                            surface = COALESCE(EXCLUDED.surface, tournaments.surface),
                            court_type = COALESCE(EXCLUDED.court_type, tournaments.court_type),
                            tour_level = COALESCE(EXCLUDED.tour_level, tournaments.tour_level),
                            updated_at = CURRENT_TIMESTAMP
                        RETURNING tournament_id
                    """),
                    {
                        "atp_id": tournament_data.get('atp_id'),
                        "name": tournament_data['name'],
                        "surface": surface,
                        "court_type": tournament_data.get('court_type'),
                        "tour_level": tournament_data.get('tour_level'),
                    }
                )
                tournament_id = result.fetchone()[0]
                conn.commit()
                return tournament_id

        return self._execute_with_retry(_do_upsert)

    # -------------------------------------------------------------------------
    # Match upsert
    # -------------------------------------------------------------------------

    def upsert_match(self, match_data: Dict[str, Any]) -> str:
        """
        Insert or update a match record.

        Args:
            match_data: Dictionary with keys:
                match_id, tournament_id, match_date, winner_id, loser_id,
                score, best_of, round, duration_minutes, winner_rank, loser_rank, stats

        Returns:
            match_id of the upserted match
        """
        self._validate_required_fields(match_data, ['match_id', 'match_date'])
        self._validate_date(match_data['match_date'])
        self._validate_score_format(match_data.get('score'))

        def _do_upsert():
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        INSERT INTO matches (
                            match_id, tournament_id, match_date, winner_id, loser_id,
                            score, best_of, round, duration_minutes,
                            winner_rank, loser_rank, stats
                        ) VALUES (
                            :match_id, :tournament_id, :match_date, :winner_id, :loser_id,
                            :score, :best_of, :round, :duration_minutes,
                            :winner_rank, :loser_rank, CAST(:stats AS jsonb)
                        )
                        ON CONFLICT (match_id) DO UPDATE SET
                            tournament_id = COALESCE(EXCLUDED.tournament_id, matches.tournament_id),
                            match_date = EXCLUDED.match_date,
                            winner_id = COALESCE(EXCLUDED.winner_id, matches.winner_id),
                            loser_id = COALESCE(EXCLUDED.loser_id, matches.loser_id),
                            score = COALESCE(EXCLUDED.score, matches.score),
                            best_of = COALESCE(EXCLUDED.best_of, matches.best_of),
                            round = COALESCE(EXCLUDED.round, matches.round),
                            duration_minutes = COALESCE(EXCLUDED.duration_minutes, matches.duration_minutes),
                            winner_rank = COALESCE(EXCLUDED.winner_rank, matches.winner_rank),
                            loser_rank = COALESCE(EXCLUDED.loser_rank, matches.loser_rank),
                            stats = COALESCE(EXCLUDED.stats, matches.stats),
                            updated_at = CURRENT_TIMESTAMP
                        RETURNING match_id
                    """),
                    {
                        "match_id": match_data['match_id'],
                        "tournament_id": match_data.get('tournament_id'),
                        "match_date": match_data['match_date'],
                        "winner_id": match_data.get('winner_id'),
                        "loser_id": match_data.get('loser_id'),
                        "score": match_data.get('score'),
                        "best_of": match_data.get('best_of'),
                        "round": match_data.get('round'),
                        "duration_minutes": match_data.get('duration_minutes'),
                        "winner_rank": match_data.get('winner_rank'),
                        "loser_rank": match_data.get('loser_rank'),
                        "stats": match_data.get('stats'),
                    }
                )
                match_id = result.fetchone()[0]
                conn.commit()
                return match_id

        return self._execute_with_retry(_do_upsert)

    # -------------------------------------------------------------------------
    # Player Rating upsert
    # -------------------------------------------------------------------------

    def upsert_player_rating(self, rating_data: Dict[str, Any]) -> int:
        """
        Insert or update a player rating record.

        Args:
            rating_data: Dictionary with keys:
                player_id, rating_date, overall_elo, hard_elo, clay_elo, grass_elo, matches_played

        Returns:
            rating_id of the upserted rating
        """
        self._validate_required_fields(
            rating_data,
            ['player_id', 'rating_date', 'overall_elo', 'hard_elo', 'clay_elo', 'grass_elo']
        )
        self._validate_date(rating_data['rating_date'])

        def _do_upsert():
            with self.engine.connect() as conn:
                result = conn.execute(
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
                        RETURNING rating_id
                    """),
                    {
                        "player_id": rating_data['player_id'],
                        "rating_date": rating_data['rating_date'],
                        "overall_elo": rating_data['overall_elo'],
                        "hard_elo": rating_data['hard_elo'],
                        "clay_elo": rating_data['clay_elo'],
                        "grass_elo": rating_data['grass_elo'],
                        "matches_played": rating_data.get('matches_played', 0),
                    }
                )
                rating_id = result.fetchone()[0]
                conn.commit()
                return rating_id

        return self._execute_with_retry(_do_upsert)

    # -------------------------------------------------------------------------
    # Pipeline Metadata
    # -------------------------------------------------------------------------

    def get_metadata(self, key: str) -> Optional[str]:
        """
        Get a metadata value by key.

        Args:
            key: Metadata key

        Returns:
            Value string if found, None otherwise
        """
        def _do_get():
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("SELECT value FROM pipeline_metadata WHERE key = :key"),
                    {"key": key}
                )
                row = result.fetchone()
                return row[0] if row else None

        return self._execute_with_retry(_do_get)

    def set_metadata(self, key: str, value: str):
        """
        Set a metadata value (upsert).

        Args:
            key: Metadata key
            value: Metadata value
        """
        def _do_set():
            with self.engine.connect() as conn:
                conn.execute(
                    text("""
                        INSERT INTO pipeline_metadata (key, value)
                        VALUES (:key, :value)
                        ON CONFLICT (key) DO UPDATE SET
                            value = EXCLUDED.value,
                            updated_at = CURRENT_TIMESTAMP
                    """),
                    {"key": key, "value": value}
                )
                conn.commit()

        self._execute_with_retry(_do_set)

    def get_last_sync_timestamp(self) -> Optional[str]:
        """
        Get the last sync timestamp.

        Returns:
            ISO format timestamp string or None
        """
        return self.get_metadata('last_sync_timestamp')

    def set_last_sync_timestamp(self, timestamp: str):
        """
        Set the last sync timestamp.

        Args:
            timestamp: ISO format timestamp string
        """
        self.set_metadata('last_sync_timestamp', timestamp)
