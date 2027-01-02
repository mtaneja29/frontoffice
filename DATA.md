# Data sources

Raw files are never committed. `python -m pipelines.download` fetches them, and
[data/manifest.csv](data/manifest.csv) records each file's address, size, SHA-256 hash and download date.
The download stops if a file no longer matches its recorded hash. The exceptions are the NBA.com trades file and the
files of the season being played, which keep growing. `python -m pipelines.update` downloads those again and records
the new versions. Later rows do not change the audits, because each uses only what was known on its date.

| Source | Files | Version | Terms |
|---|---|---|---|
| [SportsDataverse data releases](https://github.com/sportsdataverse/sportsdataverse-data/releases) | Player and team game logs, schedules, season rosters and inactive lists, 2015-16 to 2026-27 | Finished seasons downloaded 25 December 2026, 2026-27 on the date in the manifest | Compilation is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The statistics come from NBA.com, so its terms also apply. |
| [NBA.com](https://www.nba.com) player movement file (address in `pipelines/download.py`) | Trades, signings, waivers and claims since July 2015 | Downloaded on the date in the manifest | NBA.com terms of use, last updated 13 July 2026 |

Statistics: [NBA.com](https://www.nba.com). Data: [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) (sportsdataverse.org), CC BY 4.0, cleaned and modified here.

**Permitted use.** NBA.com's terms limit its statistics to news reporting or private, non-commercial use, with
attribution, and restrict sites that offer a comprehensive, regularly updated statistics database. This project
is non-commercial and publishes its own model results, with the names, records and schedule needed to read
them: no box scores, game logs, logos or player photos.

## Published files

`python -m pipelines.update` works these out from the sources above, using only games and moves from before the
date shown on the site. The exceptions are the remaining schedule and the listed positions, which are as of the
download. The files are snapshots. They are updated by hand a few times a season, not daily.

| File | Used by | Contents |
|---|---|---|
| `frontend/public/data/league.json` | Players page and Trade lab | Teams with their records. For each player: name, position, team, our rating and its range, expected minutes, share of games played, two made-up prices, and his percentiles in eight skills. |
| `backend/data/league_day.json` | Trade lab simulator, in the browser or on a server | The remaining schedule, team strength adjustments, and for each player his recent minutes, share of games played and estimated value, with 100 refits of that value. |
| `frontend/public/data/lab_example.json` | Trade lab | One finished simulation of a made-up trade: two stars swapped, picked by a rule in `pipelines/league_day.py`. |

Records, names, positions and the schedule are facts from the sources. The only playing statistics given as
numbers are a player's average minutes over his last ten games, the share of games he played, and the two
multiplied together (expected minutes). Shooting, rebounding and the rest appear only as percentiles, but the
blended rates behind a player's rating can be worked back from the refits and the published weights. Those
rates mix two seasons and are pulled towards replacement level, so they are not his real averages. The
ratings, values and ranges are this project's own estimates, and the prices are not salaries. The remaining
schedule is the one the source listed at the download.

`tests/data/deadline_day_2026.json` is the simulator's file for 5 February 2026. It lets the tests check the simulator
against a published audit, and never changes.

## Known quirks

- Seasons are named by the year they end in: 2023 means 2022-23.
- The files called game rosters hold only the players who were inactive for each game.
- Season rosters show a player's last team that season, so only the listed position is used.
- The player logs have no play-in or NBA Cup final games.
- Draft picks and cash appear as "draft consideration", with no count.
- Two trades are listed twice because they were reworked (James Harden 2021, Bol Bol 2022). `is_superseded` marks the first listing.
- A few trades were cancelled later with no reversal in the file (Mark Williams to the Lakers, 2025), and a few
  real moves are missing. `is_superseded` marks the Williams trade too. Every audited trade is therefore checked against later games.
- Some players were traded twice in one day. Five deals made in the 30 days up to a deadline (2018113, 2023027, 2024031, 2025030, 2025044)
  cannot be applied to that morning's rosters, so they are not audited.
- Rosters are incomplete in the first weeks of a season, before every player has appeared somewhere.
- Schedules are as played, so 2019-20 lists only the games that took place.
- Postponed games appear on the date they were played, not the date first scheduled.

## Checks

- Player points add up to the team score in every game of every season. `pipelines/clean.py` stops if they do not.
- On each of the 11 trade deadlines, the rebuilt rosters are compared with who played or was listed inactive in
  the next 14 days. Of 4,728 players compared, one was on the wrong team and one was missing:
  - John Tonje, 2026: his move to Boston is not in the trade file.
  - Mike Tobey, 2017: his 10-day contract covered a game on the eleventh day.

  Not covered: 108 players on our rosters who were not seen in those 14 days, and 682 with a transaction in them.
  Run `python -m pipelines.roster_check` to repeat it.
