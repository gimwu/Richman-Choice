import re
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.group import AssetGroupCreateIn, AssetGroupOut


def list_groups(db: Session) -> list[AssetGroupOut]:
    group_rows = db.execute(
        text(
            """
            SELECT id, name
            FROM asset_groups
            ORDER BY created_at ASC
            """
        )
    ).mappings()

    groups: list[AssetGroupOut] = []
    for group_row in group_rows:
        member_rows = db.execute(
            text(
                """
                SELECT member_type, member_id, weight
                FROM asset_group_members
                WHERE group_id = :group_id
                ORDER BY id ASC
                """
            ),
            {"group_id": group_row["id"]},
        ).mappings()
        groups.append(
            AssetGroupOut(
                id=group_row["id"],
                name=group_row["name"],
                members=[dict(member_row) for member_row in member_rows],
            )
        )
    return groups


def get_group_nav_series(
    db: Session,
    group_id: str,
    start_date: object | None = None,
    end_date: object | None = None,
) -> list[tuple[str, float]]:
    query = """
        SELECT ts, nav
        FROM group_nav_daily
        WHERE group_id = :group_id
    """
    params: dict[str, object] = {"group_id": group_id}
    if start_date is not None:
        query += " AND ts >= :start_date"
        params["start_date"] = start_date
    if end_date is not None:
        query += " AND ts <= :end_date"
        params["end_date"] = end_date
    query += " ORDER BY ts ASC"
    rows = db.execute(text(query), params).all()
    return [(row[0].isoformat(), float(row[1])) for row in rows]


def recompute_group_nav(db: Session, group_id: str, visiting: set[str] | None = None) -> list[tuple[str, float]]:
    if visiting is None:
        visiting = set()
    if group_id in visiting:
        raise ValueError(f"Cycle detected while computing group nav: {group_id}")

    visiting.add(group_id)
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

    member_series: list[tuple[float, list[tuple[str, float]]]] = []
    for member in member_rows:
        weight = float(member["weight"])
        if member["member_type"] == "asset":
            rows = db.execute(
                text(
                    """
                    SELECT ts, close
                    FROM asset_prices
                    WHERE asset_id = :asset_id
                    ORDER BY ts ASC
                    """
                ),
                {"asset_id": member["member_id"]},
            ).all()
            series = [(row[0].isoformat(), float(row[1])) for row in rows]
        else:
            series = recompute_group_nav(db, member["member_id"], visiting)

        if series:
            member_series.append((weight, series))

    visiting.remove(group_id)

    if not member_series:
        db.execute(text("DELETE FROM group_nav_daily WHERE group_id = :group_id"), {"group_id": group_id})
        db.commit()
        return []

    anchor = max((series for _, series in member_series), key=len)
    nav_rows: list[tuple[str, float]] = []
    for idx, (time_str, _) in enumerate(anchor):
        nav = 0.0
        for weight, series in member_series:
            base = series[0][1]
            current = series[idx][1] if idx < len(series) else series[-1][1]
            nav += weight * (current / base)
        nav_rows.append((time_str, round(nav * 100, 4)))

    db.execute(text("DELETE FROM group_nav_daily WHERE group_id = :group_id"), {"group_id": group_id})
    db.execute(
        text(
            """
            INSERT INTO group_nav_daily (group_id, ts, nav, source)
            VALUES (:group_id, :ts, :nav, 'precomputed')
            """
        ),
        [{"group_id": group_id, "ts": ts, "nav": nav} for ts, nav in nav_rows],
    )
    db.commit()
    return nav_rows


def create_group(db: Session, payload: AssetGroupCreateIn) -> AssetGroupOut:
    slug = re.sub(r"[^a-z0-9]+", "_", payload.name.lower()).strip("_")
    group_id = f"g_{slug or 'custom'}_{uuid4().hex[:6]}"
    db.execute(
        text(
            """
            INSERT INTO asset_groups (id, name)
            VALUES (:id, :name)
            """
        ),
        {"id": group_id, "name": payload.name},
    )
    if payload.members:
        db.execute(
            text(
                """
                INSERT INTO asset_group_members (group_id, member_type, member_id, weight)
                VALUES (:group_id, :member_type, :member_id, :weight)
                """
            ),
            [
                {
                    "group_id": group_id,
                    "member_type": member.member_type,
                    "member_id": member.member_id,
                    "weight": member.weight,
                }
                for member in payload.members
            ],
        )
    db.commit()
    recompute_group_nav(db, group_id)
    return AssetGroupOut(id=group_id, name=payload.name, members=payload.members)
