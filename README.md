# FrontOffice

For a real NBA deadline trade, FrontOffice will compare three versions of the rest of the season for both teams:
no trade, the trade that happened, and the best alternative found under stated constraints.

**Status:** in progress. The data layer works. Models, simulator and site come next.

## Run it

You need [uv](https://docs.astral.sh/uv/). Docker is only needed for Postgres.

```
uv sync
uv run python -m pipelines.download      # about 66 MB into data/raw
uv run python -m pipelines.clean         # tidy tables into data/clean
uv run python -m pipelines.roster_check  # test the rosters on every deadline
uv run python -m pipelines.roster_check --deal 2022093
uv run pytest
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
| `pipelines/` | Offline jobs: download, clean, load and check. |
| `tests/` | Tests on a small made-up league whose answers can be worked out by hand. |

Sources, terms and known data problems are in [DATA.md](DATA.md).
