from datetime import datetime, timedelta
from time import perf_counter

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.compare import CompareLine, CompareLinePoint, CompareResponse, RankingItem
from app.services.group_service import get_group_nav_series, recompute_group_nav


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
    debug_timing: bool = False,
) -> CompareResponse:
    total_start = perf_counter()

    def elapsed_ms(start: float) -> float:
        return round((perf_counter() - start) * 1000, 3)

    timings: dict[str, float | int] = {}

    unique_selected_ids = list(dict.fromkeys(selected_ids))

    step_start = perf_counter()
    selected_asset_rows = db.execute(
        text(
            """
            SELECT id, symbol, name
            FROM assets
            WHERE id = ANY(:ids)
            """
        ),
        {"ids": unique_selected_ids},
    ).mappings()
    asset_name_map = {row["id"]: f"{row['name']} ({row['symbol']})" for row in selected_asset_rows}
    timings["load_selected_assets_ms"] = elapsed_ms(step_start)

    selected_group_ids = [item_id for item_id in unique_selected_ids if item_id not in asset_name_map]
    group_name_map: dict[str, str] = {}
    group_members_map: dict[str, list[dict[str, object]]] = {}

    step_start = perf_counter()
    pending_group_ids = list(selected_group_ids)
    visited_group_ids: set[str] = set()
    while pending_group_ids:
        group_id = pending_group_ids.pop()
        if group_id in visited_group_ids:
            continue

        group_row = db.execute(
            text(
                """
                SELECT id, name
                FROM asset_groups
                WHERE id = :group_id
                """
            ),
            {"group_id": group_id},
        ).mappings().first()
        visited_group_ids.add(group_id)
        if group_row is None:
            continue

        group_name_map[group_row["id"]] = group_row["name"]
        member_rows = db.execute(
            text(
                """
                SELECT member_type, member_id, weight
                FROM asset_group_members
                WHERE group_id = :group_id
                ORDER BY id ASC
                """
            ),
            {"group_id": group_id},
        ).mappings()
        members = [dict(row) for row in member_rows]
        group_members_map[group_row["id"]] = members

        for member in members:
            if member["member_type"] == "group":
                nested_group_id = str(member["member_id"])
                if nested_group_id not in visited_group_ids:
                    pending_group_ids.append(nested_group_id)
    timings["load_group_graph_ms"] = elapsed_ms(step_start)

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

    required_asset_ids: set[str] = set(asset_name_map.keys())
    for members in group_members_map.values():
        for member in members:
            if member["member_type"] == "asset":
                required_asset_ids.add(str(member["member_id"]))

    step_start = perf_counter()
    missing_asset_ids = [item_id for item_id in required_asset_ids if item_id not in asset_name_map]
    if missing_asset_ids:
        missing_asset_rows = db.execute(
            text(
                """
                SELECT id, symbol, name
                FROM assets
                WHERE id = ANY(:ids)
                """
            ),
            {"ids": missing_asset_ids},
        ).mappings()
        for row in missing_asset_rows:
            asset_name_map[row["id"]] = f"{row['name']} ({row['symbol']})"
    timings["load_group_member_assets_ms"] = elapsed_ms(step_start)

    step_start = perf_counter()
    for asset_id in required_asset_ids:
        if asset_id in asset_name_map:
            series_cache[asset_id] = load_asset_series(asset_id)
    timings["load_asset_series_ms"] = elapsed_ms(step_start)

    start_day = start_date.date() if start_date else None
    end_day = end_date.date() if end_date else None
    group_nav_cache_hit = 0
    group_nav_cache_miss = 0

    def load_group_series(group_id: str) -> list[tuple[str, float]]:
        nonlocal group_nav_cache_hit
        nonlocal group_nav_cache_miss
        series = get_group_nav_series(db, group_id, start_day, end_day)
        if series:
            group_nav_cache_hit += 1
            return series
        group_nav_cache_miss += 1
        recompute_group_nav(db, group_id)
        return get_group_nav_series(db, group_id, start_day, end_day)

    def resolve_series(target_id: str) -> list[tuple[str, float]]:
        if target_id in series_cache:
            return series_cache[target_id]

        if target_id not in group_name_map:
            return []

        series = load_group_series(target_id)
        series_cache[target_id] = series
        return series

    lines: list[CompareLine] = []
    ranking: list[RankingItem] = []
    step_start = perf_counter()

    for target_id in unique_selected_ids:
        raw_series = resolve_series(target_id)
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
            item_name = group_name_map.get(target_id, target_id)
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
    timings["build_response_ms"] = elapsed_ms(step_start)
    timings["selected_ids_count"] = len(unique_selected_ids)
    timings["selected_assets_count"] = len([item_id for item_id in unique_selected_ids if item_id in asset_name_map])
    timings["selected_groups_count"] = len([item_id for item_id in unique_selected_ids if item_id in group_name_map])
    timings["required_assets_count"] = len(required_asset_ids)
    timings["lines_count"] = len(lines)
    timings["group_nav_cache_hit"] = group_nav_cache_hit
    timings["group_nav_cache_miss"] = group_nav_cache_miss
    timings["total_ms"] = elapsed_ms(total_start)
    return CompareResponse(lines=lines, ranking=ranking, timings=timings if debug_timing else None)
