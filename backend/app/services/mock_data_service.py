from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from random import Random

from app.schemas.asset import AssetOut
from app.schemas.group import AssetGroupMemberOut, AssetGroupOut


@dataclass(frozen=True)
class SeriesConfig:
    seed: int
    drift: float
    volatility: float


DEFAULT_ASSETS: list[AssetOut] = [
    AssetOut(
        id="a_cn_hs300",
        symbol="000300.SH",
        name="沪深300",
        asset_type="equity_index",
        market="CN",
        currency="CNY",
        is_active=True,
    ),
    AssetOut(
        id="a_us_spy",
        symbol="SPY",
        name="S&P 500 ETF",
        asset_type="equity_etf",
        market="US",
        currency="USD",
        is_active=True,
    ),
    AssetOut(
        id="a_btc",
        symbol="BTC",
        name="Bitcoin",
        asset_type="crypto",
        market="CRYPTO",
        currency="USD",
        is_active=True,
    ),
    AssetOut(
        id="a_eth",
        symbol="ETH",
        name="Ethereum",
        asset_type="crypto",
        market="CRYPTO",
        currency="USD",
        is_active=True,
    ),
]

DEFAULT_GROUPS: list[AssetGroupOut] = [
    AssetGroupOut(
        id="g_balanced",
        name="稳健组合",
        members=[
            AssetGroupMemberOut(member_type="asset", member_id="a_cn_hs300", weight=0.4),
            AssetGroupMemberOut(member_type="asset", member_id="a_us_spy", weight=0.4),
            AssetGroupMemberOut(member_type="asset", member_id="a_btc", weight=0.1),
            AssetGroupMemberOut(member_type="asset", member_id="a_eth", weight=0.1),
        ],
    ),
    AssetGroupOut(
        id="g_crypto_focus",
        name="加密偏重组合",
        members=[
            AssetGroupMemberOut(member_type="asset", member_id="a_btc", weight=0.6),
            AssetGroupMemberOut(member_type="asset", member_id="a_eth", weight=0.3),
            AssetGroupMemberOut(member_type="asset", member_id="a_us_spy", weight=0.1),
        ],
    ),
]

_SERIES_CONFIG: dict[str, SeriesConfig] = {
    "a_cn_hs300": SeriesConfig(seed=301, drift=0.0002, volatility=0.009),
    "a_us_spy": SeriesConfig(seed=500, drift=0.00035, volatility=0.008),
    "a_btc": SeriesConfig(seed=777, drift=0.0007, volatility=0.03),
    "a_eth": SeriesConfig(seed=888, drift=0.00075, volatility=0.036),
}

_ASSET_SERIES_CACHE: dict[str, list[tuple[str, float]]] = {}


def _to_iso(d: date) -> str:
    return d.isoformat()


def get_mock_asset_series(asset_id: str, days: int = 500) -> list[tuple[str, float]]:
    if asset_id in _ASSET_SERIES_CACHE:
        return _ASSET_SERIES_CACHE[asset_id]

    config = _SERIES_CONFIG[asset_id]
    rnd = Random(config.seed)
    start = datetime.utcnow().date() - timedelta(days=days - 1)
    price = 100.0
    result: list[tuple[str, float]] = []

    for idx in range(days):
        noise = (rnd.random() - 0.5) * config.volatility
        price = max(0.5, price * (1 + config.drift + noise))
        current_date = start + timedelta(days=idx)
        result.append((_to_iso(current_date), round(price, 4)))

    _ASSET_SERIES_CACHE[asset_id] = result
    return result
