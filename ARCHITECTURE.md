# Architecture

## Overview

```
Browser (frontend/index.html)
   |  REST (JSON)                 |  WebSocket /ws?matchId&since
   v                              v
FastAPI app (backend/app/main.py)
   routers: auth, matches, predictions, ask, realtime
   |                              ^
   v                              | hub.publish(ball)
SQLite (krikbuzz.db)  <--  simulator thread (writes ball + state, then publishes)
```

## Data model

- `matches`: id, title, innings, over, legal_in_over, batter_idx, bowler_idx. The last five fields hold the simulator's state so restarts continue the same over.
- `balls`: match_id, seq, innings, over, ball_in_over, batter, bowler, runs, extras, is_legal, wicket. Unique on (match_id, seq), so no sequence number can be stored twice.
- `users`: id, email (unique), name, password_hash, role. Passwords are stored as bcrypt hashes.
- `predictions`: match_id, user_id, innings, over, bucket. Unique on (match_id, user_id, innings, over), so one prediction per fan per over, enforced by the database.

## Key flows

**Ball delivery.** The simulator builds a ball, then writes the ball row and the match state in one commit. Only after the commit does it hand the message to the hub, through `call_soon_threadsafe`, because the simulator runs in a background thread.

**Reconnect.** A client connects with `since=<last seq>`. The server subscribes the socket to the hub first, then sends every stored ball after `since`, then sends live balls. Any live ball with a sequence number already sent is skipped, so nothing is missed and nothing is duplicated.

**Predictions.** Only one over is open: `match.over + 1`. Once the simulator moves on, that over can no longer be predicted, so the lock needs no extra timer. A duplicate is rejected by the unique constraint.

**Scoring.** Points are computed when the leaderboard is requested, from the stored balls. Overs that are finished get scored; the open over does not.

**Ask the match.** The server answers with SQL queries on stored balls, not with a language model. Every number comes from a query, and a question it does not recognise gets a refusal, so it cannot invent a figure.

## Trade-offs

- **SQLite:** zero setup and easy to explain, but one writer at a time and it is wiped on free-host redeploys. Postgres would be the next step.
- **Simulator and hub in one process:** simple, but only one instance can run. A second instance would have its own hub and miss the other's balls. Redis pub/sub fixes this (G1).
- **Scoring on read:** always correct and simple, but every leaderboard request recalculates. At scale, store points when each over ends.
- **Ask without an LLM:** numbers are always right, but it answers only a few kinds of question. An LLM could phrase answers better, but would need the same guardrails.
- **No commentary yet:** the brief requires one line per ball. It is not built, and the README says so.

## Scaling (what breaks first at 100,000 fans)

1. Open WebSocket connections on one process run out of memory and file descriptors first.
2. The single SQLite writer becomes the bottleneck on every ball and prediction.
3. The leaderboard query recalculates on every request.

Fixes, in order: Redis pub/sub across instances, Postgres, storing points at over end, and caching the leaderboard for a few seconds.