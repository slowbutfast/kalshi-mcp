import unittest
import pandas as pd
from datetime import datetime
from src.calibration import CalibrationEngine

class TestCalibration(unittest.TestCase):
    
    def setUp(self):
        # Create a mock dataframe of trades conforming to standard schema
        trades_data = []
        
        # Bucket 1: 20 cents (implied 20%). Actual YES win rate is 10% (1 out of 10 win)
        for i in range(10):
            trades_data.append({
                'ticker': f'TENNIS-MOCK-20-C{i}',
                'timestamp': datetime(2025, 5, i + 1),
                'price_cents': 20,
                'side': 'yes',
                'resolved_value': 1 if i == 0 else 0 # Only first trade resolved to 1
            })
            
        # Bucket 2: 80 cents (implied 80%). Actual YES win rate is 90% (9 out of 10 win)
        for i in range(10):
            trades_data.append({
                'ticker': f'TENNIS-MOCK-80-C{i}',
                'timestamp': datetime(2025, 5, i + 1),
                'price_cents': 80,
                'side': 'yes',
                'resolved_value': 1 if i < 9 else 0 # 9 out of 10 resolved to 1
            })
            
        self.mock_df = pd.DataFrame(trades_data)
        
    def test_calibration_queries(self):
        """Verify that DuckDB correctly computes implied prob, actual resolved rate, and calibration error."""
        engine = CalibrationEngine(db_path=":memory:")
        engine.initialize_db(mock_df=self.mock_df)
        
        df_cal = engine.get_calibration_stats()
        
        self.assertEqual(len(df_cal), 2)
        
        # Verify 20% bucket (bucket min = 20)
        row_20 = df_cal[df_cal['price_bucket_min'] == 20].iloc[0]
        self.assertEqual(row_20['trade_count'], 10)
        self.assertAlmostEqual(row_20['avg_implied_prob'], 0.20, places=2)
        self.assertAlmostEqual(row_20['actual_resolved_win_rate'], 0.10, places=2)
        self.assertAlmostEqual(row_20['calibration_error'], -0.10, places=2) # -10% bias
        
        # Verify 80% bucket (bucket min = 80)
        row_80 = df_cal[df_cal['price_bucket_min'] == 80].iloc[0]
        self.assertEqual(row_80['trade_count'], 10)
        self.assertAlmostEqual(row_80['avg_implied_prob'], 0.80, places=2)
        self.assertAlmostEqual(row_80['actual_resolved_win_rate'], 0.90, places=2)
        self.assertAlmostEqual(row_80['calibration_error'], 0.10, places=2) # +10% bias
        
    def test_favorite_longshot_bias_analysis_text(self):
        """Verify bias analysis string output format."""
        engine = CalibrationEngine(db_path=":memory:")
        engine.initialize_db(mock_df=self.mock_df)
        
        analysis = engine.check_favorite_longshot_bias()
        
        # Verify analysis output prints nicely
        self.assertIn("Favorite-Longshot Bias Analysis", analysis)
        self.assertIn("Bucket: 20%-29%", analysis)
        self.assertIn("Implied Prob: 20.00%", analysis)
        self.assertIn("Actual Resolved Rate: 10.00%", analysis)
        self.assertIn("Edge/Error: -10.00%", analysis)

if __name__ == '__main__':
    unittest.main()
