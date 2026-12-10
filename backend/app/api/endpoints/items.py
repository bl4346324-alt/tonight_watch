"""
模块职责：条目 CRUD、入库实时查重及看后反馈/弃坑/复活接口。

端点清单（挂载前缀 `/api/v1/items`）：
- `GET /items/check-duplicate`：输入标题时检索历史库（拦截已弃坑或重复条目）
- `POST /items`：极速录入新待看条目（默认 `status='backlog'`, `skip_count=0`）
- `GET /items`：按状态（`backlog` / `watching` / `done` / `dropped`）及关键字查询列表
- `GET /items/{item_id}`：查询单条详情
- `PATCH /items/{item_id}`：部分编辑条目元数据
- `POST /items/{item_id}/start`：手动开始观看（`backlog -> watching`）
- `PATCH /items/{item_id}/progress`：更新“在看”自由文本进度
- `POST /items/{item_id}/finish`：看完归档（可选写 1 句短评，`-> done`）
- `POST /items/{item_id}/drop`：半途弃坑（记录进度 + 弃坑原因，`-> dropped`）
- `POST /items/{item_id}/revive`：弃坑复活（`dropped -> backlog`，`skip_count` 清零）
- `DELETE /items/{item_id}`：移出库存 / 删除条目
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Response
from fastapi import status as http_status
from sqlmodel import Session

from app.core.database import get_session
from app.models.media_item import WatchStatus
from app.schemas.media_item import (
    DropItemRequest,
    DuplicateCheckResponse,
    FinishItemRequest,
    MediaItemCreate,
    MediaItemRead,
    MediaItemUpdate,
    ProgressUpdateRequest,
    ReviveItemRequest,
    StartWatchingRequest,
)
from app.services import item_service

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_session)]


@router.get(
    "/check-duplicate",
    response_model=DuplicateCheckResponse,
    summary="标题模糊/精确查重（重点拦截已弃坑条目）",
)
def check_duplicate_endpoint(
    session: SessionDep,
    title: Annotated[
        str,
        Query(min_length=1, max_length=255, description="待查重的作品标题"),
    ],
) -> DuplicateCheckResponse:
    return item_service.check_duplicate_title(session, title)


@router.post(
    "",
    response_model=MediaItemRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="3 秒极速录入新待看条目",
)
def create_item_endpoint(
    session: SessionDep,
    payload: MediaItemCreate,
) -> MediaItemRead:
    return item_service.create_item(session, payload)


@router.get(
    "",
    response_model=list[MediaItemRead],
    summary="按状态与关键字查询条目列表",
)
def list_items_endpoint(
    session: SessionDep,
    status: Annotated[
        WatchStatus | None,
        Query(description="按流转状态过滤：backlog / watching / done / dropped"),
    ] = None,
    keyword: Annotated[
        str | None,
        Query(max_length=255, description="按标题关键字模糊匹配"),
    ] = None,
) -> list[MediaItemRead]:
    return item_service.list_items(session, watch_status=status, keyword=keyword)


@router.get(
    "/{item_id}",
    response_model=MediaItemRead,
    summary="获取单条条目详情",
)
def get_item_endpoint(
    session: SessionDep,
    item_id: str,
) -> MediaItemRead:
    return item_service.get_item_detail(session, item_id)


@router.patch(
    "/{item_id}",
    response_model=MediaItemRead,
    summary="部分更新条目字段",
)
def update_item_endpoint(
    session: SessionDep,
    item_id: str,
    payload: MediaItemUpdate,
) -> MediaItemRead:
    return item_service.update_item(session, item_id, payload)


@router.post(
    "/{item_id}/start",
    response_model=MediaItemRead,
    summary="手动设为在看（backlog -> watching，不计 skip）",
)
def start_watching_endpoint(
    session: SessionDep,
    item_id: str,
    payload: Annotated[StartWatchingRequest | None, Body()] = None,
) -> MediaItemRead:
    return item_service.start_watching_item(session, item_id, payload)


@router.patch(
    "/{item_id}/progress",
    response_model=MediaItemRead,
    summary="更新在看自由文本进度",
)
def update_progress_endpoint(
    session: SessionDep,
    item_id: str,
    payload: ProgressUpdateRequest,
) -> MediaItemRead:
    return item_service.update_item_progress(session, item_id, payload)


@router.post(
    "/{item_id}/finish",
    response_model=MediaItemRead,
    summary="看完归档（可选写 1 句短评）",
)
def finish_item_endpoint(
    session: SessionDep,
    item_id: str,
    payload: Annotated[FinishItemRequest | None, Body()] = None,
) -> MediaItemRead:
    return item_service.finish_item(session, item_id, payload)


@router.post(
    "/{item_id}/drop",
    response_model=MediaItemRead,
    summary="半途弃坑留痕（记录进度与弃坑原因）",
)
def drop_item_endpoint(
    session: SessionDep,
    item_id: str,
    payload: Annotated[DropItemRequest | None, Body()] = None,
) -> MediaItemRead:
    return item_service.drop_item(session, item_id, payload)


@router.post(
    "/{item_id}/revive",
    response_model=MediaItemRead,
    summary="弃坑复活回待看库存（dropped -> backlog，skip_count 清零）",
)
def revive_item_endpoint(
    session: SessionDep,
    item_id: str,
    payload: Annotated[ReviveItemRequest | None, Body()] = None,
) -> MediaItemRead:
    return item_service.revive_item(session, item_id, payload)


@router.delete(
    "/{item_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="移出库存 / 删除条目",
)
def delete_item_endpoint(
    session: SessionDep,
    item_id: str,
) -> Response:
    item_service.delete_item(session, item_id)
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)
