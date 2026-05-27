from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.api.router import api_router
from app.core.config import settings
from app.db.session import SessionLocal
from app.services.db_schema_service import ensure_domain_tables


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        version="0.1.0",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        docs_url=f"{settings.api_v1_prefix}/docs",
        redoc_url=f"{settings.api_v1_prefix}/redoc",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_total_time_header(request: Request, call_next) -> Response:
        from time import perf_counter

        start = perf_counter()
        response = await call_next(request)
        total_ms = round((perf_counter() - start) * 1000, 3)
        response.headers["X-Request-Time-Ms"] = str(total_ms)
        return response

    @app.on_event("startup")
    def initialize_schema_once() -> None:
        with SessionLocal() as db:
            ensure_domain_tables(db)

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
