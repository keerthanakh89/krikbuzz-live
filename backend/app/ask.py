from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Ball

router = APIRouter(prefix="/api/matches", tags=["ask"])


class AskBody(BaseModel):
    question: str = Field(min_length=1, max_length=300)


@router.post("/{match_id}/ask")
def ask(match_id: str, body: AskBody, db: Session = Depends(get_db)):
    q = body.question.lower()
    innings = db.query(func.max(Ball.innings)).filter(Ball.match_id == match_id).scalar()
    if innings is None:
        raise HTTPException(status_code=404, detail="No balls for this match yet")

    if "top" in q and ("scor" in q or "bat" in q):
        row = (
            db.query(Ball.batter, func.sum(Ball.runs))
            .filter(Ball.match_id == match_id, Ball.extras.is_(None))
            .group_by(Ball.batter)
            .order_by(func.sum(Ball.runs).desc())
            .first()
        )
        if row is None:
            return {"answer": "No runs have been scored yet."}
        return {"answer": f"{row[0]} is the top scorer with {int(row[1])} runs off the bat."}

    if "score" in q or "run rate" in q:
        runs, wickets, legal = (
            db.query(func.sum(Ball.runs), func.sum(Ball.wicket), func.sum(Ball.is_legal))
            .filter(Ball.match_id == match_id, Ball.innings == innings)
            .one()
        )
        runs, wickets, legal = runs or 0, wickets or 0, legal or 0
        overs = f"{legal // 6}.{legal % 6}"
        rr = f"{runs / (legal / 6):.2f}" if legal else "0.00"
        return {"answer": f"Innings {innings}: {runs}/{wickets} in {overs} overs, run rate {rr}."}

    return {
        "answer": "I can only answer about the top scorer, the score, or the run rate from the stored balls right now."
    }