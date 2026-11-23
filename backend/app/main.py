"""FastAPI 入口：统一异常、日志、CORS、静态前端与 API 路由。"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api import api_router
from app.core.config import settings
from app.core.db import Base, SessionLocal, engine
from app.core.errors import BizError
from app.core.logging_setup import TraceMiddleware, setup_logging
from app.models import entities  # noqa: F401 - 注册所有 ORM 表
from app.models import multi_agent_entities  # noqa: F401 - 多智能体父子运行链表
from app.services import llm

setup_logging()
logger = logging.getLogger("app")


def _migrate_schema(engine) -> None:
    """轻量列迁移：create_all 只建新表不补旧表列，这里按需 ALTER TABLE（幂等）。"""
    wanted = {
        "t_agent_run": ["session_no VARCHAR(40)"],
        "t_eval_run": ["mode VARCHAR(10) DEFAULT 'hybrid'", "review SMALLINT DEFAULT 0"],
        "t_orchestration_config": ["graph_json TEXT"],
    }
    with engine.connect() as conn:
        for table, columns in wanted.items():
            existing = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table})"))}
            if not existing:
                continue
            for col_def in columns:
                col_name = col_def.split()[0]
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_def}"))
                    logger.info("schema 迁移：%s 新增列 %s", table, col_name)
        conn.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _migrate_schema(engine)
    logger.info("应用启动：%s (%s)，数据库已就绪", settings.app_name, settings.app_env)
    rag = settings.rag_llm
    agent_cfg = settings.agent_llm
    fallback = settings.agent_fallback_llm
    logger.info(
        "RAG 模型链路：%s（%s）；Agent 模型链路：%s（%s，key=%s）；Agent 兜底：%s",
        f"{rag.model} @ {rag.base_url}" if rag.enabled else "未配置（抽取式降级）",
        llm.provider(rag) if rag.enabled else "none",
        f"{agent_cfg.model} @ {agent_cfg.base_url}" if agent_cfg.enabled else "未配置（规则降级）",
        llm.provider(agent_cfg) if agent_cfg.enabled else "none",
        f"已配置(*{agent_cfg.key_tail})" if agent_cfg.key_set else "缺失",
        f"{fallback.model} @ {fallback.base_url}" if fallback.enabled else "已关闭",
    )
    logger.info("Embedding：%s", settings.embedding_provider)
    yield
    logger.info("应用关闭")


app = FastAPI(
    title=settings.app_name,
    description=(
        "道路智慧运维平台后端：巡查结构化、路段挂接、知识检索/ RAG、养护建议、工单闭环、"
        "看板分析、Agent 多步编排。接口统一返回 {code, message, data}。"
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.app_env == "dev" else ["http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Trace-Id"],
)
app.add_middleware(TraceMiddleware)


@app.exception_handler(BizError)
async def biz_error_handler(request: Request, exc: BizError):
    trace_id = getattr(request.state, "trace_id", None)
    return JSONResponse(
        status_code=exc.http_status,
        content={"code": exc.code, "message": exc.message, "data": exc.data, "trace_id": trace_id},
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = []
    for error in exc.errors():
        field = ".".join(str(part) for part in error.get("loc", []) if part != "body")
        errors.append({"field": field, "message": error.get("msg")})
    return JSONResponse(
        status_code=422,
        content={
            "code": 4220,
            "message": "参数校验失败",
            "data": {"errors": errors},
            "trace_id": getattr(request.state, "trace_id", None),
        },
    )


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.status_code,
            "message": exc.detail if isinstance(exc.detail, str) else "请求失败",
            "data": None,
            "trace_id": getattr(request.state, "trace_id", None),
        },
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    logger.exception("未处理异常 path=%s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "code": 5000,
            "message": "服务器内部错误，请携带 trace_id 联系管理员",
            "data": None,
            "trace_id": getattr(request.state, "trace_id", None),
        },
    )


app.include_router(api_router, prefix=settings.api_prefix)


@app.api_route(
    f"{settings.api_prefix}/{{rest:path}}",
    methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    include_in_schema=False,
)
def api_not_found(rest: str):
    """未命中的接口路径也返回统一响应体，避免前端拿到 Starlette 的 {"detail": ...}。"""
    raise BizError(4004, f"接口不存在：{settings.api_prefix}/{rest}", 404)


def _health() -> dict:
    database_ok = True
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        database_ok = False
    rag = settings.rag_llm
    agent_cfg = settings.agent_llm
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "status": "ok" if database_ok else "degraded",
            "database": "up" if database_ok else "down",
            "embedding_provider": settings.embedding_provider,
            "rag_llm": {
                "enabled": rag.enabled,
                "provider": llm.provider(rag) if rag.enabled else None,
                "model": rag.model or None,
            },
            "agent_llm": {
                "enabled": agent_cfg.enabled,
                "provider": llm.provider(agent_cfg) if agent_cfg.enabled else None,
                "model": agent_cfg.model or None,
                "api_key_set": agent_cfg.key_set,
            },
            "version": "1.0.0",
        },
    }


@app.get("/healthz", tags=["系统"], summary="健康检查（无鉴权）")
def healthz():
    return _health()


@app.get(f"{settings.api_prefix}/healthz", tags=["系统"], summary="健康检查（带前缀）")
def healthz_api():
    return _health()


if settings.web_dist.exists():
    app.mount("/", StaticFiles(directory=str(settings.web_dist), html=True), name="web")

    @app.get("/download", include_in_schema=False)
    def frontend_download():
        return FileResponse(settings.web_dist / "index.html")
else:
    logger.warning("前端构建目录不存在：%s（可先执行 cd frontend && npm install && npm run build）", settings.web_dist)
