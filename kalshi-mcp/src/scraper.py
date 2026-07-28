import random
import logging

logger = logging.getLogger(__name__)

# Predefined profiles for high-profile players to simulate highly realistic statistics
PLAYER_PROFILES = {
    'Roger Federer': {
        'base_ace_rate': 0.10,
        'base_df_rate': 0.03,
        'base_first_serve_in': 0.63,
        'base_first_serve_won': 0.77,
        'base_second_serve_won': 0.57,
        'base_bp_saved': 0.65,
        'hand': 'R',
        'age': 38.0
    },
    'Rafael Nadal': {
        'base_ace_rate': 0.04,
        'base_df_rate': 0.03,
        'base_first_serve_in': 0.68,
        'base_first_serve_won': 0.72,
        'base_second_serve_won': 0.60,
        'base_bp_saved': 0.67,
        'hand': 'L',
        'age': 33.0
    },
    'Novak Djokovic': {
        'base_ace_rate': 0.06,
        'base_df_rate': 0.04,
        'base_first_serve_in': 0.65,
        'base_first_serve_won': 0.74,
        'base_second_serve_won': 0.58,
        'base_bp_saved': 0.66,
        'hand': 'R',
        'age': 32.0
    }
}

def get_mid_tournament_stats(player_name, opponent_name=None):
    """
    Simulates mid-tournament statistics for a player, adding minor random noise 
    to represent dynamic match form. Falls back to realistic default rates.
    """
    clean_name = str(player_name).strip().title()
    profile = PLAYER_PROFILES.get(clean_name, {
        'base_ace_rate': 0.07,
        'base_df_rate': 0.04,
        'base_first_serve_in': 0.62,
        'base_first_serve_won': 0.70,
        'base_second_serve_won': 0.52,
        'base_bp_saved': 0.60,
        'hand': 'R',
        'age': 28.0
    })
    
    # Introduce dynamic mid-tournament fluctuations (+/- 5% relative variance)
    random.seed(clean_name) # Ensure consistent mock stats for each player name
    variance = random.uniform(0.95, 1.05)
    
    ace_rate = min(0.30, max(0.01, profile['base_ace_rate'] * variance))
    df_rate = min(0.15, max(0.00, profile['base_df_rate'] * (2.0 - variance))) # df rate moves inversely to form
    first_serve_in = min(0.85, max(0.40, profile['base_first_serve_in'] * variance))
    first_serve_won = min(0.90, max(0.50, profile['base_first_serve_won'] * variance))
    second_serve_won = min(0.75, max(0.35, profile['base_second_serve_won'] * variance))
    bp_saved = min(0.85, max(0.40, profile['base_bp_saved'] * variance))
    
    stats = {
        'player_name': clean_name,
        'current_tournament_form': 'Excellent' if variance >= 1.02 else ('Good' if variance >= 0.98 else 'Average'),
        'ace_rate': ace_rate,
        'double_fault_rate': df_rate,
        'first_serve_in_pct': first_serve_in,
        'first_serve_points_won_pct': first_serve_won,
        'second_serve_points_won_pct': second_serve_won,
        'break_points_saved_pct': bp_saved,
        'hand': profile['hand'],
        'age': profile['age']
    }
    
    logger.debug(f"Generated mid-tournament stats for {clean_name}")
    return stats

def get_mock_h2h_record(player_a, player_b):
    """Generates a realistic mock head-to-head record between two players."""
    p1 = str(player_a).strip().title()
    p2 = str(player_b).strip().title()
    
    # Establish deterministic seeds based on concatenated sorted names
    pair_seed = "".join(sorted([p1, p2]))
    random.seed(pair_seed)
    
    total_matches = random.randint(0, 15)
    
    if total_matches == 0:
        return {
            'player_a': p1,
            'player_b': p2,
            'player_a_wins': 0,
            'player_b_wins': 0,
            'total_matches': 0,
            'summary': "First career head-to-head match."
        }
        
    p1_wins = random.randint(0, total_matches)
    p2_wins = total_matches - p1_wins
    
    # Roger/Rafa profile bias
    if p1 == "Roger Federer" and p2 == "Rafael Nadal":
        p1_wins, p2_wins = 16, 24
        total_matches = 40
    elif p1 == "Rafael Nadal" and p2 == "Roger Federer":
        p1_wins, p2_wins = 24, 16
        total_matches = 40
        
    return {
        'player_a': p1,
        'player_b': p2,
        'player_a_wins': p1_wins,
        'player_b_wins': p2_wins,
        'total_matches': total_matches,
        'summary': f"Head-to-head record is {p1_wins}-{p2_wins} in favor of {'Player A' if p1_wins > p2_wins else ('Player B' if p2_wins > p1_wins else 'tied')}."
    }
