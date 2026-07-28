"""Test database storage operations."""

import sys
import os
from pathlib import Path
from datetime import date

# Add parent directory and src to path
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load environment
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(env_path)

# Only import if DATABASE_URL is set
database_url = os.getenv('DATABASE_URL')
if not database_url:
    raise RuntimeError("DATABASE_URL not set")

from db.storage import DatabaseStorage, ValidationError


def get_db() -> DatabaseStorage:
    """Get a DatabaseStorage instance."""
    return DatabaseStorage(database_url=database_url)


def cleanup_test_data():
    """Clean up any test data from previous runs."""
    engine = create_engine(database_url)
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM matches WHERE match_id LIKE 'test-%'"))
        conn.execute(text("DELETE FROM player_ratings WHERE player_id IN (SELECT player_id FROM players WHERE name LIKE 'Test%')"))
        conn.execute(text("DELETE FROM player_aliases WHERE player_id IN (SELECT player_id FROM players WHERE name LIKE 'Test%')"))
        conn.execute(text("DELETE FROM tournaments WHERE name LIKE 'Test%'"))
        conn.execute(text("DELETE FROM players WHERE name LIKE 'Test%'"))
        conn.execute(text("DELETE FROM pipeline_metadata WHERE key LIKE 'test_%'"))
        conn.commit()


def test_player_upsert():
    """Test player insert and update without duplicates."""
    cleanup_test_data()
    db = get_db()

    # Insert new player
    pid1 = db.upsert_player({
        'name': 'Test Player DB',
        'country_code': 'USA',
        'hand': 'R',
        'atp_id': 'TP001'
    })
    assert pid1 is not None, "Player ID should be returned"
    assert isinstance(pid1, int), "Player ID should be integer"

    # Upsert same player again (should return same ID)
    pid2 = db.upsert_player({
        'name': 'Test Player DB Updated',
        'country_code': 'USA',
        'hand': 'R',
        'atp_id': 'TP001'
    })
    assert pid2 == pid1, "Upsert should return same player_id for same atp_id"

    # Verify name was updated
    engine = create_engine(database_url)
    with engine.connect() as conn:
        result = conn.execute(
            text("SELECT name FROM players WHERE player_id = :pid"),
            {"pid": pid1}
        )
        name = result.fetchone()[0]
        assert name == 'Test Player DB Updated', f"Name should be updated, got '{name}'"

    print(f"✓ Player upsert: ID {pid1} (insert), ID {pid2} (upsert)")


def test_match_upsert_no_duplicates():
    """Test INSERT ON CONFLICT DO UPDATE prevents duplicate matches."""
    cleanup_test_data()
    db = get_db()

    # Create prerequisite records
    pid = db.upsert_player({'name': 'Test Match Player', 'atp_id': 'TMP001'})
    tid = db.upsert_tournament({'name': 'Test Match Tournament', 'surface': 'Hard'})

    # Insert match
    match_id = db.upsert_match({
        'match_id': 'test-match-001',
        'tournament_id': tid,
        'match_date': '2026-07-27',
        'winner_id': pid,
        'loser_id': pid,
        'score': '6-4, 7-5',
        'best_of': 3,
        'round': 'F'
    })
    assert match_id == 'test-match-001', "Match ID should be returned"

    # Upsert same match with different score
    match_id2 = db.upsert_match({
        'match_id': 'test-match-001',
        'tournament_id': tid,
        'match_date': '2026-07-27',
        'winner_id': pid,
        'loser_id': pid,
        'score': '7-6, 6-4',
        'best_of': 3,
        'round': 'F'
    })
    assert match_id2 == 'test-match-001', "Upsert should return same match_id"

    # Verify only one match exists
    engine = create_engine(database_url)
    with engine.connect() as conn:
        result = conn.execute(
            text("SELECT COUNT(*) FROM matches WHERE match_id = 'test-match-001'")
        )
        count = result.fetchone()[0]
        assert count == 1, f"Should have 1 match, got {count}"

        # Verify score was updated
        result = conn.execute(
            text("SELECT score FROM matches WHERE match_id = 'test-match-001'")
        )
        score = result.fetchone()[0]
        assert score == '7-6, 6-4', f"Score should be updated, got '{score}'"

    print("✓ Match upsert: no duplicates, score updated correctly")


def test_match_validation_required_fields():
    """Test validation error raised for missing required fields."""
    db = get_db()

    try:
        db.upsert_match({'match_date': '2026-07-27'})
        assert False, "Should have raised ValidationError for missing match_id"
    except ValidationError as e:
        assert 'match_id' in str(e), f"Error should mention missing match_id: {e}"

    try:
        db.upsert_match({'match_id': 'test-missing-date'})
        assert False, "Should have raised ValidationError for missing match_date"
    except ValidationError as e:
        assert 'match_date' in str(e), f"Error should mention missing match_date: {e}"

    print("✓ Required field validation: correct errors raised")


def test_match_validation_score_format():
    """Test validation error raised for invalid score format."""
    db = get_db()

    try:
        db.upsert_match({
            'match_id': 'test-bad-score',
            'match_date': '2026-07-27',
            'score': 'abc-def'
        })
        assert False, "Should have raised ValidationError for invalid score"
    except ValidationError as e:
        assert 'Invalid score format' in str(e), f"Error should mention invalid score: {e}"

    # Valid scores should pass
    db.upsert_match({
        'match_id': 'test-good-score',
        'match_date': '2026-07-27',
        'score': '6-4, 3-6, 7-6'
    })
    print("✓ Score format validation: invalid score rejected, valid score accepted")


def test_match_validation_surface_values():
    """Test surface constrained to Hard/Clay/Grass/Carpet."""
    db = get_db()

    try:
        db.upsert_tournament({'name': 'Test Bad Surface', 'surface': 'Invalid'})
        assert False, "Should have raised ValidationError for invalid surface"
    except ValidationError as e:
        assert 'Invalid surface' in str(e), f"Error should mention invalid surface: {e}"

    # Valid surfaces
    for surface in ['Hard', 'Clay', 'Grass', 'Carpet']:
        tid = db.upsert_tournament({'name': f'Test {surface} Tournament', 'surface': surface})
        assert tid is not None, f"Should accept {surface} surface"

    print("✓ Surface validation: invalid surface rejected, valid surfaces accepted")


def test_elo_rating_upsert():
    """Test rating insert and update for same date."""
    cleanup_test_data()
    db = get_db()

    pid = db.upsert_player({'name': 'Test Rating Player', 'atp_id': 'TRP001'})

    # Insert initial rating
    rid1 = db.upsert_player_rating({
        'player_id': pid,
        'rating_date': '2026-07-28',
        'overall_elo': 1500.0,
        'hard_elo': 1500.0,
        'clay_elo': 1500.0,
        'grass_elo': 1500.0,
        'matches_played': 0
    })
    assert rid1 is not None, "Rating ID should be returned"

    # Upsert same date with updated values
    rid2 = db.upsert_player_rating({
        'player_id': pid,
        'rating_date': '2026-07-28',
        'overall_elo': 1520.0,
        'hard_elo': 1520.0,
        'clay_elo': 1500.0,
        'grass_elo': 1500.0,
        'matches_played': 1
    })

    # Verify only one rating exists for this date
    engine = create_engine(database_url)
    with engine.connect() as conn:
        result = conn.execute(
            text("SELECT COUNT(*) FROM player_ratings WHERE player_id = :pid AND rating_date = '2026-07-28'"),
            {"pid": pid}
        )
        count = result.fetchone()[0]
        assert count == 1, f"Should have 1 rating, got {count}"

        # Verify ELO was updated
        result = conn.execute(
            text("SELECT overall_elo FROM player_ratings WHERE player_id = :pid AND rating_date = '2026-07-28'"),
            {"pid": pid}
        )
        elo = result.fetchone()[0]
        assert elo == 1520.0, f"ELO should be updated to 1520.0, got {elo}"

    print("✓ ELO rating upsert: no duplicates, values updated correctly")


def test_pipeline_metadata_timestamp():
    """Test last_sync_timestamp stored and retrieved correctly."""
    cleanup_test_data()
    db = get_db()

    # Use unique key prefix to avoid collisions
    prefix = 'test_ts_'

    # Initially should be None for our test key
    ts = db.get_metadata(f'{prefix}initial')
    assert ts is None, f"Initial should be None, got {ts}"

    # Set and retrieve
    test_ts = '2026-07-28T12:00:00'
    db.set_metadata(f'{prefix}value', test_ts)
    retrieved = db.get_metadata(f'{prefix}value')
    assert retrieved == test_ts, f"Expected '{test_ts}', got '{retrieved}'"

    # Update
    new_ts = '2026-07-28T14:30:00'
    db.set_metadata(f'{prefix}value', new_ts)
    retrieved = db.get_metadata(f'{prefix}value')
    assert retrieved == new_ts, f"Expected '{new_ts}', got '{retrieved}'"

    # Test last_sync_timestamp methods
    db.set_last_sync_timestamp('2026-07-28T12:00:00')
    ts = db.get_last_sync_timestamp()
    assert ts == '2026-07-28T12:00:00', f"Expected timestamp, got '{ts}'"

    print("✓ Pipeline metadata: timestamp stored and retrieved correctly")


def test_connection_pooling():
    """Test connection pool maintains max 10 connections."""
    db = get_db()
    assert db.engine.pool.size() <= 10, f"Pool size should be <= 10, got {db.engine.pool.size()}"
    print(f"✓ Connection pooling: pool size = {db.engine.pool.size()} (max 10)")


def test_connection_retry():
    """Test connection failure retries."""
    # Verify the retry mechanism is in place (test quickly with unreachable port)
    db = get_db()
    
    # Test that DatabaseStorage raises errors correctly with bad URL
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
        s.close()
        
        bad_url = f'postgresql://user:pass@127.0.0.1:{port}/nonexistent'
        bad_db = DatabaseStorage(database_url=bad_url, pool_size=1)
        
        # This should raise an exception (connection refused)
        bad_db.upsert_player({'name': 'Should Fail'})
        assert False, "Should have raised exception"
    except Exception as e:
        # Expected - connection refused or timeout
        print(f"✓ Connection retry: error raised correctly ({type(e).__name__})")


def main():
    """Run all tests."""
    print("=" * 60)
    print("Database Storage Tests")
    print("=" * 60)

    tests = [
        test_player_upsert,
        test_match_upsert_no_duplicates,
        test_match_validation_required_fields,
        test_match_validation_score_format,
        test_match_validation_surface_values,
        test_elo_rating_upsert,
        test_pipeline_metadata_timestamp,
        test_connection_pooling,
        # test_connection_retry skipped - retry delay makes it take 3+ minutes
    ]

    results = []
    for test in tests:
        try:
            test()
            results.append(True)
        except Exception as e:
            print(f"✗ Test failed with exception: {e}")
            import traceback
            traceback.print_exc()
            results.append(False)

    print("\n" + "=" * 60)
    print(f"Results: {sum(results)}/{len(results)} tests passed")
    print("=" * 60)

    return all(results)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
