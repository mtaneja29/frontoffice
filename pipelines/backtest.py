"""Score win predictions on past games, using only what was known each morning."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from model.as_of import League, as_of
from model.rosters import roster_on
from model.team_strength import lineup, player_pool, team_budgets, team_strength
from model.win_prob import WinModel, brier_score, log_loss, win_prob
from pipelines.league import load_league

RESULTS_DIR = Path("data/results")
WIN_MODEL_FILE = RESULTS_DIR / "win_model.json"
TRAIN_SEASONS = [2017, 2018, 2019, 2020, 2021]
VALIDATION_SEASON = 2022
# Rosters are incomplete until most players have appeared, so early games are left out.
SKIPPED_DAYS = 30
BUBBLE_START = pd.Timestamp("2020-07-30")


def scored_games(league: League, season: int) -> pd.DataFrame:
    """Return the regular-season games a model is trained or judged on."""
    games = league.games
    games = games[(games["season"] == season) & (games["season_type"] == "regular-season")]
    first_day = games["game_date"].min() + pd.Timedelta(days=SKIPPED_DAYS)
    # The 2020 bubble was played at one neutral site, so home advantage did not apply.
    in_bubble = (season == 2020) & (games["game_date"] >= BUBBLE_START)
    return games[(games["game_date"] >= first_day) & ~in_bubble]


def strengths_before_games(season: int) -> pd.DataFrame:
    """Return each game with both teams' strength that morning."""
    league = load_league()
    rows = []
    for game_date, games in scored_games(league, season).groupby("game_date"):
        snapshot = as_of(league, game_date)
        pool = player_pool(snapshot)
        rosters = roster_on(snapshot).groupby("team_id")["player_id"].apply(list)
        strengths = {}
        for team_id in pd.concat([games["home_team_id"], games["away_team_id"]]):
            players = lineup(pool, rosters[team_id], team_budgets(pool, rosters[team_id]))
            strengths[team_id] = team_strength(players, pool.replacement)
        for game in games.itertuples():
            rows.append(
                {
                    "game_id": game.game_id,
                    "season": season,
                    "home_strength": strengths[game.home_team_id],
                    "away_strength": strengths[game.away_team_id],
                    "home_won": game.home_points > game.away_points,
                }
            )
    return pd.DataFrame(rows)


def fit_win_model(games: pd.DataFrame) -> WinModel:
    """Fit home advantage and the value of a strength gap."""
    gap = (games["home_strength"] - games["away_strength"]).to_numpy().reshape(-1, 1)
    # Zero alpha switches off the penalty, leaving an ordinary logistic regression.
    fitted = LogisticRegression(alpha=0).fit(gap, games["home_won"])
    return WinModel(intercept=float(fitted.intercept_[0]), slope=float(fitted.coef_[0, 0]))


def scores(probability: np.ndarray, games: pd.DataFrame) -> dict[str, float]:
    """Return log loss, Brier score and accuracy for one set of predictions."""
    home_won = games["home_won"].to_numpy()
    return {
        "log_loss": round(log_loss(probability, home_won), 4),
        "brier": round(brier_score(probability, home_won), 4),
        "accuracy": round(float(((probability > 0.5) == home_won).mean()), 4),
    }


def main() -> None:
    """Fit on the training seasons, score on the validation season and save both."""
    seasons = [*TRAIN_SEASONS, VALIDATION_SEASON]
    with ProcessPoolExecutor(max_workers=4) as workers:
        games = pd.concat(workers.map(strengths_before_games, seasons))
    train = games[games["season"].isin(TRAIN_SEASONS)]
    validation = games[games["season"] == VALIDATION_SEASON]
    model = fit_win_model(train)

    home_rate = np.full(len(validation), train["home_won"].mean())
    predicted = win_prob(model, validation["home_strength"], validation["away_strength"])
    report = {
        "intercept": model.intercept,
        "slope": model.slope,
        "train_seasons": TRAIN_SEASONS,
        "train_games": len(train),
        "validation_season": VALIDATION_SEASON,
        "validation_games": len(validation),
        "simple_ratings": scores(predicted, validation),
        "home_team_only": scores(home_rate, validation),
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    WIN_MODEL_FILE.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
