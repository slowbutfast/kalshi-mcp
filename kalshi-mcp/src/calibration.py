import os
import duckdb
import pandas as pd
import logging

logger = logging.getLogger(__name__)

class CalibrationEngine:
    def __init__(self, db_path=":memory:", parquet_glob=None):
        from src.paths import TRADES_PARQUET_GLOB
        self.db_path = db_path
        self.parquet_glob = parquet_glob if parquet_glob is not None else TRADES_PARQUET_GLOB
        self.con = duckdb.connect(self.db_path)
        self._initialized = False

    def initialize_db(self, mock_df=None):
        """
        Initializes the DuckDB database.
        Loads from Parquet files if found, otherwise falls back to custom dataframe (for testing).
        """
        if mock_df is not None:
            # Register pandas DataFrame as a table for testing/fallbacks
            self.con.register("trades", mock_df)
            self._initialized = True
            logger.info("DuckDB registered local trades table from mock dataframe.")
            return

        # Check if any parquet files exist
        import glob
        parquet_files = glob.glob(self.parquet_glob)
        
        if parquet_files:
            try:
                # Create a view directly on Parquet files for ultra-fast DuckDB querying
                self.con.execute(f"CREATE OR REPLACE VIEW trades AS SELECT * FROM read_parquet('{self.parquet_glob}')")
                self._initialized = True
                logger.info(f"DuckDB initialized view over {len(parquet_files)} Parquet trade files.")
            except Exception as e:
                logger.error(f"Failed to load Parquet files in DuckDB: {e}")
                self._initialized = False
        else:
            logger.warning(f"No trade Parquet files found at {self.parquet_glob}. Calibration engine is uninitialized.")
            self._initialized = False

    def query_raw_trades(self, limit=10):
        """Queries the first N trade records."""
        if not self._initialized:
            logger.warning("CalibrationEngine is not initialized.")
            return pd.DataFrame()
        try:
            return self.con.execute(f"SELECT * FROM trades LIMIT {limit}").df()
        except Exception as e:
            logger.error(f"Error querying trades: {e}")
            return pd.DataFrame()

    def get_calibration_stats(self, min_price_cents=1, max_price_cents=99, min_date=None):
        """
        Queries the database to calculate calibration statistics:
        implied probability (average price) vs actual resolved frequency (actual win rate).
        """
        if not self._initialized:
            logger.warning("CalibrationEngine is not initialized. Returning empty results.")
            return pd.DataFrame()

        # Build SQL query dynamically
        where_clauses = [
            f"price_cents >= {min_price_cents}",
            f"price_cents <= {max_price_cents}"
        ]
        
        if min_date:
            where_clauses.append(f"timestamp >= '{min_date}'")
            
        where_str = " AND ".join(where_clauses)
        
        # Group by 10-cent price buckets (representing 10% probability steps)
        query = f"""
        SELECT 
            (price_cents / 10) * 10 as price_bucket_min,
            (price_cents / 10) * 10 + 9 as price_bucket_max,
            COUNT(*) as trade_count,
            AVG(price_cents) / 100.0 as avg_implied_prob,
            AVG(resolved_value) as actual_resolved_win_rate,
            AVG(resolved_value) - (AVG(price_cents) / 100.0) as calibration_error
        FROM trades
        WHERE {where_str}
        GROUP BY 1
        ORDER BY 1
        """
        
        try:
            df_res = self.con.execute(query).df()
            return df_res
        except Exception as e:
            logger.error(f"Error calculating calibration: {e}")
            return pd.DataFrame()

    def check_favorite_longshot_bias(self):
        """
        Exploits favorite-longshot bias: identifies buckets where actual win frequency 
        is significantly different than implied market prices (particularly overpriced low-probability events).
        """
        df_cal = self.get_calibration_stats()
        if df_cal.empty:
            return "No calibration trades data available."
            
        summary_lines = ["--- Favorite-Longshot Bias Analysis ---"]
        for idx, row in df_cal.iterrows():
            bucket = f"{int(row['price_bucket_min'])}%-{int(row['price_bucket_max'])}%"
            implied = row['avg_implied_prob']
            actual = row['actual_resolved_win_rate']
            error = row['calibration_error']
            count = int(row['trade_count'])
            
            line = f"Bucket: {bucket:8s} | Trades: {count:5d} | Implied Prob: {implied:.2%} | Actual Resolved Rate: {actual:.2%} | Edge/Error: {error:+.2%}"
            summary_lines.append(line)
            
        return "\n".join(summary_lines)
