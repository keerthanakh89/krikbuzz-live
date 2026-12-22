import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from app.ask import router as ask_router

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app import models  # noqa: F401  registers the tables
from app.auth import router as auth_router
from app.matches import router as matches_router
from app.predictions import router as predictions_router
from app.realtime import hub, router as realtime_router
from app.simulator import MATCH_ID, start_simulator

FRONTEND_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    start_simulator(on_ball=lambda msg: loop.call_soon_threadsafe(hub.publish, MATCH_ID, msg))
    yield


app = FastAPI(title="Krikbuzz Live", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(matches_router)
app.include_router(predictions_router)
app.include_router(realtime_router)
app.include_router(ask_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/")
def home():
    return FileResponse(FRONTEND_PAGE)