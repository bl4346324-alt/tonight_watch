"""
模块职责：聚合 API v1 各功能子路由。

已注册子路由：
- `/items`：条目入库、查重与状态流转
- `/draw`：强制三选一抽签、换一批与选中开看
（注：`backup` 导入导出子路由按最小闭环约束保持骨架，待后续迭代接入。）
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.endpoints import draw, items

api_router = APIRouter()
api_router.include_router(items.router, prefix="/items", tags=["items"])
api_router.include_router(draw.router, prefix="/draw", tags=["draw"])
