# Data sources

Raw files are never committed. `python -m pipelines.download` fetches them, and
[data/manifest.csv](data/manifest.csv) records each file's address, size, SHA-256 hash and download date.
The download stops if a file no longer matches its recorded hash.

| Source | Files | Version | Terms |
|---|---|---|---|
| [SportsDataverse data releases](https://github.com/sportsdataverse/sportsdataverse-data/releases) | Player and team game logs, schedules, season rosters and inactive lists, 2015-16 to 2025-26 | Downloaded 25 December 2026 | Compilation is CC BY 4.0. The statistics come from NBA.com, so its terms also apply. |
| [NBA.com player movement file](https://stats.nba.com/js/data/playermovement/NBA_Player_Movement.json) | Trades, signings, waivers and claims since July 2015 | Downloaded 25 December 2026 | [NBA.com terms of use](https://www.nba.com/termsofuse) |

Statistics: NBA.com, through SportsDataverse where noted.

**Permitted use.** NBA.com's terms limit its statistics to news reporting or private, non-commercial use, with
attribution. Whether a public portfolio site counts is unclear, so nothing is published until that is decided.

## Known quirks

- Seasons are named by the year they end in: 2023 means 2022-23.
- The files called game rosters hold only the players who were inactive for each game.
- Season rosters show a player's last team that season, so only the listed position is used.
- The player logs have no play-in or NBA Cup final games.
- Draft picks and cash appear as "draft consideration", with no count.
- Two trades are listed twice because they were reworked (James Harden 2021, Bol Bol 2022). `is_superseded` marks the first listing.
- Postponed games appear on the date they were played, not the date first scheduled.

## Checks

- Player points add up to the team score in all 28,256 team games. `pipelines/clean.py` stops if they do not.
- On each of the 11 trade deadlines, the rebuilt rosters are compared with who played in the next 14 days. Of
  3,924 players checked, none was on the wrong team and none was missing. Players who changed teams in those
  14 days are left out. Run `python -m pipelines.roster_check` to repeat it.
