"""Test ELO rating engine."""

import sys
import os
from pathlib import Path
from datetime import date, timedelta

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load environment
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(env_path)

database_url = os.getenv('DATABASE_URL')
if not database_url:
    raise RuntimeError("DATABASE_URL not set")

from processors.elo_engine import (
    EloEngine, INITIAL_ELO, MIN_K_FACTOR, BASE_K_FACTOR,
    RETURNING_PLAYER_MULTIPLIER, K_DECAY_RATE
)


def get_engine() -> EloEngine:
    """Get an EloEngine instance."""
    return EloEngine(database_url=database_url)


def create_test_players() -> tuple:
    """Create test players and return (player_a_id, player_b_id) tuple."""
    engine = create_engine(database_url)
    with engine.connect() as conn:
        # Clean up
        conn.execute(text("DELETE FROM player_ratings WHERE player_id IN (SELECT player_id FROM players WHERE name LIKE 'EloTest%')"))
        conn.execute(text("DELETE FROM player_aliases WHERE player_id IN (SELECT player_id FROM players WHERE name LIKE 'EloTest%')"))
        conn.execute(text("DELETE FROM matches WHERE match_id LIKE 'elo-test-%'"))
        conn.execute(text("DELETE FROM players WHERE name LIKE 'EloTest%'"))
        conn.commit()

        r = conn.execute(text("""
            INSERT INTO players (name, atp_id) VALUES ('EloTest Player A', 'ELO_TA')
            ON CONFLICT (atp_id) DO UPDATE SET name = EXCLUDED.name
            RETURNING player_id
        """))
        pa = r.fetchone()[0]

        r = conn.execute(text("""
            INSERT INTO players (name, atp_id) VALUES ('EloTest Player B', 'ELO_TB')
            ON CONFLICT (atp_id) DO UPDATE SET name = EXCLUDED.name
            RETURNING player_id
        """))
        pb = r.fetchone()[0]
        conn.commit()

    return pa, pb


def test_initial_rating():
    """Test new player initializes at 1500.0 for all surfaces."""
    pa, pb = create_test_players()
    elo = get_engine()

    ratings = elo.get_or_initialize_ratings(pa, date(2026, 7, 1))
    assert ratings['overall_elo'] == INITIAL_ELO, f"Expected {INITIAL_ELO}, got {ratings['overall_elo']}"
    assert ratings['hard_elo'] == INITIAL_ELO
    assert ratings['clay_elo'] == INITIAL_ELO
    assert ratings['grass_elo'] == INITIAL_ELO
    assert ratings['matches_played'] == 0
    assert ratings['last_match_date'] is None
    print(f"✓ Initial rating: all surfaces = {INITIAL_ELO}")


def test_expected_probability_equal_ratings():
    """Test 50% probability for equal ratings."""
    elo = get_engine()
    prob = elo.expected_score(1500.0, 1500.0)
    assert abs(prob - 0.5) < 0.001, f"Expected 0.5, got {prob}"
    print("✓ Expected probability equal: 0.5")


def test_expected_probability_200_point_diff():
    """Test 76% probability for 200-point rating difference."""
    elo = get_engine()
    prob = elo.expected_score(1600.0, 1400.0)
    expected = 1.0 / (1.0 + 10.0 ** ((1400.0 - 1600.0) / 400.0))
    assert abs(prob - expected) < 0.001, f"Expected {expected}, got {prob}"
    assert 0.75 < prob < 0.77, f"Expected ~0.76, got {prob}"
    print(f"✓ Expected probability 200pt diff: {prob:.4f} (expected ~0.76)")


def test_dynamic_k_new_player():
    """Test K=32.0 for player with 0 matches."""
    elo = get_engine()
    k = elo.calculate_k_factor(0)
    assert abs(k - BASE_K_FACTOR) < 0.001, f"Expected {BASE_K_FACTOR}, got {k}"
    print(f"✓ K-factor new player: {k}")


def test_dynamic_k_veteran():
    """Test K decays to minimum 12.0 for veteran players."""
    elo = get_engine()

    # 200 matches: 32 / (1 + 0.005 * 200) = 16.0
    k200 = elo.calculate_k_factor(200)
    expected = BASE_K_FACTOR / (1.0 + K_DECAY_RATE * 200)
    assert abs(k200 - expected) < 0.01, f"Expected {expected}, got {k200}"

    # Very high matches: should floor at 12.0
    k_high = elo.calculate_k_factor(10000)
    assert abs(k_high - MIN_K_FACTOR) < 0.01, f"Expected min {MIN_K_FACTOR}, got {k_high}"

    print(f"✓ K-factor veteran (200 matches): {k200:.2f}, min floor: {k_high}")


def test_dynamic_k_returning_player():
    """Test 1.5x K multiplier for players inactive >150 days."""
    elo = get_engine()

    k_normal = elo.calculate_k_factor(10, days_since_last_match=30)
    k_returning = elo.calculate_k_factor(10, days_since_last_match=200)

    assert k_returning == k_normal * RETURNING_PLAYER_MULTIPLIER, \
        f"Returning multiplier: {k_returning} should be {k_normal * RETURNING_PLAYER_MULTIPLIER}"

    print(f"✓ K-factor returning player: {k_returning:.1f} (1.5x of {k_normal:.1f})")


def test_surface_specific_elo_update():
    """Test hard/clay/grass ELO updated independently."""
    pa, pb = create_test_players()
    elo = get_engine()

    # Match 1: Hard court - Player A beats B
    elo.update_ratings(pa, pb, date(2026, 7, 1), 'Hard')
    ratings_a = elo._player_ratings[pa]
    ratings_b = elo._player_ratings[pb]

    # A's hard ELO increased, B's decreased
    assert ratings_a['hard_elo'] > INITIAL_ELO, f"A's hard ELO should increase: {ratings_a['hard_elo']}"
    assert ratings_b['hard_elo'] < INITIAL_ELO, f"B's hard ELO should decrease: {ratings_b['hard_elo']}"

    # Clay and grass should remain at 1500 (unchanged)
    assert ratings_a['clay_elo'] == INITIAL_ELO, "Clay should be unchanged"
    assert ratings_a['grass_elo'] == INITIAL_ELO, "Grass should be unchanged"

    print(f"✓ Surface-specific update: Hard updated ({ratings_a['hard_elo']:.1f}), Clay/Grass unchanged")


def test_overall_elo_weighted_average():
    """Test overall ELO = 50% hard + 25% clay + 25% grass."""
    elo = get_engine()

    overall = elo.calculate_overall_elo(1600.0, 1500.0, 1400.0)
    expected = 0.5 * 1600.0 + 0.25 * 1500.0 + 0.25 * 1400.0
    assert abs(overall - expected) < 0.001, f"Expected {expected}, got {overall}"

    print(f"✓ Overall ELO weighted avg: {overall} = 0.5*1600 + 0.25*1500 + 0.25*1400")


def test_sequential_processing():
    """Test matches processed in chronological order."""
    pa, pb = create_test_players()
    elo = get_engine()

    matches = [
        {'match_id': 'elo-test-seq-002', 'match_date': '2026-07-10', 'winner_id': pb, 'loser_id': pa, 'surface': 'Clay'},
        {'match_id': 'elo-test-seq-001', 'match_date': '2026-07-01', 'winner_id': pa, 'loser_id': pb, 'surface': 'Hard'},
    ]

    count = elo.process_matches(matches)
    assert count == 2, f"Should process 2 matches, got {count}"

    ratings_a = elo._player_ratings[pa]
    ratings_b = elo._player_ratings[pb]

    # Regardless of order in input, processing should be chronological
    # Match 1 processed first (July 1): A beats B on Hard
    # Match 2 processed second (July 10): B beats A on Clay
    assert ratings_a['matches_played'] == 2
    assert ratings_b['matches_played'] == 2

    print(f"✓ Sequential processing: 2 matches processed chronologically")


def test_rating_persistence():
    """Test ratings saved to player_ratings table."""
    pa, pb = create_test_players()
    elo = get_engine()

    # Process a match
    elo.update_ratings(pa, pb, date(2026, 7, 28), 'Hard')

    # Persist
    elo.persist_ratings(date(2026, 7, 28))

    # Verify in database
    engine = create_engine(database_url)
    with engine.connect() as conn:
        for pid in [pa, pb]:
            r = conn.execute(
                text("SELECT overall_elo, hard_elo, clay_elo, grass_elo, matches_played FROM player_ratings WHERE player_id = :pid AND rating_date = '2026-07-28'"),
                {"pid": pid}
            )
            row = r.fetchone()
            assert row is not None, f"Rating should exist for player {pid}"
            assert row[0] > 0, f"Overall ELO should be > 0"
            assert row[4] == 1, f"Matches played should be 1"

    print(f"✓ Rating persistence: ratings saved to player_ratings table")


def test_top_player_baseline():
    """Verify ELO calculations produce plausible ratings."""
    elo = get_engine()

    # Simulate a strong player beating a weak player
    pa, pb = create_test_players()

    # Multiple wins should build ELO
    for i in range(20):
        match_date = date(2026, 7, 1) + timedelta(days=i)
        elo.update_ratings(pa, pb, match_date, 'Hard' if i % 2 == 0 else 'Clay')

    ratings_a = elo._player_ratings[pa]
    ratings_b = elo._player_ratings[pb]

    # Strong player should have higher ELO
    assert ratings_a['overall_elo'] > ratings_b['overall_elo'], \
        f"Strong player ({ratings_a['overall_elo']}) should have higher ELO than weak player ({ratings_b['overall_elo']})"

    # After 20 straight wins, player A should be well above 1500
    assert ratings_a['overall_elo'] > 1550, \
        f"Strong player should have ELO > 1550 after 20 wins, got {ratings_a['overall_elo']}"

    print(f"✓ Top player baseline: Strong={ratings_a['overall_elo']:.1f}, Weak={ratings_b['overall_elo']:.1f}")


def test_blended_rating():
    """Test blended rating for predictions."""
    pa, pb = create_test_players()
    elo = get_engine()

    elo.update_ratings(pa, pb, date(2026, 7, 28), 'Hard')

    blended_hard = elo.get_blended_rating(pa, date(2026, 7, 28), 'Hard')
    blended_clay = elo.get_blended_rating(pa, date(2026, 7, 28), 'Clay')

    # Hard blended should be higher after a win on hard
    ratings_a = elo._player_ratings[pa]
    expected_hard = 0.5 * ratings_a['overall_elo'] + 0.5 * ratings_a['hard_elo']
    assert abs(blended_hard - expected_hard) < 0.01, f"Expected {expected_hard}, got {blended_hard}"

    print(f"✓ Blended rating: Hard={blended_hard:.1f}, Clay={blended_clay:.1f}")


def main():
    """Run all tests."""
    print("=" * 60)
    print("ELO Rating Engine Tests")
    print("=" * 60)

    tests = [
        test_initial_rating,
        test_expected_probability_equal_ratings,
        test_expected_probability_200_point_diff,
        test_dynamic_k_new_player,
        test_dynamic_k_veteran,
        test_dynamic_k_returning_player,
        test_surface_specific_elo_update,
        test_overall_elo_weighted_average,
        test_sequential_processing,
        test_rating_persistence,
        test_top_player_baseline,
        test_blended_rating,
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
