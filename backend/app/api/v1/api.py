from fastapi import APIRouter

from app.api.v1.endpoints.assets import router as assets_router
from app.api.v1.endpoints.compare import router as compare_router
from app.api.v1.endpoints.groups import router as groups_router
from app.api.v1.endpoints.health import router as health_router


router = APIRouter()
router.include_router(health_router, tags=["health"])
router.include_router(assets_router, prefix="/assets", tags=["assets"])
router.include_router(groups_router, prefix="/groups", tags=["groups"])
router.include_router(compare_router, prefix="/compare", tags=["compare"])
