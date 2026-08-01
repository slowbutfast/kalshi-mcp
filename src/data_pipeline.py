import os
import pandas as pd
import numpy as np
import urllib.request
import ssl
from datetime import datetime, date, timedelta
import pathlib
import logging

# Bypass SSL certificate verification issues on macOS python
try:
    ssl._create_default_https_context = ssl._create_unverified_context
except AttributeError:
    pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Base URLs for Jeff Sackmann's tennis datasets
ATP_BASE_URL = "https://raw.githubusercontent.com/JeffSackmann/tennis_atp/master/"
CHALLENGER_BASE_URL = "https://raw.githubusercontent.com/JeffSackmann/tennis_challenger/master/"

# Day offsets from a tournament's start date to the day each round is played.
#
# The raw Sackmann feeds carry a single `tourney_date` (the tournament start) for
# every match in an event, so without this table all matches in a draw collapse
# onto one calendar day. That is wrong twice over: reported last-match dates are
# off by up to a week, and the chronological ELO pass in calculate_elo_ratings
# has no intra-tournament ordering signal beyond `match_num`.
#
# Offsets are deterministic rather than sampled from a range. A random jitter
# would make match_date -- and therefore the ELO sort key and every rating
# derived from it -- non-reproducible across rebuilds.
#
# Main-draw rounds advance one day per round, which both matches typical
# scheduling and guarantees a strict ordering of a player's matches within an
# event. Qualifying is played before the main draw but shares the same
# tourney_date, so it maps to 0 to stay at or before R128 without emitting dates
# earlier than the tournament start. Round robin is an approximation: group
# play at a season finale spans several days, and 2 places it mid-event, ahead
# of the semifinals it feeds.
ROUND_DAY_OFFSETS = {
    "Q1": 0,
    "Q2": 0,
    "Q3": 0,
    "R128": 0,
    "R64": 1,
    "R32": 2,
    "R16": 3,
    "QF": 4,
    "SF": 5,
    "BR": 6,
    "F": 6,
    "RR": 2,
}

# Applied when `round` is absent, null, or an unrecognized code. Preserves the
# historical behaviour of pinning the match to the tournament start date.
DEFAULT_ROUND_OFFSET = 0


def get_round_offset(round_name):
    """Returns the day offset from tourney_date for a given tournament round.

    Unknown or missing rounds fall back to DEFAULT_ROUND_OFFSET so a feed that
    introduces a new round code degrades to today's behaviour instead of
    dropping the match.
    """
    if round_name is None:
        return DEFAULT_ROUND_OFFSET
    try:
        if pd.isna(round_name):
            return DEFAULT_ROUND_OFFSET
    except (TypeError, ValueError):
        pass

    key = str(round_name).strip().upper()
    if key not in ROUND_DAY_OFFSETS:
        logger.debug(f"Unrecognized round '{round_name}', defaulting to offset {DEFAULT_ROUND_OFFSET}")
        return DEFAULT_ROUND_OFFSET
    return ROUND_DAY_OFFSETS[key]


def download_file(url, target_path):
    """Downloads a file if it does not already exist."""
    path = pathlib.Path(target_path)
    if path.exists():
        logger.debug(f"File already exists: {target_path}")
        return True
    
    path.parent.mkdir(parents=True, exist_ok=True)
    logger.info(f"Downloading {url} -> {target_path}")
    try:
        urllib.request.urlretrieve(url, target_path)
        return True
    except Exception as e:
        logger.error(f"Failed to download {url}: {e}")
        return False

def download_sackmann_data(start_year=2000, end_year=2026, data_dir="data"):
    """Downloads ATP and Challenger CSV files from Jeff Sackmann's GitHub repos."""
    raw_dir = pathlib.Path(data_dir) / "raw"
    
    # Download ATP matches
    for year in range(start_year, end_year + 1):
        url = f"{ATP_BASE_URL}atp_matches_{year}.csv"
        target = raw_dir / "atp" / f"atp_matches_{year}.csv"
        download_file(url, target)
        
    # Download Challenger matches
    for year in range(start_year, end_year + 1):
        url = f"{CHALLENGER_BASE_URL}challenger_matches_{year}.csv"
        target = raw_dir / "challenger" / f"challenger_matches_{year}.csv"
        download_file(url, target)

def load_and_clean_data(start_year=2000, end_year=2026, data_dir="data"):
    """Loads ATP and Challenger CSVs, merges them, and cleans columns."""
    raw_dir = pathlib.Path(data_dir) / "raw"
    all_matches = []
    
    # Load ATP files
    for year in range(start_year, end_year + 1):
        path = raw_dir / "atp" / f"atp_matches_{year}.csv"
        if path.exists():
            try:
                df = pd.read_csv(path)
                df['tourney_level'] = df.get('tourney_level', 'A') # Default ATP Tour
                all_matches.append(df)
            except Exception as e:
                logger.error(f"Error loading {path}: {e}")
                
    # Load Challenger files
    for year in range(start_year, end_year + 1):
        path = raw_dir / "challenger" / f"challenger_matches_{year}.csv"
        if path.exists():
            try:
                df = pd.read_csv(path)
                df['tourney_level'] = 'C' # Force C for Challenger Tour
                all_matches.append(df)
            except Exception as e:
                logger.error(f"Error loading {path}: {e}")
                
    if not all_matches:
        logger.error("No matches loaded!")
        return pd.DataFrame()
        
    # Combine all matches
    df_all = pd.concat(all_matches, ignore_index=True)
    logger.info(f"Loaded {len(df_all)} matches total.")
    
    # Clean tourney_date
    df_all['tourney_date'] = pd.to_numeric(df_all['tourney_date'], errors='coerce')
    df_all = df_all.dropna(subset=['tourney_date'])
    
    # Convert tourney_date to datetime.date
    def parse_date(date_val):
        try:
            return datetime.strptime(str(int(date_val)), '%Y%m%d').date()
        except:
            return None
            
    df_all['tourney_start_date'] = df_all['tourney_date'].apply(parse_date)
    df_all = df_all.dropna(subset=['tourney_start_date'])

    # Resolve each match to the day its round was actually played. Without this
    # every match in a draw shares the tournament start date, which both
    # misreports last-match dates and leaves the ELO pass below with no
    # intra-tournament ordering beyond match_num.
    if 'round' in df_all.columns:
        df_all['round_offset_days'] = df_all['round'].apply(get_round_offset)
    else:
        logger.warning("No 'round' column in the raw feed; all matches will pin to their tournament start date.")
        df_all['round_offset_days'] = DEFAULT_ROUND_OFFSET

    df_all['match_date'] = [
        start + timedelta(days=int(offset))
        for start, offset in zip(df_all['tourney_start_date'], df_all['round_offset_days'])
    ]
    df_all = df_all.dropna(subset=['match_date'])

    # Sort chronologically by match date, tournament name, and match number.
    # match_num still breaks ties between matches sharing a round and day.
    df_all = df_all.sort_values(by=['match_date', 'tourney_name', 'match_num']).reset_index(drop=True)
    return df_all

def calculate_elo_ratings(df):
    """
    Computes overall and surface-specific ELO ratings chronologically.
    Implements dynamic K-factors (Base=32, Veteran=24, Newcomer=48, Returning=48).
    Strictly uses pre-match ratings for features to prevent data leakage.
    """
    logger.info("Calculating player ELO ratings chronologically...")
    
    # Track player states
    # Schema: { name: { 'elo': 1500, 'elo_hard': 1500, 'elo_clay': 1500, 'elo_grass': 1500, 'matches': 0, 'last_match_date': None, 'returning_matches_left': 0 } }
    player_states = {}
    
    def get_player_state(name):
        if name not in player_states:
            player_states[name] = {
                'elo': 1500.0,
                'elo_hard': 1500.0,
                'elo_clay': 1500.0,
                'elo_grass': 1500.0,
                'matches': 0,
                'last_match_date': None,
                'returning_matches_left': 0,
                'age': 28.0,
                'hand': 'R'
            }
        return player_states[name]
        
    def get_surface_elo(state, surface):
        s = str(surface).lower().strip()
        if s == 'hard':
            return state['elo_hard']
        elif s == 'clay':
            return state['elo_clay']
        elif s == 'grass':
            return state['elo_grass']
        else:
            return state['elo'] # Fallback
            
    def get_k_factor(state, match_date):
        matches = state['matches']
        last_date = state['last_match_date']
        
        # Check if returning from a break (>150 days inactive)
        if last_date is not None:
            delta_days = (match_date - last_date).days
            if delta_days > 150:
                state['returning_matches_left'] = 5
                
        if state['returning_matches_left'] > 0:
            return 48.0
        elif matches <= 30:
            return 48.0
        elif matches > 100:
            return 24.0
        else:
            return 32.0

    # Lists to store computed features
    w_elo_before_list = []
    l_elo_before_list = []
    w_surf_elo_before_list = []
    l_surf_elo_before_list = []
    
    w_k_list = []
    l_k_list = []
    
    # Process each match
    for idx, row in df.iterrows():
        winner = row['winner_name']
        loser = row['loser_name']
        surface = row['surface']
        match_date = row['match_date']
        
        w_state = get_player_state(winner)
        l_state = get_player_state(loser)
        
        # Update player age and hand from the latest match data if available
        if not pd.isna(row.get('winner_age')):
            w_state['age'] = float(row['winner_age'])
        if not pd.isna(row.get('loser_age')):
            l_state['age'] = float(row['loser_age'])
        if not pd.isna(row.get('winner_hand')):
            w_state['hand'] = str(row['winner_hand']).strip().upper()
        if not pd.isna(row.get('loser_hand')):
            l_state['hand'] = str(row['loser_hand']).strip().upper()
        
        
        # 1. Record pre-match ELO ratings (strictly prior to update!)
        w_elo_before = w_state['elo']
        l_elo_before = l_state['elo']
        
        w_surf_elo_before = get_surface_elo(w_state, surface)
        l_surf_elo_before = get_surface_elo(l_state, surface)
        
        w_elo_before_list.append(w_elo_before)
        l_elo_before_list.append(l_elo_before)
        w_surf_elo_before_list.append(w_surf_elo_before)
        l_surf_elo_before_list.append(l_surf_elo_before)
        
        # 2. Get dynamic K-factors
        w_k = get_k_factor(w_state, match_date)
        l_k = get_k_factor(l_state, match_date)
        
        w_k_list.append(w_k)
        l_k_list.append(l_k)
        
        # 3. Calculate expected outcomes (probabilities)
        # Expected score for Winner
        dr = l_elo_before - w_elo_before
        w_expected = 1.0 / (1.0 + 10.0 ** (dr / 400.0))
        l_expected = 1.0 - w_expected
        
        # Expected surface score for Winner
        dr_surf = l_surf_elo_before - w_surf_elo_before
        w_surf_expected = 1.0 / (1.0 + 10.0 ** (dr_surf / 400.0))
        l_surf_expected = 1.0 - w_surf_expected
        
        # 4. Update overall ELO
        w_state['elo'] = w_elo_before + w_k * (1.0 - w_expected)
        l_state['elo'] = l_elo_before + l_k * (0.0 - l_expected)
        
        # 5. Update surface-specific ELO
        s = str(surface).lower().strip()
        if s == 'hard':
            w_state['elo_hard'] = w_surf_elo_before + w_k * (1.0 - w_surf_expected)
            l_state['elo_hard'] = l_surf_elo_before + l_k * (0.0 - l_surf_expected)
        elif s == 'clay':
            w_state['elo_clay'] = w_surf_elo_before + w_k * (1.0 - w_surf_expected)
            l_state['elo_clay'] = l_surf_elo_before + l_k * (0.0 - l_surf_expected)
        elif s == 'grass':
            w_state['elo_grass'] = w_surf_elo_before + w_k * (1.0 - w_surf_expected)
            l_state['elo_grass'] = l_surf_elo_before + l_k * (0.0 - l_surf_expected)
            
        # 6. Update play statistics and returning counter
        if w_state['returning_matches_left'] > 0:
            w_state['returning_matches_left'] -= 1
        if l_state['returning_matches_left'] > 0:
            l_state['returning_matches_left'] -= 1
            
        w_state['matches'] += 1
        l_state['matches'] += 1
        
        w_state['last_match_date'] = match_date
        l_state['last_match_date'] = match_date
        
    # Assign pre-match ratings to dataframe
    df['w_elo_before'] = w_elo_before_list
    df['l_elo_before'] = l_elo_before_list
    df['w_surf_elo_before'] = w_surf_elo_before_list
    df['l_surf_elo_before'] = l_surf_elo_before_list
    df['w_k_factor'] = w_k_list
    df['l_k_factor'] = l_k_list
    
    return df, player_states

def build_symmetric_features(df):
    """
    Converts winner/loser records into symmetric rows with binary target (player_a_wins: 0 or 1).
    Player A is designated alphabetically to avoid data leakage and symmetric bias.
    """
    logger.info("Building symmetric pre-match features...")
    
    records = []
    
    for idx, row in df.iterrows():
        p1 = row['winner_name']
        p2 = row['loser_name']
        
        # Alphabetical sorting determines Player A vs Player B
        if p1 < p2:
            p_a, p_b = p1, p2
            p_a_wins = 1
            
            p_a_elo = row['w_elo_before']
            p_b_elo = row['l_elo_before']
            p_a_surf_elo = row['w_surf_elo_before']
            p_b_surf_elo = row['l_surf_elo_before']
            p_a_k = row['w_k_factor']
            p_b_k = row['l_k_factor']
            p_a_age = row.get('winner_age', np.nan)
            p_b_age = row.get('loser_age', np.nan)
            p_a_hand = row.get('winner_hand', 'R')
            p_b_hand = row.get('loser_hand', 'R')
        else:
            p_a, p_b = p2, p1
            p_a_wins = 0
            
            p_a_elo = row['l_elo_before']
            p_b_elo = row['w_elo_before']
            p_a_surf_elo = row['l_surf_elo_before']
            p_b_surf_elo = row['w_surf_elo_before']
            p_a_k = row['l_k_factor']
            p_b_k = row['w_k_factor']
            p_a_age = row.get('loser_age', np.nan)
            p_b_age = row.get('winner_age', np.nan)
            p_a_hand = row.get('loser_hand', 'R')
            p_b_hand = row.get('winner_hand', 'R')
            
        record = {
            'match_date': row['match_date'],
            'tourney_name': row['tourney_name'],
            'tourney_level': row['tourney_level'],
            'surface': row['surface'],
            'player_a': p_a,
            'player_b': p_b,
            'p_a_wins': p_a_wins,
            
            # Raw pre-match ELO
            'elo_a': p_a_elo,
            'elo_b': p_b_elo,
            'surf_elo_a': p_a_surf_elo,
            'surf_elo_b': p_b_surf_elo,
            
            # ELO Diffs
            'elo_diff': p_a_elo - p_b_elo,
            'surf_elo_diff': p_a_surf_elo - p_b_surf_elo,
            
            # Meta features
            'age_a': p_a_age,
            'age_b': p_b_age,
            'age_diff': (p_a_age - p_b_age) if not (np.isnan(p_a_age) or np.isnan(p_b_age)) else 0.0,
            
            'hand_a': p_a_hand,
            'hand_b': p_b_hand,
            'hand_l_r_matchup': 1 if (p_a_hand == 'L' and p_b_hand == 'R') else (-1 if (p_a_hand == 'R' and p_b_hand == 'L') else 0)
        }
        records.append(record)
        
    return pd.DataFrame(records)

def split_data_chronological(df_feat, val_year=2025, test_year=2026):
    """Splits data chronologically to strictly prevent future data leakage."""
    logger.info("Splitting data chronologically...")
    
    # Add a year column for split indexing
    df_feat['year'] = df_feat['match_date'].apply(lambda d: d.year)
    
    train_df = df_feat[df_feat['year'] < val_year].copy()
    val_df = df_feat[(df_feat['year'] == val_year)].copy()
    test_df = df_feat[df_feat['year'] >= test_year].copy()
    
    logger.info(f"Train size: {len(train_df)} (up to {val_year - 1})")
    logger.info(f"Val size: {len(val_df)} ({val_year})")
    logger.info(f"Test size: {len(test_df)} ({test_year}+)")
    
    return train_df, val_df, test_df
