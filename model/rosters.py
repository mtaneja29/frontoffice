"""Work out who was on each team on a date, using only a Snapshot."""

import pandas as pd

from model.as_of import Snapshot

TEN_DAY_CONTRACT = pd.Timedelta(days=10)

# The order events are applied when a player has several on one day. Games come first
# because trades and signings are normally announced for the games that follow them.
EVENT_ORDER = {
    "Game": 0,
    "Trade": 1,
    "Waive": 2,
    "AwardOnWaivers": 3,
    "Signing": 4,
    "ContractConverted": 5,
}


def roster_on(snapshot: Snapshot) -> pd.DataFrame:
    """Return player_id, team_id and the date each player was last known to be on that team.

    A player belongs to the team in the latest event about him: a game he played or was
    listed inactive for, or a trade, signing, claim or waiver.
    """
    events = _roster_events(snapshot)
    latest = events.drop_duplicates("player_id", keep="last")
    roster = latest[latest["team_id"].notna()]
    roster = roster[~_ten_day_lapsed(roster, events, snapshot.as_of_date)]
    roster = roster.rename(columns={"event_date": "last_seen"}).astype({"team_id": int})
    columns = ["player_id", "team_id", "last_seen"]
    return roster[columns].sort_values(["team_id", "player_id"], ignore_index=True)


def apply_deal(roster: pd.DataFrame, deal: pd.DataFrame) -> pd.DataFrame:
    """Return the roster after one trade. Raise if a player is not on the team sending him."""
    moves = deal.dropna(subset=["player_id"])
    current_team = roster.set_index("player_id")["team_id"]
    after = roster.set_index("player_id").copy()
    for move in moves.itertuples():
        if current_team.get(move.player_id) != move.from_team_id:
            raise ValueError(f"Player {move.player_id} is not on team {move.from_team_id}")
        after.loc[move.player_id, "team_id"] = int(move.to_team_id)
    return after.reset_index().sort_values(["team_id", "player_id"], ignore_index=True)


def _ten_day_lapsed(
    roster: pd.DataFrame, events: pd.DataFrame, as_of_date: pd.Timestamp
) -> pd.Series:
    """Mark players whose newest contract was a 10-day one that has run out.

    A player seen with the team after the ten days must have a new deal, so he is kept.
    """
    moves = events[events["kind"] != "Game"].drop_duplicates("player_id", keep="last")
    ten_day = moves[moves["is_ten_day"]].set_index("player_id")["event_date"]
    last_day = ten_day.reindex(roster["player_id"]).set_axis(roster.index) + TEN_DAY_CONTRACT
    return (as_of_date > last_day) & (roster["event_date"] <= last_day)


def _roster_events(snapshot: Snapshot) -> pd.DataFrame:
    """Stack this season's games and transactions, oldest first."""
    game_columns = ["player_id", "team_id", "game_date"]
    games = pd.concat(
        [snapshot.player_games[game_columns], snapshot.inactive_players[game_columns]]
    )
    games = games.rename(columns={"game_date": "event_date"})
    games = games.assign(kind="Game", is_ten_day=False)

    moves = snapshot.transactions.dropna(subset=["player_id"])
    moves = moves.rename(columns={"to_team_id": "team_id", "transaction_date": "event_date"})
    moves = moves[["player_id", "team_id", "event_date", "kind", "is_ten_day"]]

    events = pd.concat([games.astype({"team_id": "Int64"}), moves], ignore_index=True)
    events = events[events["event_date"] >= _offseason_start(snapshot.as_of_date)]
    events["order"] = events["kind"].map(EVENT_ORDER)
    return events.sort_values(["event_date", "order"], kind="stable")


def _offseason_start(date: pd.Timestamp) -> pd.Timestamp:
    """Return the 1 July before a date. Older evidence is ignored, as contracts end then."""
    year = date.year if date.month >= 7 else date.year - 1
    return pd.Timestamp(year=year, month=7, day=1)
