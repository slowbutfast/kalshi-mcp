import unittest
import pandas as pd
from datetime import date, timedelta
from src.data_pipeline import calculate_elo_ratings, build_symmetric_features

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

if __name__ == '__main__':
    unittest.main()
