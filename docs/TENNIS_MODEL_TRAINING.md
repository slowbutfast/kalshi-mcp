# Tennis Model Training Strategy

## Overview

This document covers the XGBoost model training pipeline, including data preparation, walk-forward validation, hyperparameter tuning, and monthly retraining strategy.

---

## Training Pipeline

### Data Preparation

```python
def prepare_training_data(start_date='2000-01-01', end_date='2024-12-31'):
    """Prepare training data from historical matches"""
    
    # Load all matches
    matches = load_all_matches(start_date, end_date)
    
    # Initialize ELO engine
    elo_engine = ELORatingEngine()
    elo_engine.process_all_matches(matches)
    
    # Generate features for each match
    feature_pipeline = FeaturePipeline()
    
    training_data = []
    
    for match in matches:
        # Skip matches with missing data
        if not has_complete_data(match):
            continue
        
        # Generate features
        features = feature_pipeline.generate_features(
            match.winner_id,
            match.loser_id,
            match.surface,
            match.match_date
        )
        
        # Label: 1 if player_a (alphabetically first) won
        player_a, player_b = sorted([match.winner_id, match.loser_id])
        label = 1 if match.winner_id == player_a else 0
        
        training_data.append({
            **features,
            'label': label,
            'match_date': match.match_date,
            'match_id': match.match_id
        })
    
    return pd.DataFrame(training_data)
```

### Walk-Forward Time-Series Split

**Never use random k-fold cross-validation.** Tennis data is temporal.

```python
def time_series_split(data, train_end='2023-12-31', val_end='2024-06-30'):
    """
    Split data chronologically:
    - Train: 2000 to train_end
    - Validate: train_end to val_end
    - Test: val_end to present
    """
    
    train = data[data['match_date'] <= train_end]
    val = data[(data['match_date'] > train_end) & (data['match_date'] <= val_end)]
    test = data[data['match_date'] > val_end]
    
    return train, val, test

# Example usage
data = prepare_training_data()
train, val, test = time_series_split(data)

# Feature columns (exclude metadata)
feature_cols = [c for c in data.columns if c not in ['label', 'match_date', 'match_id']]

X_train = train[feature_cols]
y_train = train['label']
X_val = val[feature_cols]
y_val = val['label']
X_test = test[feature_cols]
y_test = test['label']
```

---

## XGBoost Training

### Base Configuration

```python
import xgboost as xgb

def train_model(X_train, y_train, X_val, y_val):
    """Train XGBoost model with early stopping"""
    
    model = xgb.XGBClassifier(
        # Tree parameters
        n_estimators=500,
        max_depth=6,
        min_child_weight=5,
        
        # Learning rate
        learning_rate=0.05,
        
        # Regularization
        subsample=0.8,
        colsample_bytree=0.8,
        reg_alpha=0.1,
        reg_lambda=1.0,
        
        # Objective
        objective='binary:logistic',
        eval_metric='logloss',
        
        # Early stopping
        early_stopping_rounds=50,
        
        # Reproducibility
        random_state=42,
        n_jobs=-1
    )
    
    model.fit(
        X_train, y_train,
        eval_set=[(X_val, y_val)],
        verbose=100
    )
    
    return model
```

### Hyperparameter Tuning

```python
from sklearn.model_selection import ParameterGrid

def tune_hyperparameters(X_train, y_train, X_val, y_val):
    """Grid search for optimal hyperparameters"""
    
    param_grid = {
        'max_depth': [4, 6, 8],
        'min_child_weight': [3, 5, 7],
        'learning_rate': [0.01, 0.05, 0.1],
        'subsample': [0.7, 0.8, 0.9],
        'colsample_bytree': [0.7, 0.8, 0.9],
        'reg_alpha': [0, 0.1, 1.0],
        'reg_lambda': [1.0, 2.0, 5.0]
    }
    
    best_score = 0
    best_params = None
    best_model = None
    
    for params in ParameterGrid(param_grid):
        model = xgb.XGBClassifier(
            n_estimators=500,
            early_stopping_rounds=50,
            objective='binary:logistic',
            eval_metric='logloss',
            random_state=42,
            **params
        )
        
        model.fit(
            X_train, y_train,
            eval_set=[(X_val, y_val)],
            verbose=False
        )
        
        # Evaluate on validation set
        val_preds = model.predict(X_val)
        accuracy = accuracy_score(y_val, val_preds)
        
        if accuracy > best_score:
            best_score = accuracy
            best_params = params
            best_model = model
    
    print(f"Best validation accuracy: {best_score:.4f}")
    print(f"Best parameters: {best_params}")
    
    return best_model, best_params
```

---

## Evaluation Metrics

### Accuracy & Log Loss

```python
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score

def evaluate_model(model, X_test, y_test):
    """Comprehensive model evaluation"""
    
    # Predictions
    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test)[:, 1]
    
    # Metrics
    accuracy = accuracy_score(y_test, y_pred)
    logloss = log_loss(y_test, y_prob)
    auc = roc_auc_score(y_test, y_prob)
    
    print(f"Test Accuracy: {accuracy:.4f}")
    print(f"Test Log Loss: {logloss:.4f}")
    print(f"Test AUC: {auc:.4f}")
    
    return {
        'accuracy': accuracy,
        'logloss': logloss,
        'auc': auc
    }
```

### Calibration Analysis

```python
from sklearn.calibration import calibration_curve

def plot_calibration(y_test, y_prob):
    """Plot calibration curve"""
    
    prob_true, prob_pred = calibration_curve(y_test, y_prob, n_bins=10)
    
    plt.figure(figsize=(8, 6))
    plt.plot(prob_pred, prob_true, marker='o', label='Model')
    plt.plot([0, 1], [0, 1], linestyle='--', label='Perfectly calibrated')
    plt.xlabel('Mean Predicted Probability')
    plt.ylabel('Fraction of Positives')
    plt.title('Calibration Curve')
    plt.legend()
    plt.savefig('calibration_curve.png')
```

### Feature Importance

```python
def plot_feature_importance(model, feature_names, top_n=20):
    """Plot top feature importance"""
    
    importance = model.feature_importances_
    indices = np.argsort(importance)[::-1][:top_n]
    
    plt.figure(figsize=(10, 8))
    plt.barh(range(top_n), importance[indices][::-1])
    plt.yticks(range(top_n), [feature_names[i] for i in indices][::-1])
    plt.xlabel('Feature Importance')
    plt.title(f'Top {top_n} Features')
    plt.tight_layout()
    plt.savefig('feature_importance.png')
```

---

## Retraining Strategy

### Monthly Retraining

```python
def monthly_retrain():
    """Retrain model monthly with new data"""
    
    # Load all data up to current date
    data = prepare_training_data(end_date=today())
    
    # Walk-forward split
    train, val, test = time_series_split(data)
    
    # Train model
    model = train_model(
        train[feature_cols], train['label'],
        val[feature_cols], val['label']
    )
    
    # Evaluate
    metrics = evaluate_model(model, test[feature_cols], test['label'])
    
    # Check for model degradation
    if metrics['accuracy'] < 0.58:  # Below threshold
        send_alert("Model accuracy below threshold")
    
    # Save model
    model.save_model('models/xgboost_tennis_model.json')
    
    # Log metrics
    log_training_metrics(metrics)
    
    return model, metrics
```

### Drift Detection

```python
def detect_model_drift(recent_predictions, threshold=0.05):
    """Detect if model performance is degrading"""
    
    # Compare recent accuracy to baseline
    recent_accuracy = calculate_accuracy(recent_predictions)
    baseline_accuracy = load_baseline_accuracy()
    
    drift = baseline_accuracy - recent_accuracy
    
    if drift > threshold:
        return {
            'drift_detected': True,
            'drift_amount': drift,
            'action': 'retrain'
        }
    
    return {
        'drift_detected': False,
        'drift_amount': drift,
        'action': 'none'
    }
```

---

## Model Versioning

```python
import json
from datetime import datetime

def save_model_version(model, metrics, feature_names):
    """Save model with metadata"""
    
    version = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    # Save model
    model_path = f'models/xgboost_v{version}.json'
    model.save_model(model_path)
    
    # Save metadata
    metadata = {
        'version': version,
        'timestamp': datetime.now().isoformat(),
        'metrics': metrics,
        'feature_names': feature_names,
        'training_data': {
            'start_date': '2000-01-01',
            'end_date': today().isoformat(),
            'num_matches': len(train) + len(val) + len(test)
        }
    }
    
    metadata_path = f'models/metadata_v{version}.json'
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)
    
    # Update latest symlink
    os.symlink(model_path, 'models/xgboost_latest.json')
    
    return version
```

---

## Model Blending

### Stacking ELO + XGBoost

```python
from sklearn.linear_model import LogisticRegression

class BlendedPredictor:
    def __init__(self):
        self.xgb_model = None
        self.meta_learner = LogisticRegression()
    
    def train(self, X_train, y_train, X_val, y_val):
        """Train base model and meta-learner"""
        
        # Train XGBoost
        self.xgb_model = train_model(X_train, y_train, X_val, y_val)
        
        # Get XGBoost predictions on validation set
        xgb_probs = self.xgb_model.predict_proba(X_val)[:, 1]
        
        # Calculate ELO probabilities
        elo_probs = calculate_elo_probabilities(X_val)
        
        # Stack features for meta-learner
        meta_features = np.column_stack([xgb_probs, elo_probs])
        
        # Train meta-learner
        self.meta_learner.fit(meta_features, y_val)
    
    def predict(self, X, elo_probs):
        """Predict using blended model"""
        
        xgb_probs = self.xgb_model.predict_proba(X)[:, 1]
        meta_features = np.column_stack([xgb_probs, elo_probs])
        
        return self.meta_learner.predict_proba(meta_features)[:, 1]
```

---

## A/B Testing Models

```python
def ab_test_models(model_a, model_b, test_data, days=30):
    """Compare two models over time"""
    
    results = {
        'model_a': {'correct': 0, 'total': 0},
        'model_b': {'correct': 0, 'total': 0}
    }
    
    for _, row in test_data.iterrows():
        # Model A prediction
        pred_a = model_a.predict(row[feature_cols].values.reshape(1, -1))[0]
        if pred_a == row['label']:
            results['model_a']['correct'] += 1
        results['model_a']['total'] += 1
        
        # Model B prediction
        pred_b = model_b.predict(row[feature_cols].values.reshape(1, -1))[0]
        if pred_b == row['label']:
            results['model_b']['correct'] += 1
        results['model_b']['total'] += 1
    
    # Calculate accuracy
    acc_a = results['model_a']['correct'] / results['model_a']['total']
    acc_b = results['model_b']['correct'] / results['model_b']['total']
    
    print(f"Model A accuracy: {acc_a:.4f}")
    print(f"Model B accuracy: {acc_b:.4f}")
    print(f"Winner: {'A' if acc_a > acc_b else 'B'}")
    
    return acc_a, acc_b
```

---

## Checklist

### Before Training
- [ ] Data loaded and cleaned
- [ ] Features generated correctly
- [ ] Walk-forward split implemented
- [ ] No data leakage (pre-match data only)

### During Training
- [ ] Early stopping configured
- [ ] Validation set monitored
- [ ] Hyperparameters tuned
- [ ] Feature importance analyzed

### After Training
- [ ] Test set evaluated
- [ ] Calibration curve checked
- [ ] Model versioned and saved
- [ ] Metrics logged
- [ ] Baseline updated

---

## Next Steps

1. **Implement training pipeline** - Data prep, split, train
2. **Tune hyperparameters** - Grid search or Bayesian optimization
3. **Evaluate thoroughly** - Accuracy, calibration, feature importance
4. **Set up retraining** - Monthly schedule with drift detection
5. **Version models** - Track experiments and results

