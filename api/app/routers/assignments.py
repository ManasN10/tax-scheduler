from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime

from app.auth import Coordinator
from app.db import Db
from app.models import ScheduleJob
from app.schemas import AssignIn, AssignRefused, JobOut, JobStarted, Problem, RuleBroken
from app.services import schedule

router = APIRouter(tags=["schedule"])


@router.post(
    "/assignments",
    status_code=204,
    response_model=None,
    responses={404: {"model": Problem}, 409: {"model": AssignRefused}},
)
def assign(db: Db, _: Coordinator, wanted: AssignIn) -> JSONResponse | None:
    """Place a volunteer by hand. The solver keeps hand-placed people where they are."""
    try:
        schedule.assign(db, wanted.shift_id, wanted.volunteer_id, wanted.from_shift_id)
        return None
    except schedule.Missing as e:
        raise HTTPException(404, "No such shift or volunteer") from e
    except schedule.Refused as e:
        body = AssignRefused(
            detail=" ".join(b.message for b in e.broken),
            broken=[RuleBroken(rule=b.rule, message=b.message) for b in e.broken],
        )
        return JSONResponse(body.model_dump(mode="json"), 409)


@router.delete(
    "/assignments/{shift_id}/{volunteer_id}",
    status_code=204,
    responses={404: {"model": Problem}},
)
def unassign(db: Db, _: Coordinator, shift_id: int, volunteer_id: int) -> None:
    if not schedule.unassign(db, shift_id, volunteer_id):
        raise HTTPException(404, "They aren't on that shift")


@router.post("/schedule/solve", status_code=202)
def solve(db: Db, _: Coordinator, week: AwareDatetime) -> JobStarted:
    """Fill the week that contains this time. Poll the job, or wait for a schedule event."""
    return JobStarted(job_id=schedule.start_job(db, week))


@router.get("/schedule/jobs/{id}", response_model=JobOut, responses={404: {"model": Problem}})
def job(db: Db, _: Coordinator, id: int) -> ScheduleJob:
    found = db.get(ScheduleJob, id)
    if found is None:
        raise HTTPException(404, "No such job")
    return found
