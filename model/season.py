"""Play out the rest of a season for two versions of the rosters, and summarise the difference.

Uses NumPy only, because it also runs in the browser and on a small server.
"""

from dataclasses import dataclass

import numpy as np

from model.playoffs import PlayoffDraws, PlayoffOdds, playoff_draws, simulate_playoffs
from model.simulate import season_draws, simulate_wins, standard_error, strength_drift
from model.win_prob import WinCurve, win_prob

# At least four in five simulated seasons fall inside the published range. Its ends are whole
# wins and count as inside, so the real share is a little higher.
RANGE_PERCENTILES = (10, 90)
RATING_PERCENTILES = (5, 95)


@dataclass(frozen=True)
class RestOfSeason:
    """The games left and the standings on one morning. Teams are known by their column."""

    # One entry per game: the two teams' columns, and whether it is played on the trade day.
    home: np.ndarray
    away: np.ndarray
    on_trade_day: np.ndarray
    # One entry per team.
    wins_so_far: np.ndarray
    is_east: np.ndarray
    home_advantage: float
    curve: WinCurve


@dataclass(frozen=True)
class Draws:
    """One set of luck, shared by every version it is used for."""

    games: np.ndarray
    # Points added to each team's strength, by season and team column.
    drift: np.ndarray
    playoffs: PlayoffDraws


@dataclass(frozen=True)
class SimulatedSeasons:
    """Final wins and playoff results, by season and team column."""

    wins: np.ndarray
    odds: PlayoffOdds


def make_draws(seed: int, seasons: int, rest: RestOfSeason) -> Draws:
    """Draw the luck for every remaining game and every playoff game."""
    teams = len(rest.wins_so_far)
    return Draws(
        games=season_draws(seed, seasons, len(rest.home)),
        drift=strength_drift(seed, seasons, teams),
        playoffs=playoff_draws(seed, seasons, teams),
    )


def fixture_margins(rest: RestOfSeason, before: np.ndarray, after: np.ndarray) -> np.ndarray:
    """Return expected home margins. A trade only counts from the day after it was made."""
    home, away = (
        np.where(rest.on_trade_day, before[column], after[column])
        for column in (rest.home, rest.away)
    )
    return rest.home_advantage + home - away


def simulate_rest(
    rest: RestOfSeason, before: np.ndarray, after: np.ndarray, draws: Draws
) -> SimulatedSeasons:
    """Play out the remaining games and the playoffs for one version of the rosters.

    before and after hold each team's strength without and with the trade.
    """
    margins = fixture_margins(rest, before, after)
    # One row per simulated season, because each season has its own drift.
    margins = margins + draws.drift[:, rest.home] - draws.drift[:, rest.away]
    chances = win_prob(rest.curve, margins)
    wins = simulate_wins(chances, rest.home, rest.away, rest.wins_so_far, draws.games)
    odds = simulate_playoffs(
        wins,
        rest.is_east,
        after + draws.drift,
        rest.home_advantage,
        rest.curve,
        draws.playoffs,
    )
    return SimulatedSeasons(wins, odds)


def summarise_version(
    kind: str, seasons: SimulatedSeasons, baseline: SimulatedSeasons, index: int
) -> dict:
    """Summarise one team's seasons in one version, and the change from no trade."""
    wins = seasons.wins[:, index]
    low, high = np.percentile(wins, RANGE_PERCENTILES)
    totals, counts = np.unique(wins, return_counts=True)
    change = wins - baseline.wins[:, index]
    return {
        "kind": kind,
        "mean_wins": round(float(wins.mean()), 1),
        "low_wins": int(low),
        "high_wins": int(high),
        "win_totals": [
            {"wins": int(total), "share": round(int(count) / len(wins), 4)}
            for total, count in zip(totals, counts, strict=True)
        ],
        "playoff_chance": round(float(seasons.odds.made_playoffs[:, index].mean()), 3),
        "title_chance": round(float(seasons.odds.won_title[:, index].mean()), 3),
        "wins_change": round(float(change.mean()), 2),
        "wins_change_error": round(standard_error(change), 3),
    }


def summarise_points(change: float, refit_changes: np.ndarray) -> dict[str, float]:
    """Round a change in points per game, with its 90% range over the refitted weights."""
    low, high = np.percentile(refit_changes, RATING_PERCENTILES)
    return {
        "points_change": round(float(change), 2),
        "points_change_low": round(float(low), 2),
        "points_change_high": round(float(high), 2),
    }


def player_rows(lineups: dict[str, dict[int, float]], facts: dict[int, dict]) -> list[dict]:
    """List a team's players with projected minutes in each version. None means not there.

    lineups holds minutes by player_id for each version. facts holds each player's name,
    position and rating.
    """
    everyone = sorted(set().union(*lineups.values()))
    rows = [
        facts[player_id]
        | {
            "minutes": {
                kind: round(float(minutes[player_id]), 1) if player_id in minutes else None
                for kind, minutes in lineups.items()
            }
        }
        for player_id in everyone
    ]
    return sorted(rows, key=lambda row: -max(value or 0 for value in row["minutes"].values()))
