from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.timing import StepTimer, attach_timings_headers
from app.db.session import get_db
from app.schemas.asset import AssetOut
from app.services.asset_service import list_assets


router = APIRouter()


@router.get("", response_model=list[AssetOut])
def get_assets(
    response: Response,
    debug_timing: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[AssetOut]:
    timer = StepTimer()
    assets = list_assets(db)
    timer.mark("list_assets_ms")
    timings = timer.finish()
    if debug_timing:
        attach_timings_headers(response, timings)
    return assets
