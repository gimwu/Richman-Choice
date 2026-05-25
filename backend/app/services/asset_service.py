from app.schemas.asset import AssetOut
from app.services.mock_data_service import DEFAULT_ASSETS


def list_assets() -> list[AssetOut]:
    return list(DEFAULT_ASSETS)
