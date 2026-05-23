import json
import logging
import traceback
from src.scraper import get_mid_tournament_stats, get_mock_h2h_record

logger = logging.getLogger("tools.atp_dataset")

class ATPDataset:
    def __init__(self):
        logger.info("Initializing ATPDataset controller...")

    def get_player_stats(self, player_name: str, opponent_name: str = None) -> str:
        logger.info(f"ATPDataset get_player_stats with player={player_name}, opponent={opponent_name}")
        try:
            # 1. Lazily import the engines from our registry
            from src.engines import get_inference_engine, get_h2h_features
            inference_engine = get_inference_engine()
            df_features = get_h2h_features()

            # 2. Query Player State Profile from ELO engine
            player_data = inference_engine.get_player_data(player_name)
            clean_p_name = str(player_name).strip().title()
            exists_in_dataset = clean_p_name in inference_engine.player_states
            
            player_profile = {
                'exists_in_dataset': exists_in_dataset,
                'overall_elo': player_data.get('elo', 1500.0),
                'elo_hard': player_data.get('elo_hard', 1500.0),
                'elo_clay': player_data.get('elo_clay', 1500.0),
                'elo_grass': player_data.get('elo_grass', 1500.0),
                'matches': player_data.get('matches', 0),
                'last_match_date': str(player_data.get('last_match_date')) if player_data.get('last_match_date') else None,
                'hand': player_data.get('hand', 'R'),
                'age': player_data.get('age', 28.0),
                'dynamic_status': "Veteran (>100 matches)" if player_data.get('matches', 0) > 100 else ("Newcomer (<=30 matches)" if player_data.get('matches', 0) <= 30 else "Active Standard")
            }
            
            # 3. Query mid-tournament mock form stats
            form_stats = get_mid_tournament_stats(clean_p_name)
            form_stats['age'] = player_profile['age']
            form_stats['hand'] = player_profile['hand']
            
            # 4. Dynamic H2H calculations on processed features
            h2h = None
            if opponent_name:
                opp_clean = str(opponent_name).strip().title()
                
                if df_features is not None and not df_features.empty:
                    # Sort alphabetically to align with symmetric features schema
                    if clean_p_name < opp_clean:
                        sort_a, sort_b = clean_p_name, opp_clean
                        is_flipped = False
                    else:
                        sort_a, sort_b = opp_clean, clean_p_name
                        is_flipped = True
                        
                    # Query matches where these two players faced each other
                    df_matchup = df_features[(df_features['player_a'] == sort_a) & (df_features['player_b'] == sort_b)]
                    
                    if not df_matchup.empty:
                        total_matches = len(df_matchup)
                        sort_a_wins = int(df_matchup['p_a_wins'].sum())
                        sort_b_wins = total_matches - sort_a_wins
                        
                        if not is_flipped:
                            p_wins = sort_a_wins
                            opp_wins = sort_b_wins
                        else:
                            p_wins = sort_b_wins
                            opp_wins = sort_a_wins
                            
                        last_row = df_matchup.iloc[-1]
                        last_match_date = str(last_row['match_date'])
                        last_match_tourney = last_row.get('tourney_name', 'Unknown Tournament')
                        last_match_surf = last_row.get('surface', 'hard')
                        
                        if last_row['p_a_wins'] == 1:
                            last_winner = sort_a
                        else:
                            last_winner = sort_b
                            
                        h2h = {
                            'player_a': clean_p_name,
                            'player_b': opp_clean,
                            'player_a_wins': p_wins,
                            'player_b_wins': opp_wins,
                            'total_matches': total_matches,
                            'win_rate_a': p_wins / total_matches,
                            'last_match_winner': last_winner,
                            'last_match_date': last_match_date,
                            'last_match_tournament': last_match_tourney,
                            'last_match_surface': last_match_surf,
                            'summary': f"Head-to-head record is {p_wins}-{opp_wins} in favor of {'Player A' if p_wins > opp_wins else ('Player B' if opp_wins > p_wins else 'tied')}."
                        }
                    else:
                        h2h = {
                            'player_a': clean_p_name,
                            'player_b': opp_clean,
                            'player_a_wins': 0,
                            'player_b_wins': 0,
                            'total_matches': 0,
                            'summary': "First career head-to-head match."
                        }
                else:
                    # Fallback to mock H2H if df_features is not loaded
                    h2h = get_mock_h2h_record(clean_p_name, opp_clean)
                    
            result = {
                'player': clean_p_name,
                'player_profile': player_profile,
                'form_stats': form_stats,
                'head_to_head': h2h
            }
            return json.dumps(result, indent=2)
        except Exception as e:
            tb = traceback.format_exc()
            logger.error(f"Error executing get_player_stats: {e}\n{tb}")
            raise e
