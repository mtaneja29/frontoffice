"""Play out the play-in and the playoffs for every simulated season at once."""

from dataclasses import dataclass

import numpy as np

from model.win_prob import WinCurve, win_prob

SERIES_GAMES = 7
# The better seed hosts games 1, 2, 5 and 7.
BETTER_SEED_AT_HOME = np.array([True, True, False, False, True, False, True])
# Per conference: three play-in games, then four first-round series, two and one.
PLAY_IN_GAMES = 3
CONFERENCE_SERIES = 7
FIRST_ROUND = [(0, 7), (3, 4), (2, 5), (1, 6)]


@dataclass(frozen=True)
class PlayoffDraws:
    """Random numbers tied to a place in the bracket, not to a pair of teams.

    Two versions of a season can send different teams to the same series. Fixing the draws to
    the bracket keeps the luck the same in both.
    """

    ties: np.ndarray
    play_in: np.ndarray
    series: np.ndarray
    final: np.ndarray


@dataclass(frozen=True)
class PlayoffOdds:
    """Whether each team made the playoffs and won the title, by season and team column."""

    made_playoffs: np.ndarray
    won_title: np.ndarray


def playoff_draws(seed: int, seasons: int, teams: int) -> PlayoffDraws:
    """Draw every random number the bracket can need."""
    # The extra 1 keeps these apart from the regular-season draws made with the same seed.
    rng = np.random.default_rng([seed, 1])
    return PlayoffDraws(
        ties=rng.random((seasons, teams)),
        play_in=rng.random((seasons, 2, PLAY_IN_GAMES)),
        series=rng.random((seasons, 2, CONFERENCE_SERIES, SERIES_GAMES)),
        final=rng.random((seasons, SERIES_GAMES)),
    )


def seed_conference(
    order: np.ndarray,
    members: np.ndarray,
    strength: np.ndarray,
    home_advantage: float,
    curve: WinCurve,
    luck: np.ndarray,
) -> np.ndarray:
    """Return a conference's eight playoff teams by seed, one row per season.

    strength has one row per season and one column per team.

    The top six go straight in. Seventh hosts eighth for the seventh seed. The loser then
    hosts the winner of ninth against tenth for the last place.
    """

    season = np.arange(len(order))

    def winner(host: np.ndarray, visitor: np.ndarray, draw: np.ndarray) -> np.ndarray:
        margin = home_advantage + strength[season, host] - strength[season, visitor]
        return np.where(draw < win_prob(curve, margin), host, visitor)

    ranking = np.argsort(-order[:, members], axis=1)
    placed = members[ranking[:, :10]]
    seventh, eighth, ninth, tenth = placed[:, 6:10].T
    seventh_seed = winner(seventh, eighth, luck[:, 0])
    loser = np.where(seventh_seed == seventh, eighth, seventh)
    eighth_seed = winner(loser, winner(ninth, tenth, luck[:, 1]), luck[:, 2])
    return np.column_stack([placed[:, :6], seventh_seed, eighth_seed])


def simulate_playoffs(
    wins: np.ndarray,
    is_east: np.ndarray,
    strength: np.ndarray,
    home_advantage: float,
    curve: WinCurve,
    draws: PlayoffDraws,
) -> PlayoffOdds:
    """Seed both conferences, play the bracket and return who got in and who won it all.

    strength has one row per season, because a team can turn out better in one than in another.
    Equal records are split at random. The real tie-breaks need head-to-head results.
    """
    order = wins + draws.ties
    season = np.arange(len(wins))

    def series_winner(better: np.ndarray, other: np.ndarray, luck: np.ndarray) -> np.ndarray:
        gap = (strength[season, better] - strength[season, other])[:, None]
        # The curve is for the home team, so a road game is one minus the host's chance.
        at_home = win_prob(curve, home_advantage + gap)
        on_the_road = 1 - win_prob(curve, home_advantage - gap)
        chance = np.where(BETTER_SEED_AT_HOME, at_home, on_the_road)
        # Playing all seven games gives the same winner as stopping at four wins.
        games_won = (luck < chance).sum(axis=1)
        return np.where(games_won * 2 > SERIES_GAMES, better, other)

    made_playoffs = np.zeros(wins.shape, dtype=bool)
    champions = []
    for conference, members in enumerate((np.flatnonzero(is_east), np.flatnonzero(~is_east))):
        seeds = seed_conference(
            order, members, strength, home_advantage, curve, draws.play_in[:, conference]
        )
        made_playoffs[season[:, None], seeds] = True

        # Teams are followed by seed number, because the better seed hosts in every round.
        slot = 0
        pairs = [
            (np.full(len(wins), better), np.full(len(wins), other)) for better, other in FIRST_ROUND
        ]
        while pairs:
            winners = []
            for one, other in pairs:
                better, worse = np.minimum(one, other), np.maximum(one, other)
                winner = series_winner(
                    seeds[season, better], seeds[season, worse], draws.series[:, conference, slot]
                )
                winners.append(np.where(winner == seeds[season, better], better, worse))
                slot += 1
            pairs = list(zip(winners[::2], winners[1::2], strict=False))
        champions.append(seeds[season, winners[0]])

    east, west = champions
    east_hosts = order[season, east] > order[season, west]
    better, other = np.where(east_hosts, east, west), np.where(east_hosts, west, east)
    title = series_winner(better, other, draws.final)
    won_title = np.zeros(wins.shape, dtype=bool)
    won_title[season, title] = True
    return PlayoffOdds(made_playoffs, won_title)
