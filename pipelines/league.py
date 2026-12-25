"""Load the clean tables into the League object the model works from."""

import os

import pandas as pd
import psycopg

from model.as_of import League
from pipelines.clean import CLEAN_DIR


def read_table(name: str) -> pd.DataFrame:
    """Read one table from Postgres when DATABASE_URL is set, otherwise from its CSV file."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        text_ids = {"game_id": str, "deal_id": str}
        return pd.read_csv(CLEAN_DIR / f"{name}.csv", dtype=text_ids)
    with psycopg.connect(database_url) as connection:
        # Table names come from this file, never from user input.
        cursor = connection.execute(f"SELECT * FROM {name}")
        columns = [column.name for column in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=columns)


def load_league() -> League:
    """Load every table, with real dates and a game date on each player row."""
    games = read_table("games")
    games["game_date"] = pd.to_datetime(games["game_date"])
    transactions = read_table("transactions")
    transactions["transaction_date"] = pd.to_datetime(transactions["transaction_date"])
    nullable_ids = ["player_id", "from_team_id", "to_team_id"]
    transactions[nullable_ids] = transactions[nullable_ids].astype("Int64")

    game_dates = games[["game_id", "season", "season_type", "game_date"]]
    return League(
        games=games,
        player_games=read_table("player_games").merge(game_dates, on="game_id"),
        inactive_players=read_table("inactive_players").merge(game_dates, on="game_id"),
        transactions=transactions,
        positions=read_table("positions"),
    )
