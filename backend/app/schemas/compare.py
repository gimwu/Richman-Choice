from app.schemas.common import RichmanBaseModel


class CompareLinePoint(RichmanBaseModel):
    time: str
    value: float


class CompareLine(RichmanBaseModel):
    id: str
    name: str
    type: str
    data: list[CompareLinePoint]


class RankingItem(RichmanBaseModel):
    id: str
    name: str
    type: str
    return_pct: float


class CompareResponse(RichmanBaseModel):
    lines: list[CompareLine]
    ranking: list[RankingItem]
    timings: dict[str, float | int] | None = None
