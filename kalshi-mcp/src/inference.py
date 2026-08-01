import os
import pickle
import logging
import pandas as pd
import numpy as np

try:
    import xgboost as xgb
except Exception as e:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    logging.getLogger(__name__).warning(f"Failed to import xgboost: {e}. XGBoost inference will be disabled, falling back to ELO baseline.")
    xgb = None

logger = logging.getLogger(__name__)

class TennisInferenceEngine:
    def __init__(self, models_dir=None):
        from src.paths import MODELS_DIR
        self.models_dir = models_dir if models_dir is not None else MODELS_DIR
        self.model_path = os.path.join(self.models_dir, "xgboost_tennis_model.json")
        self.player_states_path = os.path.join(self.models_dir, "player_states.pkl")
        
        # Load XGBoost model
        if xgb is not None:
            self.model = xgb.XGBClassifier()
            if os.path.exists(self.model_path):
                try:
                    self.model.load_model(self.model_path)
                    logger.info(f"Successfully loaded XGBoost model from {self.model_path}")
                except Exception as e:
                    logger.error(f"Failed to load XGBoost model: {e}")
                    self.model = None
            else:
                logger.warning(f"No XGBoost model found at {self.model_path}. Will use ELO-based mathematical baseline as fallback.")
                self.model = None
        else:
            logger.warning("XGBoost import is unavailable. Reverting to ELO-based mathematical baseline.")
            self.model = None

            
        # Load Player States
        if os.path.exists(self.player_states_path):
            try:
                with open(self.player_states_path, "rb") as f:
                    self.player_states = pickle.load(f)
                logger.info(f"Loaded states for {len(self.player_states)} players.")
            except Exception as e:
                logger.error(f"Failed to load player states: {e}")
                self.player_states = {}
        else:
            logger.warning(f"No player states file found at {self.player_states_path}. Standard ELO default (1500) will be used.")
            self.player_states = {}

    def get_player_data(self, name):
        """Fetches player state with default fallbacks."""
        # Clean name format to match Jeff Sackmann database (First Last, e.g. Roger Federer)
        clean_name = str(name).strip().title()
        
        if clean_name in self.player_states:
            res = self.player_states[clean_name].copy()
            res.setdefault('age', 28.0)
            res.setdefault('hand', 'R')
            return res
            
        # Try to find a partial match (e.g. "Federer" matches "Roger Federer")
        for k, v in self.player_states.items():
            if clean_name in k:
                res = v.copy()
                res.setdefault('age', 28.0)
                res.setdefault('hand', 'R')
                return res
                
        # Return default state if completely unknown
        return {
            'elo': 1500.0,
            'elo_hard': 1500.0,
            'elo_clay': 1500.0,
            'elo_grass': 1500.0,
            'matches': 0,
            'last_match_date': None,
            'returning_matches_left': 0,
            'age': 28.0, # Default average player age
            'hand': 'R'
        }

    def get_surface_elo(self, state, surface):
        s = str(surface).lower().strip()
        if s == 'hard':
            return state.get('elo_hard', state.get('elo', 1500.0))
        elif s == 'clay':
            return state.get('elo_clay', state.get('elo', 1500.0))
        elif s == 'grass':
            return state.get('elo_grass', state.get('elo', 1500.0))
        else:
            return state.get('elo', 1500.0)

    def predict_match_probability(self, player_a, player_b, surface="hard"):
        """
        Calculates the true probability of Player A winning against Player B on a given surface.
        Symmetric representation aligns players alphabetically matching model training protocols.
        """
        p1 = str(player_a).strip().title()
        p2 = str(player_b).strip().title()
        surf = str(surface).lower().strip()
        
        state1 = self.get_player_data(p1)
        state2 = self.get_player_data(p2)
        
        # Determine alphabetical alignment (Player A vs Player B symmetric split)
        if p1 < p2:
            sort_player_a, sort_player_b = p1, p2
            sort_state_a, sort_state_b = state1, state2
            is_flipped = False
        else:
            sort_player_a, sort_player_b = p2, p1
            sort_state_a, sort_state_b = state2, state1
            is_flipped = True
            
        # Calculate pre-match ELO differences
        elo_a = sort_state_a.get('elo', 1500.0)
        elo_b = sort_state_b.get('elo', 1500.0)
        
        surf_elo_a = self.get_surface_elo(sort_state_a, surf)
        surf_elo_b = self.get_surface_elo(sort_state_b, surf)
        
        elo_diff = elo_a - elo_b
        surf_elo_diff = surf_elo_a - surf_elo_b
        
        age_a = sort_state_a.get('age', 28.0)
        age_b = sort_state_b.get('age', 28.0)
        age_diff = age_a - age_b
        
        hand_a = sort_state_a.get('hand', 'R')
        hand_b = sort_state_b.get('hand', 'R')
        hand_l_r = 1 if (hand_a == 'L' and hand_b == 'R') else (-1 if (hand_a == 'R' and hand_b == 'L') else 0)
        
        # Prepare symmetric feature vector
        feat_dict = {
            'elo_diff': elo_diff,
            'surf_elo_diff': surf_elo_diff,
            'age_diff': age_diff,
            'hand_l_r_matchup': hand_l_r
        }
        
        features_list = ['elo_diff', 'surf_elo_diff', 'age_diff', 'hand_l_r_matchup']
        
        # Run inference using XGBoost if available, otherwise fallback to ELO formula
        if xgb is not None and self.model is not None:
            X_df = pd.DataFrame([feat_dict])[features_list]
            try:
                # Probability that alphabetically first player (sort_player_a) wins
                prob_a_wins = float(self.model.predict_proba(X_df)[0, 1])
            except Exception as e:
                logger.error(f"Inference error, reverting to baseline ELO probability: {e}")
                # Fallback to surface ELO rating expectation formula
                dr_surf = surf_elo_b - surf_elo_a
                prob_a_wins = 1.0 / (1.0 + 10.0 ** (dr_surf / 400.0))
        else:
            # Baseline ELO rating expectation formula
            dr_surf = surf_elo_b - surf_elo_a
            prob_a_wins = 1.0 / (1.0 + 10.0 ** (dr_surf / 400.0))
            
        # Flip probability back if the request requested Player A vs B in opposite alphabetical order
        if is_flipped:
            p_player_a_wins = 1.0 - prob_a_wins
        else:
            p_player_a_wins = prob_a_wins
            
        # Returns probability of Player A winning, Player B winning, and features
        return {
            'prob_winner': p_player_a_wins,
            'prob_loser': 1.0 - p_player_a_wins,
            'features': {
                'player_a_name': p1,
                'player_b_name': p2,
                'player_a_elo': state1.get('elo', 1500.0),
                'player_b_elo': state2.get('elo', 1500.0),
                'player_a_surf_elo': self.get_surface_elo(state1, surf),
                'player_b_surf_elo': self.get_surface_elo(state2, surf),
                'elo_diff': state1.get('elo', 1500.0) - state2.get('elo', 1500.0),
                'surf_elo_diff': self.get_surface_elo(state1, surf) - self.get_surface_elo(state2, surf),
                'surface': surf
            }
        }
