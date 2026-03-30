from fastapi import FastAPI

from app.api.routes import agent, health, jobs
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import initialize_database


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    initialize_database()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.app_debug,
        description="AI-assisted job discovery and application workflow API.",
    )
    app.include_router(agent.router)
    app.include_router(health.router)
    app.include_router(jobs.router)
    return app


app = create_app()
