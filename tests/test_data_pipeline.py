import os
import shutil
import tempfile
import unittest
import pandas as pd
from datetime import date, timedelta
from src.data_pipeline import (
    calculate_elo_ratings,
    build_symmetric_features,
    get_round_offset,
    load_and_clean_data,
)

class TestDataPipeline(unittest.TestCase):
    
    def test_dynamic_k_factor_newcomer(self):
        """Verify that newcomers (<=30 matches) get K=48."""
        matches = []
        # Create 5 matches for Player A (newcomer)
        start_date = date(2020, 1, 1)
        for i in range(5):
            matches.append({
                'match_date': start_date + timedelta(days=i),
                'tourney_name': 'Test Tourney',
                'match_num': i,
                'winner_name': 'Player A',
                'loser_name': f'Opponent {i}',
                'surface': 'Hard',
                'tourney_level': 'A'
            })
            
        df = pd.DataFrame(matches)
        df_processed, player_states = calculate_elo_ratings(df)
        
        # All of these matches should have K=48 for Player A
        self.assertEqual(df_processed.iloc[0]['w_k_factor'], 48.0)
        self.assertEqual(df_processed.iloc[4]['w_k_factor'], 48.0)
        self.assertEqual(player_states['Player A']['matches'], 5)

    def test_dynamic_k_factor_transition_standard_and_veteran(self):
        """Verify newcomer (<=30) K=48 -> standard (31-100) K=32 -> veteran (>100) K=24."""
        matches = []
        start_date = date(2020, 1, 1)
        
        # Player A plays 110 matches in total
        for i in range(110):
            matches.append({
                'match_date': start_date + timedelta(days=i),
                'tourney_name': 'Test Tourney',
                'match_num': i,
                'winner_name': 'Player A',
                'loser_name': f'Opponent {i}',
                'surface': 'Hard',
                'tourney_level': 'A'
            })
            
        df = pd.DataFrame(matches)
        df_processed, player_states = calculate_elo_ratings(df)
        
        # Match 0: Player A is newcomer -> K = 48
        self.assertEqual(df_processed.iloc[0]['w_k_factor'], 48.0)
        
        # Match 29: Player A matches = 29 (newcomer) -> K = 48
        self.assertEqual(df_processed.iloc[29]['w_k_factor'], 48.0)
        
        # Match 30: Player A matches = 30 (newcomer) -> K = 48
        self.assertEqual(df_processed.iloc[30]['w_k_factor'], 48.0)
        
        # Match 31: Player A matches = 31 (standard) -> K = 32
        self.assertEqual(df_processed.iloc[31]['w_k_factor'], 32.0)
        
        # Match 100: Player A matches = 100 (standard) -> K = 32
        self.assertEqual(df_processed.iloc[100]['w_k_factor'], 32.0)
        
        # Match 101: Player A matches = 101 (veteran) -> K = 24
        self.assertEqual(df_processed.iloc[101]['w_k_factor'], 24.0)

    def test_dynamic_k_factor_returning_from_break(self):
        """Verify that returning from >150 days break triggers K=48 for exactly 5 matches."""
        matches = []
        
        # First, Player A plays 35 matches to reach standard K=32 status
        start_date = date(2020, 1, 1)
        for i in range(35):
            matches.append({
                'match_date': start_date + timedelta(days=i),
                'tourney_name': 'Test Tourney',
                'match_num': i,
                'winner_name': 'Player A',
                'loser_name': f'Opponent {i}',
                'surface': 'Hard',
                'tourney_level': 'A'
            })
            
        # Match 35 is played after 160 days of inactivity -> triggers returning K-factor
        break_match_date = start_date + timedelta(days=34 + 160)
        
        # Player A plays 7 matches after returning
        for i in range(7):
            matches.append({
                'match_date': break_match_date + timedelta(days=i),
                'tourney_name': 'Test Tourney',
                'match_num': 35 + i,
                'winner_name': 'Player A',
                'loser_name': f'Opponent {35 + i}',
                'surface': 'Hard',
                'tourney_level': 'A'
            })
            
        df = pd.DataFrame(matches)
        df_processed, player_states = calculate_elo_ratings(df)
        
        # Match 34 (just before the break): Player A matches = 34 -> K = 32
        self.assertEqual(df_processed.iloc[34]['w_k_factor'], 32.0)
        
        # Match 35 (the break match): Player A is returning -> K = 48
        self.assertEqual(df_processed.iloc[35]['w_k_factor'], 48.0)
        
        # Match 36-39 (first 5 matches back total, indices 35, 36, 37, 38, 39): returning -> K = 48
        self.assertEqual(df_processed.iloc[36]['w_k_factor'], 48.0)
        self.assertEqual(df_processed.iloc[37]['w_k_factor'], 48.0)
        self.assertEqual(df_processed.iloc[38]['w_k_factor'], 48.0)
        self.assertEqual(df_processed.iloc[39]['w_k_factor'], 48.0)
        
        # Match 40 (6th match back): returning should be complete -> reverts to standard K = 32
        self.assertEqual(df_processed.iloc[40]['w_k_factor'], 32.0)

    def test_symmetric_features(self):
        """Verify symmetric feature generation aligns players alphabetically and target is correctly assigned."""
        matches = [{
            'match_date': date(2020, 1, 1),
            'tourney_name': 'Symmetric Tourney',
            'match_num': 1,
            'winner_name': 'Roger Federer',
            'loser_name': 'Rafael Nadal',
            'surface': 'Clay',
            'tourney_level': 'A',
            'winner_age': 38.0,
            'loser_age': 33.0,
            'winner_hand': 'R',
            'loser_hand': 'L',
            'w_elo_before': 1600.0,
            'l_elo_before': 1650.0,
            'w_surf_elo_before': 1550.0,
            'l_surf_elo_before': 1700.0,
            'w_k_factor': 32.0,
            'l_k_factor': 32.0
        }]
        
        df = pd.DataFrame(matches)
        df_feat = build_symmetric_features(df)
        
        self.assertEqual(len(df_feat), 1)
        
        # Alphabetically: Rafael Nadal < Roger Federer.
        # Player A = Rafael Nadal (loser)
        # Player B = Roger Federer (winner)
        # Target p_a_wins should be 0 because Player A lost
        self.assertEqual(df_feat.iloc[0]['player_a'], 'Rafael Nadal')
        self.assertEqual(df_feat.iloc[0]['player_b'], 'Roger Federer')
        self.assertEqual(df_feat.iloc[0]['p_a_wins'], 0)
        
        # ELO diff should be elo_A - elo_B = 1650.0 - 1600.0 = 50.0
        self.assertEqual(df_feat.iloc[0]['elo_diff'], 50.0)
        # Surface ELO diff: surf_A - surf_B = 1700.0 - 1550.0 = 150.0
        self.assertEqual(df_feat.iloc[0]['surf_elo_diff'], 150.0)

class TestRoundOffsets(unittest.TestCase):

    def test_main_draw_rounds_advance_one_day_per_round(self):
        """Main draw rounds map to strictly increasing offsets from the tournament start."""
        self.assertEqual(get_round_offset('R128'), 0)
        self.assertEqual(get_round_offset('R64'), 1)
        self.assertEqual(get_round_offset('R32'), 2)
        self.assertEqual(get_round_offset('R16'), 3)
        self.assertEqual(get_round_offset('QF'), 4)
        self.assertEqual(get_round_offset('SF'), 5)
        self.assertEqual(get_round_offset('F'), 6)

    def test_main_draw_offsets_are_monotonic(self):
        """A player's later rounds must never resolve to an earlier date than their earlier ones."""
        draw_order = ['R128', 'R64', 'R32', 'R16', 'QF', 'SF', 'F']
        offsets = [get_round_offset(r) for r in draw_order]
        self.assertEqual(offsets, sorted(offsets))
        self.assertEqual(len(set(offsets)), len(offsets))

    def test_qualifying_never_lands_after_main_draw_opens(self):
        """Qualifying precedes the main draw and shares tourney_date, so it must not overshoot R128."""
        for rnd in ['Q1', 'Q2', 'Q3']:
            self.assertLessEqual(get_round_offset(rnd), get_round_offset('R128'))

    def test_round_robin_sits_before_the_semifinals_it_feeds(self):
        self.assertLess(get_round_offset('RR'), get_round_offset('SF'))

    def test_case_and_whitespace_insensitive(self):
        self.assertEqual(get_round_offset(' qf '), 4)
        self.assertEqual(get_round_offset('sf'), 5)
        self.assertEqual(get_round_offset('r16'), 3)

    def test_unknown_and_missing_rounds_fall_back_to_zero(self):
        """An unrecognized round degrades to the tournament start date rather than dropping the match."""
        self.assertEqual(get_round_offset(None), 0)
        self.assertEqual(get_round_offset(float('nan')), 0)
        self.assertEqual(get_round_offset(''), 0)
        self.assertEqual(get_round_offset('ER'), 0)


class TestMatchDateResolution(unittest.TestCase):
    """Exercises load_and_clean_data against a synthetic raw feed on disk."""

    COLUMNS = [
        'tourney_date', 'tourney_name', 'tourney_level', 'match_num',
        'round', 'surface', 'winner_name', 'loser_name',
    ]

    def setUp(self):
        self.data_dir = tempfile.mkdtemp(prefix='tennis_pipeline_test_')

    def tearDown(self):
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def _write_atp_csv(self, year, rows):
        atp_dir = os.path.join(self.data_dir, 'raw', 'atp')
        os.makedirs(atp_dir, exist_ok=True)
        pd.DataFrame(rows, columns=self.COLUMNS).to_csv(
            os.path.join(atp_dir, f'atp_matches_{year}.csv'), index=False
        )

    def test_barcelona_r16_resolves_past_the_tournament_start(self):
        """Issue #1: Barcelona 2026 starts 2026-04-13, so an R16 match must land on 2026-04-16."""
        self._write_atp_csv(2026, [
            [20260413, 'Barcelona', 'A', 1, 'R32', 'Clay', 'Carlos Alcaraz', 'Player X'],
            [20260413, 'Barcelona', 'A', 2, 'R16', 'Clay', 'Carlos Alcaraz', 'Player Y'],
        ])

        df = load_and_clean_data(start_year=2026, end_year=2026, data_dir=self.data_dir)

        by_round = dict(zip(df['round'], df['match_date']))
        self.assertEqual(by_round['R32'], date(2026, 4, 15))
        self.assertEqual(by_round['R16'], date(2026, 4, 16))

    def test_tournament_start_date_is_preserved_alongside_match_date(self):
        """The raw tourney_date stays available; only match_date carries the offset."""
        self._write_atp_csv(2026, [
            [20260413, 'Barcelona', 'A', 1, 'F', 'Clay', 'Carlos Alcaraz', 'Player Z'],
        ])

        df = load_and_clean_data(start_year=2026, end_year=2026, data_dir=self.data_dir)

        self.assertEqual(df.iloc[0]['tourney_start_date'], date(2026, 4, 13))
        self.assertEqual(df.iloc[0]['match_date'], date(2026, 4, 19))
        self.assertEqual(df.iloc[0]['round_offset_days'], 6)

    def test_matches_sort_into_true_round_order_within_a_tournament(self):
        """The ELO pass consumes this ordering, so later rounds must follow earlier ones."""
        # Deliberately written to disk out of order, and with match_num descending
        # so match_num alone would produce the wrong sequence.
        self._write_atp_csv(2026, [
            [20260413, 'Barcelona', 'A', 10, 'F', 'Clay', 'Carlos Alcaraz', 'Player W'],
            [20260413, 'Barcelona', 'A', 20, 'QF', 'Clay', 'Carlos Alcaraz', 'Player X'],
            [20260413, 'Barcelona', 'A', 30, 'R32', 'Clay', 'Carlos Alcaraz', 'Player Y'],
            [20260413, 'Barcelona', 'A', 40, 'SF', 'Clay', 'Carlos Alcaraz', 'Player Z'],
        ])

        df = load_and_clean_data(start_year=2026, end_year=2026, data_dir=self.data_dir)

        self.assertEqual(list(df['round']), ['R32', 'QF', 'SF', 'F'])
        self.assertTrue(df['match_date'].is_monotonic_increasing)

    def test_unknown_round_still_yields_a_usable_match_date(self):
        self._write_atp_csv(2026, [
            [20260413, 'Barcelona', 'A', 1, 'ZZ', 'Clay', 'Carlos Alcaraz', 'Player X'],
        ])

        df = load_and_clean_data(start_year=2026, end_year=2026, data_dir=self.data_dir)

        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['match_date'], date(2026, 4, 13))

    def test_elo_consumes_rounds_in_order(self):
        """A player's rating going into the final must reflect their earlier wins in the same event."""
        self._write_atp_csv(2026, [
            [20260413, 'Barcelona', 'A', 10, 'F', 'Clay', 'Carlos Alcaraz', 'Player W'],
            [20260413, 'Barcelona', 'A', 20, 'SF', 'Clay', 'Carlos Alcaraz', 'Player X'],
            [20260413, 'Barcelona', 'A', 30, 'QF', 'Clay', 'Carlos Alcaraz', 'Player Y'],
        ])

        df = load_and_clean_data(start_year=2026, end_year=2026, data_dir=self.data_dir)
        df_processed, _ = calculate_elo_ratings(df)

        elo_by_round = dict(zip(df_processed['round'], df_processed['w_elo_before']))
        self.assertLess(elo_by_round['QF'], elo_by_round['SF'])
        self.assertLess(elo_by_round['SF'], elo_by_round['F'])


if __name__ == '__main__':
    unittest.main()
