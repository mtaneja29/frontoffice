"""Choose the real trades to audit by written rules, using nothing about how the seasons ended."""

import json
import sys
from pathlib import Path

import pandas as pd

from model.as_of import League, Snapshot, as_of
from model.minutes import playing_time
from model.rosters import apply_deal, roster_on
from pipelines.features import TEST_SEASONS
from pipelines.league import load_league, read_table
from pipelines.roster_check import DEADLINES, LATER_DAYS

TRADES_FILE = Path("data/results/audited_trades.json")
WINDOW_DAYS = 30
TRADES_PER_SEASON = 3
MAX_FIRST_ROUND_PICKS = 1

RULES = [
    "The trade was made in the 30 days up to and including the 2024, 2025 or 2026 deadline.",
    "Exactly two teams took part, at least one player went each way, and the trade was not voided.",
    "The trade file lists at most one draft row, and no more than one first-round pick changed "
    "hands in the reported terms. A right to swap picks is not counted as a pick.",
    "Every traded player was on the team that sent him in that morning's rosters.",
    "In the next 14 days, each traded player's first game or inactive listing was with his new "
    "team, unless he had moved again, and each team had at least one new player listed.",
    "From the trades left, the three in each season that moved the most usual minutes. A player's "
    "usual minutes are his average over his last 10 games times the share of games he has played.",
]

# The trade file keeps deals that were cancelled afterwards.
VOIDED = {"2024038": "Voided two days later, after Mark Williams did not pass his physical."}

# The trade file never says how many picks a draft row covers, so the terms of every trade that
# ranked high enough were checked in at least two news or team reports. Each entry holds the number
# of first-round picks and the draft terms.
REPORTED_PICKS = {
    "2023024": (0, "Two second-round picks went to Washington."),
    "2023027": (3, "Three first-round picks went to Toronto."),
    "2023028": (1, "One protected first-round pick went to Charlotte."),
    "2023036": (0, "Two second-round picks went to Detroit."),
    "2024021": (0, "One second-round pick went to Utah."),
    "2024039": (0, "Three second-round picks and two first-round swap rights went to Atlanta."),
    "2024040": (0, "Three second-round picks went to the LA Clippers."),
    "2025019": (0, "No picks were included."),
    "2025022": (3, "Three first-round picks went to Memphis."),
    "2025026": (0, "One second-round pick went to the LA Clippers."),
    "2025040": (2, "Two first-round picks and a second-round pick went to the LA Clippers."),
    "2025042": (0, "Four second-round picks went to Chicago."),
}

# Every other team's place is its name without the last word.
PLACES = {
    "LA Clippers": "the LA Clippers",
    "Los Angeles Lakers": "the LA Lakers",
    "Portland Trail Blazers": "Portland",
}


def deals_before(transactions: pd.DataFrame, deadline: str) -> pd.DataFrame:
    """Return every trade row in the 30 days that end on the deadline."""
    last_day = pd.Timestamp(deadline)
    first_day = last_day - pd.Timedelta(days=WINDOW_DAYS - 1)
    in_window = transactions["transaction_date"].between(first_day, last_day)
    return transactions[(transactions["kind"] == "Trade") & in_window]


def is_two_team_swap(deal: pd.DataFrame) -> bool:
    """Say whether two teams took part and each of them sent a player."""
    teams = set(deal["from_team_id"]) | set(deal["to_team_id"])
    return len(teams) == 2 and deal.dropna(subset=["player_id"])["from_team_id"].nunique() == 2


def main_players(deal: pd.DataFrame, recent_minutes: pd.Series) -> list[int]:
    """Return the player from each team who played most when fit, the bigger of the two first.

    They only name the trade. Minutes when fit are used so that an injured star is not missed.
    """
    players = deal.dropna(subset=["player_id"])
    minutes = recent_minutes.reindex(players["player_id"]).fillna(0)
    by_team = minutes.groupby(players["from_team_id"].to_numpy())
    leaders = [side.idxmax() for _, side in by_team]
    return sorted(leaders, key=lambda player_id: minutes[player_id], reverse=True)


def sightings_after(league: League, deal: pd.DataFrame) -> pd.DataFrame:
    """Return each traded player's first game or inactive listing in the 14 days after the trade.

    The day itself is left out because many players are still listed with their old team.
    """
    trade_date = deal["transaction_date"].iloc[0]
    last_day = trade_date + pd.Timedelta(days=LATER_DAYS)
    listings = pd.concat([league.player_games, league.inactive_players])
    is_later = (listings["game_date"] > trade_date) & (listings["game_date"] <= last_day)
    listings = listings[is_later & listings["player_id"].isin(deal["player_id"].dropna())]
    first = listings.sort_values("game_date", kind="stable").drop_duplicates("player_id")
    return first[["player_id", "team_id", "game_date"]]


def moved_again(league: League, deal: pd.DataFrame, player_id: int, by: pd.Timestamp) -> bool:
    """Say whether a player had another transaction between this trade and a later date."""
    moves = league.transactions
    dates = moves["transaction_date"].between(deal["transaction_date"].iloc[0], by)
    is_other = moves["deal_id"] != deal["deal_id"].iloc[0]
    return bool((dates & is_other & (moves["player_id"] == player_id)).any())


def later_games_problem(
    league: League, deal: pd.DataFrame, names: pd.Series, places: pd.Series
) -> str | None:
    """Return why the next 14 days do not confirm the trade, or None if they do."""
    new_team = deal.dropna(subset=["player_id"]).set_index("player_id")["to_team_id"]
    teams_seen = set()
    for seen in sightings_after(league, deal).itertuples():
        if seen.team_id == new_team[seen.player_id]:
            teams_seen.add(seen.team_id)
        elif not moved_again(league, deal, seen.player_id, seen.game_date):
            return f"{names[seen.player_id]} was next listed with {places[seen.team_id]}."
    for team_id in sorted(set(new_team) - teams_seen):
        return f"No player going to {places[team_id]} was listed there in the next 14 days."
    return None


def first_problem(
    league: League, deal: pd.DataFrame, names: pd.Series, places: pd.Series
) -> str | None:
    """Return the first rule before the ranking that a two-team swap fails, or None."""
    deal_id = deal["deal_id"].iloc[0]
    if deal_id in VOIDED:
        return VOIDED[deal_id]
    if deal["is_superseded"].any():
        return "Reworked and listed again as a later trade."
    draft_rows = int(deal["player_id"].isna().sum())
    if draft_rows > 1:
        return f"The trade file lists {draft_rows} draft rows."
    first_round_picks, terms = REPORTED_PICKS.get(deal_id, (0, ""))
    if first_round_picks > MAX_FIRST_ROUND_PICKS:
        return terms
    try:
        apply_deal(roster_on(as_of(league, deal["transaction_date"].iloc[0])), deal)
    except ValueError:
        return "A traded player was not on the team that sent him that morning."
    return later_games_problem(league, deal, names, places)


def describe(deal: pd.DataFrame, season: int, snapshot: Snapshot) -> dict:
    """Return the facts kept for every deal, with the minutes known on the trade's morning."""
    players = deal.dropna(subset=["player_id"])
    playing = playing_time(snapshot)
    usual_minutes = playing["recent_minutes"] * playing["availability"]
    # A player who has not appeared this season has no usual minutes to move.
    moved = usual_minutes.reindex(players["player_id"]).fillna(0)
    return {
        "deal_id": deal["deal_id"].iloc[0],
        "season": season,
        "trade_date": f"{deal['transaction_date'].iloc[0]:%Y-%m-%d}",
        "player_ids": list(players["player_id"]),
        "main_players": main_players(deal, playing["recent_minutes"]),
        "minutes_moved": float(moved.sum()),
    }


def rank_by_minutes(deals: list[dict]) -> list[dict]:
    """Sort one season's deals so that the one moving the most usual minutes comes first."""
    return sorted(deals, key=lambda deal: deal["minutes_moved"], reverse=True)


def choose_season(
    league: League, season: int, names: pd.Series, places: pd.Series
) -> tuple[list[dict], list[dict], int]:
    """Return one season's chosen trades, the swaps left out, and how many deals were read."""
    passed, left_out = [], []
    deals = deals_before(league.transactions, DEADLINES[season]).groupby("deal_id")
    for _, deal in deals:
        if not is_two_team_swap(deal):
            continue
        snapshot = as_of(league, deal["transaction_date"].iloc[0])
        entry = describe(deal, season, snapshot)
        problem = first_problem(league, deal, names, places)
        if problem:
            left_out.append(entry | {"reason": problem})
        else:
            passed.append(entry)

    ranked = rank_by_minutes(passed)
    season_name = f"{season - 1}-{season % 100}"
    for rank, entry in enumerate(ranked, start=1):
        minutes = f"{entry['minutes_moved']:.1f} usual minutes a game"
        entry["reason"] = f"Ranked {rank} of {len(ranked)} in {season_name}, with {minutes} moved."
    left_out += ranked[TRADES_PER_SEASON:]
    return ranked[:TRADES_PER_SEASON], left_out, len(deals)


def main() -> None:
    """Choose the trades for every test season, save them and print them."""
    league = load_league()
    names = read_table("players").set_index("player_id")["name"]
    team_names = read_table("teams").set_index("team_id")["name"]
    places = team_names.map(lambda name: PLACES.get(name, name.rsplit(" ", 1)[0]))

    chosen, left_out, considered = [], [], 0
    for season in TEST_SEASONS:
        season_chosen, season_left_out, deals_read = choose_season(league, season, names, places)
        chosen += season_chosen
        left_out += season_left_out
        considered += deals_read
        print(f"{season}: {deals_read} trades, {len(season_chosen)} chosen")
    unchecked = [entry["deal_id"] for entry in chosen if entry["deal_id"] not in REPORTED_PICKS]
    if unchecked:
        raise SystemExit(f"Look up the draft picks in these trades first: {unchecked}")

    trades = [
        {
            "deal_id": entry["deal_id"],
            "season": entry["season"],
            "trade_date": entry["trade_date"],
            "title": " for ".join(names[entry["main_players"]]),
            "reason": entry["reason"],
            "minutes_moved": round(entry["minutes_moved"], 1),
        }
        for entry in chosen
    ]
    rejected = [
        {
            "deal_id": entry["deal_id"],
            "season": entry["season"],
            "trade_date": entry["trade_date"],
            "players": [names[player_id] for player_id in entry["player_ids"]],
            "reason": entry["reason"],
        }
        for entry in sorted(left_out, key=lambda entry: entry["deal_id"])
    ]
    saved = {"rules": RULES, "considered": considered, "trades": trades, "left_out": rejected}
    text = json.dumps(saved, indent=2, ensure_ascii=False)
    TRADES_FILE.write_text(text + "\n", encoding="utf-8")

    print(f"\nChosen, from {considered} trades")
    for trade in trades:
        when = f"{trade['deal_id']}  {trade['trade_date']}"
        print(f"  {when}  {trade['title']:<38}{trade['reason']}")
    print("\nTwo-team player swaps left out")
    for trade in rejected:
        print(f"  {trade['deal_id']}  {trade['trade_date']}  {', '.join(trade['players'])}")
        print(f"           {trade['reason']}")


if __name__ == "__main__":
    # The default Windows console encoding cannot print names such as Dončić.
    sys.stdout.reconfigure(encoding="utf-8")
    main()
