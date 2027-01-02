"""Tests that the versions of a season differ only because of the trade, and what gets audited."""

import json
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from model.as_of import League, as_of
from model.player_value import STATS
from model.season import Draws, RestOfSeason, fixture_margins, make_draws
from model.team_strength import MarginModel, PlayerPool, player_pool
from model.trade_search import Trade
from model.what_if import SEED
from model.win_prob import WinCurve
from pipelines import audit, features
from pipelines.alternatives import SearchResult, last_season_totals, trade_market
from pipelines.audit import (
    CHOOSING_SEED,
    PUBLISHING_SEED,
    SeasonSetup,
    Version,
    adjustments_before,
    audit_deal,
    check_season_is_open,
    choose_alternative,
    fitness_note,
    games_left,
    in_index_order,
    index_entry,
    later_trades,
    points_change,
    prepare_trade,
    rest_of_season,
    roster_after,
    simulate_version,
    write_json,
)
from pipelines.features import (
    CALIBRATION_SEASON,
    TEST_SEASONS,
    TRAIN_SEASONS,
    VALIDATION_SEASON,
)
from tests.conftest import ANN, BEN, BULLS, CAM, DEE, HAWKS
from tests.test_as_of import with_scrambled_future

BOX_SCORE = ["fgm", "fga", "fg3m", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"]
TRADE_DATE = pd.Timestamp("2023-02-06")
MODEL = MarginModel(home_advantage=2.0, weights={})
CURVE = WinCurve(intercept=0.0, slope=0.1)
# Strengths by team column, so the Hawks come first.
BEFORE, AFTER = np.array([50.0, 50.0]), np.array([60.0, 50.0])


def rest_with(*is_trade_day: bool) -> RestOfSeason:
    """Two even teams with 2 points of home advantage, meeting once for each flag."""
    games = len(is_trade_day)
    return RestOfSeason(
        home=np.zeros(games, dtype=int),
        away=np.ones(games, dtype=int),
        on_trade_day=np.array(is_trade_day),
        wins_so_far=np.zeros(2, dtype=int),
        is_east=np.array([True, False]),
        home_advantage=2.0,
        curve=CURVE,
    )


def test_trade_counts_from_the_day_after():
    # Even teams leave the 2 points of home advantage. The trade is worth ten more.
    margins = fixture_margins(rest_with(True, False), BEFORE, AFTER)
    assert margins.tolist() == [2, 12]


def test_trade_counts_at_once_when_nobody_plays_on_trade_day():
    assert fixture_margins(rest_with(False), BEFORE, AFTER).tolist() == [12]


def league_setup() -> SeasonSetup:
    """Twenty teams with one round of games left, starting on trade day."""
    teams = list(range(1, 21))
    fixtures = pd.DataFrame(
        {
            "game_date": pd.date_range(TRADE_DATE, periods=10),
            "home_team_id": teams[:10],
            "away_team_id": teams[10:],
        }
    )
    return SeasonSetup(
        trade_date=TRADE_DATE,
        fixtures=fixtures,
        team_ids=teams,
        is_east=np.arange(20) % 2 == 0,
        wins_so_far=np.full(20, 30),
        no_trade_strength=dict.fromkeys(teams, 50.0),
        model=MODEL,
        curve=CURVE,
    )


def draw_luck(setup: SeasonSetup) -> Draws:
    return make_draws(1, 10_000, rest_of_season(setup))


def test_the_games_left_are_known_by_team_column():
    rest = rest_of_season(league_setup())
    # Team ids start at 1 and columns at 0. Only the first game is on the trade day.
    assert rest.home.tolist() == list(range(10)) and rest.away.tolist() == list(range(10, 20))
    assert rest.on_trade_day.tolist() == [True] + [False] * 9
    assert rest.home_advantage == 2.0


def test_a_trade_that_changes_nothing_changes_no_season():
    setup = league_setup()
    draws = draw_luck(setup)
    before = simulate_version(setup, setup.no_trade_strength, draws)
    after = simulate_version(setup, dict(setup.no_trade_strength), draws)
    assert (before.wins == after.wins).all()
    assert (before.odds.won_title == after.odds.won_title).all()


def test_a_stronger_team_never_loses_wins_under_shared_draws():
    setup = league_setup()
    draws = draw_luck(setup)
    before = simulate_version(setup, setup.no_trade_strength, draws)
    after = simulate_version(setup, setup.no_trade_strength | {2: 60.0}, draws)
    assert (after.wins[:, 1] >= before.wins[:, 1]).all()
    assert after.odds.won_title[:, 1].mean() > before.odds.won_title[:, 1].mean()


def test_choosing_and_publishing_use_different_luck():
    assert CHOOSING_SEED != PUBLISHING_SEED


def test_the_live_simulator_uses_the_published_luck():
    assert SEED == PUBLISHING_SEED


def test_points_change_and_its_range():
    rates = pd.DataFrame(0.0, index=[1, 2], columns=STATS)
    rates["ast"] = [10.0, 4.0]
    pool = PlayerPool(pd.DataFrame(), rates, pd.Series(0.0, index=STATS))
    before, after = pd.Series({2: 240.0}), pd.Series({1: 240.0})
    # Six more assists per 48 for 240 minutes is 30 more a game. Refitted weights run evenly
    # from 0.00 to 1.00, so the middle 90% is 0.05 to 0.95.
    refits = pd.DataFrame(0.0, index=range(101), columns=STATS)
    refits["ast"] = np.arange(101) / 100
    model = MarginModel(0.0, dict.fromkeys(STATS, 0.0) | {"ast": 0.5})
    assert points_change(pool, before, after, model, refits) == {
        "points_change": 15.0,
        "points_change_low": 1.5,
        "points_change_high": 28.5,
    }


def test_second_price_list_uses_last_season_only():
    games = pd.DataFrame(0, index=range(3), columns=[*BOX_SCORE, "player_id", "season"])
    games["player_id"], games["season"] = [1, 1, 2], [2022, 2023, 2023]
    games["ftm"] = games["fta"] = [5, 100, 100]

    class FakeSnapshot:
        as_of_date = TRADE_DATE
        player_games = games

    totals = last_season_totals(FakeSnapshot(), pd.Index([1, 2]))
    assert totals.to_dict() == {1: 5, 2: float("-inf")}


def test_alternative_moves_only_the_named_players():
    roster = pd.DataFrame({"player_id": [1, 2, 3, 4], "team_id": [HAWKS, HAWKS, BULLS, 9]})
    after = roster_after(roster, HAWKS, Trade(partner_id=BULLS, sends=(1,), gets=(3,)))
    assert after["team_id"].tolist() == [BULLS, HAWKS, HAWKS, 9]


def test_seasons_are_used_in_order_and_never_twice():
    assert max(TRAIN_SEASONS) < VALIDATION_SEASON < CALIBRATION_SEASON < min(TEST_SEASONS)


LAST_DAY = pd.Timestamp("2023-04-09")
CELTICS = 3


def feed_of(*moves: tuple) -> pd.DataFrame:
    """Build a transaction feed from (date, kind, deal, from, to, superseded) rows."""
    columns = ["transaction_date", "kind", "deal_id", "from_team_id", "to_team_id"]
    feed = pd.DataFrame(list(moves), columns=[*columns, "is_superseded"])
    feed["transaction_date"] = pd.to_datetime(feed["transaction_date"])
    return feed.astype({"from_team_id": "Int64", "to_team_id": "Int64"})


def test_later_trades_counts_whole_deals_of_that_team():
    feed = feed_of(
        ("2023-02-05", "Trade", "early", HAWKS, BULLS, False),
        ("2023-02-06", "Trade", "audited", HAWKS, BULLS, False),
        ("2023-02-06", "Trade", "audited", BULLS, HAWKS, False),
        # Another deal on the same day counts, once, however many rows it has.
        ("2023-02-06", "Trade", "same day", HAWKS, CELTICS, False),
        ("2023-02-06", "Trade", "same day", CELTICS, HAWKS, False),
        ("2023-02-08", "Trade", "voided", HAWKS, CELTICS, True),
        ("2023-02-09", "Trade", "reworked", HAWKS, CELTICS, False),
        ("2023-02-09", "Trade", "others", BULLS, CELTICS, False),
        ("2023-02-10", "Signing", None, None, HAWKS, False),
        ("2023-02-11", "Waive", None, HAWKS, None, False),
        ("2023-06-22", "Trade", "summer", HAWKS, BULLS, False),
    )
    # Hawks: "same day" and "reworked". Bulls: "others". Celtics: all three of those.
    counts = [
        later_trades(feed, team, "audited", TRADE_DATE, LAST_DAY)
        for team in (HAWKS, BULLS, CELTICS)
    ]
    assert counts == [2, 1, 3]


def test_a_trade_on_the_last_day_of_the_season_still_counts():
    feed = feed_of(
        ("2023-04-09", "Trade", "last day", HAWKS, BULLS, False),
        ("2023-04-10", "Trade", "too late", HAWKS, BULLS, False),
    )
    assert later_trades(feed, HAWKS, "audited", TRADE_DATE, LAST_DAY) == 1


@pytest.mark.parametrize("season", TEST_SEASONS)
def test_test_seasons_are_closed_until_the_final_test(season, tmp_path, monkeypatch):
    final_test = tmp_path / "final_test.json"
    monkeypatch.setattr(audit, "FINAL_TEST_FILE", final_test)
    with pytest.raises(SystemExit, match="Run the final test"):
        check_season_is_open(season)
    final_test.write_text("{}", encoding="utf-8")
    check_season_is_open(season)


def test_development_seasons_are_always_open(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "FINAL_TEST_FILE", tmp_path / "missing.json")
    check_season_is_open(CALIBRATION_SEASON)


def test_the_guard_runs_before_anything_about_the_trade_is_worked_out(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "FINAL_TEST_FILE", tmp_path / "missing.json")
    # February 2024 is in the 2023-24 season, the first test season. The league has no games,
    # so going any further would fail in another way.
    feed = feed_of(("2024-02-08", "Trade", "2023999", HAWKS, BULLS, False))
    league = League(None, None, None, feed, None)
    with pytest.raises(SystemExit, match="Season 2024 is a test season"):
        prepare_trade(league, "2023999", MODEL, CURVE)


def test_a_trade_morning_knows_nothing_from_its_own_day_on(league, monkeypatch):
    trade_date = pd.Timestamp("2023-01-15")
    # A game on the trade day itself, and a cup game, which does not count as a win.
    league.games.loc[league.games["game_id"] == "g3", "game_date"] = trade_date
    league.player_games.loc[league.player_games["game_id"] == "g3", "game_date"] = trade_date
    cup = league.games.iloc[[0]].assign(
        game_id="cup", season_type="nba-cup", game_date=pd.Timestamp("2023-01-05")
    )
    league = replace(league, games=pd.concat([league.games, cup], ignore_index=True))
    # The one game the team adjustments learn from: the Hawks beat the Bulls by 33 at home.
    features_table = pd.DataFrame(0.0, index=[0], columns=STATS).assign(
        season=2023,
        home_team_id=HAWKS,
        away_team_id=BULLS,
        margin=33.0,
        game_date=pd.Timestamp("2023-01-10"),
    )
    tables = {
        "teams": pd.DataFrame({"team_id": [HAWKS, BULLS], "conference": ["East", "West"]}),
        "players": pd.DataFrame({"player_id": [ANN, BEN, CAM, DEE], "name": list("ABCD")}),
    }
    monkeypatch.setattr(audit, "read_season_features", lambda season: features_table)
    monkeypatch.setattr(audit, "read_table", lambda name: tables[name])
    no_weights = MarginModel(2.0, dict.fromkeys(STATS, 0.0))

    before = prepare_trade(league, "d1", no_weights, CURVE)
    assert before.setup.wins_so_far.tolist() == [2, 0]
    assert before.setup.is_east.tolist() == [True, False]
    # Weights are zero, so only the adjustment is left: (33 - 2) / 31 = 1 point each way,
    # and it stays with the team when players move.
    for version in before.versions.values():
        assert version.strength == pytest.approx({HAWKS: 1.0, BULLS: -1.0})

    future = with_scrambled_future(league, trade_date)
    # The trade itself has to stay as it was.
    until_trade = league.transactions["transaction_date"] <= trade_date
    future.transactions.loc[until_trade] = league.transactions[until_trade]
    after = prepare_trade(future, "d1", no_weights, CURVE)
    assert after.setup.wins_so_far.tolist() == [2, 0]
    for kind, version in before.versions.items():
        for team_id, minutes in version.lineups.items():
            pd.testing.assert_series_equal(minutes, after.versions[kind].lineups[team_id])


def test_index_is_newest_first_with_the_development_trade_last():
    trades = [
        ("2023999", "2024-02-08", False),
        ("2022093", "2026-03-01", True),
        ("2025050", "2026-02-04", False),
        ("2024070", "2025-02-06", False),
        ("2025051", "2026-02-04", False),
    ]
    entries = [
        {"deal_id": deal_id, "trade_date": date, "is_development": is_development}
        for deal_id, date, is_development in trades
    ]
    ordered = [entry["deal_id"] for entry in in_index_order(entries)]
    assert ordered == ["2025051", "2025050", "2024070", "2023999", "2022093"]


def test_index_shows_what_the_real_trade_changed():
    changes = {"no_trade": 0.0, "actual": -1.25, "alternative": 0.5}
    team = {
        "abbreviation": "ATL",
        "name": "Atlanta Hawks",
        "later_trades": 0,
        "scenarios": [{"kind": kind, "wins_change": wins} for kind, wins in changes.items()],
    }
    details = {
        "deal_id": "2022001",
        "title": "A trade",
        "season": 2023,
        "trade_date": "2023-02-06",
        "is_development": False,
    }
    assert index_entry(details | {"notes": [], "teams": [team]}) == details | {
        "teams": [{"abbreviation": "ATL", "name": "Atlanta Hawks", "wins_change": -1.25}]
    }


def test_saved_files_never_hold_nan(tmp_path):
    with pytest.raises(ValueError):
        write_json(tmp_path / "audit.json", {"rating": float("nan")})
    write_json(tmp_path / "audit.json", {"name": "Dončić"})
    assert json.loads((tmp_path / "audit.json").read_text(encoding="utf-8")) == {"name": "Dončić"}


def test_results_on_or_after_the_date_never_reach_the_adjustments(monkeypatch):
    games = pd.DataFrame(0.0, index=range(3), columns=STATS)
    games["season"], games["home_team_id"], games["away_team_id"] = 2023, HAWKS, BULLS
    games["game_date"] = pd.to_datetime(["2023-02-01", "2023-02-06", "2023-02-07"])
    games["margin"] = [12.0, 5.0, 5.0]
    monkeypatch.setattr(audit, "read_season_features", lambda season: games)
    model = MarginModel(2.0, dict.fromkeys(STATS, 0.0))
    before = adjustments_before(2023, TRADE_DATE, model)
    games.loc[1:, "margin"] = 500.0
    assert adjustments_before(2023, TRADE_DATE, model) == before
    # The one earlier game beat expectations by ten, so it must count.
    assert before[HAWKS] > 0 > before[BULLS]


def test_drift_moves_a_team_only_in_its_own_season():
    setup = league_setup()
    draws = draw_luck(setup)
    drift = np.zeros_like(draws.drift)
    # Team 2 hosts its one game and team 12 is its visitor. Both columns are tried.
    drift[0, 1], drift[1, 1], drift[2, 11] = 500, -500, 500
    seasons = simulate_version(setup, setup.no_trade_strength, replace(draws, drift=drift))
    assert seasons.wins[:3, 1].tolist() == [31, 30, 30]
    assert seasons.wins[:3, 11].tolist() == [30, 31, 31]
    assert seasons.odds.won_title[0, 1] and seasons.odds.won_title[2, 11]


def test_the_finalist_with_the_most_wins_is_chosen(monkeypatch):
    setup = league_setup()
    weak, strong, middling = (Trade(partner, (1,), (2,)) for partner in (3, 4, 5))
    gain = {weak: 1.0, strong: 9.0, middling: 5.0}
    monkeypatch.setattr(audit, "roster_after", lambda roster, team_id, trade: trade)
    monkeypatch.setattr(
        audit,
        "build_version",
        lambda pool, trade, model, adjustments: Version(
            {}, setup.no_trade_strength | {2: 50.0 + gain[trade]}
        ),
    )
    morning = SimpleNamespace(setup=setup, pool=None, roster=None, adjustments=None)
    finalists = [weak, strong, middling]
    chosen, version = choose_alternative(morning, 2, finalists, draw_luck(setup))
    assert chosen == strong
    assert version.strength[2] == 59.0
    assert choose_alternative(morning, 2, [], draw_luck(setup)) is None


def test_the_alternative_is_chosen_and_published_on_different_draws(monkeypatch):
    used = {"choosing": [], "publishing": []}
    monkeypatch.setattr(audit, "make_draws", lambda seed, seasons, rest: seed)
    monkeypatch.setattr(
        audit, "simulate_version", lambda setup, strength, draws: used["publishing"].append(draws)
    )

    def choose(morning, team_id, finalists, draws):
        used["choosing"].append(draws)
        return Trade(3, (1,), (2,)), Version({}, {})

    monkeypatch.setattr(audit, "choose_alternative", choose)
    monkeypatch.setattr(audit, "describe_trade", lambda *facts: {})
    monkeypatch.setattr(audit, "describe_team", lambda *facts: {})
    deal = pd.DataFrame({"deal_id": ["d1"], "player_id": [1]})
    morning = SimpleNamespace(
        setup=league_setup(),
        versions={"no_trade": Version({}, {}), "actual": Version({}, {})},
        deal=deal,
        season=2023,
        market=None,
        teams=None,
        details=None,
    )
    audit_deal(None, morning, {2: SearchResult([], {})}, None)
    assert used == {"choosing": [CHOOSING_SEED], "publishing": [PUBLISHING_SEED] * 3}


def test_only_regulars_who_missed_many_games_get_a_note():
    def note(minutes: float, availability: float) -> str | None:
        playing = pd.Series({"recent_minutes": minutes, "availability": availability})
        return fitness_note("Ann", playing)

    assert "only 26%" in note(28, 0.26)
    assert note(28, 0.9) is None
    assert note(12, 0.26) is None


def test_games_left_counts_home_and_away():
    fixtures = pd.DataFrame({"home_team_id": [1, 2, 3], "away_team_id": [2, 3, 1]})
    assert games_left(fixtures, 1) == 2
    assert games_left(fixtures.iloc[:1], 3) == 0


def test_a_player_out_for_30_days_is_not_offered(league):
    snapshot = as_of(league, "2023-02-15")
    roster = pd.DataFrame({"player_id": [BEN, DEE], "team_id": [HAWKS, BULLS]})
    model = MarginModel(0.0, dict.fromkeys(STATS, 1.0))
    market = trade_market(snapshot, player_pool(snapshot), roster, model)
    # Ben last played on 20 January, 26 days before. Dee last played on the 10th, 36 days before.
    assert market.players["played_lately"].to_dict() == {BEN: True, DEE: False}


def test_each_season_is_read_from_its_own_file(monkeypatch):
    monkeypatch.setattr(features, "read_features", lambda: pd.DataFrame({"season": [2022, 2023]}))
    monkeypatch.setattr(features, "read_test_features", lambda: pd.DataFrame({"season": [2024]}))
    current = pd.DataFrame({"season": [features.CURRENT_SEASON]})
    monkeypatch.setattr(features, "read_current_features", lambda: current)
    assert features.read_season_features(features.CURRENT_SEASON).equals(current)
    assert features.read_season_features(2023)["season"].tolist() == [2023]
    assert features.read_season_features(2024)["season"].tolist() == [2024]
