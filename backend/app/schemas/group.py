from app.schemas.common import RichmanBaseModel


class AssetGroupMemberIn(RichmanBaseModel):
    member_type: str
    member_id: str
    weight: float


class AssetGroupCreateIn(RichmanBaseModel):
    name: str
    members: list[AssetGroupMemberIn]


class AssetGroupMemberOut(RichmanBaseModel):
    member_type: str
    member_id: str
    weight: float


class AssetGroupOut(RichmanBaseModel):
    id: str
    name: str
    members: list[AssetGroupMemberOut]
