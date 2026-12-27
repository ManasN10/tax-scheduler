"""The clinic API. It also serves the built web app when web/dist exists."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import appointments, session

app = FastAPI(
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
for module in (session, appointments):
    app.include_router(module.router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
