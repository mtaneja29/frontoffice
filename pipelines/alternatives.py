"""Find the trades each team could have made instead, by three different searches."""

from dataclasses import dataclass

import pandas as pd

from model.as_of import Snapshot, season_of
from model.player_value import GAME_SCORE_WEIGHTS, STATS, count_events
from model.prices import tier_prices
from model.team_strength import MarginModel, PlayerPool
from model.trade_search import (
    Trade,
    TradeMarket,
    rank_trades,
    search_by_integer_program,
    search_greedily,
    search_randomly,
)

# Without injury news, a player absent for this long is assumed to be hurt and is not offered.
LONG_ABSENCE = pd.Timedelta(days=30)
RANDOM_TRIES = 10_000
RANDOM_SEED = 1


@dataclass(frozen=True)
class SearchResult:
    """The best trades found for one team, and how each search did."""

    finalists: list[Trade]
    best_gain: dict[str, float]


def trade_market(
    snapshot: Snapshot, pool: PlayerPool, roster: pd.DataFrame, model: MarginModel
) -> TradeMarket:
    """Put every rostered player who has appeared this season on the market."""
    weights = pd.Series(model.weights)[STATS]
    players = pool.playing_time.join(roster.set_index("player_id")["team_id"], how="inner")
    last_played = snapshot.player_games.groupby("player_id")["game_date"].max()
    players = players.assign(
        played_lately=last_played[players.index] > snapshot.as_of_date - LONG_ABSENCE,
        value=pool.rates @ weights,
        price=tier_prices(players["recent_minutes"]),
        second_price=tier_prices(last_season_totals(snapshot, players.index)),
    )
    return TradeMarket(players, float(pool.replacement @ weights))


def last_season_totals(snapshot: Snapshot, player_ids: pd.Index) -> pd.Series:
    """Return each player's total Game Score last season. Newcomers rank below everyone."""
    games = snapshot.player_games
    last = games[games["season"] == season_of(snapshot.as_of_date) - 1]
    scores = (count_events(last) * pd.Series(GAME_SCORE_WEIGHTS)).sum(axis=1)
    totals = scores.groupby(last["player_id"]).sum()
    return totals.reindex(player_ids, fill_value=float("-inf"))


def find_alternatives(market: TradeMarket, team_id: int, finalists: int) -> SearchResult:
    """Run the integer program and both baselines, and keep the best few trades of all."""
    searches = {
        "integer_program": search_by_integer_program(market, team_id),
        "greedy": search_greedily(market, team_id),
        "random": search_randomly(market, team_id, RANDOM_TRIES, RANDOM_SEED),
    }
    ranked = {name: rank_trades(market, team_id, trades) for name, trades in searches.items()}
    best_gain = {name: found[0][1] if found else 0.0 for name, found in ranked.items()}
    together = sorted((one for found in ranked.values() for one in found), key=lambda one: -one[1])
    distinct = list(dict.fromkeys(_tidy(trade) for trade, _ in together))
    return SearchResult(distinct[:finalists], best_gain)


def _tidy(trade: Trade) -> Trade:
    """Sort the players, so that the same trade from two searches counts once."""
    return Trade(trade.partner_id, tuple(sorted(trade.sends)), tuple(sorted(trade.gets)))
