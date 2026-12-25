"""Build the table every model learns from: what each lineup should produce, game by game."""

from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from model.as_of import League, as_of
from model.player_value import STATS
from model.rosters import roster_on
from model.team_strength import lineup_minutes, player_pool, team_rates
from pipelines.clean import CLEAN_DIR
from pipelines.league import load_league

FEATURES_FILE = CLEAN_DIR / "features.csv"
TRAIN_SEASONS = [2017, 2018, 2019, 2020, 2021]
VALIDATION_SEASON = 2022
CALIBRATION_SEASON = 2023
# Kept untouched until the model is frozen.
TEST_SEASONS = [2024, 2025, 2026]
# The first days have too few box scores to project any lineup.
FIRST_DAY = 10
BUBBLE_START = pd.Timestamp("2020-07-30")


def game_features(league: League, season: int) -> pd.DataFrame:
    """Return one row per regular-season game, using only what was known that morning.

    Each stat column is the home lineup's projected events per game minus the away lineup's.
    """
    games = league.games
    games = games[(games["season"] == season) & (games["season_type"] == "regular-season")]
    day = (games["game_date"] - games["game_date"].min()).dt.days
    games = games.assign(day=day, margin=games["home_points"] - games["away_points"])
    # The 2020 bubble was played at one neutral site, so home advantage did not apply.
    in_bubble = (games["season"] == 2020) & (games["game_date"] >= BUBBLE_START)
    games = games[(games["day"] >= FIRST_DAY) & ~in_bubble]

    gaps = []
    for game_date, on_date in games.groupby("game_date"):
        snapshot = as_of(league, game_date)
        pool = player_pool(snapshot)
        rosters = roster_on(snapshot).groupby("team_id")["player_id"].apply(list)
        teams = pd.concat([on_date["home_team_id"], on_date["away_team_id"]])
        rates = {team: team_rates(pool, lineup_minutes(pool, rosters[team])) for team in teams}
        for game in on_date.itertuples():
            gap = rates[game.home_team_id] - rates[game.away_team_id]
            gaps.append(gap.rename(game.Index))
    columns = ["game_id", "season", "game_date", "day", "home_team_id", "away_team_id", "margin"]
    table = games[columns].join(pd.DataFrame(gaps)[STATS])
    return table.sort_values(["game_date", "game_id"], ignore_index=True)


def season_features(season: int) -> pd.DataFrame:
    """Load the league and build one season, so seasons can run side by side."""
    return game_features(load_league(), season)


def read_features() -> pd.DataFrame:
    """Read the saved table back with the right types."""
    return pd.read_csv(FEATURES_FILE, dtype={"game_id": str}, parse_dates=["game_date"])


if __name__ == "__main__":
    seasons = [*TRAIN_SEASONS, VALIDATION_SEASON, CALIBRATION_SEASON]
    with ProcessPoolExecutor(max_workers=4) as workers:
        features = pd.concat(workers.map(season_features, seasons))
    features.to_csv(FEATURES_FILE, index=False)
    print(f"{len(features):,} games")
