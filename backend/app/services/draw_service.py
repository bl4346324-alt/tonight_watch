"""
模块职责：“强制三选一”抽签与“换一批”防囤积计数服务。

严格遵循 docs/DECISIONS.md 决策 1, 2, 3, 4, 6, 9, 11：
- 仅从 `status='backlog'` 池抽取；`watching / done / dropped` 绝不混入
- 筛选维度仅有 `energy_level` + `duration_tier`；`media_type`（含 `podcast`）绝不参与筛选
- `relax_duration=True` 或 `duration_tier is None` 时放宽时长限制，仅按 `energy_level` 抽签，`relax_duration_applied=True`
- 同一轮去重：优先从排除 `seen_ids / skipped_ids` 后的未见候选中随机抽；仅当未见候选不足 3 个时从已见候选中随机补齐（总候选数不超过 `min(3, total_matching)`）
- `skip_count` 仅对前端在『换一批』时显式回传的 `skipped_ids` 累加 +1；达到 `SKIP_CLEANUP_THRESHOLD` 时进入 `cleanup_prompts`，绝不自动移出库存
- 选中开看 `pick_candidate`：`backlog -> watching`，刷新 `updated_at`，不增加 `skip_count`
"""

from __future__ import annotations

import random

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlmodel import Session, col, select

from app.core.config import settings
from app.models.media_item import MediaItem, WatchStatus, utc_now
from app.schemas.media_item import (
    DrawRequest,
    DrawResponse,
    MediaItemRead,
    StartWatchingRequest,
)
from app.services.item_service import get_item_or_404

MAX_DRAW_CANDIDATES = 3


def draw_candidates(session: Session, request: DrawRequest) -> DrawResponse:
    """执行一次三选一抽签（或『换一批』重抽）。"""
    cleanup_prompts: list[MediaItemRead] = []

    # 1. 处理上一批『换一批』回传的未选中候选：仅对仍在 backlog 的条目累加 skip_count
    unique_skipped_ids = list(dict.fromkeys(item_id for item_id in request.skipped_ids if item_id))
    if unique_skipped_ids:
        skipped_stmt = select(MediaItem).where(
            col(MediaItem.id).in_(unique_skipped_ids),
            col(MediaItem.status) == WatchStatus.BACKLOG,
        )
        skipped_items_by_id = {
            item.id: item for item in session.exec(skipped_stmt).all()
        }
        now = utc_now()
        for skipped_id in unique_skipped_ids:
            item = skipped_items_by_id.get(skipped_id)
            if item is None:
                continue
            item.skip_count += 1
            item.updated_at = now
            session.add(item)

        session.commit()

        for skipped_id in unique_skipped_ids:
            item = skipped_items_by_id.get(skipped_id)
            if item is not None:
                session.refresh(item)
                if item.skip_count >= settings.SKIP_CLEANUP_THRESHOLD:
                    cleanup_prompts.append(MediaItemRead.model_validate(item))

    # 2. 统计全局 backlog 总数（用于区分全局空库存 vs 当前筛选条件无匹配）
    total_backlog_stmt = (
        select(func.count())
        .select_from(MediaItem)
        .where(col(MediaItem.status) == WatchStatus.BACKLOG)
    )
    total_backlog = int(session.exec(total_backlog_stmt).one() or 0)

    # 3. 按精力 + 时长（或放宽时长）查询符合条件的 backlog 池；media_type 不参与筛选
    relax_applied = bool(request.relax_duration or request.duration_tier is None)
    matching_stmt = select(MediaItem).where(
        col(MediaItem.status) == WatchStatus.BACKLOG,
        col(MediaItem.energy_level) == request.energy_level,
    )
    if not relax_applied and request.duration_tier is not None:
        matching_stmt = matching_stmt.where(
            col(MediaItem.duration_tier) == request.duration_tier
        )

    matching_items = list(session.exec(matching_stmt).all())
    total_matching = len(matching_items)

    if total_matching == 0:
        return DrawResponse(
            candidates=[],
            total_matching=0,
            total_backlog=total_backlog,
            relax_duration_applied=relax_applied,
            cleanup_prompts=cleanup_prompts,
        )

    # 4. 同一轮去重抽样：优先从未见过的候选中随机抽，不足 3 个再从已见候选中补齐
    seen_set = set(request.seen_ids) | set(unique_skipped_ids)
    unseen_pool = [item for item in matching_items if item.id not in seen_set]
    seen_pool = [item for item in matching_items if item.id in seen_set]

    target_count = min(MAX_DRAW_CANDIDATES, total_matching)
    if len(unseen_pool) >= target_count:
        selected = random.sample(unseen_pool, target_count)
    else:
        selected = random.sample(unseen_pool, len(unseen_pool))
        remaining = target_count - len(selected)
        if remaining > 0 and seen_pool:
            selected.extend(random.sample(seen_pool, min(remaining, len(seen_pool))))

    return DrawResponse(
        candidates=[MediaItemRead.model_validate(item) for item in selected],
        total_matching=total_matching,
        total_backlog=total_backlog,
        relax_duration_applied=relax_applied,
        cleanup_prompts=cleanup_prompts,
    )


def pick_candidate(
    session: Session,
    item_id: str,
    payload: StartWatchingRequest | None = None,
) -> MediaItemRead:
    """
    抽中开看（决策 9）：
    - 仅允许 `backlog -> watching`
    - 刷新 `updated_at`，绝不累加任何条目的 `skip_count`
    """
    item = get_item_or_404(session, item_id)
    if item.status != WatchStatus.BACKLOG:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"仅待看(backlog)条目可抽中开看，当前状态为 {item.status.value}",
        )

    item.status = WatchStatus.WATCHING
    if payload is not None and payload.progress is not None:
        item.progress = payload.progress
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return MediaItemRead.model_validate(item)
