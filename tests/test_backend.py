"""Tests of the web server: what it accepts, what it refuses and what it sends back."""

import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import BoundedSemaphore, Event, Lock

import pytest
from fastapi.testclient import TestClient

from backend import main

EXAMPLE_FILE = Path("frontend/public/data/lab_example.json")
# The site's own league changes with every update, so most tests use one that never does.
DEADLINE_DAY_FILE = Path("tests/data/deadline_day_2026.json")
SITE = "https://mtaneja29.github.io"

# Two Bulls for two Timberwolves, a trade made on the day of the 2026 deadline.
DOSUNMU, PHILLIPS = 1630245, 1641763
DILLINGHAM, MILLER = 1642265, 1631159


def trade_of(*sides: tuple[str, list]) -> dict:
    """Write a request from pairs of a team and the players it sends."""
    return {"sides": [{"team": team, "sends": sends} for team, sends in sides]}


GOOD_TRADE = trade_of(("CHI", [DOSUNMU, PHILLIPS]), ("MIN", [DILLINGHAM, MILLER]))


class FakeSimulator:
    """Stands in for the real simulator, and counts how many trades it works on at once."""

    def __init__(self) -> None:
        self.trades = []
        self.running = 0
        self.most_running = 0
        self.counting = Lock()
        self.started = Event()
        self.may_finish = Event()
        self.may_finish.set()

    def simulate(self, trade: main.ProposedTrade) -> dict:
        with self.counting:
            self.trades.append(trade)
            self.running += 1
            self.most_running = max(self.most_running, self.running)
        self.started.set()
        self.may_finish.wait(timeout=10)
        with self.counting:
            self.running -= 1
        return {
            "trade_date": "2026-02-05",
            "simulated_seasons": 1,
            "teams": [{"abbreviation": trade.first_team}, {"abbreviation": trade.second_team}],
        }


@pytest.fixture
def simulator(monkeypatch) -> FakeSimulator:
    """Replace the simulator, but keep a real league and the real checks."""
    fake = FakeSimulator()
    monkeypatch.setattr(main, "LEAGUE_DAY_FILE", DEADLINE_DAY_FILE)
    monkeypatch.setattr(main, "TradeSimulator", lambda day: fake)
    return fake


@pytest.fixture
def client(simulator):
    """Start the server, so that its start-up work runs too."""
    with TestClient(main.app) as client:
        yield client


def abbreviations(response) -> list[str]:
    return [team["abbreviation"] for team in response.json()["teams"]]


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_the_saved_example_is_what_the_server_answers():
    example = json.loads(EXAMPLE_FILE.read_text(encoding="utf-8"))
    with TestClient(main.app) as client:
        response = client.post("/simulate", json=example["request"])
    assert response.status_code == 200
    assert response.json() == example["result"]


def test_teams_come_back_in_the_order_they_were_sent(client):
    swapped = {"sides": GOOD_TRADE["sides"][::-1]}
    assert abbreviations(client.post("/simulate", json=GOOD_TRADE)) == ["CHI", "MIN"]
    assert abbreviations(client.post("/simulate", json=swapped)) == ["MIN", "CHI"]


def test_the_same_trade_written_another_way_is_simulated_once(client, simulator):
    client.post("/simulate", json=GOOD_TRADE)
    rewritten = trade_of(("MIN", [MILLER, DILLINGHAM]), ("CHI", [PHILLIPS, DOSUNMU]))
    client.post("/simulate", json=rewritten)
    assert len(simulator.trades) == 1


def test_different_trades_are_simulated_separately(client, simulator):
    client.post("/simulate", json=GOOD_TRADE)
    client.post("/simulate", json=trade_of(("CHI", [DOSUNMU]), ("MIN", [DILLINGHAM])))
    assert len(simulator.trades) == 2


IMPOSSIBLE_TRADES = {
    "nobody sent by one side": trade_of(("CHI", [DOSUNMU]), ("MIN", [])),
    "six players": trade_of(("CHI", [1, 2, 3, 4, 5, 6]), ("MIN", [DILLINGHAM])),
    "a player twice": trade_of(("CHI", [DOSUNMU, DOSUNMU]), ("MIN", [DILLINGHAM])),
    "a player on the other team": trade_of(("CHI", [DILLINGHAM]), ("MIN", [MILLER])),
    "an unknown player": trade_of(("CHI", [999]), ("MIN", [DILLINGHAM])),
    "an unknown team": trade_of(("XYZ", [DOSUNMU]), ("MIN", [DILLINGHAM])),
    "one team twice": trade_of(("CHI", [DOSUNMU]), ("CHI", [PHILLIPS])),
}
WRONG_SHAPES = {
    "one side": trade_of(("CHI", [DOSUNMU])),
    "three sides": trade_of(("CHI", [DOSUNMU]), ("MIN", [DILLINGHAM]), ("BOS", [1])),
    "no sides": {},
    "a name instead of an id": trade_of(("CHI", ["Ayo Dosunmu"]), ("MIN", [DILLINGHAM])),
    "a truth value instead of an id": trade_of(("CHI", [True]), ("MIN", [DILLINGHAM])),
    "a number instead of a team": trade_of((41, [DOSUNMU]), ("MIN", [DILLINGHAM])),
    # Repeating this one back would fail, because it cannot be written as text.
    "half a character instead of a team": trade_of(("\ud800", [DOSUNMU]), ("MIN", [DILLINGHAM])),
    "a list": [],
}


@pytest.mark.parametrize(
    "body",
    [*IMPOSSIBLE_TRADES.values(), *WRONG_SHAPES.values()],
    ids=[*IMPOSSIBLE_TRADES, *WRONG_SHAPES],
)
def test_a_bad_trade_is_refused_with_one_readable_sentence(client, simulator, body):
    # Written out here, because the test client cannot encode half a character itself.
    response = client.post(
        "/simulate", content=json.dumps(body), headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert response.json()["detail"]
    assert simulator.trades == []


def test_a_body_that_is_not_json_is_refused(client):
    response = client.post(
        "/simulate", content="{sides", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


def test_the_largest_trade_allowed_is_not_too_large(client, simulator):
    players = json.loads(main.LEAGUE_DAY_FILE.read_text(encoding="utf-8"))["players"]
    first, second = ([one["id"] for one in players if one["team"] == team][:5] for team in (0, 1))
    response = client.post("/simulate", json=trade_of(("ATL", first), ("BOS", second)))
    assert response.status_code == 200
    assert len(simulator.trades) == 1


def test_a_huge_request_is_refused_before_it_is_read(client, simulator):
    huge = trade_of(("CHI", list(range(1_000))), ("MIN", [DILLINGHAM]))
    response = client.post("/simulate", json=huge, headers={"Origin": SITE})
    assert response.status_code == 413
    # Without this header the site could not tell a refusal from a server that is down.
    assert response.headers["access-control-allow-origin"] == SITE
    assert simulator.trades == []


def test_a_huge_request_that_hides_its_size_is_refused(client, simulator):
    pieces = (b"1," * 500 for _ in range(100))
    assert client.post("/simulate", content=pieces).status_code == 413
    assert simulator.trades == []


def ask_permission(client: TestClient, origin: str):
    """Send the question a browser asks before it posts JSON to another site."""
    return client.options(
        "/simulate",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )


@pytest.mark.parametrize("origin", [SITE, "http://localhost:5173", "http://127.0.0.1:5173"])
def test_the_site_may_call_the_server(client, origin):
    permission = ask_permission(client, origin)
    assert permission.status_code == 200
    assert permission.headers["access-control-allow-origin"] == origin
    refused = client.post("/simulate", json={}, headers={"Origin": origin})
    assert refused.headers["access-control-allow-origin"] == origin


@pytest.mark.parametrize(
    "origin", ["https://example.com", "http://mtaneja29.github.io", "http://localhost:3000"]
)
def test_other_sites_may_not(client, origin):
    permission = ask_permission(client, origin)
    assert permission.status_code == 400
    assert "access-control-allow-origin" not in permission.headers
    answer = client.get("/health", headers={"Origin": origin})
    assert "access-control-allow-origin" not in answer.headers


def test_two_trades_at_once_take_turns_while_health_answers(client, simulator):
    other_trade = trade_of(("CHI", [DOSUNMU]), ("MIN", [DILLINGHAM]))
    simulator.may_finish.clear()
    with ThreadPoolExecutor(max_workers=2) as visitors:
        answers = [
            visitors.submit(client.post, "/simulate", json=trade)
            for trade in (GOOD_TRADE, other_trade)
        ]
        assert simulator.started.wait(timeout=10)
        # Long enough for the second trade to start too, if nothing held it back.
        time.sleep(0.2)
        asked = time.monotonic()
        assert client.get("/health").status_code == 200
        # The simulations are still held back here, so only a blocked server would take longer.
        assert time.monotonic() - asked < 1
        assert not simulator.may_finish.is_set()
        simulator.may_finish.set()
    assert [answer.result().status_code for answer in answers] == [200, 200]
    assert len(simulator.trades) == 2
    assert simulator.most_running == 1


def test_a_trade_is_turned_away_when_too_many_are_waiting(client, simulator, monkeypatch):
    monkeypatch.setattr(main, "places", BoundedSemaphore(1))
    other_trade = trade_of(("CHI", [DOSUNMU]), ("MIN", [DILLINGHAM]))
    simulator.may_finish.clear()
    with ThreadPoolExecutor(max_workers=1) as visitor:
        first = visitor.submit(client.post, "/simulate", json=GOOD_TRADE)
        assert simulator.started.wait(timeout=10)
        turned_away = client.post("/simulate", json=other_trade)
        simulator.may_finish.set()
    assert first.result().status_code == 200
    assert turned_away.status_code == 429
    assert "busy" in turned_away.json()["detail"]
    # The place is free again.
    assert client.post("/simulate", json=other_trade).status_code == 200


def test_the_server_loads_only_light_packages():
    # A small server has none of these, and little memory. A new process is needed because the
    # other tests have loaded them all.
    check = (
        "import sys, backend.main\n"
        "print(*{'pandas', 'sklearn', 'ortools', 'scipy', 'xgboost', 'psycopg'} & set(sys.modules))"
    )
    loaded = subprocess.run(
        [sys.executable, "-c", check], capture_output=True, text=True, check=True
    )
    assert loaded.stdout.strip() == ""
