"""Main pipeline module for tennis data sync.

Orchestrates fetching, validation, storage, and ELO rating updates
using Prefect for task orchestration and retry logic.
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

from dotenv import load_dotenv
from prefect import task, flow, get_run_logger
from prefect.tasks import task_input_hash

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv

# Load environment
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(env_path)

# Import our modules
from db.storage import DatabaseStorage, ValidationError
from processors.name_normalizer import NameNormalizer
from processors.elo_engine import EloEngine
from fetchers.rapidapi_client import RapidAPIClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def _get_db() -> DatabaseStorage:
    """Get a DatabaseStorage instance."""
    return DatabaseStorage()


def _get_normalizer() -> NameNormalizer:
    """Get a NameNormalizer instance."""
    return NameNormalizer()


def _get_elo() -> EloEngine:
    """Get an EloEngine instance."""
    return EloEngine()


# -------------------------------------------------------------------------
# Prefect Tasks
# -------------------------------------------------------------------------

@task(
    name="fetch_new_matches",
    retries=3,
    retry_delay_seconds=60,
    cache_key_fn=task_input_hash,
    tags=["fetch"],
)
def fetch_new_matches() -> List[Dict]:
    """
    Fetch new matches since the last sync timestamp.

    Returns:
        List of match dictionaries

    Raises:
        Exception: If all retries fail
    """
    logger = get_run_logger()
    db = _get_db()

    # Read last sync timestamp
    last_sync = db.get_last_sync_timestamp()

    # Determine date range
    if last_sync:
        last_sync_date = datetime.fromisoformat(last_sync)
        start_date = last_sync_date.strftime('%Y-%m-%d')
        logger.info(f"Last sync: {last_sync}. Fetching matches since {start_date}")
    else:
        # First run: default to 7 days ago
        start_date = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
        logger.info(f"No previous sync found. Defaulting to {start_date}")

    end_date = datetime.now().strftime('%Y-%m-%d')

    # Fetch matches from API
    try:
        client = RapidAPIClient()
        matches = client.fetch_matches(start_date, end_date)
        logger.info(f"Fetched {len(matches)} matches from {start_date} to {end_date}")
        return matches
    except Exception as e:
        logger.error(f"Failed to fetch matches: {e}")
        raise


@task(
    name="validate_and_store",
    retries=2,
    retry_delay_seconds=60,
    tags=["storage"],
)
def validate_and_store(matches: List[Dict]) -> int:
    """
    Validate match data and store in database.

    Args:
        matches: List of match dictionaries

    Returns:
        Number of matches successfully stored
    """
    logger = get_run_logger()
    db = _get_db()
    normalizer = _get_normalizer()

    if not matches:
        logger.info("No matches to process")
        return 0

    stored_count = 0
    skipped_count = 0

    for match in matches:
        try:
            # Normalize player names to canonical IDs
            winner_name = match.get('winner_name') or match.get('winner_id_text', '')
            loser_name = match.get('loser_name') or match.get('loser_id_text', '')

            if winner_name:
                winner_id = normalizer.normalize(winner_name, source='rapidapi')
                if winner_id:
                    match['winner_id'] = winner_id

            if loser_name:
                loser_id = normalizer.normalize(loser_name, source='rapidapi')
                if loser_id:
                    match['loser_id'] = loser_id

            # Validate required fields
            if not match.get('match_id') or not match.get('match_date'):
                logger.warning(f"Skipping match: missing match_id or match_date")
                skipped_count += 1
                continue

            # Upsert tournament if available
            tournament_data = match.get('tournament', {})
            if tournament_data:
                try:
                    tid = db.upsert_tournament({
                        'atp_id': tournament_data.get('id'),
                        'name': tournament_data.get('name', 'Unknown Tournament'),
                        'surface': tournament_data.get('surface'),
                        'court_type': tournament_data.get('court_type'),
                        'tour_level': tournament_data.get('tour_level'),
                    })
                    match['tournament_id'] = tid
                except (ValidationError, Exception) as e:
                    logger.warning(f"Could not upsert tournament: {e}")

            # Upsert match
            db.upsert_match({
                'match_id': match.get('match_id'),
                'tournament_id': match.get('tournament_id'),
                'match_date': match.get('match_date'),
                'winner_id': match.get('winner_id'),
                'loser_id': match.get('loser_id'),
                'score': match.get('score'),
                'best_of': match.get('best_of'),
                'round': match.get('round'),
                'duration_minutes': match.get('duration_minutes'),
                'winner_rank': match.get('winner_rank'),
                'loser_rank': match.get('loser_rank'),
                'stats': match.get('stats'),
            })
            stored_count += 1

        except ValidationError as e:
            logger.warning(f"Validation error for match {match.get('match_id', 'unknown')}: {e}")
            skipped_count += 1
        except Exception as e:
            logger.error(f"Unexpected error storing match {match.get('match_id', 'unknown')}: {e}")
            skipped_count += 1

    logger.info(f"Stored {stored_count} matches, skipped {skipped_count}")
    return stored_count


@task(
    name="update_elo_ratings",
    retries=2,
    retry_delay_seconds=60,
    tags=["elo"],
)
def update_elo_ratings(match_date: Optional[str] = None) -> int:
    """
    Update ELO ratings for matches on a given date.

    Args:
        match_date: Date to process (defaults to today)

    Returns:
        Number of matches processed for ELO updates
    """
    logger = get_run_logger()
    db = _get_db()
    elo = _get_elo()

    if not match_date:
        match_date = datetime.now().strftime('%Y-%m-%d')

    try:
        # Get matches for this date from database
        from sqlalchemy import create_engine, text

        engine = create_engine(db.database_url)
        with engine.connect() as conn:
            result = conn.execute(
                text("""
                    SELECT m.match_id, m.match_date, m.winner_id, m.loser_id,
                           t.surface
                    FROM matches m
                    LEFT JOIN tournaments t ON m.tournament_id = t.tournament_id
                    WHERE m.match_date = :match_date
                      AND m.winner_id IS NOT NULL
                      AND m.loser_id IS NOT NULL
                    ORDER BY m.match_date ASC
                """),
                {"match_date": match_date}
            )
            matches = [
                {
                    'match_id': row[0],
                    'match_date': str(row[1]) if hasattr(row[1], 'strftime') else row[1],
                    'winner_id': row[2],
                    'loser_id': row[3],
                    'surface': row[4],
                }
                for row in result
            ]

        if not matches:
            logger.info(f"No new matches to process for {match_date}")
            return 0

        # Process matches in chronological order
        count = elo.process_matches(matches)

        # Persist updated ratings
        from datetime import date
        elo_date = date.fromisoformat(match_date) if isinstance(match_date, str) else match_date
        elo.persist_ratings(elo_date)

        logger.info(f"Updated ELO ratings for {count} matches on {match_date}")
        return count

    except Exception as e:
        logger.error(f"Failed to update ELO ratings: {e}")
        raise


@task(
    name="update_timestamp",
    tags=["metadata"],
)
def update_timestamp(matches: List[Dict]) -> None:
    """
    Update the last_sync_timestamp after successful sync.

    Args:
        matches: List of processed matches (to determine latest date)
    """
    logger = get_run_logger()
    db = _get_db()

    if not matches:
        logger.info("No matches processed, timestamp unchanged")
        return

    # Find the most recent match date
    max_date = None
    for match in matches:
        match_date = match.get('match_date')
        if match_date:
            if isinstance(match_date, str):
                try:
                    match_date = datetime.fromisoformat(match_date)
                except ValueError:
                    match_date = datetime.strptime(match_date, '%Y-%m-%d')
            if max_date is None or match_date > max_date:
                max_date = match_date

    if max_date:
        timestamp = max_date.isoformat() if hasattr(max_date, 'isoformat') else str(max_date)
        db.set_last_sync_timestamp(timestamp)
        logger.info(f"Updated last_sync_timestamp to {timestamp}")
    else:
        logger.warning("Could not determine latest match date, timestamp unchanged")


# -------------------------------------------------------------------------
# Prefect Flow
# -------------------------------------------------------------------------

@flow(
    name="sync_pipeline",
    description="Fetch, validate, store, and update ELO ratings for tennis matches",
    log_prints=True,
)
def sync_pipeline():
    """
    Main pipeline flow that orchestrates all tasks.

    Tasks run in order:
    1. fetch_new_matches - Fetch matches from RapidAPI
    2. validate_and_store - Validate and store matches in database
    3. update_elo_ratings - Update ELO ratings for new matches
    4. update_timestamp - Update last_sync_timestamp
    """
    logger = get_run_logger()
    logger.info("=" * 60)
    logger.info("Tennis Data Pipeline Starting")
    logger.info("=" * 60)

    try:
        # Step 1: Fetch new matches
        logger.info("Step 1/4: Fetching new matches...")
        matches = fetch_new_matches()

        if not matches:
            logger.info("No new matches since last sync. Pipeline complete.")
            return

        # Step 2: Validate and store
        logger.info(f"Step 2/4: Validating and storing {len(matches)} matches...")
        stored = validate_and_store(matches)

        if stored == 0:
            logger.warning("No matches were stored successfully.")
            return

        # Step 3: Update ELO ratings
        logger.info("Step 3/4: Updating ELO ratings...")
        match_date = matches[0].get('match_date', datetime.now().strftime('%Y-%m-%d'))
        elo_count = update_elo_ratings(match_date)

        # Step 4: Update timestamp
        logger.info("Step 4/4: Updating sync timestamp...")
        update_timestamp(matches)

        # Summary
        logger.info("=" * 60)
        logger.info("Pipeline Execution Summary")
        logger.info("=" * 60)
        logger.info(f"  Matches fetched:     {len(matches)}")
        logger.info(f"  Matches stored:      {stored}")
        logger.info(f"  ELO ratings updated: {elo_count}")
        logger.info(f"  Timestamp:           {datetime.now().isoformat()}")
        logger.info("=" * 60)
        logger.info("Pipeline completed successfully")

    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        logger.error("Pipeline execution failed. last_sync_timestamp NOT updated.")
        raise


# -------------------------------------------------------------------------
# CLI entry point
# -------------------------------------------------------------------------

def main():
    """CLI entry point for running the pipeline manually."""
    import argparse

    parser = argparse.ArgumentParser(description='Tennis Data Pipeline')
    parser.add_argument('--date', help='Process matches for a specific date (YYYY-MM-DD)')
    parser.add_argument('--days', type=int, default=7, help='Days to look back on first run')
    parser.add_argument('--no-prefect', action='store_true', help='Run without Prefect orchestration')

    args = parser.parse_args()

    if args.no_prefect:
        # Run without Prefect (simple sequential execution)
        run_simple_pipeline(args.date, args.days)
    else:
        # Run with Prefect
        sync_pipeline()


def run_simple_pipeline(match_date: Optional[str] = None, lookback_days: int = 7) -> bool:
    """
    Run pipeline without Prefect orchestration.

    Args:
        match_date: Specific date to process
        lookback_days: Days to look back on first run

    Returns:
        True if successful, False otherwise
    """
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

    logger.info("Running pipeline (simple mode)...")

    try:
        db = _get_db()

        # Read timestamp or default
        last_sync = db.get_last_sync_timestamp()
        if last_sync:
            start_date = datetime.fromisoformat(last_sync).strftime('%Y-%m-%d')
        else:
            start_date = (datetime.now() - timedelta(days=lookback_days)).strftime('%Y-%m-%d')

        end_date = match_date or datetime.now().strftime('%Y-%m-%d')

        # Step 1: Fetch
        logger.info(f"Fetching matches from {start_date} to {end_date}...")
        try:
            client = RapidAPIClient()
            matches = client.fetch_matches(start_date, end_date)
        except ValueError as e:
            if 'API key' in str(e):
                logger.warning(f"RapidAPI key not configured. Using empty match list.")
                matches = []
            else:
                raise

        if not matches:
            logger.info("No matches to process.")
            return True

        # Step 2: Validate and store
        logger.info(f"Storing {len(matches)} matches...")
        stored = 0
        normalizer = _get_normalizer()
        for match in matches:
            try:
                winner_name = match.get('winner_name') or match.get('winner_id_text', '')
                loser_name = match.get('loser_name') or match.get('loser_id_text', '')

                if winner_name:
                    wid = normalizer.normalize(winner_name, source='rapidapi')
                    if wid:
                        match['winner_id'] = wid
                if loser_name:
                    lid = normalizer.normalize(loser_name, source='rapidapi')
                    if lid:
                        match['loser_id'] = lid

                tournament_data = match.get('tournament', {})
                if tournament_data:
                    tid = db.upsert_tournament({
                        'atp_id': tournament_data.get('id'),
                        'name': tournament_data.get('name', 'Unknown'),
                        'surface': tournament_data.get('surface'),
                        'court_type': tournament_data.get('court_type'),
                        'tour_level': tournament_data.get('tour_level'),
                    })
                    match['tournament_id'] = tid

                db.upsert_match({
                    'match_id': match.get('match_id'),
                    'tournament_id': match.get('tournament_id'),
                    'match_date': match.get('match_date'),
                    'winner_id': match.get('winner_id'),
                    'loser_id': match.get('loser_id'),
                    'score': match.get('score'),
                    'best_of': match.get('best_of'),
                    'round': match.get('round'),
                    'duration_minutes': match.get('duration_minutes'),
                    'winner_rank': match.get('winner_rank'),
                    'loser_rank': match.get('loser_rank'),
                    'stats': match.get('stats'),
                })
                stored += 1
            except Exception as e:
                logger.warning(f"Error storing match {match.get('match_id', 'unknown')}: {e}")

        logger.info(f"Stored {stored} matches")

        # Step 3: Update ELO
        if stored > 0:
            logger.info("Updating ELO ratings...")
            elo = _get_elo()
            from sqlalchemy import create_engine, text
            from datetime import date

            engine = create_engine(db.database_url)
            with engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT m.match_id, m.match_date, m.winner_id, m.loser_id, t.surface
                        FROM matches m
                        LEFT JOIN tournaments t ON m.tournament_id = t.tournament_id
                        WHERE m.match_date >= :start_date AND m.match_date <= :end_date
                          AND m.winner_id IS NOT NULL AND m.loser_id IS NOT NULL
                        ORDER BY m.match_date ASC
                    """),
                    {"start_date": start_date, "end_date": end_date}
                )
                match_list = [
                    {
                        'match_id': row[0],
                        'match_date': str(row[1]),
                        'winner_id': row[2],
                        'loser_id': row[3],
                        'surface': row[4],
                    }
                    for row in result
                ]

            if match_list:
                count = elo.process_matches(match_list)
                elo.persist_ratings(date.today())
                logger.info(f"Updated ELO ratings for {count} matches")

        # Step 4: Update timestamp
        db.set_last_sync_timestamp(datetime.now().isoformat())
        logger.info(f"Timestamp updated to {datetime.now().isoformat()}")

        logger.info("Pipeline completed successfully")
        return True

    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
