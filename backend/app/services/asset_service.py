from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.asset import AssetOut
from app.services.db_schema_service import ensure_domain_tables


def list_assets(db: Session) -> list[AssetOut]:
    ensure_domain_tables(db)
    rows = db.execute(
        text(
            """
            SELECT id, symbol, name, asset_type, market, currency, is_active
            FROM assets
            WHERE is_active = TRUE
            ORDER BY symbol ASC
            """
        )
    ).mappings()
    return [AssetOut(**row) for row in rows]
