from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.auth import Staff
from app.events import hub

router = APIRouter(tags=["events"])


@router.get("/events", response_class=StreamingResponse)
async def events(_: Staff) -> StreamingResponse:
    """Server-sent events named queue, booking and schedule: refetch that data."""
    return StreamingResponse(
        hub.stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
