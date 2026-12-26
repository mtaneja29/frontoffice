"""Trade search tests, including a check of the solver against every possible trade."""

from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from model.prices import tier_prices
from model.trade_search import (
    MINUTES_ALLOWANCE,
    Trade,
    TradeMarket,
    prices_match,
    rank_trades,
    search_by_integer_program,
    search_greedily,
    search_randomly,
)


def small_market(seed: int = 0) -> TradeMarket:
    """Three teams of nine: strong, average and weak, so useful trades exist."""
    rng = np.random.default_rng(seed)
    count = 9
    players = pd.DataFrame(
        {
            "team_id": np.repeat([1, 2, 3], count),
            "recent_minutes": np.tile(np.linspace(36, 23, count), 3)
            + rng.uniform(-3, 3, 3 * count),
            "availability": rng.uniform(0.9, 1, 3 * count),
            "value": np.repeat([16.0, 13.0, 9.0], count) + rng.normal(0, 2, 3 * count),
            "price": rng.choice([4, 10, 20], 3 * count),
            "second_price": rng.choice([10, 20], 3 * count),
            "played_lately": True,
        },
        index=range(100, 100 + 3 * count),
    )
    return TradeMarket(players, replacement=6.0)


def every_trade(market: TradeMarket, team_id: int) -> list[Trade]:
    trades = []
    for partner in market.rosters:
        if partner == team_id:
            continue
        for size in (1, 2, 3):
            for sends in combinations(market.tradable(team_id), size):
                for gets in combinations(market.tradable(partner), size):
                    trades.append(Trade(partner, sends, gets))
    return trades


def test_players_out_for_long_are_never_offered():
    players = small_market().players
    # Team 1's best starter is kept anyway, so eight are left. Hurting one of them leaves seven.
    hurt = small_market().tradable(1)[0]
    market = TradeMarket(players.assign(played_lately=players.index != hurt), replacement=6.0)
    assert hurt not in market.tradable(1)
    assert len(market.tradable(1)) == 7


@pytest.mark.parametrize(("seed", "team_id"), [(0, 1), (0, 2)])
def test_solver_finds_the_best_of_all_possible_trades(seed, team_id):
    market = small_market(seed)
    best_of_all = rank_trades(market, team_id, every_trade(market, team_id))[0]
    found = rank_trades(market, team_id, search_by_integer_program(market, team_id))[0]
    assert best_of_all[1] > 0
    assert found[1] == pytest.approx(best_of_all[1], abs=0.001)


def test_solver_finds_nothing_when_nothing_helps():
    market = small_market(1)
    assert rank_trades(market, 1, every_trade(market, 1)) == []
    assert rank_trades(market, 1, search_by_integer_program(market, 1)) == []


def test_every_ranked_trade_follows_the_rules():
    market = small_market(0)
    trades = search_by_integer_program(market, 1) + search_greedily(market, 1)
    trades += search_randomly(market, 1, tries=500, seed=1)
    usual = market.players["usual"]
    ranked = rank_trades(market, 1, trades)
    assert ranked
    for trade, gain in ranked:
        sends, gets = list(trade.sends), list(trade.gets)
        assert 1 <= len(sends) == len(gets) <= 3
        assert market.kept[1] not in sends and market.kept[trade.partner_id] not in gets
        assert abs(usual[sends].sum() - usual[gets].sum()) <= MINUTES_ALLOWANCE
        for prices in (market.players["price"], market.players["second_price"]):
            assert prices[gets].sum() <= 1.25 * prices[sends].sum() + 1
            assert prices[sends].sum() <= 1.25 * prices[gets].sum() + 1
        assert gain > 0 and market.gains(1, trade)[1] >= 0


def test_solver_itself_follows_every_rule():
    market = small_market(0)
    trades = search_by_integer_program(market, 1)
    assert trades
    for trade in trades:
        assert 1 <= len(trade.sends) == len(trade.gets) <= 3
        assert market.is_allowed(trade)


def test_the_same_search_twice_gives_the_same_trades():
    market = small_market(2)
    assert search_by_integer_program(market, 2) == search_by_integer_program(market, 2)


def test_strength_by_hand():
    players = pd.DataFrame(
        {
            "team_id": 1,
            "recent_minutes": 30.0,
            "availability": 1.0,
            "value": [20.0] * 5 + [10.0] * 5,
            "price": 1,
            "second_price": 1,
            "played_lately": True,
        },
        index=range(10),
    )
    # Ten players at 24 minutes each: (5*24*20 + 5*24*10) / 48 = 75.
    assert TradeMarket(players, replacement=0.0).strength[1] == pytest.approx(75)


def test_price_rule_at_its_edge():
    # Sending 20 allows 25 + 1 back.
    assert prices_match(sent=20, got=26)
    assert not prices_match(sent=20, got=27)


def test_prices_follow_the_ranking():
    minutes = pd.Series(np.arange(400, 0, -1.0), index=range(400))
    prices = tier_prices(minutes)
    # The tiers end at places 30, 60, 120, 210 and 330.
    edges = [0, 29, 30, 59, 60, 119, 120, 209, 210, 329, 330, 399]
    assert prices[edges].tolist() == [40, 40, 30, 30, 20, 20, 10, 10, 4, 4, 1, 1]
