import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import database
from app.config import get_settings
from app.routers import auth, dashboard, market, materials, menu, sales
from app.seed import seed_database

logger = logging.getLogger("spicebooks")


def _boot() -> None:
    last_error: Exception | None = None
    for attempt in range(30):
        try:
            database.init_engine()
            database.ping()
            return
        except Exception as exc:  # database may still be starting in Docker
            last_error = exc
            logger.warning("Database not ready (%s/30): %s", attempt + 1, exc)
            time.sleep(1)
    assert last_error is not None
    raise last_error


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logging.basicConfig(level=logging.INFO)
    _boot()
    settings = get_settings()
    if settings.seed_on_startup:
        assert database.SessionLocal is not None
        db = database.SessionLocal()
        try:
            seed_database(db)
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="SpiceBooks API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(auth.router)
    app.include_router(auth.shop_router)
    app.include_router(dashboard.router)
    app.include_router(materials.router)
    app.include_router(menu.router)
    app.include_router(sales.router)
    app.include_router(market.router)

    @app.get("/api/health")
    def health():
        database.ping()
        return {"status": "ok"}

    @app.get("/")
    def root():
        return {"name": "SpiceBooks API", "docs": "/docs", "health": "/api/health"}

    return app


app = create_app()
