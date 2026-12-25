# FrontOffice

What would a season have looked like without a deadline trade? FrontOffice simulates the rest of an NBA season
with and without a real trade, for both teams.

**[Open the site](https://mtaneja29.github.io/frontoffice/)**

[![CI](https://github.com/mtaneja29/frontoffice/actions/workflows/ci.yml/badge.svg)](https://github.com/mtaneja29/frontoffice/actions/workflows/ci.yml)

![The Kyrie Irving trade, simulated for Dallas and Brooklyn](docs/audit.jpg)

## How it works

1. Rate each player from box scores dated before the trade.
2. Project each team's 240 minutes, with and without the trade, and add up the ratings.
3. Turn the gap between two teams into a win probability.
4. Play out the remaining games 10,000 times, using the same random draws for both versions, so that a
   difference comes from the trade and not from luck.

## How good is it so far?

The model was fitted on 4,670 games from 2016-17 to 2020-21, then scored on 1,007 games from 2021-22 that it had not seen.

| Prediction | Log loss (lower is better) | Winner picked |
|---|---|---|
| This model | 0.658 | 62.4% |
| Always favour the home team | 0.692 | 53.8% |

**Status:** in progress. This first version uses simple ratings. Stronger models, an Elo baseline and a search for
alternative trades come next.

**Limits:** box scores say little about defence, later trades are left out, and the published ranges cover luck in
the games but not mistakes in the ratings or projected minutes. The comparison is between model estimates. It does
not show that a front office was right or wrong.

## Run it

You need [uv](https://docs.astral.sh/uv/). Docker is only needed for Postgres.

```
uv sync
uv run python -m pipelines.download      # about 66 MB into data/raw
uv run python -m pipelines.clean         # tidy tables into data/clean
uv run python -m pipelines.roster_check  # test the rosters on every deadline
uv run python -m pipelines.roster_check --deal 2022093
uv run python -m pipelines.backtest      # fit and score the win model
uv run python -m pipelines.audit         # simulate the trade and write the site's JSON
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
| `model/` | The maths. `as_of.py` is the only way to get data for a date, so nothing from the future gets in. |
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
