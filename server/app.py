"""FastAPI entry point, preserving the frontend's /api contract."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware

from server.database import db
from server.routes import auth, conversations, messages, portal
from server.services.app_sessions import purge_expired_sessions, require_app_request

logger = logging.getLogger(__name__)


async def clean_sessions():
    while True:
        await asyncio.sleep(900)
        try:
            await run_in_threadpool(purge_expired_sessions)
        except Exception:
            logger.exception("Could not purge expired app sessions")


@asynccontextmanager
async def lifespan(app):
    await run_in_threadpool(db.initialize)
    cleanup = asyncio.create_task(clean_sessions())
    try:
        yield
    finally:
        cleanup.cancel()
        try:
            await cleanup
        except asyncio.CancelledError:
            pass
        db.close()


def create_app():
    app = FastAPI(title="UTH Chatbot API", lifespan=lifespan, redirect_slashes=False,
                  dependencies=[Depends(require_app_request)])
    app.add_middleware(
        CORSMiddleware, allow_origin_regex=r"http://(?:localhost|127\.0\.0\.1):\d+", allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"], allow_headers=["*"],
    )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        payload = error.detail if isinstance(error.detail, dict) else {"success": False, "message": str(error.detail)}
        return JSONResponse(payload, status_code=error.status_code, headers=error.headers)

    @app.exception_handler(Exception)
    async def server_error(request: Request, error: Exception):
        logger.exception("Application request failed")
        return JSONResponse({"success": False, "message": "Lỗi server. Vui lòng thử lại."}, status_code=500)

    @app.get("/api/health")
    def health():
        return {"status": "OK", "message": "UTH Chatbot Server đang hoạt động!",
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}

    @app.get("/api/ready")
    def readiness():
        try:
            result = db.one("SELECT 1 AS ok")
        except Exception:
            logger.exception("Database readiness check failed")
            return JSONResponse(
                {"status": "NOT_READY", "database": "unavailable"},
                status_code=503,
            )

        if isinstance(result, dict) and type(result.get("ok")) is int and result["ok"] == 1:
            return {"status": "READY", "database": "ok"}
        return JSONResponse(
            {"status": "NOT_READY", "database": "unavailable"},
            status_code=503,
        )

    app.include_router(auth.router)
    app.include_router(conversations.router)
    app.include_router(messages.router)
    app.include_router(portal.router)
    return app


app = create_app()
