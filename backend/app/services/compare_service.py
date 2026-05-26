from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.compare import CompareLine, CompareLinePoint, CompareResponse, RankingItem
from app.schemas.group import AssetGroupOut
from app.services.asset_service import list_assets
from app.services.db_schema_service import ensure_domain_tables
from app.services.group_service import list_groups


def _resolve_start_date(range_preset: str, custom_start: str | None) -> datetime | None:
    now = datetime.utcnow()
    if range_preset == "CUSTOM":
        return datetime.fromisoformat(custom_start) if custom_start else None
    if range_preset == "YTD":
        return datetime(now.year, 1, 1)
    if range_preset == "1Y":
        return now - timedelta(days=365)
    if range_preset == "30D":
        return now - timedelta(days=30)
    if range_preset == "7D":
        return now - timedelta(days=7)
    return now - timedelta(days=30)


def _resolve_end_date(range_preset: str, custom_end: str | None) -> datetime | None:
    if range_preset != "CUSTOM":
        return None
    return datetime.fromisoformat(custom_end) if custom_end else None


def get_compare_result(
    db: Session,
    selected_ids: list[str],
    range_preset: str,
    custom_start: str | None = None,
    custom_end: str | None = None,
) -> CompareResponse:
    ensure_domain_tables(db)
    assets = list_assets(db)
    groups: list[AssetGroupOut] = list_groups(db)
    asset_name_map = {asset.id: f"{asset.name} ({asset.symbol})" for asset in assets}
    group_map = {group.id: group for group in groups}
    start_date = _resolve_start_date(range_preset, custom_start)
    end_date = _resolve_end_date(range_preset, custom_end)

    series_cache: dict[str, list[tuple[str, float]]] = {}

    def load_asset_series(asset_id: str) -> list[tuple[str, float]]:
        query = """
            SELECT ts, close
            FROM asset_prices
            WHERE asset_id = :asset_id
        """
        params: dict[str, object] = {"asset_id": asset_id}
        if start_date:
            query += " AND ts >= :start_date"
            params["start_date"] = start_date.date()
        if end_date:
            query += " AND ts <= :end_date"
            params["end_date"] = end_date.date()
        query += " ORDER BY ts ASC"
        rows = db.execute(text(query), params).all()
        return [(row[0].isoformat(), float(row[1])) for row in rows]

    for asset in assets:
        series_cache[asset.id] = load_asset_series(asset.id)

    def resolve_series(target_id: str, visiting: set[str]) -> list[tuple[str, float]]:
        if target_id in series_cache:
            return series_cache[target_id]

        group = group_map.get(target_id)
        if group is None or target_id in visiting:
            return []

        visiting.add(target_id)
        member_series = []
        for member in group.members:
            series = resolve_series(member.member_id, visiting)
            if series:
                member_series.append((member.weight, series))
        visiting.remove(target_id)

        if not member_series:
            series_cache[target_id] = []
            return []

        anchor = max((series for _, series in member_series), key=len)
        mixed: list[tuple[str, float]] = []
        for idx, (time, _) in enumerate(anchor):
            nav = 0.0
            for weight, series in member_series:
                base = series[0][1]
                current = series[idx][1] if idx < len(series) else series[-1][1]
                nav += weight * (current / base)
            mixed.append((time, round(nav * 100, 4)))

        series_cache[target_id] = mixed
        return mixed

    lines: list[CompareLine] = []
    ranking: list[RankingItem] = []

    for target_id in selected_ids:
        raw_series = resolve_series(target_id, set())
        if len(raw_series) <= 1:
            continue

        filtered = raw_series

        if len(filtered) <= 1:
            continue

        base = filtered[0][1]
        line_data = [
            CompareLinePoint(time=time_str, value=round((close / base) * 100, 2))
            for time_str, close in filtered
        ]

        if target_id in asset_name_map:
            item_name = asset_name_map[target_id]
            item_type = "asset"
        else:
            item_name = group_map[target_id].name if target_id in group_map else target_id
            item_type = "group"

        lines.append(CompareLine(id=target_id, name=item_name, type=item_type, data=line_data))

        return_pct = ((filtered[-1][1] - filtered[0][1]) / filtered[0][1]) * 100
        ranking.append(
            RankingItem(
                id=target_id,
                name=item_name,
                type=item_type,
                return_pct=round(return_pct, 2),
            )
        )

    ranking.sort(key=lambda item: item.return_pct, reverse=True)
    return CompareResponse(lines=lines, ranking=ranking)
