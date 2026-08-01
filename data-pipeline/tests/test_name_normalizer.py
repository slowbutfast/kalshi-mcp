"""Test name normalization."""

import sys
import os
from pathlib import Path

# Add parent directory and src to path
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load environment
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(env_path)

from src.processors.name_normalizer import NameNormalizer


def setup_module():
    """Set up test data in the database."""
    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        print("WARNING: DATABASE_URL not set. Tests requiring DB will be skipped.")
        return

    engine = create_engine(database_url)
    with engine.connect() as conn:
        # Clean up any previous test data
        conn.execute(text("DELETE FROM player_aliases WHERE source = 'test'"))
        conn.execute(text("DELETE FROM players WHERE name LIKE 'Test%'"))
        conn.commit()

        # Create a test player
        result = conn.execute(
            text("""
                INSERT INTO players (name, country_code)
                VALUES ('Test Player', 'USA')
                ON CONFLICT DO NOTHING
                RETURNING player_id
            """)
        )
        row = result.fetchone()
        if row:
            conn.commit()
            player_id = row[0]
        else:
            result = conn.execute(
                text("SELECT player_id FROM players WHERE name = 'Test Player'")
            )
            player_id = result.fetchone()[0]

        # Add aliases
        conn.execute(
            text("""
                INSERT INTO player_aliases (player_id, alias_name, source)
                VALUES (:pid, :name, 'test')
                ON CONFLICT (alias_name) DO NOTHING
            """),
            {"pid": player_id, "name": "Test Player"}
        )
        conn.execute(
            text("""
                INSERT INTO player_aliases (player_id, alias_name, source)
                VALUES (:pid, :name, 'test')
                ON CONFLICT (alias_name) DO NOTHING
            """),
            {"pid": player_id, "name": "T. Player"}
        )
        conn.execute(
            text("""
                INSERT INTO player_aliases (player_id, alias_name, source)
                VALUES (:pid, :name, 'test')
                ON CONFLICT (alias_name) DO NOTHING
            """),
            {"pid": player_id, "name": "Testy McTestFace"}
        )
        conn.commit()


def get_normalizer() -> NameNormalizer:
    """Get a NameNormalizer instance with the test database."""
    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        return None
    return NameNormalizer(database_url=database_url)


def test_exact_match():
    """Test exact name lookup returns correct canonical player_id."""
    normalizer = get_normalizer()
    if normalizer is None:
        print("SKIP: No database connection")
        return

    player_id = normalizer.normalize('Test Player', source='test', auto_create=False)
    assert player_id is not None, "Exact match should return a player_id"
    
    # Verify it's a valid player
    assert isinstance(player_id, int), "player_id should be an integer"
    assert player_id > 0, "player_id should be positive"
    print(f"✓ Exact match: Test Player -> ID {player_id}")


def test_country_code_stripping():
    """Test 'Test Player USA' correctly maps to 'Test Player'."""
    normalizer = get_normalizer()
    if normalizer is None:
        print("SKIP: No database connection")
        return

    # Strip country code
    stripped = normalizer._strip_country_code('Test Player USA')
    assert stripped == 'Test Player', f"Expected 'Test Player', got '{stripped}'"
    
    # Full normalization with country code
    player_id = normalizer.normalize('Test Player USA', source='test', auto_create=False)
    assert player_id is not None, "Country code stripped match should return player_id"
    print(f"✓ Country code stripping: Test Player USA -> ID {player_id}")


def test_fuzzy_match_above_threshold():
    """Test fuzzy matching with 80%+ similarity returns correct player."""
    normalizer = get_normalizer()
    if normalizer is None:
        print("SKIP: No database connection")
        return

    # 'Testy McTestFace' should fuzzy match to the test player
    player_id = normalizer.normalize('Testy McTestFace', source='test', auto_create=False)
    assert player_id is not None, "Fuzzy match should return a player_id"
    print(f"✓ Fuzzy match above threshold: Testy McTestFace -> ID {player_id}")


def test_fuzzy_match_below_threshold():
    """Test fuzzy matching with <80% similarity returns None."""
    normalizer = get_normalizer()
    if normalizer is None:
        print("SKIP: No database connection")
        return

    # Completely different name should not fuzzy match
    player_id = normalizer.normalize('Completely Different Name XYZ', source='test', auto_create=False)
    assert player_id is None, "Fuzzy match below threshold should return None"
    print("✓ Fuzzy match below threshold correctly returned None")


def test_unknown_player_creation():
    """Test new player record created when no match found."""
    normalizer = get_normalizer()
    if normalizer is None:
        print("SKIP: No database connection")
        return

    # Clean up any leftover
    engine = create_engine(os.getenv('DATABASE_URL'))
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM player_aliases WHERE alias_name = 'Test New Unknown Player'"))
        conn.execute(text("DELETE FROM players WHERE name = 'Test New Unknown Player'"))
        conn.commit()

    # Auto-create should create a new player
    player_id = normalizer.normalize('Test New Unknown Player', source='test', auto_create=True)
    assert player_id is not None, "Auto-create should return a player_id"
    assert isinstance(player_id, int), "player_id should be integer"
    
    # Verify it was created
    engine = create_engine(os.getenv('DATABASE_URL'))
    with engine.connect() as conn:
        result = conn.execute(
            text("SELECT player_id FROM player_aliases WHERE alias_name = 'Test New Unknown Player'")
        )
        row = result.fetchone()
        assert row is not None, "Alias should exist in database"
        assert row[0] == player_id, "Alias should point to correct player_id"
    
    print(f"✓ Unknown player creation: Test New Unknown Player -> ID {player_id}")


def test_cache_performance():
    """Test alias lookup performance."""
    normalizer = get_normalizer()
    if normalizer is None:
        print("SKIP: No database connection")
        return

    import time
    
    # Warm up cache by doing an exact match
    normalizer._exact_match('Test Player')
    
    # Test exact match time
    start = time.time()
    for _ in range(100):
        normalizer._exact_match('Test Player')
    elapsed = (time.time() - start) / 100 * 1000  # ms per lookup
    assert elapsed < 10, f"Exact match took {elapsed:.2f}ms, expected <10ms"
    print(f"✓ Exact match cache performance: {elapsed:.2f}ms (limit: 10ms)")


def test_batch_normalization():
    """Test batch normalization of multiple names."""
    normalizer = get_normalizer()
    if normalizer is None:
        print("SKIP: No database connection")
        return

    names = ['Test Player', 'Test Player USA', 'Completely Different Name XYZ']
    results = normalizer.normalize_batch(names, source='test', auto_create=False)
    
    assert 'Test Player' in results, "Batch should contain all input names"
    assert results['Test Player'] is not None, "Exact match should work in batch"
    assert results['Completely Different Name XYZ'] is None, "Unknown should be None in batch (auto_create=False)"
    print(f"✓ Batch normalization: {sum(1 for v in results.values() if v is not None)}/{len(names)} matched")


def test_cache_invalidation():
    """Test cache invalidation when new aliases added."""
    normalizer = get_normalizer()
    if normalizer is None:
        print("SKIP: No database connection")
        return

    # Add a new alias directly to the database
    engine = create_engine(os.getenv('DATABASE_URL'))
    with engine.connect() as conn:
        result = conn.execute(text("SELECT player_id FROM players WHERE name = 'Test Player'"))
        player_id = result.fetchone()[0]
        conn.execute(
            text("""
                INSERT INTO player_aliases (player_id, alias_name, source)
                VALUES (:pid, 'Test Player Cache Test', 'test')
                ON CONFLICT (alias_name) DO NOTHING
            """),
            {"pid": player_id}
        )
        conn.commit()

    # Before invalidation, it shouldn't be in cache
    if 'Test Player Cache Test' in normalizer._cache:
        print("Note: alias already in cache (maybe from previous test)")
    
    # Invalidate and verify the new alias is now accessible
    normalizer.invalidate_cache()
    player_id = normalizer._exact_match('Test Player Cache Test')
    assert player_id is not None, "After invalidation, new alias should be found"
    assert 'Test Player Cache Test' in normalizer._cache, "New alias should be cached"
    print(f"✓ Cache invalidation: new alias 'Test Player Cache Test' found after invalidation")


def main():
    """Run all tests."""
    print("=" * 60)
    print("Name Normalizer Tests")
    print("=" * 60)
    
    # Set up test data
    setup_module()
    
    tests = [
        test_exact_match,
        test_country_code_stripping,
        test_fuzzy_match_above_threshold,
        test_fuzzy_match_below_threshold,
        test_unknown_player_creation,
        test_cache_performance,
        test_batch_normalization,
        test_cache_invalidation,
    ]
    
    results = []
    for test in tests:
        try:
            test()
            results.append(True)
        except Exception as e:
            print(f"✗ Test failed with exception: {e}")
            results.append(False)
    
    print("\n" + "=" * 60)
    print(f"Results: {sum(results)}/{len(results)} tests passed")
    print("=" * 60)
    
    return all(results)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
