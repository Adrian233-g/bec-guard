import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from app.api.alerts import router as alerts_router
from app.api.assistant import router as assistant_router
from app.api.auth import router as auth_router
from app.api.automation import router as automation_router
from app.api.email_analysis import router as analysis_router
from app.api.emails import router as emails_router
from app.api.health import router as health_router
from app.api.mailboxes import router as mailboxes_router
from app.api.notifications import router as notifications_router
from app.api.organizational_context import router as context_router
from app.api.product import router as product_router
from app.api.reports import router as reports_router
from app.api.users import router as users_router
from app.core.config import AuthSettings, Settings
from app.core.database import create_database_engine, create_session_factory


def create_app(
    settings: Settings | None = None, auth_settings: AuthSettings | None = None
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.auth_settings = auth_settings or AuthSettings()
        app.state.engine = create_database_engine(settings or Settings())
        app.state.session_factory = create_session_factory(app.state.engine)
        try:
            yield
        finally:
            app.state.engine.dispose()

    application = FastAPI(title="BEC Guard API", version="0.1.0", lifespan=lifespan)

    @application.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _error: RequestValidationError) -> JSONResponse:
        # Pydantic errors can contain the original password/body; never reflect them.
        return JSONResponse(status_code=400, content={"detail": "Invalid request"})

    @application.exception_handler(SQLAlchemyError)
    async def database_unavailable(_request: Request, _error: SQLAlchemyError) -> JSONResponse:
        # Do not return or log database connection details or credentials.
        return JSONResponse(status_code=503, content={"detail": "Database unavailable"})

    application.include_router(reports_router)
    application.include_router(product_router)
    application.include_router(assistant_router)
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(users_router)
    application.include_router(context_router)
    application.include_router(mailboxes_router)
    application.include_router(emails_router)
    application.include_router(analysis_router)
    application.include_router(alerts_router)
    application.include_router(notifications_router)
    application.include_router(automation_router)
    frontend_dir = os.environ.get("FRONTEND_DIST_DIR")
    if frontend_dir:
        dist = Path(frontend_dir)
        if not (dist / "index.html").is_file():
            raise RuntimeError("Frontend build is missing")
        application.mount("/assets", StaticFiles(directory=dist / "assets"), name="frontend-assets")

        @application.get("/{path:path}", include_in_schema=False)
        def frontend(path: str) -> FileResponse:
            if path.startswith("api/") or path in {"health", "docs", "redoc", "openapi.json"}:
                raise HTTPException(404)
            return FileResponse(dist / "index.html")

    return application


app = create_app()
