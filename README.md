# FrontOffice

What would a season have looked like without a deadline trade, or with a different one? FrontOffice simulates the
rest of an NBA season three ways for both teams: no trade, the real trade, and the best alternative found under
stated rules. You can also build a trade of your own and simulate it in your browser.

**[Open the site](https://mtaneja29.github.io/frontoffice/)**

Tested once on three seasons it had never seen, the model picked 67% of winners, about as well as Elo. It failed to
predict what trades change, and the site says so on every audit and simulated trade.

**Built with** Python, NumPy, scikit-learn, OR-Tools, React, TypeScript, Pyodide and GitHub Actions, by Mrigaj Taneja.

[![CI](https://github.com/mtaneja29/frontoffice/actions/workflows/ci.yml/badge.svg)](https://github.com/mtaneja29/frontoffice/actions/workflows/ci.yml)

![The audit page for James Harden for Darius Garland, with each team's simulated wins with and without the trade](docs/audit.jpg)

## How it works

1. Rate each player from box scores dated before the trade, with weights learned by ridge regression.
2. Project each team's 240 minutes, with and without the trade, and add up the ratings.
3. Add what box scores miss: how far each team has beaten expectations so far that season.
4. Turn the expected margin in each remaining game into a win probability.
5. Play out those games, the play-in and the playoffs 10,000 times. In each one, every team also turns out a little
   better or worse than expected. All versions share the same random draws, so luck has almost no part in the
   difference between them.
6. Search for each team's best alternative with any of the other 29 teams.

The site audits nine trades from the 2024, 2025 and 2026 deadlines, chosen by
[written rules](pipelines/choose_trades.py) that use nothing about how the seasons ended, plus the Kyrie Irving trade
that the audit was built on.

## Build your own trade

The Trade lab uses the rosters of one recent morning, and the page says which. Pick up to five players from each of two
teams and the site simulates the rest of the season with and without your trade. The published site needs no server for this.
The first simulation downloads Python and NumPy into your browser with [Pyodide](https://pyodide.org), about 9 MB, and
runs the same simulation code as the audits on your own device.

A [test](tests/test_league_day.py) checks that the simulator repeats the published numbers of an audited trade exactly,
and [another](frontend/tests/python.test.js) checks that Pyodide gives the same numbers as ordinary Python.

The Players page holds the ratings behind all of this, for every player who was on a team and had appeared by that
morning, with a radar to compare two of them, or one with the league average.

## How alternatives are found

An integer program (OR-Tools) picks who moves. The partner must not get weaker, one to three players go each way in
equal numbers, each team keeps its highest-rated regular, both sides send about the same playing time, and prices must
roughly match under two made-up price lists. The rules are not the NBA's and the prices are not salaries. The program
ranks trades by team strength. Greedy and random searches run beside it as baselines.

Counted before rounding, the program did as well as both baselines or better in 17 of the 20 searches. Even so, no
alternative found is worth more than 0.15 wins. In this model a trade mostly moves strength from one team to the
other, so a team that improves a lot needs a partner willing to get worse.

## How good is it?

The model was fitted on 2016-17 to 2020-21, chosen on 2021-22 and calibrated on 2022-23. It was then frozen and
tested once on the next three seasons. The [rules for that test](docs/FINAL_TEST.md) were committed before it was run.

**Predicting games: about as good as Elo.** Lower log loss is better.

| Model | Final test, 3,023 games | Winner picked | While choosing, 2021-22 |
|---|---|---|---|
| XGBoost | 0.6055 | 67% | 0.6357 |
| **Ridge, learned box-score weights (used)** | 0.6057 | 67% | 0.6303 |
| Game Score, a published formula | 0.6061 | 67% | 0.6334 |
| Elo | 0.6073 | 67% | 0.6315 |
| Always favour the home team | 0.6923 | 54% | 0.6924 |

The main question was ridge against Elo. The gap is 0.0016 with a 90% range of -0.0021 to 0.0054, so the test cannot
separate them. Game Score and XGBoost are too close to call as well. Ridge is used because it scored best on 2021-22,
which was the rule set beforehand, and because Elo does not know who is on a team.

**Predicting what a trade changes: it failed.** Across 152 cases of a team making a trade, scoring margins moved 0.80
points the opposite way for each point predicted (90% range -1.69 to 0.00), and the direction was right in 41% of
cases. In 2016-17 to 2022-23, partly the seasons it learned from, the same check had given 1.01 (0.65 to 1.38). A
separate rebuild from the raw files found no bug. Looking for reasons afterwards, wrong guesses about who would play
explain part of it, but not all. Read the audits as what the model estimates, not as forecasts.

**Wins ranges: right a month before the deadline, held less often than expected the day after.** From a month before, they held the real
total in 76 of 90 cases (84%, with 83% expected). From the day after, it was 70 of 90 (78%, with 85% expected).

**Limits:** box scores say little about defence, later trades are left out, and there is no injury news, so a star who
has missed many games counts for few minutes. The comparison is between model estimates. It does
not show that a front office was right or wrong.

## Tests

Every push runs more than 200 Python tests. Most use a small made-up league whose answers can be worked out by hand,
and none needs the raw NBA files.

- **No hindsight:** one test [scrambles everything after a date](tests/test_as_of.py) and checks that no roster
  or model input changes. A second makes sure the scrambling would expose a leak.
- **Trade search:** the integer program is [checked against every possible trade](tests/test_trade_search.py) on small
  rosters.
- **Simulator:** it must repeat a published audit exactly, in ordinary Python and in Pyodide.

The site is published only if they all pass.

## Run it

You need [uv](https://docs.astral.sh/uv/), and Node 26 for the site. The results are saved in the repo, so the tests
and the site work straight away:

```
uv sync
uv run pytest
cd frontend
npm ci
npm test       # downloads NumPy for Pyodide the first time
npm run dev
```

To move the Players page and the Trade lab to newer rosters, once the results below have been rebuilt:

```
uv run python -m pipelines.update
```

It downloads the newest files, rebuilds the ratings and saves the morning after the last results. It stops without
changing the site if the scores do not add up, a team does not have 82 games or the simulator no longer repeats the
audit. It also lists every player whose team differs from the source's own rosters, to look up by hand.

<details>
<summary>Rebuild every result from the raw data (about 10 minutes)</summary>

Run these in the main folder, in this order:

```
uv run python -m pipelines.download      # about 70 MB into data/raw
uv run python -m pipelines.clean         # tidy tables into data/clean
uv run python -m pipelines.roster_check  # test the rosters on every deadline
uv run python -m pipelines.roster_check --deal 2022093
uv run python -m pipelines.features      # what each lineup should produce, about a minute
uv run python -m pipelines.backtest      # fit and compare the models
uv run python -m pipelines.trade_check   # compare predicted trade effects with real ones
uv run python -m pipelines.range_check   # see how often the wins range holds
uv run python -m pipelines.choose_trades # apply the rules that pick the audited trades
uv run python -m pipelines.features --test
uv run python -m pipelines.final_test --final  # recompute the final test and compare it with the saved result
uv run python -m pipelines.audit         # audit all ten trades for the site, about 5 minutes
uv run python -m pipelines.report_page   # collect the results for the model report page
uv run python -m pipelines.update        # newest rosters for the Players page and the Trade lab
```

`git status` should show no changes before the last step. On another processor the last digit of a saved number can change. If
the final test then asks you to commit files, run `git checkout data/results` first.

</details>

<details>
<summary>Use Postgres instead of the CSV files</summary>

This needs Docker. Copy `.env.example` to `.env` and set a password in both lines, then:

```
docker compose up -d
uv run --env-file .env python -m pipelines.load_db
uv run --env-file .env python -m pipelines.roster_check
```

</details>

<details>
<summary>Run the Trade lab on a FastAPI server instead of in the browser</summary>

The published site does not need this. Start the server in the main folder, then the site in a second terminal, in
place of `npm run dev`:

```
uv run uvicorn backend.main:app --port 8010
```

```
cd frontend
npm run dev:server
```

</details>

## How it is organised

| Folder | Holds |
|---|---|
| `model/` | The maths. Lineups and ratings start from `as_of.py`, which returns only what was known on a date. |
| `pipelines/` | Offline jobs: download, clean, score the model and audit the trades. |
| `backend/` | An optional FastAPI server for the Trade lab. It checks a trade, calls `model/` and returns the result. |
| `frontend/` | The React and TypeScript site. It reads saved JSON, and the Trade lab runs `model/` in the browser. |
| `tests/` | Tests on a small made-up league whose answers can be worked out by hand. |

Sources, terms and known data problems are in [DATA.md](DATA.md).

## Credits and use

FrontOffice is a non-commercial portfolio project. It is not affiliated with, endorsed by or sponsored by the
NBA, its teams or SportsDataverse. Statistics come from [NBA.com](https://www.nba.com), partly through
[SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cleaned and modified here). Raw data is not
included, and NBA.com's terms apply to the underlying statistics. Team names are used only for identification.
Not for betting use.

The in-browser simulator uses [Pyodide](https://github.com/pyodide/pyodide) ([MPL 2.0](https://www.mozilla.org/MPL/2.0/)),
unmodified. Its loader is part of the built site, and its large files come from jsDelivr.
