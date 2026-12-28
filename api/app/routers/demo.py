from fastapi import APIRouter, HTTPException

from app.config import settings
from app.db import Db
from app.schemas import Problem
from app.services.demo import load_sample

router = APIRouter(prefix="/demo", tags=["demo"])


@router.post("/reset", status_code=204, responses={403: {"model": Problem}})
def reset(db: Db) -> None:
    """Replaces everything with the sample clinic. Needs no sign-in, so a visitor can start."""
    if not settings().demo_mode:
        raise HTTPException(403, "This clinic isn't a demo")
    load_sample(db)
