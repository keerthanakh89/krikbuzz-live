from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  registers the tables
from app.matches import router as matches_router
from app.simulator import start_simulator


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_simulator()
    yield


app = FastAPI(title="Krikbuzz Live", lifespan=lifespan)
app.include_router(matches_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}