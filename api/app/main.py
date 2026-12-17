from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import Base, engine
from app.routers import auth, reminders


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="NotifyFlow — Distributed Reminder Processing API",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(reminders.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "notifyflow-api"}
