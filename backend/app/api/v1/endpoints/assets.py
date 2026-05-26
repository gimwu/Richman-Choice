from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.asset import AssetOut
from app.services.asset_service import list_assets


router = APIRouter()


@router.get("", response_model=list[AssetOut])
def get_assets(db: Session = Depends(get_db)) -> list[AssetOut]:
    return list_assets(db)
