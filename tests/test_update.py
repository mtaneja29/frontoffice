"""Tests for the comparison an update prints before anything is published."""

import pandas as pd

from pipelines.update import roster_differences


def test_only_players_on_another_team_or_on_one_list_are_shown():
    ours = pd.DataFrame({"player_id": [1, 2, 3], "team_id": [10, 10, 20]})
    listed = pd.DataFrame({"player_id": [1, 2, 4], "team_id": [10, 20, 20]})
    # Player 1 agrees. Player 2 is on another team, 3 is missing there and 4 is missing here.
    assert roster_differences(ours, listed)["player_id"].tolist() == [2, 3, 4]
