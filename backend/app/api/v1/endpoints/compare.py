import logging

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.timing import StepTimer, attach_timings_headers
from app.db.session import get_db
from app.schemas.compare import CompareResponse
from app.services.compare_service import get_compare_result


router = APIRouter()


@router.get("", response_model=CompareResponse)
def compare(
    response: Response,
    selected_ids: list[str] = Query(default=[]),
    range_preset: str = Query(default="30D"),
    custom_start: str | None = Query(default=None),
    custom_end: str | None = Query(default=None),
    debug_timing: bool = Query(default=False),
    log_sql: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> CompareResponse:
    sqlalchemy_logger = logging.getLogger("sqlalchemy.engine")
    bind = db.get_bind()
    previous_echo = getattr(bind, "echo", None)
    previous_level = sqlalchemy_logger.level

    if log_sql:
        if previous_echo is not None:
            bind.echo = True
        sqlalchemy_logger.setLevel(logging.INFO)

    timer = StepTimer()
    try:
        result = get_compare_result(
            db=db,
            selected_ids=selected_ids,
            range_preset=range_preset,
            custom_start=custom_start,
            custom_end=custom_end,
            debug_timing=debug_timing,
        )
        timer.mark("compare_service_ms")
        timings = timer.finish()
        if debug_timing:
            service_timings = result.timings or {}
            merged = {**timings, **{f"svc_{k}": v for k, v in service_timings.items()}}
            attach_timings_headers(response, merged)
        return result
    finally:
        if log_sql:
            if previous_echo is not None:
                bind.echo = previous_echo
            sqlalchemy_logger.setLevel(previous_level)
