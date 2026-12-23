import asyncio
import json
import os
import re
import time
import urllib.request
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, WebSocket
from pydantic import BaseModel, Field
from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import Session

from app.db import Base, SessionLocal, get_db
from app.models import Match, User
from app.realtime import hub
from app.security import get_current_user

router = APIRouter(prefix="/api/matches", tags=["chat"])
ws_router = APIRouter()

RATE_LIMIT = 5
RATE_WINDOW_SECONDS = 10
BLOCKED_WORDS = {"idiot", "stupid", "moron", "loser", "trash", "shut"}

_recent: dict[int, deque] = defaultdict(deque)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("matches.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    text = Column(String, nullable=False)
    created_at = Column(String, nullable=False)


class ChatBody(BaseModel):
    text: str = Field(min_length=1, max_length=200)


def to_dict(row: ChatMessage) -> dict:
    return {
        "type": "chat",
        "id": row.id,
        "name": row.name,
        "text": row.text,
        "created_at": row.created_at,
    }


def check_rate(user_id: int) -> None:
    now = time.monotonic()
    q = _recent[user_id]
    while q and now - q[0] > RATE_WINDOW_SECONDS:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Too many messages, wait a few seconds")
    q.append(now)


def moderate_local(text: str) -> bool:
    words = set(re.findall(r"[a-z]+", text.lower()))
    return bool(words & BLOCKED_WORDS)


def moderate_ai(text: str):
    """Returns True if blocked, False if allowed, None if the AI check is unavailable."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        return None
    body = json.dumps({
        "model": "llama-3.3-70b-versatile",
        "messages": [
            {"role": "system", "content": "Reply with exactly one word: ALLOW or BLOCK. Reply BLOCK if the message is abusive, hateful, threatening or spam."},
            {"role": "user", "content": text},
        ],
        "max_tokens": 3,
        "temperature": 0,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            answer = json.loads(resp.read())["choices"][0]["message"]["content"]
        return answer.strip().upper().startswith("BLOCK")
    except Exception:
        return None


def recent_messages(match_id: str) -> list[dict]:
    with SessionLocal() as db:
        rows = (
            db.query(ChatMessage)
            .filter(ChatMessage.match_id == match_id)
            .order_by(ChatMessage.id.desc())
            .limit(50)
            .all()
        )
        return [to_dict(r) for r in reversed(rows)]


@router.post("/{match_id}/chat")
async def post_chat(
    match_id: str,
    body: ChatBody,
    user: User = Depends(get_current_user),
):
    check_rate(user.id)
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Message is empty")

    if moderate_local(text):
        blocked = True
    else:
        verdict = await asyncio.to_thread(moderate_ai, text)
        blocked = verdict is True
    if blocked:
        raise HTTPException(status_code=422, detail="Message blocked by moderation")

    with SessionLocal() as db:
        if db.get(Match, match_id) is None:
            raise HTTPException(status_code=404, detail="Match not found")
        row = ChatMessage(
            match_id=match_id,
            user_id=user.id,
            name=user.name,
            text=text,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        payload = to_dict(row)

    hub.publish(f"chat:{match_id}", payload)
    return payload


@ws_router.websocket("/ws/chat")
async def chat_socket(websocket: WebSocket, matchId: str):
    await websocket.accept()
    key = f"chat:{matchId}"
    queue: asyncio.Queue = asyncio.Queue()
    hub.subscribe(key, queue)  # subscribe before reading history, so nothing is missed
    try:
        history = await asyncio.to_thread(recent_messages, matchId)
        seen = set()
        for m in history:
            seen.add(m["id"])
            await websocket.send_json(m)
        while True:
            msg = await queue.get()
            if msg["id"] in seen:
                continue  # already sent as history
            seen.add(msg["id"])
            await websocket.send_json(msg)
    except Exception:
        pass  # client disconnected
    finally:
        hub.unsubscribe(key, queue)