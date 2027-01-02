"""Bring the Players page and the Trade lab up to date: download, clean, check and save.

The audits and the model report stay as they are. Look at the changed files and the printed
roster differences before publishing.
"""

import argparse

import pandas as pd

from model.as_of import League, as_of
from model.rosters import roster_on
from pipelines import clean
from pipelines.download import CURRENT_SEASON, RAW_DIR, SEASON_FILES, download_all
from pipelines.features import save_current_features
from pipelines.league import load_league, read_table
from pipelines.league_day import latest_morning, save_league


def roster_differences(roster: pd.DataFrame, listed: pd.DataFrame) -> pd.DataFrame:
    """Return the players whose team is not the one in the source's own season roster."""
    both = roster.merge(listed, on="player_id", how="outer", suffixes=("_ours", "_listed"))
    return both[both["team_id_ours"] != both["team_id_listed"]]


def print_roster_differences(league: League, date: str | pd.Timestamp) -> None:
    """List every player to look up by hand. The source's list is as of the download."""
    rosters_file = SEASON_FILES["nba_stats_rosters"].format(season=CURRENT_SEASON)
    listed = pd.read_csv(RAW_DIR / rosters_file)[["player_id", "team_id"]]
    roster = roster_on(as_of(league, date))[["player_id", "team_id"]]
    different = roster_differences(roster, listed)
    names = read_table("players").set_index("player_id")["name"]
    teams = read_table("teams").set_index("team_id")["abbreviation"]
    print(f"{len(roster)} players on our rosters, {len(different)} differ from the source's list:")
    for player in different.itertuples():
        ours, theirs = teams.get(player.team_id_ours), teams.get(player.team_id_listed)
        print(f"  {names[player.player_id]}: ours {ours}, listed {theirs}")


def main() -> None:
    """Run every step in order. A failed check stops it before the site's files change."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="a morning such as 2027-01-01, instead of the latest one")
    date = parser.parse_args().date

    download_all(refresh=True)
    clean.main()
    save_current_features()
    league = load_league()
    save_league(league, date)
    print_roster_differences(league, date or latest_morning(league))


if __name__ == "__main__":
    main()
