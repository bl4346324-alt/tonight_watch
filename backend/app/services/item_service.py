"""
模块职责：书影音条目管理、入库防踩坑查重与状态机流转业务逻辑。

严格对齐 docs/DECISIONS.md 决策 4, 5, 7, 10, 11：
- 标题模糊/精确查重：突出 `dropped` 状态的弃坑进度与原因，同时标识 `backlog / watching / done` 既有条目
- 极速入库：默认 `status='backlog'`、`skip_count=0`，未传 `force=True` 时对同名条目执行 409 查重拦截
- 状态流转：`backlog -> watching`、自由文本进度更新、`finish -> done`、`drop -> dropped`、`revive: dropped -> backlog`（`skip_count` 清零）
- 防囤积清理：支持将条目移出库存（删除）
"""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlmodel import Session, col, select

from app.models.media_item import MediaItem, WatchStatus, utc_now
from app.schemas.media_item import (
    DropItemRequest,
    DroppedMatchInfo,
    DuplicateCheckResponse,
    FinishItemRequest,
    MediaItemCreate,
    MediaItemRead,
    MediaItemUpdate,
    ProgressUpdateRequest,
    ReviveItemRequest,
    StartWatchingRequest,
)


def _escape_like(pattern: str) -> str:
    """转义 SQLite LIKE 通配符，防止用户输入 `%` 或 `_` 导致全表误匹配。"""
    return pattern.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def get_item_or_404(session: Session, item_id: str) -> MediaItem:
    """按主键读取条目，不存在则抛出 404。"""
    item = session.get(MediaItem, item_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到条目: {item_id}",
        )
    return item


def build_duplicate_response(query_title: str, matched_items: list[MediaItem]) -> DuplicateCheckResponse:
    """将查重命中的 ORM 列表组装为契约规定的 `DuplicateCheckResponse`。"""
    normalized_lower = query_title.lower()
    # 排序优先级：精确同名优先 -> 已弃坑(dropped)优先 -> 最近更新优先
    sorted_items = sorted(
        matched_items,
        key=lambda item: (
            0 if item.title.strip().lower() == normalized_lower else 1,
            0 if item.status == WatchStatus.DROPPED else 1,
            -item.updated_at.timestamp(),
        ),
    )

    dropped_items = [
        DroppedMatchInfo.model_validate(item)
        for item in sorted_items
        if item.status == WatchStatus.DROPPED
    ]
    existing_items = [
        MediaItemRead.model_validate(item)
        for item in sorted_items
        if item.status != WatchStatus.DROPPED
    ]
    all_matches = [MediaItemRead.model_validate(item) for item in sorted_items]

    return DuplicateCheckResponse(
        query_title=query_title,
        has_duplicate=len(all_matches) > 0,
        has_dropped=len(dropped_items) > 0,
        has_existing=len(existing_items) > 0,
        dropped_items=dropped_items,
        existing_items=existing_items,
        matches=all_matches,
    )


def check_duplicate_title(session: Session, title: str) -> DuplicateCheckResponse:
    """
    输入标题时检索历史库（模糊 + 精确匹配）：
    - 命中 `dropped`：`has_dropped=True`，返回当初进度与弃坑原因
    - 命中 `backlog / watching / done`：`has_existing=True`，提示已存在
    """
    cleaned = title.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="查重标题不能为空白字符串",
        )

    escaped = _escape_like(cleaned)
    statement = select(MediaItem).where(
        col(MediaItem.title).ilike(f"%{escaped}%", escape="\\")
    )
    matched_items = list(session.exec(statement).all())
    return build_duplicate_response(cleaned, matched_items)


def create_item(session: Session, payload: MediaItemCreate) -> MediaItemRead:
    """
    3 秒极速入库：
    - 当 `payload.force=False` 时检查大小写无关的精确同名条目；若存在已弃坑或既有记录，返回 409 并附带查重摘要
    - 当 `payload.force=True` 时允许用户确认「还是想再看 / 手动强加」
    - 入库默认 `status='backlog'`、`skip_count=0`、`updated_at=utc_now()`
    """
    if not payload.force:
        exact_stmt = select(MediaItem).where(
            func.lower(col(MediaItem.title)) == payload.title.lower()
        )
        exact_matches = list(session.exec(exact_stmt).all())
        if exact_matches:
            dup_info = build_duplicate_response(payload.title, exact_matches)
            message = (
                "该作品曾在弃坑列表中，确认『还是想再看』请传 force=true"
                if dup_info.has_dropped
                else "该作品已在库中，确认强制添加请传 force=true"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": message,
                    **dup_info.model_dump(mode="json"),
                },
            )

    item = MediaItem(
        title=payload.title,
        media_type=payload.media_type,
        source_url=payload.source_url,
        platform=payload.platform,
        play_url=payload.play_url,
        energy_level=payload.energy_level,
        duration_tier=payload.duration_tier,
        status=WatchStatus.BACKLOG,
        skip_count=0,
        updated_at=utc_now(),
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return MediaItemRead.model_validate(item)


def list_items(
    session: Session,
    watch_status: WatchStatus | None = None,
    keyword: str | None = None,
) -> list[MediaItemRead]:
    """按状态与标题关键字查询条目列表，按 `updated_at` 倒序返回。"""
    statement = select(MediaItem)
    if watch_status is not None:
        statement = statement.where(col(MediaItem.status) == watch_status)
    if keyword is not None and keyword.strip():
        escaped = _escape_like(keyword.strip())
        statement = statement.where(col(MediaItem.title).ilike(f"%{escaped}%", escape="\\"))

    statement = statement.order_by(col(MediaItem.updated_at).desc())
    items = session.exec(statement).all()
    return [MediaItemRead.model_validate(item) for item in items]


def get_item_detail(session: Session, item_id: str) -> MediaItemRead:
    """获取单条书影音详情。"""
    item = get_item_or_404(session, item_id)
    return MediaItemRead.model_validate(item)


def update_item(session: Session, item_id: str, payload: MediaItemUpdate) -> MediaItemRead:
    """部分编辑条目元数据或备注。"""
    item = get_item_or_404(session, item_id)
    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(item, field_name, value)
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return MediaItemRead.model_validate(item)


def start_watching_item(
    session: Session,
    item_id: str,
    payload: StartWatchingRequest | None = None,
) -> MediaItemRead:
    """手动将 `backlog` 条目切为 `watching`（不增加 `skip_count`）。"""
    item = get_item_or_404(session, item_id)
    if item.status not in (WatchStatus.BACKLOG, WatchStatus.WATCHING):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"仅待看或在看条目可设为在看，当前状态为 {item.status.value}",
        )
    item.status = WatchStatus.WATCHING
    if payload is not None and payload.progress is not None:
        item.progress = payload.progress
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return MediaItemRead.model_validate(item)


def update_item_progress(
    session: Session,
    item_id: str,
    payload: ProgressUpdateRequest,
) -> MediaItemRead:
    """更新自由文本进度（决策 10：如『第 3 集』『42%』）。"""
    item = get_item_or_404(session, item_id)
    if item.status in (WatchStatus.DONE, WatchStatus.DROPPED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"已归档({item.status.value})条目不支持更新在看进度",
        )
    item.progress = payload.progress
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return MediaItemRead.model_validate(item)


def finish_item(
    session: Session,
    item_id: str,
    payload: FinishItemRequest | None = None,
) -> MediaItemRead:
    """看完归档（`watching / backlog -> done`，可选附 1 句短评与最终进度）。"""
    item = get_item_or_404(session, item_id)
    if item.status == WatchStatus.DROPPED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="已弃坑条目请先复活后再标记为已看",
        )
    item.status = WatchStatus.DONE
    if payload is not None:
        if payload.review_note is not None:
            item.review_note = payload.review_note
        if payload.progress is not None:
            item.progress = payload.progress
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return MediaItemRead.model_validate(item)


def drop_item(
    session: Session,
    item_id: str,
    payload: DropItemRequest | None = None,
) -> MediaItemRead:
    """半途弃坑留痕（`watching / backlog -> dropped`，记录进度与弃坑原因）。"""
    item = get_item_or_404(session, item_id)
    if item.status == WatchStatus.DONE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="已看完归档条目不能直接标记为弃坑",
        )
    item.status = WatchStatus.DROPPED
    if payload is not None:
        if payload.progress is not None:
            item.progress = payload.progress
        if payload.review_note is not None:
            item.review_note = payload.review_note
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return MediaItemRead.model_validate(item)


def revive_item(
    session: Session,
    item_id: str,
    payload: ReviveItemRequest | None = None,
) -> MediaItemRead:
    """
    弃坑复活（决策 7）：
    - 仅允许 `dropped -> backlog`
    - 强制将 `skip_count` 清零
    - 按需清空原弃坑原因/进度或更新两维标签
    """
    item = get_item_or_404(session, item_id)
    if item.status != WatchStatus.DROPPED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"仅已弃坑(dropped)条目可复活，当前状态为 {item.status.value}",
        )

    item.status = WatchStatus.BACKLOG
    item.skip_count = 0
    if payload is not None:
        if payload.clear_review_note:
            item.review_note = None
        if payload.reset_progress:
            item.progress = None
        if payload.energy_level is not None:
            item.energy_level = payload.energy_level
        if payload.duration_tier is not None:
            item.duration_tier = payload.duration_tier
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return MediaItemRead.model_validate(item)


def delete_item(session: Session, item_id: str) -> None:
    """将条目移出库存（物理删除）。"""
    item = get_item_or_404(session, item_id)
    session.delete(item)
    session.commit()
