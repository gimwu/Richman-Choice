import re
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.group import AssetGroupCreateIn, AssetGroupOut
from app.services.db_schema_service import ensure_domain_tables


def list_groups(db: Session) -> list[AssetGroupOut]:
    ensure_domain_tables(db)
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


def create_group(db: Session, payload: AssetGroupCreateIn) -> AssetGroupOut:
    ensure_domain_tables(db)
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
    return AssetGroupOut(id=group_id, name=payload.name, members=payload.members)
