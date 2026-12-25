"""Work out who was on each team on a date, using only a Snapshot."""

import pandas as pd

from model.as_of import Snapshot, season_of, season_start

TEN_DAY_CONTRACT = pd.Timedelta(days=10)

# The order events are applied when a player has several on one day. Games come first
# because trades and signings are normally announced for the games that follow them.
# Waivers come last because teams often sign a player and cut him the same day.
EVENT_ORDER = {
    "Inactive": 0,
    "Played": 0,
    "Trade": 1,
    "AwardOnWaivers": 2,
    "Signing": 3,
    "ContractConverted": 4,
    "Waive": 5,
}
GAME_KINDS = ["Inactive", "Played"]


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
    The signing day counts as the first of the ten.
    """
    moves = events[~events["kind"].isin(GAME_KINDS)].drop_duplicates("player_id", keep="last")
    ten_day = moves[moves["is_ten_day"]].set_index("player_id")["event_date"]
    lapse_date = ten_day.reindex(roster["player_id"]).set_axis(roster.index) + TEN_DAY_CONTRACT
    return (as_of_date >= lapse_date) & (roster["event_date"] < lapse_date)


def _roster_events(snapshot: Snapshot) -> pd.DataFrame:
    """Stack this season's games and transactions, oldest first."""
    columns = ["player_id", "team_id", "event_date", "kind", "is_ten_day", "waived_by"]
    played = snapshot.player_games.assign(kind="Played")
    inactive = snapshot.inactive_players.assign(kind="Inactive")
    games = pd.concat([played, inactive]).rename(columns={"game_date": "event_date"})
    games = games.assign(is_ten_day=False, waived_by=pd.NA).astype({"team_id": "Int64"})

    moves = snapshot.transactions.dropna(subset=["player_id"])
    moves = moves.rename(columns={"to_team_id": "team_id", "transaction_date": "event_date"})
    # Zero stands for "not waived", so that a later signing clears an earlier waiver.
    moves["waived_by"] = moves["from_team_id"].where(moves["kind"] == "Waive", 0)

    events = pd.concat([games[columns], moves[columns]], ignore_index=True)
    # Contracts end with the season, so older evidence is ignored.
    events = events[events["event_date"] >= season_start(season_of(snapshot.as_of_date))]
    events["order"] = events["kind"].map(EVENT_ORDER)
    events = events.sort_values(["event_date", "order"], kind="stable")

    # Teams sometimes leave a player on the inactive list for days after waiving him.
    waived_by = events.groupby("player_id")["waived_by"].ffill()
    stale = (events["kind"] == "Inactive") & (events["team_id"] == waived_by).fillna(False)
    return events[~stale]
