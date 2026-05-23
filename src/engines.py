import os
import logging

logger = logging.getLogger("engines")

# Cached singletons
_inference_engine = None
_calibration_engine = None
_kalshi_client = None
_df_features = None

_atp_dataset = None
_historical_analysis = None
_kalshi_exchange = None

def get_inference_engine():
    global _inference_engine
    if _inference_engine is None:
        logger.info("Lazily loading TennisInferenceEngine...")
        from src.inference import TennisInferenceEngine
        _inference_engine = TennisInferenceEngine()
    return _inference_engine

def get_calibration_engine():
    global _calibration_engine
    if _calibration_engine is None:
        logger.info("Lazily loading CalibrationEngine...")
        import pandas as pd
        from datetime import datetime
        from src.calibration import CalibrationEngine
        _calibration_engine = CalibrationEngine()
        
        # Load calibration DuckDB with default mock data if Parquet view cannot be created
        mock_trades = []
        for i in range(20):
            mock_trades.append({
                'ticker': f'TENNIS-MOCK-YES-{i}',
                'timestamp': datetime(2025, 5, i + 1),
                'price_cents': 20 if i < 10 else 75,
                'side': 'yes',
                'resolved_value': 0 if i < 8 else 1
            })
        _calibration_engine.initialize_db(mock_df=pd.DataFrame(mock_trades))
    return _calibration_engine

def get_kalshi_client():
    global _kalshi_client
    if _kalshi_client is None:
        logger.info("Lazily loading KalshiClient...")
        from src.kalshi_client import KalshiClient
        _kalshi_client = KalshiClient(dry_run=True)
    return _kalshi_client

def get_h2h_features():
    global _df_features
    if _df_features is None:
        import pandas as pd
        features_path = "data/processed_features.csv"
        if not os.path.exists(features_path):
            features_path = "../data/processed_features.csv"
            
        if os.path.exists(features_path):
            try:
                logger.info(f"Caching historical features from {features_path} for H2H queries...")
                _df_features = pd.read_csv(features_path)
                logger.info(f"Cached {len(_df_features)} historical match features.")
            except Exception as e:
                logger.error(f"Failed to load processed features for H2H: {e}")
                _df_features = None
        else:
            logger.warning(f"No processed features file found at {features_path}. Dynamic H2H will be disabled.")
            _df_features = None
    return _df_features

def get_atp_dataset():
    global _atp_dataset
    if _atp_dataset is None:
        logger.info("Lazily instantiating ATPDataset controller...")
        from src.tools.atp_dataset import ATPDataset
        _atp_dataset = ATPDataset()
    return _atp_dataset

def get_historical_analysis():
    global _historical_analysis
    if _historical_analysis is None:
        logger.info("Lazily instantiating HistoricalAnalysis controller...")
        from src.tools.historical_analysis import HistoricalAnalysis
        _historical_analysis = HistoricalAnalysis()
    return _historical_analysis

def get_kalshi_exchange():
    global _kalshi_exchange
    if _kalshi_exchange is None:
        logger.info("Lazily instantiating KalshiExchange controller...")
        from src.tools.kalshi_exchange import KalshiExchange
        _kalshi_exchange = KalshiExchange()
    return _kalshi_exchange
