"""The Trade lab's web server: check a proposed trade, simulate it and send back the result."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore, Lock
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StrictInt, StringConstraints
from starlette.middleware.body_limit import RequestBodyLimitMiddleware

from model.what_if import ProposedTrade, TradeSimulator, check_trade, league_day_from

LEAGUE_DAY_FILE = Path(__file__).parent / "data" / "league_day.json"
ALLOWED_ORIGINS = [
    "https://mtaneja29.github.io",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
# A trade of five players each way takes about 150 bytes.
LARGEST_REQUEST_BYTES = 2_000
REMEMBERED_TRADES = 100
# A simulation needs about 110 MB while it runs. Taking turns keeps several visitors at once
# within the 512 MB that a small server has.
one_simulation = Lock()
# On a small server a simulation can take several seconds. A longer queue would keep visitors
# waiting for minutes, and would work through trades whose visitors have already left.
MOST_AT_ONCE = 8
places = BoundedSemaphore(MOST_AT_ONCE)


class TradeSide(BaseModel):
    """One team in a trade and the ids of the players it sends."""

    # Refused by its shape, because a reply that repeats strange characters could fail.
    team: Annotated[str, StringConstraints(pattern="^[A-Z]{3}$")]
    sends: list[StrictInt]


class TradeRequest(BaseModel):
    """A trade between two teams. TradeRequest in frontend/src/api/types.ts must match it."""

    sides: tuple[TradeSide, TradeSide]


def in_standard_order(request: TradeRequest) -> ProposedTrade:
    """Sort the teams and players, so that one trade is always written the same way."""
    first, second = sorted(request.sides, key=lambda side: side.team)
    return ProposedTrade(
        first_team=first.team,
        first_sends=tuple(sorted(first.sends)),
        second_team=second.team,
        second_sends=tuple(sorted(second.sends)),
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Load the league and prepare the simulator before the first request."""
    day = league_day_from(json.loads(LEAGUE_DAY_FILE.read_text(encoding="utf-8")))
    app.state.day = day
    app.state.simulate = lru_cache(maxsize=REMEMBERED_TRADES)(TradeSimulator(day).simulate)
    yield


app = FastAPI(title="FrontOffice trade simulator", lifespan=lifespan)
app.add_middleware(RequestBodyLimitMiddleware, max_body_size=LARGEST_REQUEST_BYTES)
# Added last so that it runs first: a refused request still needs the header that lets the
# site read the reason.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
def explain_wrong_shape(request: Request, error: RequestValidationError) -> JSONResponse:
    """Put what is wrong with a request in one sentence, instead of FastAPI's list."""
    problem = error.errors()[0]
    place = ".".join(str(part) for part in problem["loc"])
    detail = f"This is not a trade the simulator can read. {place}: {problem['msg']}"
    return JSONResponse({"detail": detail}, status_code=422)


# Async, so that it answers even when every worker thread is waiting for a simulation.
@app.get("/health")
async def health() -> dict[str, str]:
    """Say that the server is awake."""
    return {"status": "ok"}


# Not async, so that FastAPI runs it in a worker thread and /health stays free to answer.
@app.post("/simulate")
def simulate(request: TradeRequest) -> dict:
    """Return the rest of the season without the trade and with it."""
    trade = in_standard_order(request)
    try:
        check_trade(app.state.day, trade)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not places.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="The simulator is busy with other trades. Try again in a minute.",
        )
    try:
        with one_simulation:
            result = app.state.simulate(trade)
    finally:
        places.release()
    teams = {team["abbreviation"]: team for team in result["teams"]}
    return {**result, "teams": [teams[side.team] for side in request.sides]}
