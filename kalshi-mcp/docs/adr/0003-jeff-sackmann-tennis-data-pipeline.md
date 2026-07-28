# Jeff Sackmann Tennis Data Pipeline

To obtain high-quality, comprehensive historical tennis matches from 2000 to the present (including both ATP and Challenger Tour matches), the data pipeline will automatically download, cache, and process csv datasets directly from Jeff Sackmann's public GitHub repositories (`tennis_atp` and `tennis_challenger`). Using Challenger Tour data alongside ATP data is necessary to correctly calculate historical ELO ratings and avoid qualifier performance data leakage.
