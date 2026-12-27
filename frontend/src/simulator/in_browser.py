"""Run the Trade lab's simulator inside the visitor's browser, with the audits' own model."""

import json
from pathlib import Path

from model.what_if import ProposedTrade, TradeSimulator, league_day_from

SIMULATOR = TradeSimulator(
    league_day_from(json.loads(Path("league_day.json").read_text(encoding="utf-8")))
)


def simulate(request: str) -> str:
    """Take a trade as JSON text and return its result as JSON text."""
    first, second = json.loads(request)["sides"]
    trade = ProposedTrade(
        first_team=first["team"],
        first_sends=tuple(first["sends"]),
        second_team=second["team"],
        second_sends=tuple(second["sends"]),
    )
    return json.dumps(SIMULATOR.simulate(trade))
