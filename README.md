# FrontOffice

What would a season have looked like without a deadline trade, or with a different one? FrontOffice simulates the
rest of an NBA season three ways for both teams: no trade, the real trade, and the best alternative found under
stated rules.

**[Open the site](https://mtaneja29.github.io/frontoffice/)**

[![CI](https://github.com/mtaneja29/frontoffice/actions/workflows/ci.yml/badge.svg)](https://github.com/mtaneja29/frontoffice/actions/workflows/ci.yml)

![The Kyrie Irving trade, simulated for Dallas and Brooklyn](docs/audit.jpg)

## How it works

1. Rate each player from box scores dated before the trade, with weights learned by ridge regression.
2. Project each team's 240 minutes, with and without the trade, and add up the ratings.
3. Add what box scores miss: how far each team has beaten expectations so far that season.
4. Turn the expected margin in each remaining game into a win probability.
5. Play out those games, the play-in and the playoffs 10,000 times, using the same random draws for every
   version, so that a difference comes from the trade and not from luck.
6. Search for each team's best alternative with any of the other 29 teams.

## How alternatives are found

An integer program (OR-Tools) picks who moves. The partner must not get weaker, one to three players go each way in
equal numbers, each team keeps its highest-rated regular, both sides send about the same playing time, and prices must
roughly match under two made-up price lists. The rules are not the NBA's and the prices are not salaries. The program
ranks trades by team strength. Greedy and random searches run beside it as baselines.

For the Irving trade the best alternative found for either team is worth about 0.1 wins. In this model a trade mostly
moves strength from one team to the other, so a team that improves a lot needs a partner willing to get worse.

## How good is it?

Models were fitted on 4,670 games from 2016-17 to 2020-21 and compared on 1,007 games from 2021-22. The last
column repeats the comparison on 1,010 games from 2022-23. Lower log loss is better.

| Model | Log loss 2021-22 | Winner picked 2021-22 | Log loss 2022-23 |
|---|---|---|---|
| **Ridge, learned box-score weights (used)** | 0.630 | 65.3% | 0.637 |
| Elo | 0.631 | 65.4% | 0.642 |
| Game Score, a published formula | 0.633 | 64.6% | 0.638 |
| XGBoost | 0.636 | 64.3% | 0.637 |
| Always favour the home team | 0.692 | 53.8% | 0.681 |

Ridge was chosen because it scored best on 2021-22, which was the rule set beforehand. Its lead is small: 0.0032 over
Game Score (90% range 0.0010 to 0.0053), and Game Score did slightly better inside the training seasons. Elo is close
behind but cannot judge a trade, because it does not know who is on a team. XGBoost did not beat ridge on 2021-22,
so it is not used.

**Do results follow the trade estimates?** On average, yes. Across 300 cases of a team making a trade from 2016-17 to
2022-23, scoring margins moved by 1.01 points for each point predicted (90% range 0.65 to 1.38). On the 89 cases from
seasons the weights were not learned from, it was 1.30 (0.47 to 2.22). Single trades are much harder to call: the
direction was right in 58% of cases. This shows that results moved with the estimates, not that the trades caused
all of the change.

**Status:** in progress. More trades and a live trade simulator come next. The
2023-24 to 2025-26 seasons are being kept for one final test.

**Limits:** box scores say little about defence, later trades are left out, and the published ranges do not
cover mistakes in projected minutes or changes in how a player performs. The comparison is between model estimates. It does
not show that a front office was right or wrong.

## Run it

You need [uv](https://docs.astral.sh/uv/). Docker is only needed for Postgres.

```
uv sync
uv run python -m pipelines.download      # about 66 MB into data/raw
uv run python -m pipelines.clean         # tidy tables into data/clean
uv run python -m pipelines.roster_check  # test the rosters on every deadline
uv run python -m pipelines.roster_check --deal 2022093
uv run python -m pipelines.features      # what each lineup should produce, about a minute
uv run python -m pipelines.backtest      # fit and compare the models
uv run python -m pipelines.trade_check   # compare predicted trade effects with real ones
uv run python -m pipelines.audit         # search, simulate and write the site's JSON, about two minutes
uv run pytest
```

For the site you need Node 26:

```
cd frontend
npm ci
npm run dev
```

To use Postgres instead of the CSV files, copy `.env.example` to `.env` and set a password in both lines, then:

```
docker compose up -d
uv run --env-file .env python -m pipelines.load_db
uv run --env-file .env python -m pipelines.roster_check
```

## How it is organised

| Folder | Holds |
|---|---|
| `model/` | The maths. Lineups and ratings start from `as_of.py`, which returns only what was known on a date. |
| `pipelines/` | Offline jobs: download, clean, score the model and simulate the trade. |
| `frontend/` | The React and TypeScript site. It reads saved JSON, so it needs no server. |
| `tests/` | Tests on a small made-up league whose answers can be worked out by hand. |

Sources, terms and known data problems are in [DATA.md](DATA.md).

## Credits and use

FrontOffice is a non-commercial portfolio project. It is not affiliated with, endorsed by or sponsored by the
NBA, its teams or SportsDataverse. Statistics come from [NBA.com](https://www.nba.com), partly through
[SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cleaned and modified here). Raw data is not
included, and NBA.com's terms apply to the underlying statistics. Team names are used only for identification.
Not for betting use.
