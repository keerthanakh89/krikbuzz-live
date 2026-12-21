import random
import threading
import time
from datetime import datetime, timezone

from sqlalchemy import func

from app.db import Base, SessionLocal, engine
from app.models import Ball, Match

MATCH_ID = "demo"
BALL_INTERVAL_SECONDS = 3
OVERS_PER_INNINGS = 20
BATTERS = ["R. Sharma", "S. Gill", "V. Kohli", "S. Iyer"]
BOWLERS = ["J. Bumrah", "M. Siraj", "K. Yadav", "H. Pandya"]
RUN_CHOICES = [0, 1, 2, 3, 4, 6]
RUN_WEIGHTS = [30, 30, 10, 2, 18, 10]


class SimState:
    def __init__(self, last_seq: int):
        self.seq = last_seq
        self.innings = 1
        self.over = 0
        self.legal_in_over = 0
        self.batter_idx = 0
        self.bowler_idx = 0

    @property
    def batter(self) -> str:
        return BATTERS[self.batter_idx % len(BATTERS)]

    @property
    def bowler(self) -> str:
        return BOWLERS[self.bowler_idx % len(BOWLERS)]


def next_ball(state: SimState) -> dict:
    state.seq += 1
    runs = random.choices(RUN_CHOICES, RUN_WEIGHTS)[0]

    roll = random.random()
    extras = None
    is_legal = True
    if roll < 0.04:
        extras = "wide"
        is_legal = False
        runs = 1
    elif roll < 0.08:
        extras = "no-ball"
        is_legal = False
        runs = 1

    wicket = 1 if is_legal and random.random() < 0.05 else 0

    ball = {
        "seq": state.seq,
        "innings": state.innings,
        "over": state.over,
        "ball_in_over": state.legal_in_over,
        "batter": state.batter,
        "bowler": state.bowler,
        "runs": runs,
        "extras": extras,
        "is_legal": 1 if is_legal else 0,
        "wicket": wicket,
    }

    if is_legal:
        state.legal_in_over += 1
    if wicket:
        state.batter_idx += 1

    if state.legal_in_over == 6:
        state.legal_in_over = 0
        state.over += 1
        state.bowler_idx += 1
        if state.over >= OVERS_PER_INNINGS:
            state.over = 0
            state.innings = 2 if state.innings == 1 else 1

    return ball


def to_message(data: dict) -> dict:
    return {
        "type": "ball",
        "seq": data["seq"],
        "innings": data["innings"],
        "over": data["over"],
        "ball_in_over": data["ball_in_over"],
        "batter": data["batter"],
        "bowler": data["bowler"],
        "runs": data["runs"],
        "extras": data["extras"],
        "is_legal": bool(data["is_legal"]),
        "wicket": bool(data["wicket"]),
        "commentary": None,
    }


def ensure_demo_match(db) -> Match:
    match = db.get(Match, MATCH_ID)
    if match is None:
        match = Match(id=MATCH_ID, title="Demo T20 Match", status="live")
        db.add(match)
        db.commit()
    return match


def load_state(db, match: Match) -> SimState:
    last_seq = db.query(func.max(Ball.seq)).filter(Ball.match_id == MATCH_ID).scalar() or 0
    state = SimState(last_seq)
    state.innings = match.innings
    state.over = match.over
    state.legal_in_over = match.legal_in_over
    state.batter_idx = match.batter_idx
    state.bowler_idx = match.bowler_idx
    return state


def save_state(match: Match, state: SimState) -> None:
    match.innings = state.innings
    match.over = state.over
    match.legal_in_over = state.legal_in_over
    match.batter_idx = state.batter_idx
    match.bowler_idx = state.bowler_idx


def run_forever(on_ball=None) -> None:
    with SessionLocal() as db:
        match = ensure_demo_match(db)
        state = load_state(db, match)

    while True:
        data = next_ball(state)
        with SessionLocal() as db:
            match = ensure_demo_match(db)
            db.add(
                Ball(
                    match_id=MATCH_ID,
                    created_at=datetime.now(timezone.utc).isoformat(),
                    **data,
                )
            )
            save_state(match, state)
            db.commit()  # save to the database before broadcasting
        if on_ball is not None:
            on_ball(to_message(data))
        time.sleep(BALL_INTERVAL_SECONDS)


def start_simulator(on_ball=None) -> None:
    Base.metadata.create_all(bind=engine)
    thread = threading.Thread(target=run_forever, kwargs={"on_ball": on_ball}, daemon=True)
    thread.start()