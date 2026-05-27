from fastapi import APIRouter, Query, Response

from app.core.timing import StepTimer, attach_timings_headers


router = APIRouter()


@router.get("/health")
def health_check(response: Response, debug_timing: bool = Query(default=False)) -> dict[str, str]:
    timer = StepTimer()
    payload = {"status": "ok"}
    timer.mark("build_payload_ms")
    timings = timer.finish()
    if debug_timing:
        attach_timings_headers(response, timings)
    return payload
