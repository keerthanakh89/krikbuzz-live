# Krikbuzz Live

A real-time cricket match centre built for the India AI Open Round 2 brief (Full Stack Developer, solo).

## Live link

https://krikbuzz-live-xtfo.onrender.com

The free instance sleeps when idle, so the first load can take about a minute.

## What it does

- Runs one demo match (`demo`) that adds a ball every 3 seconds, forever.
- Shows a live scoreboard and ball-by-ball feed over a WebSocket.
- Replays missed balls when a client reconnects with its last sequence number.
- Lets fans predict the runs in the next over. One prediction per fan per over, locked once that over starts.
- Scores predictions when an over ends: 10 points for the right bucket, 3 for the adjacent one.
- Shows a leaderboard.
- "Ask the match" answers the top scorer, the score, and the run rate from stored data. It refuses anything else.

## Setup (local)

Requirements: Python 3.12 or 3.13, Git.

1. Clone the repo and go into the backend folder:

```powershell
git clone https://github.com/keerthanakh89/krikbuzz-live.git
cd krikbuzz-live\backend
```

2. Create a virtual environment and install the packages:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

3. Create `backend/.env` by copying `.env.example`. Set `JWT_SECRET` to a random string of at least 32 characters:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

4. Start the server:

```powershell
uvicorn app.main:app --port 8000
```

5. Open http://127.0.0.1:8000

The SQLite database `krikbuzz.db` is created automatically on first run.

## Test accounts

Sign up on the page with any email and a password of at least 8 characters.

For judges: [create one account on the live site and write its email and password here. Do not commit real passwords.]

## Feature status

- [x] Sign up, log in, bearer-token auth (JWT)
- [x] Live feed with sequence numbers, legal-ball overs and run rate
- [x] WebSocket with replay of missed balls on reconnect
- [x] Predictions: locked per over, one per fan per over, scored 10 / 3 / 0
- [x] Leaderboard
- [x] Ask the match (SQL-backed, refuses unsupported questions)
- [ ] Admin-only simulate endpoint
- [ ] Match list endpoint
- [ ] Fan chat, rate limit and AI moderation
- [ ] AI commentary per ball
- [ ] Multi-instance hub with Redis

Known issues:
- Scoreboard totals should reset per innings. Verify this before submitting.
- The database resets on redeploy because the free host has no persistent disk.
- Only the `demo` match exists.

## AI usage log

- Tool: Claude (Anthropic), used in chat.
- Used for: first drafts of the FastAPI app, simulator, WebSocket hub, auth, predictions, leaderboard, the single-page frontend, the Ask endpoint, and help debugging deploy errors.
- What I did with that output: ran each step, read every error, and fixed them. These included an import error, an indentation error, and a missing route. I checked results in the database, the browser console, and the server log. I also changed the simulator so state persists across restarts, and tested locking, the duplicate rule, and scoring.
- [Edit this section to describe what you changed and why, in your own words.]

## Tests

```powershell
python -m pytest -q
```

Five tests cover bucket boundaries, scoring, password hashing, and the simulator's over rules.