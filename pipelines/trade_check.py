"""Test the audit's main claim: do predicted trade effects match what happened next?"""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from model.as_of import as_of
from model.player_value import STATS
from model.rosters import apply_deal, roster_on
from model.team_strength import PlayerPool, lineup_minutes, player_pool, team_rates
from pipelines.backtest import BOOTSTRAP_SAMPLES, REPORT_FILE
from pipelines.features import (
    CALIBRATION_SEASON,
    TRAIN_SEASONS,
    VALIDATION_SEASON,
    read_season_features,
)
from pipelines.league import load_league

RESULT_FILE = Path("data/results/trade_check.json")
FIRST_TRADE_DAY = 30
MIN_GAMES_BEFORE = 15
MIN_GAMES_AFTER = 10


def adjusted_margins(games: pd.DataFrame, home_advantage: float) -> pd.DataFrame:
    """Return every team's margin per game, allowing for home court and the opponent."""
    home = games[["game_date", "home_team_id", "away_team_id", "margin"]].copy()
    home["margin"] -= home_advantage
    away = home.assign(margin=-home["margin"])[
        ["game_date", "away_team_id", "home_team_id", "margin"]
    ]
    columns = ["game_date", "team_id", "opponent_id", "margin"]
    margins = pd.concat([home.set_axis(columns, axis=1), away.set_axis(columns, axis=1)])
    quality = margins.groupby("team_id")["margin"].mean()
    margins["margin"] += margins["opponent_id"].map(quality)
    return margins


def split_at_trade(
    margins: pd.DataFrame, team_id: int, trade_date: pd.Timestamp
) -> tuple[pd.Series, pd.Series]:
    """Return one team's margins before and after a trade. Games on the day itself are dropped."""
    team = margins[margins["team_id"] == team_id]
    earlier = team.loc[team["game_date"] < trade_date, "margin"]
    later = team.loc[team["game_date"] > trade_date, "margin"]
    return earlier, later


def lineup_events(pool: PlayerPool, roster: pd.DataFrame, team_id: int) -> pd.Series:
    """Return the box-score events a team's players should produce per game."""
    members = roster.loc[roster["team_id"] == team_id, "player_id"]
    return team_rates(pool, lineup_minutes(pool, list(members)))


def season_trades(season: int) -> pd.DataFrame:
    """Compare the predicted and real change in margin for each team in each trade."""
    league = load_league()
    model = json.loads(REPORT_FILE.read_text(encoding="utf-8"))["margin_model"]
    weights = pd.Series(model["weights"])[STATS]
    games = read_season_features(season)
    margins = adjusted_margins(games, model["home_advantage"])
    first_day = games["game_date"].min() + pd.Timedelta(days=FIRST_TRADE_DAY)

    trades = league.transactions
    trades = trades[(trades["kind"] == "Trade") & ~trades["is_superseded"]]
    trades = trades[trades["transaction_date"].between(first_day, games["game_date"].max())]
    rows = []
    for deal_id, deal in trades.groupby("deal_id"):
        trade_date = deal["transaction_date"].iloc[0]
        snapshot = as_of(league, trade_date)
        roster = roster_on(snapshot)
        try:
            traded = apply_deal(roster, deal)
        except ValueError:
            continue  # A player moved twice that day, so this deal cannot stand alone.
        pool = player_pool(snapshot)
        for team_id in sorted(set(deal["from_team_id"]) | set(deal["to_team_id"])):
            before = lineup_events(pool, roster, team_id)
            after = lineup_events(pool, traded, team_id)
            earlier, later = split_at_trade(margins, team_id, trade_date)
            if len(earlier) < MIN_GAMES_BEFORE or len(later) < MIN_GAMES_AFTER:
                continue
            rows.append(
                {
                    "deal_id": deal_id,
                    "team_season": f"{team_id}-{season}",
                    "predicted": float((after - before) @ weights),
                    "real": later.mean() - earlier.mean(),
                    # Averages over more games are steadier, so they count for more.
                    "weight": 1 / (1 / len(earlier) + 1 / len(later)),
                }
            )
    return pd.DataFrame(rows)


def weighted_slope(trades: pd.DataFrame) -> float:
    """Return how many real points came with each predicted point."""
    fitted = np.polyfit(trades["predicted"], trades["real"], 1, w=np.sqrt(trades["weight"]))
    return float(fitted[0])


def summarise(trades: pd.DataFrame, seasons: list[int]) -> dict:
    """Return the slope for a set of trades, with a 90% range from resampling deals."""
    # Both sides of a deal move together, so whole deals are resampled.
    by_deal = [rows for _, rows in trades.groupby("deal_id")]
    rng = np.random.default_rng(1)
    slopes = []
    for _ in range(BOOTSTRAP_SAMPLES):
        picks = rng.integers(len(by_deal), size=len(by_deal))
        slopes.append(weighted_slope(pd.concat([by_deal[pick] for pick in picks])))
    low, high = np.percentile(slopes, [5, 95])
    return {
        "seasons": seasons,
        "team_trades": len(trades),
        "team_seasons": int(trades["team_season"].nunique()),
        "right_direction": round(float((trades["predicted"] * trades["real"] > 0).mean()), 2),
        "slope": round(weighted_slope(trades), 2),
        "low": round(float(low), 2),
        "high": round(float(high), 2),
    }


def main() -> None:
    """Measure the slope on the seasons ridge learned from, and on later ones it did not."""
    later = [VALIDATION_SEASON, CALIBRATION_SEASON]
    with ProcessPoolExecutor(max_workers=4) as workers:
        learned = pd.concat(workers.map(season_trades, TRAIN_SEASONS), ignore_index=True)
        unseen = pd.concat(workers.map(season_trades, later), ignore_index=True)
    result = {
        "training": summarise(learned, TRAIN_SEASONS),
        "later": summarise(unseen, later),
        "all": summarise(pd.concat([learned, unseen]), [*TRAIN_SEASONS, *later]),
    }
    RESULT_FILE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
