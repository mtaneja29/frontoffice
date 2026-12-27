"""Simulate one trade that a visitor makes up, from a saved morning of the league.

Uses NumPy only, because it also runs in the browser and on a small server.
"""

from dataclasses import dataclass

import numpy as np

from model.minutes import TEAM_MINUTES, project_minutes
from model.season import (
    RestOfSeason,
    SimulatedSeasons,
    make_draws,
    player_rows,
    simulate_rest,
    summarise_points,
    summarise_version,
)
from model.win_prob import WinCurve

# The seed the audit publishes with, so that both give the same answer for the same trade.
SEED = 20230207
MAX_PLAYERS_SENT = 5


@dataclass(frozen=True)
class LeagueDay:
    """The league on one morning. Teams and players are known by their place in the arrays."""

    as_of_date: str
    rest: RestOfSeason
    team_abbreviations: list[str]
    team_names: list[str]
    adjustments: np.ndarray
    player_ids: np.ndarray
    player_names: list[str]
    positions: list[str]
    ratings: np.ndarray
    # The column of each player's team.
    player_team: np.ndarray
    recent_minutes: np.ndarray
    availability: np.ndarray
    # Points per 48 minutes, from the published weights and from each refit of them.
    value: np.ndarray
    value_refits: np.ndarray
    replacement: float
    replacement_refits: np.ndarray

    def column_of(self, team: str) -> int:
        """Return a team's column from its abbreviation."""
        return self.team_abbreviations.index(team)


@dataclass(frozen=True)
class ProposedTrade:
    """Two teams, by abbreviation, and the ids of the players each one sends."""

    first_team: str
    first_sends: tuple[int, ...]
    second_team: str
    second_sends: tuple[int, ...]


@dataclass(frozen=True)
class Rosters:
    """Each player's team and projected minutes in one version, in the order of LeagueDay."""

    player_team: np.ndarray
    minutes: np.ndarray


def league_day_from(content: dict) -> LeagueDay:
    """Turn the saved league day into arrays."""
    teams, fixtures = content["teams"], content["fixtures"]
    # The audit adds up a team in this order. Another order could change the last digits.
    players = sorted(content["players"], key=lambda player: player["id"])
    return LeagueDay(
        as_of_date=content["as_of_date"],
        rest=RestOfSeason(
            home=np.array(fixtures["home"], dtype=int),
            away=np.array(fixtures["away"], dtype=int),
            on_trade_day=np.array(fixtures["on_trade_day"], dtype=bool),
            wins_so_far=np.array([team["wins"] for team in teams]),
            is_east=np.array([team["is_east"] for team in teams]),
            home_advantage=content["home_advantage"],
            curve=WinCurve(**content["win_curve"]),
        ),
        team_abbreviations=[team["abbreviation"] for team in teams],
        team_names=[team["name"] for team in teams],
        adjustments=np.array([team["adjustment"] for team in teams]),
        player_ids=np.array([player["id"] for player in players]),
        player_names=[player["name"] for player in players],
        positions=[player["position"] for player in players],
        ratings=np.array([player["rating"] for player in players]),
        player_team=np.array([player["team"] for player in players]),
        recent_minutes=np.array([player["recent_minutes"] for player in players]),
        availability=np.array([player["availability"] for player in players]),
        value=np.array([player["value"] for player in players]),
        value_refits=np.array([player["value_refits"] for player in players]),
        replacement=content["replacement"],
        replacement_refits=np.array(content["replacement_refits"]),
    )


def check_trade(day: LeagueDay, trade: ProposedTrade) -> None:
    """Raise ValueError, in words a visitor can read, if the trade cannot be made."""
    for team in (trade.first_team, trade.second_team):
        if team not in day.team_abbreviations:
            raise ValueError(f'There is no team with the abbreviation "{team}".')
    if trade.first_team == trade.second_team:
        raise ValueError("Pick two different teams.")
    _check_side(day, trade.first_team, trade.first_sends)
    _check_side(day, trade.second_team, trade.second_sends)


def _check_side(day: LeagueDay, team: str, sends: tuple[int, ...]) -> None:
    column = day.column_of(team)
    team_name = day.team_names[column]
    if not 1 <= len(sends) <= MAX_PLAYERS_SENT:
        raise ValueError(f"The {team_name} must send 1 to {MAX_PLAYERS_SENT} players.")
    row = {int(player_id): index for index, player_id in enumerate(day.player_ids)}
    for player_id in sends:
        if player_id not in row:
            raise ValueError(f"No player on this date has the id {player_id}.")
        name = day.player_names[row[player_id]]
        if day.player_team[row[player_id]] != column:
            raise ValueError(f"{name} is not on the {team_name}.")
        if sends.count(player_id) > 1:
            raise ValueError(f"{name} is listed twice.")


def project_rosters(day: LeagueDay, player_team: np.ndarray) -> Rosters:
    """Project every team's minutes for one version of the rosters."""
    minutes = np.zeros(len(player_team))
    for column in range(len(day.team_names)):
        on_team = player_team == column
        minutes[on_team] = project_minutes(day.recent_minutes[on_team], day.availability[on_team])
    return Rosters(player_team, minutes)


def rosters_after(day: LeagueDay, trade: ProposedTrade) -> Rosters:
    """Move the traded players and project the minutes again. The saved day stays as it is."""
    player_team = day.player_team.copy()
    player_team[np.isin(day.player_ids, trade.first_sends)] = day.column_of(trade.second_team)
    player_team[np.isin(day.player_ids, trade.second_sends)] = day.column_of(trade.first_team)
    return project_rosters(day, player_team)


def team_points(
    rosters: Rosters, column: int, value: np.ndarray, replacement: float | np.ndarray
) -> float | np.ndarray:
    """Add up a team's points per game, with open minutes at replacement level.

    With value_refits and replacement_refits it returns one number per refit.
    """
    on_team = rosters.player_team == column
    minutes = rosters.minutes[on_team]
    open_minutes = TEAM_MINUTES - minutes.sum()
    return (minutes @ value[on_team] + open_minutes * replacement) / 48


def team_strengths(day: LeagueDay, rosters: Rosters) -> np.ndarray:
    """Return each team's strength in points per game, by team column."""
    points = [
        team_points(rosters, column, day.value, day.replacement)
        for column in range(len(day.team_names))
    ]
    return np.array(points) + day.adjustments


def points_change(day: LeagueDay, before: Rosters, after: Rosters, column: int) -> dict:
    """Return a team's change in points per game, and its range when the weights are refitted."""
    change, refit_changes = (
        team_points(after, column, value, replacement)
        - team_points(before, column, value, replacement)
        for value, replacement in (
            (day.value, day.replacement),
            (day.value_refits, day.replacement_refits),
        )
    )
    return summarise_points(change, refit_changes)


def team_players(day: LeagueDay, versions: dict[str, Rosters], column: int) -> list[dict]:
    """List the players a team has in any version, with their minutes in each."""
    lineups = {
        kind: {
            int(row): float(rosters.minutes[row])
            for row in np.flatnonzero(rosters.player_team == column)
        }
        for kind, rosters in versions.items()
    }
    facts = {
        row: {
            "name": day.player_names[row],
            "position": day.positions[row],
            "rating": float(day.ratings[row]),
        }
        for row in set().union(*lineups.values())
    }
    return player_rows(lineups, facts)


class TradeSimulator:
    """Simulates trades made on one morning, all against the same no-trade seasons.

    Everything kept here is worked out once and only read afterwards, so requests that run at
    the same time can share one simulator.
    """

    def __init__(self, day: LeagueDay, seasons: int = 10_000, seed: int = SEED):
        self._day = day
        self._draws = make_draws(seed, seasons, day.rest)
        self._rosters = project_rosters(day, day.player_team)
        self._strength = team_strengths(day, self._rosters)
        self._no_trade = simulate_rest(day.rest, self._strength, self._strength, self._draws)

    def simulate(self, trade: ProposedTrade) -> dict:
        """Compare the rest of the season with and without a trade, for both teams."""
        day = self._day
        check_trade(day, trade)
        rosters = rosters_after(day, trade)
        strength = team_strengths(day, rosters)
        seasons = simulate_rest(day.rest, self._strength, strength, self._draws)
        return {
            "trade_date": day.as_of_date,
            "simulated_seasons": len(seasons.wins),
            "teams": [
                self._describe_team(day.column_of(team), rosters, seasons)
                for team in (trade.first_team, trade.second_team)
            ],
        }

    def _describe_team(self, column: int, rosters: Rosters, seasons: SimulatedSeasons) -> dict:
        day, rest = self._day, self._day.rest
        versions = {"no_trade": self._rosters, "your_trade": rosters}
        played = {"no_trade": self._no_trade, "your_trade": seasons}
        return {
            "abbreviation": day.team_abbreviations[column],
            "name": day.team_names[column],
            "wins_before": int(rest.wins_so_far[column]),
            "games_left": int(((rest.home == column) | (rest.away == column)).sum()),
            "scenarios": [
                summarise_version(kind, played[kind], self._no_trade, column)
                | points_change(day, self._rosters, versions[kind], column)
                for kind in versions
            ],
            "players": team_players(day, versions, column),
        }
