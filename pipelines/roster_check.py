"""Show both rosters around one real trade, or test the roster rule on every deadline."""

import argparse
import sys

import pandas as pd

from model.as_of import League, as_of
from model.rosters import apply_deal, roster_on
from pipelines.league import load_league, read_table

# Trade deadlines, keyed by the year the season ends.
DEADLINES = {
    2016: "2016-02-18",
    2017: "2017-02-23",
    2018: "2018-02-08",
    2019: "2019-02-07",
    2020: "2020-02-06",
    2021: "2021-03-25",
    2022: "2022-02-10",
    2023: "2023-02-09",
    2024: "2024-02-08",
    2025: "2025-02-06",
    2026: "2026-02-05",
}
LATER_DAYS = 14


def show_deal(league: League, deal_id: str) -> None:
    """Print each team's roster on the morning of the trade, and what the trade changed."""
    deal = league.transactions[league.transactions["deal_id"] == deal_id]
    if deal.empty:
        raise SystemExit(f"No trade has the id {deal_id}")
    deal_date = deal["transaction_date"].iloc[0]
    before = roster_on(as_of(league, deal_date))
    after = apply_deal(before, deal)
    names = read_table("players").set_index("player_id")["name"]
    team_names = read_table("teams").set_index("team_id")["name"]

    print(f"Trade {deal_id}, {deal_date:%d %B %Y}")
    for line in deal["description"]:
        print(f"  {line}")
    for team_id in sorted(set(deal["from_team_id"]) | set(deal["to_team_id"])):
        old = set(before.loc[before["team_id"] == team_id, "player_id"])
        new = set(after.loc[after["team_id"] == team_id, "player_id"])
        print(f"\n{team_names[team_id]}: {len(old)} players before, {len(new)} after")
        for label, players in [("OUT", old - new), ("IN", new - old), ("stay", old & new)]:
            print(f"  {label:>4}: {', '.join(sorted(names[list(players)])) or 'nobody'}")


def check_deadline(league: League, deadline: str) -> dict[str, int]:
    """Compare a deadline morning's rosters with who was on each team in the next two weeks.

    Players with any transaction in those two weeks are left out, as they may really differ.
    """
    start = pd.Timestamp(deadline)
    end = start + pd.Timedelta(days=LATER_DAYS)
    roster = roster_on(as_of(league, start))

    evidence = pd.concat([league.player_games, league.inactive_players])
    later = evidence[(evidence["game_date"] >= start) & (evidence["game_date"] < end)]
    first_later = later.sort_values("game_date").drop_duplicates("player_id")
    moves = league.transactions
    moved = moves[(moves["transaction_date"] >= start) & (moves["transaction_date"] < end)]
    moved_ids = moved["player_id"].dropna()

    compared = roster.merge(
        first_later[["player_id", "team_id"]],
        on="player_id",
        how="outer",
        suffixes=("_ours", "_real"),
    )
    left_out = compared["player_id"].isin(moved_ids)
    compared = compared[~left_out]
    missing = compared["team_id_ours"].isna()
    not_seen = compared["team_id_real"].isna()
    both = compared[~missing & ~not_seen]
    team_sizes = roster.groupby("team_id").size()
    return {
        "compared": len(both) + int(missing.sum()),
        "wrong_team": int((both["team_id_ours"] != both["team_id_real"]).sum()),
        "missing": int(missing.sum()),
        "not_seen": int(not_seen.sum()),
        "left_out": int(left_out.sum()),
        "smallest": int(team_sizes.min()),
        "largest": int(team_sizes.max()),
    }


if __name__ == "__main__":
    # The default Windows console encoding cannot print names such as Dončić.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deal", help="trade id, such as 2022093")
    chosen_deal = parser.parse_args().deal
    loaded = load_league()
    if chosen_deal:
        show_deal(loaded, chosen_deal)
    else:
        checks = {season: check_deadline(loaded, day) for season, day in DEADLINES.items()}
        table = pd.DataFrame.from_dict(checks, orient="index")
        print(table.to_string())
        print("\nAll deadlines:", table.drop(columns=["smallest", "largest"]).sum().to_dict())
