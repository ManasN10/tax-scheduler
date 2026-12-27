from fastapi import APIRouter
from sqlalchemy import select, update

from app.auth import Coordinator
from app.config import settings
from app.db import Db
from app.models import Clinic, QueuePolicy, Station, Volunteer
from app.schemas import ClinicOut, PolicyIn

router = APIRouter(prefix="/clinic", tags=["clinic"])


@router.get("", response_model=ClinicOut)
def clinic(db: Db) -> dict[str, object]:
    """Open to everyone, since the sign-in page needs it. It holds only made-up volunteers."""
    c = db.get(Clinic, 1)
    return {
        "loaded": c is not None,
        "demo_mode": settings().demo_mode,
        "timezone": c.timezone if c else "UTC",
        "policy": c.policy if c else QueuePolicy.CERT_AWARE,
        "volunteers": db.scalars(select(Volunteer).order_by(Volunteer.id)).all(),
        "stations": db.scalars(select(Station).order_by(Station.id)).all(),
    }


@router.put("/policy", status_code=204)
def set_policy(db: Db, _: Coordinator, wanted: PolicyIn) -> None:
    db.execute(update(Clinic).values(policy=wanted.policy))
    db.commit()
