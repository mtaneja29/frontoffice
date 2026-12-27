# The final test

Written before any model was scored on 2023-24, 2024-25 or 2025-26. The commit that adds this file is older than the
commit that adds the result, `data/results/final_test.json`.

## What is tested

- **Games:** every regular-season game of the three seasons from day 30 onwards.
- **Models:** ridge (used in the audits), Elo, Game Score, XGBoost, and always favouring the home team.
- **Fitting:** weights come from 2016-17 to 2020-21. Every model's win curve comes from 2022-23. Nothing is fitted on
  the test seasons. Elo and the team adjustments keep updating, but only from games already played.
- **Simulator:** every team's strength drifts by a random amount in each simulated season, typically 3 points a game.
  The size was chosen on 2016-17 to 2018-19 and 2020-21, using the ridge weights learned from those seasons and the
  win curve from 2022-23.
- **Trades:** the trades to audit were chosen by the rules in `pipelines/choose_trades.py`, before this test.

## How the result is read

1. **The main question is ridge against Elo**, on log loss over the three seasons together. Everything else is
   secondary.
2. The gap comes with a 90% range from resampling whole weeks. If the range is wholly above zero, ridge did better. If
   it is wholly below zero, ridge did worse. If it includes zero, the test cannot separate them, whichever number
   is lower.
3. In a rehearsal on 2021-22 and 2022-23, ridge, Elo, Game Score and XGBoost were too close to separate. The same may
   happen here.
4. The audits use ridge whatever happens, because Elo does not know who is on a team and so cannot judge a trade. If
   ridge does worse, the site and the README say so.
5. **Wins range:** a team's real total is compared with its simulated range from two dates, 30 days before the trade
   deadline and the day after it. The share inside is set against the share the simulator expected. Teams in one
   season share games, so the 90 cases are not independent. There is no pass mark: both shares are published.
6. **Trade estimates:** the slope of real change on predicted change, over every trade that applies to that morning's
   rosters. A trade counts if it was made on day 30 or later, and a team counts if it played at least 15 games
   before it (from day 10) and 10 after. With about 150 cases it is weak evidence. It may show that the estimates
   carry some signal, but not how large the effect is.

## Running it

It is run once, on committed code. The commit and a hash of every data file are saved with the result. Running it
again compares and never overwrites. If it stops with an error before saving, only that error is fixed, and the fix
is listed here. If a mistake is found after the result is known, the first result stays and the correction is shown
beside it.

## Limits known beforehand

- The schedule used is the one that was really played, so postponed games sit on their new dates.
- The file has no neutral-site mark, so the few neutral games keep a home advantage.
- The list of trades keeps deals as they were announced. Mark Williams to the Lakers in February 2025 was cancelled
  two days later. It is not scored as a trade, but rosters that week still show it.

## What happened

Added after the test was run on commit `f3e6007`. Nothing in the model was changed because of it.

- **Ridge against Elo:** log loss 0.6057 against 0.6073 over 3,023 games. The gap is 0.0016, with a 90% range of
  -0.0021 to 0.0054, so the test cannot separate them. Game Score and XGBoost are also too close to call.
- **Wins range:** it held the real total in 76 of 90 cases from 30 days before the deadline (84%, expected 83%), and in
  70 of 90 from the day after it (78%, expected 85%).
- **Trade estimates failed.** Over 152 cases, margins moved 0.80 points the opposite way for each point predicted, with
  a 90% range of -1.69 to 0.00. The direction was right in 41% of cases.

### Looking for reasons, after seeing the result

These checks were not planned, so they are clues and not tests. Their scripts are not in this repository.

- The result was worked out again from the raw files with separate code. All 452 cases since 2016-17 match.
- If the estimates were right on average, a result this bad would almost never come up by chance. If they said nothing
  at all, it would come up about one time in twenty. So the estimates showed no value in these seasons, but it is not
  shown that they point the wrong way.
- Four trades were skipped because one of their players moved twice that day, the Siakam and Butler trades among them.
  Adding same-day trades together brings the slope to -0.31 (-1.03 to 0.41). That is still no evidence that the
  estimates work.
- Teams losing on purpose, later trades and arrivals who did not play do not explain it.
- Wrong guesses about minutes explain only part of it. With the minutes players really went on to play, margins did
  follow the ratings (slope 1.29). But even allowing for who played, margins still moved against the estimates, and we
  do not know why.

### Correction

- The rules above say that a trade counts from day 30. The code counts 30 days from the first game with features, which
  is day 10, so trades counted from day 40. No trade in the test seasons fell between the two.
