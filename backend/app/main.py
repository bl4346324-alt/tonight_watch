"""
模块职责：FastAPI 应用启动入口。

- 生命周期钩子：启动时幂等执行 `init_db()` 初始化 SQLite 表与索引
- CORS 中间件：放行 `settings.CORS_ORIGINS`（本地 5173）以及局域网手机端私有网段访问
- 挂载 `/api/v1` 主路由与 `/health` 健康检查端点
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.database import init_db

# 允许本地开发端口（5173 等）与局域网手机（192.168.x.x / 10.x.x.x / 172.16-31.x.x / *.local）跨域访问
LAN_ORIGIN_REGEX = (
    r"^https?://("
    r"localhost|"
    r"127\.0\.0\.1|"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"192\.168\.\d{1,3}\.\d{1,3}|"
    r"172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}|"
    r"[a-zA-Z0-9-]+\.local"
    r")(:\d+)?$"
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """应用启动时幂等创建 SQLite 数据表与索引。"""
    init_db()
    yield


def create_app() -> FastAPI:
    """构建并配置 FastAPI 应用实例。"""
    application = FastAPI(
        title="今晚看点啥 (Tonight Watch) API",
        description="私人书影音防囤积选择器后端服务",
        version="0.1.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_origin_regex=LAN_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health", tags=["system"], summary="服务健康检查")
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": "tonight-watch-backend"}

    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()
