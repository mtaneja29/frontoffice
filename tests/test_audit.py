"""Tests that the versions of a season differ only because of the trade, and what gets audited."""

import json

import numpy as np
import pandas as pd
import pytest

from model.as_of import League
from model.player_value import STATS
from model.team_strength import MarginModel, PlayerPool
from model.trade_search import Trade
from model.win_prob import WinCurve
from pipelines import audit
from pipelines.alternatives import last_season_totals
from pipelines.audit import (
    CHOOSING_SEED,
    PUBLISHING_SEED,
    SeasonSetup,
    check_season_is_open,
    fixture_margins,
    in_index_order,
    index_entry,
    later_trades,
    make_draws,
    points_change,
    prepare_trade,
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

BOX_SCORE = ["fgm", "fga", "fg3m", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"]
TRADE_DATE = pd.Timestamp("2023-02-06")
MODEL = MarginModel(home_advantage=2.0, weights={})
CURVE = WinCurve(intercept=0.0, slope=0.1)
HAWKS, BULLS = 1, 2
BEFORE = {HAWKS: 50.0, BULLS: 50.0}
AFTER = {HAWKS: 60.0, BULLS: 50.0}


def fixtures_on(*dates: str) -> pd.DataFrame:
    return pd.DataFrame(
        {"game_date": pd.to_datetime(list(dates)), "home_team_id": HAWKS, "away_team_id": BULLS}
    )


def test_trade_counts_from_the_day_after():
    fixtures = fixtures_on("2023-02-06", "2023-02-07")
    # Even teams leave the 2 points of home advantage. The trade is worth ten more.
    assert fixture_margins(fixtures, BEFORE, AFTER, TRADE_DATE, MODEL).tolist() == [2, 12]


def test_trade_counts_at_once_when_nobody_plays_on_trade_day():
    margins = fixture_margins(fixtures_on("2023-02-08"), BEFORE, AFTER, TRADE_DATE, MODEL)
    assert margins.tolist() == [12]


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


def test_a_trade_that_changes_nothing_changes_no_season():
    setup = league_setup()
    draws = make_draws(1, setup)
    before = simulate_version(setup, setup.no_trade_strength, draws)
    after = simulate_version(setup, dict(setup.no_trade_strength), draws)
    assert (before.wins == after.wins).all()
    assert (before.odds.won_title == after.odds.won_title).all()


def test_a_stronger_team_never_loses_wins_under_shared_draws():
    setup = league_setup()
    draws = make_draws(1, setup)
    before = simulate_version(setup, setup.no_trade_strength, draws)
    after = simulate_version(setup, setup.no_trade_strength | {2: 60.0}, draws)
    assert (after.wins[:, 1] >= before.wins[:, 1]).all()
    assert after.odds.won_title[:, 1].mean() > before.odds.won_title[:, 1].mean()


def test_choosing_and_publishing_use_different_luck():
    assert CHOOSING_SEED != PUBLISHING_SEED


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
