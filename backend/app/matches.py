from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Ball, Match

router = APIRouter(prefix="/api/matches", tags=["matches"])


def ball_to_dict(b: Ball) -> dict:
    return {
        "type": "ball",
        "seq": b.seq,
        "innings": b.innings,
        "over": b.over,
        "ball_in_over": b.ball_in_over,
        "batter": b.batter,
        "bowler": b.bowler,
        "runs": b.runs,
        "extras": b.extras,
        "is_legal": bool(b.is_legal),
        "wicket": bool(b.wicket),
        "commentary": b.commentary,
    }


@router.get("/{match_id}")
def match_state(match_id: str, db: Session = Depends(get_db)):
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return {
        "id": match.id,
        "title": match.title,
        "innings": match.innings,
        "current_over": match.over,
        "open_over": match.over + 1,
    }


@router.get("/{match_id}/balls")
def list_balls(
    match_id: str,
    since: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Ball)
        .filter(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq)
        .all()
    )
    return {"balls": [ball_to_dict(b) for b in rows]}