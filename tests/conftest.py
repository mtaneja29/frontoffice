"""A tiny made-up league, small enough to work out every answer by hand."""

import pandas as pd
import pytest

from model.as_of import League

HAWKS, BULLS = 1, 2
ANN, BEN, CAM, DEE = 101, 102, 103, 104

GAMES = [
    # game_id, season, type, date, home, away, home points, away points
    ("g1", 2023, "regular-season", "2023-01-02", HAWKS, BULLS, 100, 90),
    ("g2", 2023, "regular-season", "2023-01-10", BULLS, HAWKS, 95, 99),
    ("g3", 2023, "regular-season", "2023-01-20", HAWKS, BULLS, 88, 101),
    ("g4", 2023, "playoffs", "2023-04-20", BULLS, HAWKS, 120, 110),
    ("g5", 2024, "regular-season", "2023-11-01", HAWKS, BULLS, 105, 104),
]
PLAYED = [
    # game_id, player, team, points
    ("g1", ANN, HAWKS, 30),
    ("g1", BEN, BULLS, 20),
    ("g2", ANN, HAWKS, 25),
    ("g2", BEN, BULLS, 22),
    ("g2", DEE, BULLS, 4),
    ("g3", BEN, HAWKS, 18),
    ("g3", ANN, BULLS, 27),
]
INACTIVE = [("g1", CAM, HAWKS), ("g2", CAM, HAWKS)]
TRANSACTIONS = [
    # date, kind, player, from, to, deal, 10-day
    ("2023-01-05", "Signing", DEE, None, BULLS, None, True),
    ("2023-01-15", "Trade", ANN, HAWKS, BULLS, "d1", False),
    ("2023-01-15", "Trade", BEN, BULLS, HAWKS, "d1", False),
    ("2023-01-15", "Trade", None, BULLS, HAWKS, "d1", False),
    ("2023-01-18", "Waive", CAM, HAWKS, None, None, False),
]
EMPTY_STATS = ["fgm", "fga", "fg3m", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"]


@pytest.fixture
def league() -> League:
    """Build the league fresh for each test, so a test can change it safely."""
    games = pd.DataFrame(
        GAMES,
        columns=["game_id", "season", "season_type", "game_date", "home_team_id"]
        + ["away_team_id", "home_points", "away_points"],
    )
    games["game_date"] = pd.to_datetime(games["game_date"])
    dates = games[["game_id", "game_date"]]
    transactions = pd.DataFrame(
        TRANSACTIONS,
        columns=["transaction_date", "kind", "player_id", "from_team_id", "to_team_id"]
        + ["deal_id", "is_ten_day"],
    )
    transactions["is_superseded"] = False
    transactions["transaction_date"] = pd.to_datetime(transactions["transaction_date"])
    nullable_ids = ["player_id", "from_team_id", "to_team_id"]
    transactions[nullable_ids] = transactions[nullable_ids].astype("Int64")
    played = pd.DataFrame(PLAYED, columns=["game_id", "player_id", "team_id", "pts"])
    # Points come from free throws and every six points mean ten minutes, so that rates differ
    # between players and Dee counts as a bench player.
    played = played.assign(minutes=played["pts"] * 10 / 6, ftm=played["pts"], fta=played["pts"])
    played[EMPTY_STATS] = 0
    inactive = pd.DataFrame(INACTIVE, columns=["game_id", "player_id", "team_id"])
    return League(
        games=games,
        player_games=played.merge(dates, on="game_id").assign(season=2023),
        inactive_players=inactive.merge(dates, on="game_id").assign(season=2023),
        transactions=transactions,
        positions=pd.DataFrame(
            {
                "player_id": [ANN, ANN, BEN],
                "season": [2022, 2024, 2023],
                "position": ["G", "F", "C"],
            }
        ),
    )
