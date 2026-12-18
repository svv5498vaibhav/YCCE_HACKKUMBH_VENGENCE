import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from api.config.settings import Settings
from api.middleware.errors import install_handlers
from api.routes.placeholders import AREAS, placeholder_router
from api.routes.system import router
from api.routes import auth, cases, files, runs
from api.services.database import Database

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        database = Database(settings)
        app.state.database = database
        try:
            logger.info("MongoDB status: %s", await run_in_threadpool(database.check))
            yield
        finally:
            database.close()

    app = FastAPI(title="Genetic Rescue OS", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(settings.frontend_url).rstrip("/")],
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "X-CSRF-Token", "X-Requested-With", "Idempotency-Key"],
        allow_credentials=True,
    )
    install_handlers(app)
    app.include_router(router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(cases.router, prefix="/api")
    app.include_router(files.router, prefix="/api")
    app.include_router(runs.router, prefix="/api")
    for area in AREAS:
        app.include_router(placeholder_router(area), prefix="/api")
    return app


app = create_app()
