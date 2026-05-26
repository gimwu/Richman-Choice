from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.group import AssetGroupCreateIn, AssetGroupOut
from app.services.group_service import create_group, list_groups


router = APIRouter()


@router.get("", response_model=list[AssetGroupOut])
def get_groups(db: Session = Depends(get_db)) -> list[AssetGroupOut]:
    return list_groups(db)


@router.post("", response_model=AssetGroupOut)
def post_group(payload: AssetGroupCreateIn, db: Session = Depends(get_db)) -> AssetGroupOut:
    return create_group(db, payload)
