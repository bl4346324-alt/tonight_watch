"""API 请求与响应数据结构（Pydantic Schemas）。"""

from app.schemas.media_item import (
    BackupImportResult,
    BackupPayload,
    DrawRequest,
    DrawResponse,
    DropItemRequest,
    DroppedMatchInfo,
    DuplicateCheckResponse,
    FinishItemRequest,
    MediaItemCreate,
    MediaItemRead,
    MediaItemResponse,
    MediaItemUpdate,
    ProgressUpdateRequest,
    ReviveItemRequest,
    StartWatchingRequest,
)

__all__ = [
    "BackupImportResult",
    "BackupPayload",
    "DrawRequest",
    "DrawResponse",
    "DropItemRequest",
    "DroppedMatchInfo",
    "DuplicateCheckResponse",
    "FinishItemRequest",
    "MediaItemCreate",
    "MediaItemRead",
    "MediaItemResponse",
    "MediaItemUpdate",
    "ProgressUpdateRequest",
    "ReviveItemRequest",
    "StartWatchingRequest",
]
