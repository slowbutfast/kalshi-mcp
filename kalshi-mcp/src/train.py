import os
import pickle
import argparse
import xgboost as xgb
from sklearn.metrics import accuracy_score, roc_auc_score, log_loss
import logging
import pathlib

from src.data_pipeline import (
    download_sackmann_data,
    load_and_clean_data,
    calculate_elo_ratings,
    build_symmetric_features,
    split_data_chronological
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

def main(data_dir="data", models_dir="models", start_year=2000, end_year=2026, force_download=False):
    # Ensure directories exist
    pathlib.Path(data_dir).mkdir(parents=True, exist_ok=True)
    pathlib.Path(models_dir).mkdir(parents=True, exist_ok=True)
    
    # 1. Download data (or use cached files)
    logger.info("Step 1: Check and download Jeff Sackmann tennis datasets...")
    download_sackmann_data(start_year=start_year, end_year=end_year, data_dir=data_dir)
    
    # 2. Load and clean
    logger.info("Step 2: Load and clean raw CSV matches...")
    df_raw = load_and_clean_data(start_year=start_year, end_year=end_year, data_dir=data_dir)
    if df_raw.empty:
        logger.error("No matches loaded. Exiting.")
        return
        
    # 3. Calculate ELO chronologically
    logger.info("Step 3: Calculating ELO ratings...")
    df_elo, player_states = calculate_elo_ratings(df_raw)
    
    # Save player states for fast runtime ELO queries during inference
    player_states_path = os.path.join(models_dir, "player_states.pkl")
    with open(player_states_path, "wb") as f:
        pickle.dump(player_states, f)
    logger.info(f"Saved latest player ELO states to {player_states_path}")
    
    # 4. Build symmetric features
    logger.info("Step 4: Building pre-match features...")
    df_feat = build_symmetric_features(df_elo)
    
    # Save the processed features for caching/inspection
    processed_features_path = os.path.join(data_dir, "processed_features.csv")
    df_feat.to_csv(processed_features_path, index=False)
    logger.info(f"Saved processed features csv to {processed_features_path}")
    
    # 5. Chronological splitting
    logger.info("Step 5: Splitting data chronologically...")
    train_df, val_df, test_df = split_data_chronological(df_feat, val_year=2025, test_year=2026)
    
    # Define features and label
    features = ['elo_diff', 'surf_elo_diff', 'age_diff', 'hand_l_r_matchup']
    target = 'p_a_wins'
    
    X_train, y_train = train_df[features], train_df[target]
    X_val, y_val = val_df[features], val_df[target]
    X_test, y_test = test_df[features], test_df[target]
    
    # 6. Train XGBoost Model
    logger.info("Step 6: Training XGBoost Classifier...")
    model = xgb.XGBClassifier(
        n_estimators=1000,
        max_depth=4,
        learning_rate=0.03,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_alpha=0.1,
        reg_lambda=1.0,
        random_state=42
    )
    
    model.fit(
        X_train, y_train,
        eval_set=[(X_val, y_val)],
        verbose=50
    )
    
    # 7. Evaluate
    logger.info("Step 7: Evaluating trained model...")
    # Train Metrics
    p_train = model.predict_proba(X_train)[:, 1]
    loss_train = log_loss(y_train, p_train)
    acc_train = accuracy_score(y_train, (p_train >= 0.5).astype(int))
    logger.info(f"Train LogLoss: {loss_train:.5f} | Train Accuracy: {acc_train:.2%}")
    
    # Val Metrics
    p_val = model.predict_proba(X_val)[:, 1]
    loss_val = log_loss(y_val, p_val)
    acc_val = accuracy_score(y_val, (p_val >= 0.5).astype(int))
    logger.info(f"Val LogLoss: {loss_val:.5f} | Val Accuracy: {acc_val:.2%}")
    
    # Test Metrics
    if not X_test.empty:
        p_test = model.predict_proba(X_test)[:, 1]
        loss_test = log_loss(y_test, p_test)
        acc_test = accuracy_score(y_test, (p_test >= 0.5).astype(int))
        auc_test = roc_auc_score(y_test, p_test)
        logger.info(f"Test LogLoss: {loss_test:.5f} | Test Accuracy: {acc_test:.2%} | Test ROC-AUC: {auc_test:.4f}")
    else:
        logger.warning("Test set (2026+) is empty. Skipping test evaluation.")
        
    # 8. Save model
    model_path = os.path.join(models_dir, "xgboost_tennis_model.json")
    model.save_model(model_path)
    logger.info(f"Saved model to {model_path}")
    
if __name__ == "__main__":
    from src.paths import DATA_DIR, MODELS_DIR

    parser = argparse.ArgumentParser()
    parser.add_argument("--data_dir", default=str(DATA_DIR))
    parser.add_argument("--models_dir", default=str(MODELS_DIR))
    parser.add_argument("--start_year", type=int, default=2000)
    parser.add_argument("--end_year", type=int, default=2026)
    args = parser.parse_args()
    
    main(
        data_dir=args.data_dir,
        models_dir=args.models_dir,
        start_year=args.start_year,
        end_year=args.end_year
    )
