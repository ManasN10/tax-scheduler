"""The clinic API. It also serves the built web app when web/dist exists."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.events import hub
from app.routers import appointments, assignments, checkin, clinic, live, session, shifts
from app.services.schedule import fail_unfinished_jobs


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    fail_unfinished_jobs()
    jobs = [asyncio.create_task(hub.listen())]
    yield
    for job in jobs:
        job.cancel()


app = FastAPI(
    lifespan=lifespan,
    title="Tax Site Scheduler",
    version="1.0.0",
    description="Scheduling for a free tax clinic. All data is made up.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings().web_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
for module in (session, clinic, shifts, assignments, appointments, checkin, live):
    app.include_router(module.router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
