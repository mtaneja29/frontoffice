"""Build the table every model learns from: what each lineup should produce, game by game."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from model.as_of import League, as_of
from model.player_value import STATS
from model.rosters import roster_on
from model.team_strength import lineup_minutes, player_pool, team_rates
from pipelines.clean import CLEAN_DIR
from pipelines.download import CURRENT_SEASON
from pipelines.league import load_league

FEATURES_FILE = CLEAN_DIR / "features.csv"
# The test seasons have a file of their own, so no development step can read them by accident.
TEST_FEATURES_FILE = CLEAN_DIR / "test_features.csv"
# The season being played is never used to fit or test the model, only to rate its teams.
CURRENT_FEATURES_FILE = CLEAN_DIR / "current_features.csv"
TRAIN_SEASONS = [2017, 2018, 2019, 2020, 2021]
VALIDATION_SEASON = 2022
CALIBRATION_SEASON = 2023
# Kept untouched until the model is frozen.
TEST_SEASONS = [2024, 2025, 2026]
# The first days have too few box scores to project any lineup.
FIRST_DAY = 10
BUBBLE_START = pd.Timestamp("2020-07-30")


def game_features(league: League, season: int) -> pd.DataFrame:
    """Return one row per game played in a regular season, using only what was known that morning.

    Each stat column is the home lineup's projected events per game minus the away lineup's.
    """
    games = league.games
    games = games[(games["season"] == season) & (games["season_type"] == "regular-season")]
    day = (games["game_date"] - games["game_date"].min()).dt.days
    games = games.assign(day=day, margin=games["home_points"] - games["away_points"])
    # The 2020 bubble was played at one neutral site, so home advantage did not apply.
    in_bubble = (games["season"] == 2020) & (games["game_date"] >= BUBBLE_START)
    is_played = games["home_points"].notna()
    games = games[(games["day"] >= FIRST_DAY) & ~in_bubble & is_played]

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
    """Read the saved table for the development seasons back with the right types."""
    return _read(FEATURES_FILE)


def read_test_features() -> pd.DataFrame:
    """Read the saved table for the test seasons. Only the final test and the audit use it."""
    return _read(TEST_FEATURES_FILE)


def read_current_features() -> pd.DataFrame:
    """Read the saved table for the season being played."""
    return _read(CURRENT_FEATURES_FILE)


def read_season_features(season: int) -> pd.DataFrame:
    """Return one season's rows, from whichever file holds that season."""
    if season == CURRENT_SEASON:
        games = read_current_features()
    else:
        games = read_test_features() if season in TEST_SEASONS else read_features()
    return games[games["season"] == season]


def save_current_features() -> None:
    """Build and save the table for the season being played."""
    season_features(CURRENT_SEASON).to_csv(CURRENT_FEATURES_FILE, index=False)


def _read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"game_id": str}, parse_dates=["game_date"])


def main() -> None:
    """Build and save the table for the development seasons, or for the test seasons."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="build the test seasons instead")
    is_test = parser.parse_args().test
    seasons = TEST_SEASONS if is_test else [*TRAIN_SEASONS, VALIDATION_SEASON, CALIBRATION_SEASON]
    with ProcessPoolExecutor(max_workers=4) as workers:
        features = pd.concat(workers.map(season_features, seasons))
    features.to_csv(TEST_FEATURES_FILE if is_test else FEATURES_FILE, index=False)
    print(f"{len(features):,} games")


if __name__ == "__main__":
    main()
