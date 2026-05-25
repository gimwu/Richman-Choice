from fastapi import APIRouter, Query

from app.schemas.compare import CompareResponse
from app.services.compare_service import get_compare_result


router = APIRouter()


@router.get("", response_model=CompareResponse)
def compare(
    selected_ids: list[str] = Query(default=[]),
    range_preset: str = Query(default="30D"),
    custom_start: str | None = Query(default=None),
    custom_end: str | None = Query(default=None),
) -> CompareResponse:
    return get_compare_result(
        selected_ids=selected_ids,
        range_preset=range_preset,
        custom_start=custom_start,
        custom_end=custom_end,
    )
