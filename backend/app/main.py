import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  registers the tables
from app.matches import router as matches_router
from app.realtime import hub, router as realtime_router
from app.simulator import MATCH_ID, start_simulator


@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    # The simulator runs in a background thread, so hand each ball to the event loop safely.
    start_simulator(on_ball=lambda msg: loop.call_soon_threadsafe(hub.publish, MATCH_ID, msg))
    yield


app = FastAPI(title="Krikbuzz Live", lifespan=lifespan)
app.include_router(matches_router)
app.include_router(realtime_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}