"""Save the league as it stood on one morning of the current season, for the site.

The Players page and the Trade lab read league.json, the simulator reads league_day.json,
and lab_example.json is one finished simulation to show before a visitor simulates one.
"""

import argparse
import json
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

import pandas as pd

from model.as_of import League, Snapshot, as_of, season_of
from model.player_value import STATS, rate_players
from model.rosters import roster_on
from model.season import RATING_PERCENTILES
from model.team_strength import MarginModel, PlayerPool, player_pool
from model.trade_search import (
    MINUTES_ALLOWANCE,
    PRICE_ALLOWANCE,
    PRICE_MATCH_PERCENT,
    Trade,
    TradeMarket,
)
from model.what_if import LeagueDay, ProposedTrade, TradeSimulator, league_day_from
from model.win_prob import WinCurve
from pipelines.alternatives import trade_market
from pipelines.audit import (
    AUDITS_DIR,
    adjustments_before,
    check_season_is_open,
    wins_before,
    write_json,
)
from pipelines.backtest import REPORT_FILE, RESAMPLED_WEIGHTS_FILE
from pipelines.league import load_league, read_table
from pipelines.roster_check import DEADLINES

LEAGUE_FILE = Path("frontend/public/data/league.json")
LEAGUE_DAY_FILE = Path("backend/data/league_day.json")
EXAMPLE_FILE = Path("frontend/public/data/lab_example.json")
# Rates over fewer minutes than this say little, so those players are not ranked.
MINIMUM_MINUTES = 500
# Chicago sent Ayo Dosunmu and Julian Phillips to Minnesota for Rob Dillingham and Leonard
# Miller on the day of the 2026 deadline. The simulator must repeat the audit of that trade.
AUDITED_DEAL_ID = "2025042"
AUDITED_TRADE = ProposedTrade("CHI", (1630245, 1641763), "MIN", (1642265, 1631159))
GAMES_IN_A_SEASON = 82


@dataclass(frozen=True)
class LeagueMorning:
    """What was known on the morning of the date, ready to be written out."""

    snapshot: Snapshot
    pool: PlayerPool
    market: TradeMarket
    # Rostered players who have appeared this season, by team and then by id.
    players: pd.DataFrame
    # Teams in order of id, which is the audit's order too.
    teams: pd.DataFrame
    model: MarginModel
    curve: WinCurve
    # The model's weights learned again 100 times, one row each.
    refits: pd.DataFrame


def percentile_ranks(values: pd.Series) -> pd.Series:
    """Return the percentage of the group each player is above, counting ties as half.

    A player ties with himself, so nobody reaches exactly 0 or 100 before rounding.
    """
    # The average rank is (players below) + (players level + 1) / 2.
    return 100 * (values.rank(method="average") - 0.5) / len(values)


def radar_metrics(rates: pd.DataFrame) -> pd.DataFrame:
    """Turn event rates per 48 minutes into the eight numbers on a player's radar."""
    points = 2 * rates["two_made"] + 3 * rates["three_made"] + rates["free_throw_made"]
    shots = rates["two_made"] + rates["three_made"] + rates["field_goal_missed"]
    free_throws = rates["free_throw_made"] + rates["free_throw_missed"]
    attempts = shots + 0.44 * free_throws
    return pd.DataFrame(
        {
            "points": points,
            # Without an attempt there are no points either, and zero divided by one is zero.
            "true_shooting": points / (2 * attempts.where(attempts > 0, 0.5)),
            "threes": rates["three_made"],
            "assists": rates["ast"],
            "offensive_rebounds": rates["oreb"],
            "defensive_rebounds": rates["dreb"],
            "steals": rates["stl"],
            "blocks": rates["blk"],
        }
    )


def radar_percentiles(rates: pd.DataFrame, minutes_played: pd.Series) -> pd.DataFrame:
    """Rank everyone with enough minutes this season. The others are left out."""
    regulars = minutes_played.index[minutes_played >= MINIMUM_MINUTES]
    return radar_metrics(rates.loc[regulars]).apply(percentile_ranks).round().astype(int)


def average_percentiles(
    rates: pd.DataFrame, minutes_played: pd.Series, usual_minutes: pd.Series
) -> dict[str, int]:
    """Place the league's average minute, which has a rating of 0, among the ranked players."""
    weights = usual_minutes.reindex(rates.index)
    average_rates = rates.mul(weights, axis=0).sum() / weights.sum()
    average = radar_metrics(average_rates.to_frame().T).iloc[0]
    regulars = radar_metrics(rates.loc[minutes_played.index[minutes_played >= MINIMUM_MINUTES]])
    # As in percentile_ranks, a player who is exactly level counts as half.
    ranks = 100 * ((regulars < average).mean() + (regulars == average).mean() / 2)
    return {metric: int(rank) for metric, rank in ranks.round().items()}


def rating_ranges(
    rates: pd.DataFrame, refits: pd.DataFrame, usual_minutes: pd.Series
) -> pd.DataFrame:
    """Return the 5th and 95th percentile of each player's rating over the refitted weights."""
    ratings = pd.concat(
        [rate_players(rates, refit, usual_minutes) for refit in refits.to_dict("records")], axis=1
    )
    low, high = (ratings.quantile(percent / 100, axis=1) for percent in RATING_PERCENTILES)
    return pd.DataFrame({"low": low, "high": high})


def game_records(snapshot: Snapshot, season: int, team_ids: list[int]) -> pd.DataFrame:
    """Return each team's regular-season wins and losses so far. The NBA Cup final is not one."""
    games = snapshot.results
    games = games[(games["season"] == season) & (games["season_type"] == "regular-season")]
    played = pd.concat([games["home_team_id"], games["away_team_id"]]).value_counts()
    wins = pd.Series(wins_before(snapshot, season, team_ids), index=team_ids)
    return pd.DataFrame({"wins": wins, "losses": played.reindex(team_ids, fill_value=0) - wins})


def minutes_this_season(snapshot: Snapshot) -> pd.Series:
    """Add up the minutes each player has played this season."""
    games = snapshot.player_games
    games = games[games["season"] == season_of(snapshot.as_of_date)]
    return games.groupby("player_id")["minutes"].sum()


def describe_players(
    snapshot: Snapshot,
    pool: PlayerPool,
    market: TradeMarket,
    model: MarginModel,
    refits: pd.DataFrame,
) -> pd.DataFrame:
    """Join each rostered player's name, position, ratings and prices."""
    # The average minute covers everyone who has appeared, as in the audit.
    usual_minutes = pool.playing_time["recent_minutes"] * pool.playing_time["availability"]
    ranges = rating_ranges(pool.rates, refits, usual_minutes)
    players = market.players.assign(
        name=read_table("players").set_index("player_id")["name"],
        position=snapshot.positions.set_index("player_id")["position"],
        # Rounded here, so that both files show the same rating and the sort sees the same ties.
        # Adding zero turns the -0.0 that rounding can leave into 0.0.
        rating=rate_players(pool.rates, model.weights, usual_minutes).round(1) + 0.0,
        rating_low=ranges["low"].round(1) + 0.0,
        rating_high=ranges["high"].round(1) + 0.0,
    )
    # The audit projects each team's minutes with its players in order of id.
    return players.rename_axis("player_id").sort_values(["team_id", "player_id"])


def describe_teams(snapshot: Snapshot, team_ids: list[int], model: MarginModel) -> pd.DataFrame:
    """Join each team's name, record and adjustment."""
    season = season_of(snapshot.as_of_date)
    adjustments = pd.Series(adjustments_before(season, snapshot.as_of_date, model))
    teams = read_table("teams").set_index("team_id").loc[team_ids]
    teams = teams.join(game_records(snapshot, season, team_ids))
    return teams.assign(adjustment=adjustments.reindex(team_ids, fill_value=0.0))


def prepare_morning(league: League, date: str | pd.Timestamp) -> LeagueMorning:
    """Collect everything the files need, using only what was known before the date."""
    report = json.loads(REPORT_FILE.read_text(encoding="utf-8"))
    model = MarginModel(**report["margin_model"])
    refits = pd.DataFrame(json.loads(RESAMPLED_WEIGHTS_FILE.read_text(encoding="utf-8")))

    snapshot = as_of(league, date)
    check_season_is_open(season_of(snapshot.as_of_date))
    pool = player_pool(snapshot)
    roster = roster_on(snapshot)
    market = trade_market(snapshot, pool, roster, model)
    return LeagueMorning(
        snapshot=snapshot,
        pool=pool,
        market=market,
        players=describe_players(snapshot, pool, market, model, refits),
        teams=describe_teams(snapshot, sorted(market.rosters), model),
        model=model,
        curve=WinCurve(**report["win_curve"]),
        refits=refits,
    )


def best_first(players: pd.DataFrame) -> pd.DataFrame:
    """Sort by rating, highest first. Players with the same rating go in order of id."""
    return players.sort_index().sort_values("rating", ascending=False, kind="stable")


def league_page(morning: LeagueMorning) -> dict:
    """Build what the Players page and the Trade lab show."""
    snapshot, teams = morning.snapshot, morning.teams
    rates, playing_time = morning.pool.rates, morning.pool.playing_time
    minutes_played = minutes_this_season(snapshot)
    usual_minutes = playing_time["recent_minutes"] * playing_time["availability"]
    percentiles = radar_percentiles(rates, minutes_played)
    radars = percentiles.to_dict(orient="index")
    return {
        "as_of_date": f"{snapshot.as_of_date:%Y-%m-%d}",
        "season": season_of(snapshot.as_of_date),
        "percentile_group": {"minimum_minutes": MINIMUM_MINUTES, "players": len(percentiles)},
        "average_percentiles": average_percentiles(rates, minutes_played, usual_minutes),
        "trade_rules": {
            "price_match_percent": PRICE_MATCH_PERCENT,
            "price_allowance": PRICE_ALLOWANCE,
            "minutes_allowance": MINUTES_ALLOWANCE,
        },
        "teams": teams[["abbreviation", "name", "conference", "wins", "losses"]].to_dict("records"),
        "players": [
            {
                "id": int(player.Index),
                "name": player.name,
                "team": teams.at[player.team_id, "abbreviation"],
                "position": player.position,
                "rating": player.rating,
                "rating_low": player.rating_low,
                "rating_high": player.rating_high,
                # Two decimals, because the Trade lab adds these up to check the minutes rule.
                "expected_minutes": round(player.usual, 2),
                "availability": round(player.availability, 3),
                "price": player.price,
                "second_price": player.second_price,
                "percentiles": radars.get(player.Index),
            }
            for player in best_first(morning.players).itertuples()
        ],
    }


def simulator_day(morning: LeagueMorning) -> dict:
    """Build what the simulator needs. Teams are named by their place in the list."""
    snapshot, pool, curve = morning.snapshot, morning.pool, morning.curve
    place = {team_id: index for index, team_id in enumerate(morning.teams.index)}
    fixtures = snapshot.fixtures
    refit_weights = morning.refits[STATS].T
    value_refits = (pool.rates[STATS] @ refit_weights).round(4)
    replacement_refits = (pool.replacement[STATS] @ refit_weights).round(4)
    return {
        "as_of_date": f"{snapshot.as_of_date:%Y-%m-%d}",
        "home_advantage": morning.model.home_advantage,
        "win_curve": {"intercept": curve.intercept, "slope": curve.slope},
        "replacement": morning.market.replacement,
        "replacement_refits": replacement_refits.tolist(),
        "teams": [
            {
                "abbreviation": team.abbreviation,
                "name": team.name,
                "is_east": team.conference == "East",
                "wins": team.wins,
                "adjustment": team.adjustment,
            }
            for team in morning.teams.itertuples()
        ],
        "players": [
            {
                "id": int(player.Index),
                "name": player.name,
                "position": player.position,
                "team": place[player.team_id],
                "rating": player.rating,
                # These three are not rounded. With minutes and availability at four decimals the
                # simulator no longer repeats the audit exactly.
                "recent_minutes": player.recent_minutes,
                "availability": player.availability,
                "value": player.value,
                "value_refits": value_refits.loc[player.Index].tolist(),
            }
            for player in morning.players.itertuples()
        ],
        "fixtures": {
            "home": fixtures["home_team_id"].map(place).tolist(),
            "away": fixtures["away_team_id"].map(place).tolist(),
            "on_trade_day": (fixtures["game_date"] == snapshot.as_of_date).tolist(),
        },
    }


def latest_morning(league: League) -> pd.Timestamp:
    """Return the morning after the last day with results."""
    played = league.games[league.games["home_points"].notna()]
    return played["game_date"].max() + pd.Timedelta(days=1)


def check_season_is_complete(snapshot: Snapshot, records: pd.DataFrame) -> None:
    """Stop unless the games played and the games left add up to a full season for every team.

    They do not when a result is missing, a game waits for a new date, or the source has not
    yet listed the last two games of each team, which depend on the NBA Cup.
    """
    fixtures = snapshot.fixtures
    if fixtures.empty:
        raise SystemExit(f"No games are left to simulate after {snapshot.as_of_date:%Y-%m-%d}.")
    left = pd.concat([fixtures["home_team_id"], fixtures["away_team_id"]]).value_counts()
    games = records["wins"] + records["losses"] + left.reindex(records.index, fill_value=0)
    wrong = games[games != GAMES_IN_A_SEASON]
    if len(wrong):
        raise SystemExit(
            f"These teams do not have {GAMES_IN_A_SEASON} games: {wrong.to_dict()}. "
            "No file was written. Try an earlier --date, or wait for the source to catch up."
        )


def choose_example(morning: LeagueMorning) -> ProposedTrade:
    """Find the one-for-one swap of two stars: the one whose lower-rated player is rated highest.

    A rule picks the trade, so that an update never offers a player who has changed teams.
    """
    players = best_first(morning.players[morning.players["played_lately"]])
    swaps = [
        (first, second)
        for first, second in combinations(players.itertuples(), 2)
        if first.team_id != second.team_id
        and morning.market.is_allowed(Trade(second.team_id, (first.Index,), (second.Index,)))
    ]
    if not swaps:
        raise SystemExit("The trade rules allow no swap of two players. No file was written.")
    first, second = max(swaps, key=lambda swap: (swap[1].rating, swap[0].rating))
    teams = morning.teams["abbreviation"]
    return ProposedTrade(
        teams[first.team_id], (int(first.Index),), teams[second.team_id], (int(second.Index),)
    )


def simulate_example(day: LeagueDay, trade: ProposedTrade) -> dict:
    """Simulate the example trade as the Trade lab would, and keep the request with the answer."""
    return {
        "request": {
            "sides": [
                {"team": trade.first_team, "sends": list(trade.first_sends)},
                {"team": trade.second_team, "sends": list(trade.second_sends)},
            ]
        },
        "result": TradeSimulator(day).simulate(trade),
    }


def audited_versions(team: dict) -> dict:
    """Reduce an audited team to what the simulator answers: no trade and the real trade."""
    kinds = {"no_trade": "no_trade", "actual": "your_trade"}
    players = {}
    for player in team["players"]:
        minutes = {new: player["minutes"][old] for old, new in kinds.items()}
        # The audit also lists players who only join in its alternative trade.
        if any(value is not None for value in minutes.values()):
            players[player["name"]] = player | {"minutes": minutes}
    return {
        "name": team["name"],
        "wins_before": team["wins_before"],
        "games_left": team["games_left"],
        "scenarios": [
            version | {"kind": kinds[version["kind"]]}
            for version in team["scenarios"]
            if version["kind"] in kinds
        ],
        "players": players,
    }


def check_against_audit(answer: dict, audit: dict) -> None:
    """Stop unless the simulator gave exactly the numbers published for the same trade."""
    audited = {team["abbreviation"]: audited_versions(team) for team in audit["teams"]}
    for team in answer["teams"]:
        # The order of the players may differ, because the audit sorts by three versions.
        simulated = team | {"players": {player["name"]: player for player in team["players"]}}
        for field, published in audited[team["abbreviation"]].items():
            if simulated[field] != published:
                raise SystemExit(
                    f"The simulator does not repeat audited trade {audit['deal_id']}: "
                    f"{field} differs for the {team['name']}. No file was written."
                )


def write_compact_json(path: Path, content: dict) -> None:
    """Save a file without spaces, because most of it is long lists of numbers."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(content, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8")


def check_simulator(league: League) -> None:
    """Simulate an audited trade from its own morning, and stop unless the audit is repeated."""
    day = league_day_from(simulator_day(prepare_morning(league, DEADLINES[2026])))
    audit = json.loads((AUDITS_DIR / f"{AUDITED_DEAL_ID}.json").read_text(encoding="utf-8"))
    check_against_audit(TradeSimulator(day).simulate(AUDITED_TRADE), audit)


def save_league(league: League, date: str | None = None) -> None:
    """Build the three files and run every check, then write them.

    Without a date, the files describe the morning after the last day with results.
    """
    check_simulator(league)
    morning = prepare_morning(league, date or latest_morning(league))
    check_season_is_complete(morning.snapshot, morning.teams)
    page, day = league_page(morning), simulator_day(morning)
    example = simulate_example(league_day_from(day), choose_example(morning))

    write_compact_json(LEAGUE_FILE, page)
    write_compact_json(LEAGUE_DAY_FILE, day)
    write_json(EXAMPLE_FILE, example)
    for path in (LEAGUE_FILE, LEAGUE_DAY_FILE, EXAMPLE_FILE):
        print(f"{path.as_posix()}: {path.stat().st_size / 1024:.0f} kB")
    print(f"The league on the morning of {page['as_of_date']}, with {len(page['players'])} players")


def main() -> None:
    """Save the files from the clean tables that are already there."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="a morning such as 2027-01-01, instead of the latest one")
    save_league(load_league(), parser.parse_args().date)


if __name__ == "__main__":
    main()
