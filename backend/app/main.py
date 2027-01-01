import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.config import get_settings
from app.auth import router as auth_router
from app.model_connections import router as connections_router
from app.model_catalog import router as catalog_router
from app.knowledge import router as knowledge_router
from app.knowledge_vectors import router as knowledge_vectors_router
from app.knowledge_retrieval import router as knowledge_retrieval_router
from app.knowledge_chunks import router as knowledge_chunks_router
from app.db import async_engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        yield
    finally:
        await async_engine.dispose()


def create_app() -> FastAPI:
    get_settings()
    app = FastAPI(title="Deep Agenix API", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.include_router(auth_router)
    app.include_router(knowledge_router)
    app.include_router(knowledge_vectors_router)
    app.include_router(knowledge_retrieval_router)
    app.include_router(knowledge_chunks_router)
    app.include_router(connections_router)
    app.include_router(catalog_router)

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"error": "请求失败", "request_id": request.state.request_id}, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"error": "请求格式无效", "request_id": request.state.request_id})

    @app.exception_handler(Exception)
    async def internal_error(request: Request, exc: Exception):
        logger.error("Unhandled request error: %s", request.state.request_id)
        return JSONResponse(status_code=500, content={"error": "服务暂时不可用", "request_id": request.state.request_id})

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()
