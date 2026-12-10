"""
模块职责：首页状态筛选、强制三选一抽签与换一批接口。

端点清单（挂载前缀 `/api/v1/draw`）：
- `POST /draw`：按当前精力与空闲时长（或放宽时长）从 `backlog` 抽取最多 3 个候选，对 `skipped_ids` 累加 `skip_count` 并返回防囤积清理提示
- `POST /draw/{item_id}/pick`：确认“今晚就看它”，状态由 `backlog` 转为 `watching`（不计 `skip_count`）
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends
from sqlmodel import Session

from app.core.database import get_session
from app.schemas.media_item import (
    DrawRequest,
    DrawResponse,
    MediaItemRead,
    StartWatchingRequest,
)
from app.services import draw_service

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_session)]


@router.post(
    "",
    response_model=DrawResponse,
    summary="按精力与时长执行三选一抽签 / 换一批",
)
def draw_candidates_endpoint(
    session: SessionDep,
    payload: DrawRequest,
) -> DrawResponse:
    return draw_service.draw_candidates(session, payload)


@router.post(
    "/{item_id}/pick",
    response_model=MediaItemRead,
    summary="选中某张候选卡片开看（backlog -> watching）",
)
def pick_candidate_endpoint(
    session: SessionDep,
    item_id: str,
    payload: Annotated[StartWatchingRequest | None, Body()] = None,
) -> MediaItemRead:
    return draw_service.pick_candidate(session, item_id, payload)
