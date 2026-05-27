from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.timing import StepTimer, attach_timings_headers
from app.db.session import get_db
from app.schemas.group import AssetGroupCreateIn, AssetGroupOut
from app.services.group_service import create_group, list_groups


router = APIRouter()


@router.get("", response_model=list[AssetGroupOut])
def get_groups(
    response: Response,
    debug_timing: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[AssetGroupOut]:
    timer = StepTimer()
    groups = list_groups(db)
    timer.mark("list_groups_ms")
    timings = timer.finish()
    if debug_timing:
        attach_timings_headers(response, timings)
    return groups


@router.post("", response_model=AssetGroupOut)
def post_group(
    payload: AssetGroupCreateIn,
    response: Response,
    debug_timing: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> AssetGroupOut:
    timer = StepTimer()
    group = create_group(db, payload)
    timer.mark("create_group_ms")
    timings = timer.finish()
    if debug_timing:
        attach_timings_headers(response, timings)
    return group
