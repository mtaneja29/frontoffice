"""Search for trades that strengthen one team without weakening its partner.

Uses OR-Tools, so this module runs offline only. The live simulator must not import it.
"""

from dataclasses import dataclass
from itertools import product

import numpy as np
import pandas as pd
from ortools.sat.python import cp_model

from model.minutes import TEAM_MINUTES, project_minutes

MAX_PLAYERS_SENT = 3
# Prices are made up, so a trade must balance under two different price lists. That way it
# cannot depend on a quirk of either.
PRICE_LISTS = ["price", "second_price"]
# Neither side may take back more than 125% of the price it sends, plus one.
PRICE_MATCH_PERCENT = 125
PRICE_ALLOWANCE = 1
# Each side must get back almost the playing time it sends. Otherwise a team gains on paper
# just by sending regulars away, because their minutes go to its stars.
MINUTES_ALLOWANCE = 3
STARTER_MINUTES = 20
# The solver only works with whole numbers, so values keep three decimals.
SOLVER_SCALE = 1000
# The solver's estimate for the partner is slightly off when minute caps bind, so it may look
# just below zero. rank_trades then applies the exact rule.
PARTNER_SLACK = 0.02


@dataclass(frozen=True)
class Trade:
    """The players one team sends to a partner, and the players it gets back."""

    partner_id: int
    sends: tuple[int, ...]
    gets: tuple[int, ...]


class TradeMarket:
    """Every team's players on one date, with what a trade would do to both sides.

    players needs team_id, recent_minutes, availability, value (points per 48 minutes),
    played_lately and both price lists, indexed by player_id.
    """

    def __init__(self, players: pd.DataFrame, replacement: float):
        usual = players["recent_minutes"] * players["availability"]
        self.players = players.assign(usual=usual)
        self.replacement = replacement
        # The searches score tens of thousands of rosters, and plain arrays are far faster.
        self._row = {player: row for row, player in enumerate(players.index)}
        self._recent = players["recent_minutes"].to_numpy()
        self._availability = players["availability"].to_numpy()
        self._value = players["value"].to_numpy()
        self._played_lately = players["played_lately"].to_dict()
        self._rules = {rule: self.players[rule].to_dict() for rule in [*PRICE_LISTS, "usual"]}
        self.rosters = {
            int(team_id): list(members.index) for team_id, members in players.groupby("team_id")
        }
        self.strength = {team_id: self.points(ids) for team_id, ids in self.rosters.items()}
        self.team_minutes = usual.groupby(players["team_id"]).sum().to_dict()
        self.kept = {team_id: self._best_starter(team_id) for team_id in self.rosters}

    def points(self, player_ids: list[int]) -> float:
        """Return a roster's strength in points per game, using the audit's minutes rule."""
        rows = [self._row[player] for player in player_ids]
        minutes = project_minutes(self._recent[rows], self._availability[rows])
        open_minutes = TEAM_MINUTES - minutes.sum()
        return float(minutes @ self._value[rows] + open_minutes * self.replacement) / 48

    def gains(self, team_id: int, trade: Trade) -> tuple[float, float]:
        """Return the change in strength for the team and for its partner."""
        sends, gets = set(trade.sends), set(trade.gets)
        team = [p for p in self.rosters[team_id] if p not in sends] + list(trade.gets)
        partner = [p for p in self.rosters[trade.partner_id] if p not in gets]
        partner += list(trade.sends)
        return (
            self.points(team) - self.strength[team_id],
            self.points(partner) - self.strength[trade.partner_id],
        )

    def is_allowed(self, trade: Trade) -> bool:
        """Check the price and playing-time rules."""
        sent, got = (
            {
                rule: sum(values[player] for player in players)
                for rule, values in self._rules.items()
            }
            for players in (trade.sends, trade.gets)
        )
        balanced = all(
            prices_match(sent[prices], got[prices]) and prices_match(got[prices], sent[prices])
            for prices in PRICE_LISTS
        )
        return balanced and abs(sent["usual"] - got["usual"]) <= MINUTES_ALLOWANCE

    def tradable(self, team_id: int) -> list[int]:
        """Return the players a team may send: all who played lately but its best starter."""
        return [
            player
            for player in self.rosters[team_id]
            if self._played_lately[player] and player != self.kept[team_id]
        ]

    def worth(self, player_id: int, team_id: int) -> float:
        """Return what a player adds to a team, compared with sharing out his minutes.

        With minutes scaled to 240, strength is five times the average value of a minute. A
        player lifts it by his minutes times how far he is above that average. This is exact
        for the direction of a change and close for its size until minute caps bind.
        """
        row = self._row[player_id]
        usual = self._recent[row] * self._availability[row]
        above_average = self._value[row] * 5 - self.strength[team_id]
        return usual * above_average / self.team_minutes[team_id]

    def _best_starter(self, team_id: int) -> int:
        members = self.players.loc[self.rosters[team_id]]
        starters = members[members["usual"] >= STARTER_MINUTES]
        return int((starters if len(starters) else members)["value"].idxmax())


def prices_match(sent: float, got: float) -> bool:
    """Check that a team does not take back much more than it sends."""
    return got * 100 <= sent * PRICE_MATCH_PERCENT + PRICE_ALLOWANCE * 100


def search_by_integer_program(
    market: TradeMarket, team_id: int, candidates_per_partner: int = 20
) -> list[Trade]:
    """Return the trades the solver ranks highest with each possible partner."""
    partners = [other for other in market.rosters if other != team_id]
    return [
        trade
        for partner in partners
        for trade in _solve_for_partner(market, team_id, partner, candidates_per_partner)
    ]


def _solve_for_partner(
    market: TradeMarket, team_id: int, partner_id: int, candidates: int
) -> list[Trade]:
    """Solve the integer program for one pair of teams, best trades first.

    Variables: a yes/no for each player on the two teams. Does he move?
    Constraints: one to three players each way in equal numbers, matched prices, similar
    playing time, each team keeps its best starter, and the partner does not get weaker.
    Objective: the team's gain in strength.
    """
    model = cp_model.CpModel()
    sent = {player: model.new_bool_var(f"send_{player}") for player in market.tradable(team_id)}
    got = {player: model.new_bool_var(f"get_{player}") for player in market.tradable(partner_id)}

    count = model.new_int_var(1, MAX_PLAYERS_SENT, "players_each_way")
    model.add(sum(sent.values()) == count)
    model.add(sum(got.values()) == count)

    for prices in PRICE_LISTS:
        price = market.players[prices]
        price_sent = sum(int(price[player]) * moves for player, moves in sent.items())
        price_got = sum(int(price[player]) * moves for player, moves in got.items())
        for one, other in ((price_sent, price_got), (price_got, price_sent)):
            model.add(100 * other <= PRICE_MATCH_PERCENT * one + 100 * PRICE_ALLOWANCE)

    minutes = (SOLVER_SCALE * market.players["usual"]).round().astype(int)
    minutes_apart = sum(int(minutes[player]) * moves for player, moves in sent.items()) - sum(
        int(minutes[player]) * moves for player, moves in got.items()
    )
    allowance = SOLVER_SCALE * MINUTES_ALLOWANCE
    model.add(minutes_apart <= allowance)
    model.add(minutes_apart >= -allowance)

    def gain(owner: int, arriving: dict, leaving: dict) -> cp_model.LinearExpr:
        """Add up what a team gains, in whole thousandths of a point."""
        return sum(
            sign * round(SOLVER_SCALE * market.worth(player, owner)) * moves
            for sign, group in ((1, arriving), (-1, leaving))
            for player, moves in group.items()
        )

    model.add(gain(partner_id, arriving=sent, leaving=got) >= -round(SOLVER_SCALE * PARTNER_SLACK))
    model.maximize(gain(team_id, arriving=got, leaving=sent))

    solver = cp_model.CpSolver()
    # One worker and a fixed seed make every run return the same trades.
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 1
    found = []
    everyone = sent | got
    while len(found) < candidates and solver.solve(model) == cp_model.OPTIMAL:
        moved = {player for player, moves in everyone.items() if solver.value(moves)}
        found.append(Trade(partner_id, tuple(moved & sent.keys()), tuple(moved & got.keys())))
        # Forbid exactly this trade, then ask again for the next best.
        model.add_bool_or(
            moves.negated() if player in moved else moves for player, moves in everyone.items()
        )
    return found


def rank_trades(
    market: TradeMarket, team_id: int, trades: list[Trade]
) -> list[tuple[Trade, float]]:
    """Re-score trades with the exact minutes rule, best first.

    Only trades that follow the rules, strengthen the team and do not weaken its partner are
    kept, so the list may be empty.
    """
    ranked = []
    for trade in trades:
        if market.is_allowed(trade):
            team_gain, partner_gain = market.gains(team_id, trade)
            if team_gain > 0 and partner_gain >= 0:
                ranked.append((trade, team_gain))
    return sorted(ranked, key=lambda scored: -scored[1])


def search_greedily(market: TradeMarket, team_id: int) -> list[Trade]:
    """For each partner, add the best one-for-one swap until none helps. A simple baseline."""
    found = []
    for partner in market.rosters:
        if partner == team_id:
            continue
        current, current_gain = Trade(partner, (), ()), 0.0
        while len(current.sends) < MAX_PLAYERS_SENT:
            options = [
                Trade(partner, (*current.sends, out), (*current.gets, back))
                for out, back in product(market.tradable(team_id), market.tradable(partner))
                if out not in current.sends and back not in current.gets
            ]
            ranked = rank_trades(market, team_id, options)
            if not ranked or ranked[0][1] <= current_gain:
                break
            current, current_gain = ranked[0]
        if current.sends:
            found.append(current)
    return found


def search_randomly(market: TradeMarket, team_id: int, tries: int, seed: int) -> list[Trade]:
    """Draw trades of the right shape at random. The other simple baseline."""
    rng = np.random.default_rng(seed)
    partners = [other for other in market.rosters if other != team_id]
    ours = market.tradable(team_id)
    theirs = {other: market.tradable(other) for other in partners}
    trades = []
    for _ in range(tries):
        partner = partners[rng.integers(len(partners))]
        count = int(rng.integers(1, MAX_PLAYERS_SENT + 1))
        sends = rng.choice(ours, count, replace=False)
        gets = rng.choice(theirs[partner], count, replace=False)
        trades.append(Trade(partner, tuple(map(int, sends)), tuple(map(int, gets))))
    return trades
