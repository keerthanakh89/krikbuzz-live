from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Ball, Match, Prediction, User
from app.security import get_current_user

router = APIRouter(prefix="/api/matches", tags=["predictions"])

BUCKETS = ["0-5", "6-10", "11+"]


class PredictionBody(BaseModel):
    innings: int = Field(ge=1, le=2)
    over: int = Field(ge=0)
    bucket: Literal["0-5", "6-10", "11+"]


def bucket_for(runs: int) -> str:
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def points_for(predicted: str, actual: str) -> int:
    if predicted == actual:
        return 10
    if abs(BUCKETS.index(predicted) - BUCKETS.index(actual)) == 1:
        return 3
    return 0


@router.post("/{match_id}/predictions")
def predict(
    match_id: str,
    body: PredictionBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")

    # Predictions are open only for the over after the one being bowled.
    # When that over's first ball is stored, match.over moves on, so the
    # window closes by itself. That is the lock.
    open_innings, open_over = match.innings, match.over + 1
    if (body.innings, body.over) != (open_innings, open_over):
        raise HTTPException(
            status_code=409,
            detail=f"Locked: predictions are open only for innings {open_innings}, over {open_over}",
        )

    db.add(
        Prediction(
            match_id=match_id,
            user_id=user.id,
            innings=body.innings,
            over=body.over,
            bucket=body.bucket,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="You already predicted this over")

    return {"status": "accepted", "innings": body.innings, "over": body.over, "bucket": body.bucket}


@router.get("/{match_id}/leaderboard")
def leaderboard(match_id: str, db: Session = Depends(get_db)):
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")

    # Total runs per over, computed once from stored balls.
    totals = {
        (innings, over): runs
        for innings, over, runs in db.query(Ball.innings, Ball.over, func.sum(Ball.runs))
        .filter(Ball.match_id == match_id)
        .group_by(Ball.innings, Ball.over)
        .all()
    }

    scores: dict[int, dict] = {}
    rows = (
        db.query(Prediction, User)
        .join(User, User.id == Prediction.user_id)
        .filter(Prediction.match_id == match_id)
        .all()
    )
    for pred, user in rows:
        entry = scores.setdefault(
            user.id,
            {"user_id": user.id, "name": user.name, "points": 0, "predictions": 0},
        )
        entry["predictions"] += 1

        # An over is scored once the match has moved past it.
        finished = pred.innings < match.innings or (
            pred.innings == match.innings and pred.over < match.over
        )
        if not finished:
            continue
        actual = bucket_for(totals.get((pred.innings, pred.over), 0))
        entry["points"] += points_for(pred.bucket, actual)

    board = sorted(scores.values(), key=lambda e: (-e["points"], e["name"]))
    return {"leaderboard": board}