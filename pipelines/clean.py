"""Turn the raw source files into tidy tables, one CSV per table."""

import json
from pathlib import Path

import pandas as pd

from model.as_of import season_of
from pipelines.download import RAW_DIR, SEASON_FILES, SEASONS

CLEAN_DIR = Path("data/clean")

GAME_TYPES = ["regular-season", "nba-cup", "play-in", "playoffs"]
BOX_SCORE = ["fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb"]
BOX_SCORE += ["ast", "stl", "blk", "tov", "pf", "pts"]
EAST = ["ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DET", "IND", "MIA", "MIL", "NYK", "ORL"]
EAST += ["PHI", "TOR", "WAS"]
POSITION_LETTER = {"guard": "G", "forward": "F", "center": "C"}
SUPERSEDED_WITHIN_DAYS = 10
# The trade file keeps deals that were cancelled afterwards.
VOIDED_DEALS = {"2024038": "Voided two days later, after Mark Williams did not pass his physical."}


def read_seasons(release: str) -> pd.DataFrame:
    """Stack one release's season files into a single table."""
    paths = [RAW_DIR / SEASON_FILES[release].format(season=season) for season in SEASONS]
    # Game ids start with zeros, so they must stay text.
    return pd.concat(
        [pd.read_csv(path, dtype={"game_id": str}) for path in paths], ignore_index=True
    )


def clean_games(schedules: pd.DataFrame) -> pd.DataFrame:
    """Keep games that count, with one row per game. Games still to come have no score."""
    games = schedules[schedules["season_type"].isin(GAME_TYPES)]
    games = games.rename(columns={"home_pts": "home_points", "away_pts": "away_points"})
    columns = ["game_id", "season", "season_type", "game_date"]
    columns += ["home_team_id", "away_team_id", "home_points", "away_points"]
    scores = {"home_points": "Int64", "away_points": "Int64"}
    return games[columns].astype(scores).sort_values(["game_date", "game_id"])


def clean_teams(schedules: pd.DataFrame) -> pd.DataFrame:
    """List the 30 teams under their current names."""
    games = schedules[schedules["season_type"] == "regular-season"].sort_values("game_date")
    teams = games.drop_duplicates("home_team_id", keep="last")
    teams = teams[["home_team_id", "home_team_abbreviation", "home_team_name"]]
    teams.columns = ["team_id", "abbreviation", "name"]
    teams["conference"] = teams["abbreviation"].isin(EAST).map({True: "East", False: "West"})
    return teams.sort_values("team_id")


def clean_player_games(player_logs: pd.DataFrame) -> pd.DataFrame:
    """Keep one box-score row per player per game played."""
    player_games = player_logs.rename(columns={"min": "minutes"})
    columns = ["game_id", "player_id", "team_id", "minutes", *BOX_SCORE]
    return player_games[columns].sort_values(["game_id", "team_id", "player_id"])


def clean_inactive_players(game_rosters: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """List who was on a team but inactive for each game.

    The source calls these files game rosters, but they hold only the inactive list:
    across 101,335 rows, only one player also has a box score for the same game.
    """
    inactive = game_rosters[game_rosters["game_id"].isin(games["game_id"])]
    return inactive[["game_id", "player_id", "team_id"]].sort_values(["game_id", "player_id"])


def read_movements() -> pd.DataFrame:
    """Load NBA.com's transaction feed as it was downloaded."""
    text = (RAW_DIR / "NBA_Player_Movement.json").read_text(encoding="utf-8")
    return pd.DataFrame(json.loads(text)["NBA_Player_Movement"]["rows"])


def clean_transactions(movements: pd.DataFrame) -> pd.DataFrame:
    """Give every signing, waiver, claim and trade a sender and a receiver."""
    kind = movements["Transaction_Type"]
    team_id = movements["TEAM_ID"].astype("Int64")
    transactions = pd.DataFrame(
        {
            "transaction_date": movements["TRANSACTION_DATE"].str[:10],
            "kind": kind,
            # Rows without a player are draft picks or cash. The feed never says which.
            "player_id": movements["PLAYER_ID"].astype("Int64").replace(0, pd.NA),
            "from_team_id": team_id.where(kind == "Waive").fillna(
                movements["Additional_Sort"].astype("Int64").where(kind == "Trade")
            ),
            "to_team_id": team_id.where(kind != "Waive"),
            "deal_id": movements["GroupSort"].str.removeprefix("Trade ").where(kind == "Trade"),
            "is_ten_day": movements["TRANSACTION_DESCRIPTION"].str.contains("10-Day Contract"),
            "description": movements["TRANSACTION_DESCRIPTION"],
        }
    )
    transactions["is_superseded"] = find_superseded(transactions)
    transactions = transactions.sort_values(
        ["transaction_date", "deal_id", "description"], ignore_index=True
    )
    transactions.insert(0, "transaction_id", transactions.index + 1)
    return transactions


def find_superseded(transactions: pd.DataFrame) -> pd.Series:
    """Mark deals that were voided or reworked and then listed again.

    A player cannot leave the same team twice in a few days, so the earlier deal is marked.
    The mark relies on later news, so it is only for choosing which trades to study. Rosters
    and ratings must not use it.
    """
    trades = transactions[transactions["kind"] == "Trade"].dropna(subset=["player_id"])
    trades = trades.sort_values(["transaction_date", "deal_id"])
    departures = trades.groupby(["player_id", "from_team_id"])
    dates = pd.to_datetime(trades["transaction_date"])
    next_date = pd.to_datetime(departures["transaction_date"].shift(-1))
    next_deal = departures["deal_id"].shift(-1)
    listed_again = (next_date - dates).dt.days.le(SUPERSEDED_WITHIN_DAYS)
    listed_again &= next_deal.notna() & (next_deal != trades["deal_id"])
    marked = [*trades.loc[listed_again, "deal_id"], *VOIDED_DEALS]
    return transactions["deal_id"].isin(marked)


def clean_players(
    player_logs: pd.DataFrame,
    rosters: pd.DataFrame,
    game_rosters: pd.DataFrame,
    movements: pd.DataFrame,
) -> pd.DataFrame:
    """List every player any other table refers to, using the best-written name available."""
    inactive_names = game_rosters["first_name"].fillna("") + " " + game_rosters["last_name"]
    slug_names = movements["PLAYER_SLUG"].str.replace("-", " ").str.title()
    sources = [
        (player_logs["player_id"], player_logs["player_name"]),
        (rosters["player_id"], rosters["player"]),
        (game_rosters["player_id"], inactive_names.str.strip()),
        (movements["PLAYER_ID"].astype(int), slug_names),
    ]
    named = pd.concat([pd.DataFrame({"player_id": ids, "name": names}) for ids, names in sources])
    named = named[named["player_id"] != 0]
    return named.drop_duplicates("player_id").sort_values("player_id")


def clean_positions(rosters: pd.DataFrame, movements: pd.DataFrame) -> pd.DataFrame:
    """List each player's position by season, such as G or F-C.

    The roster files' team is where a player finished the season, so it is never used.
    """
    columns = ["player_id", "season", "position"]
    listed = rosters[columns].dropna()
    # Players who left before a season ended are missing there but described in transactions.
    word = movements["TRANSACTION_DESCRIPTION"].str.extract(r"\b(guard|forward|center)\b")[0]
    dates = pd.to_datetime(movements["TRANSACTION_DATE"])
    described = pd.DataFrame(
        {
            "player_id": movements["PLAYER_ID"].astype(int),
            "season": dates.map(season_of),
            "position": word.map(POSITION_LETTER),
        }
    ).dropna()
    positions = pd.concat([listed, described]).drop_duplicates(["player_id", "season"])
    return positions.sort_values(["player_id", "season"])


def check_scores(player_games: pd.DataFrame, team_logs: pd.DataFrame) -> None:
    """Stop if the players' points do not add up to their team's score."""
    from_players = player_games.groupby(["game_id", "team_id"])["pts"].sum()
    from_teams = team_logs.set_index(["game_id", "team_id"])["pts"]
    if not from_players.sort_index().equals(from_teams.sort_index()):
        raise ValueError("Player points do not add up to the team scores")


def build_tables() -> dict[str, pd.DataFrame]:
    """Build every clean table, keyed by table name."""
    schedules = read_seasons("nba_stats_schedules")
    player_logs = read_seasons("nba_stats_player_game_logs")
    rosters = read_seasons("nba_stats_rosters")
    game_rosters = read_seasons("nba_stats_game_rosters")
    movements = read_movements()

    games = clean_games(schedules)
    player_games = clean_player_games(player_logs)
    check_scores(player_games, read_seasons("nba_stats_team_game_logs"))
    inactive = clean_inactive_players(game_rosters, games)

    return {
        "teams": clean_teams(schedules),
        "players": clean_players(player_logs, rosters, game_rosters, movements),
        "positions": clean_positions(rosters, movements),
        "games": games,
        "player_games": player_games,
        "inactive_players": inactive,
        "transactions": clean_transactions(movements),
    }


def main() -> None:
    """Build and save every clean table."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    for name, table in build_tables().items():
        table.to_csv(CLEAN_DIR / f"{name}.csv", index=False)
        print(f"{name}: {len(table):,} rows")


if __name__ == "__main__":
    main()
