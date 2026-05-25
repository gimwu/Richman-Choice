from app.schemas.common import RichmanBaseModel


class AssetOut(RichmanBaseModel):
    id: str
    symbol: str
    name: str
    asset_type: str
    market: str
    currency: str
    is_active: bool
