import asyncio
from collections import defaultdict

from fastapi import APIRouter, Query, WebSocket

from app.db import SessionLocal
from app.matches import ball_to_dict
from app.models import Ball, Match

router = APIRouter()


class Hub:
    def __init__(self):
        self.subscribers = defaultdict(set)

    def subscribe(self, match_id, queue):
        self.subscribers[match_id].add(queue)

    def unsubscribe(self, match_id, queue):
        self.subscribers[match_id].discard(queue)

    def publish(self, match_id, message):
        # Must run on the event loop thread (see main.py).
        for queue in list(self.subscribers[match_id]):
            queue.put_nowait(message)


hub = Hub()


def replay_balls(match_id: str, since: int) -> list[dict]:
    with SessionLocal() as db:
        rows = (
            db.query(Ball)
            .filter(Ball.match_id == match_id, Ball.seq > since)
            .order_by(Ball.seq)
            .all()
        )
        return [ball_to_dict(b) for b in rows]


@router.websocket("/ws")
async def ws_endpoint(
    websocket: WebSocket,
    matchId: str = Query(...),
    since: int = Query(0, ge=0),
):
    with SessionLocal() as db:
        match_exists = db.get(Match, matchId) is not None
    if not match_exists:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    queue: asyncio.Queue = asyncio.Queue()
    hub.subscribe(matchId, queue)  # subscribe before replay so nothing is missed
    try:
        last_sent = since
        for msg in await asyncio.to_thread(replay_balls, matchId, since):
            await websocket.send_json(msg)
            last_sent = msg["seq"]

        while True:
            msg = await queue.get()
            if msg["seq"] <= last_sent:
                continue  # already sent during replay
            await websocket.send_json(msg)
            last_sent = msg["seq"]
    except Exception:
        pass  # client disconnected
    finally:
        hub.unsubscribe(matchId, queue)