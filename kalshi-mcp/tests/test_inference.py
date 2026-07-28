import unittest
import os
import pickle
from src.inference import TennisInferenceEngine

class TestInference(unittest.TestCase):
    
    def setUp(self):
        # Create a temp directory for mock model states if needed
        self.temp_dir = "temp_test_models"
        os.makedirs(self.temp_dir, exist_ok=True)
        
        # Create mock player states
        self.mock_states = {
            'Roger Federer': {
                'elo': 2000.0,
                'elo_hard': 2050.0,
                'elo_clay': 1900.0,
                'elo_grass': 2100.0,
                'matches': 1200,
                'last_match_date': None,
                'returning_matches_left': 0,
                'age': 38.0,
                'hand': 'R'
            },
            'Rafael Nadal': {
                'elo': 1980.0,
                'elo_hard': 1920.0,
                'elo_clay': 2150.0,
                'elo_grass': 1950.0,
                'matches': 1150,
                'last_match_date': None,
                'returning_matches_left': 0,
                'age': 33.0,
                'hand': 'L'
            }
        }
        
        self.pkl_path = os.path.join(self.temp_dir, "player_states.pkl")
        with open(self.pkl_path, "wb") as f:
            pickle.dump(self.mock_states, f)
            
    def tearDown(self):
        if os.path.exists(self.pkl_path):
            os.remove(self.pkl_path)
        if os.path.exists(self.temp_dir):
            os.rmdir(self.temp_dir)

    def test_default_fallback_probability(self):
        """Verify that when no XGBoost model is loaded, we fallback to pure ELO expectations."""
        engine = TennisInferenceEngine(models_dir=self.temp_dir)
        
        # Since model is None, we fallback to ELO formula:
        # Roger Federer hard surface ELO = 2050
        # Rafael Nadal hard surface ELO = 1920
        # diff = Federer - Nadal = 130
        # P(Federer wins) = 1 / (1 + 10**(-130/400)) = 1 / (1 + 10**(-0.325))
        # 10**(-0.325) = 0.47315 -> P = 1 / 1.47315 = 67.88%
        res = engine.predict_match_probability("Roger Federer", "Rafael Nadal", surface="hard")
        
        self.assertAlmostEqual(res['prob_winner'], 0.6788, places=3)
        self.assertAlmostEqual(res['prob_loser'], 0.3212, places=3)
        self.assertEqual(res['features']['elo_diff'], 20.0) # 2000 - 1980
        self.assertEqual(res['features']['surf_elo_diff'], 130.0) # 2050 - 1920
        
    def test_clay_court_inversion(self):
        """Verify that Nadal gets a higher win probability on clay due to surface ELO."""
        engine = TennisInferenceEngine(models_dir=self.temp_dir)
        
        # Roger Federer clay surface ELO = 1900
        # Rafael Nadal clay surface ELO = 2150
        # P(Federer wins) = 1 / (1 + 10**(250/400)) = 19.16%
        res = engine.predict_match_probability("Roger Federer", "Rafael Nadal", surface="clay")
        
        self.assertAlmostEqual(res['prob_winner'], 0.1916, places=3)
        self.assertAlmostEqual(res['prob_loser'], 0.8084, places=3)
        self.assertEqual(res['features']['surf_elo_diff'], -250.0) # 1900 - 2150
        
    def test_unknown_player_defaults(self):
        """Verify that unknown players default to 1500 ELO and predict 50/50 probability against each other."""
        engine = TennisInferenceEngine(models_dir=self.temp_dir)
        
        res = engine.predict_match_probability("Unknown Player A", "Unknown Player B", surface="hard")
        self.assertEqual(res['prob_winner'], 0.5)
        self.assertEqual(res['prob_loser'], 0.5)

if __name__ == '__main__':
    unittest.main()
