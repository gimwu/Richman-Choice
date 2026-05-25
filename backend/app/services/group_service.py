import re
from uuid import uuid4

from app.schemas.group import AssetGroupCreateIn, AssetGroupOut
from app.services.mock_data_service import DEFAULT_GROUPS

_groups_store: dict[str, AssetGroupOut] = {group.id: group for group in DEFAULT_GROUPS}


def list_groups() -> list[AssetGroupOut]:
    return list(_groups_store.values())


def get_group_map() -> dict[str, AssetGroupOut]:
    return _groups_store.copy()


def create_group(payload: AssetGroupCreateIn) -> AssetGroupOut:
    slug = re.sub(r"[^a-z0-9]+", "_", payload.name.lower()).strip("_")
    group_id = f"g_{slug or 'custom'}_{uuid4().hex[:6]}"
    group = AssetGroupOut(id=group_id, name=payload.name, members=payload.members)
    _groups_store[group.id] = group
    return group
