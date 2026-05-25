from fastapi import APIRouter

from app.schemas.group import AssetGroupCreateIn, AssetGroupOut
from app.services.group_service import create_group, list_groups


router = APIRouter()


@router.get("", response_model=list[AssetGroupOut])
def get_groups() -> list[AssetGroupOut]:
    return list_groups()


@router.post("", response_model=AssetGroupOut)
def post_group(payload: AssetGroupCreateIn) -> AssetGroupOut:
    return create_group(payload)
