"""
模块职责：书影音条目的接口入参与出参 Schema 定义。

覆盖 docs/DECISIONS.md 全部 11 条决策的数据契约：
- 极速入库：`MediaItemCreate`（必填标题 + 类型 + 精力 + 时长，选填链接与强制入库标记）
- 入库查重：`DuplicateCheckResponse` + `DroppedMatchInfo`（突出 `dropped` 的历史进度与弃坑原因）
- 强制三选一抽签：`DrawRequest`（含 `relax_duration`、`skipped_ids`、`seen_ids`）与 `DrawResponse`（最多 3 候选 + 待清理提示）
- 状态流转：`StartWatchingRequest` / `ProgressUpdateRequest` / `FinishItemRequest` / `DropItemRequest` / `ReviveItemRequest`
- 通用出参与编辑：`MediaItemRead` / `MediaItemUpdate`
- JSON 备份导入导出：`BackupPayload` / `BackupImportResult`
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.media_item import DurationTier, EnergyLevel, MediaType, WatchStatus


def _strip_or_none(value: str | None) -> str | None:
    """去除首尾空白；空字符串归一化为 `None`。"""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class MediaItemRead(BaseModel):
    """`MediaItem` 标准出参 Schema。"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    media_type: MediaType
    source_url: str | None = None
    platform: str | None = None
    play_url: str | None = None
    energy_level: EnergyLevel
    duration_tier: DurationTier
    status: WatchStatus
    progress: str | None = None
    review_note: str | None = None
    skip_count: int
    updated_at: datetime


# 兼容别名（便于 API / Service 层按习惯引用）
MediaItemResponse = MediaItemRead


class MediaItemCreate(BaseModel):
    """极速入库请求体（3 秒录入：标题 + 类型 + 精力 + 时长，链接可选）。"""

    title: str = Field(..., min_length=1, max_length=255, description="作品名称")
    media_type: MediaType = Field(..., description="作品类型（6 类）")
    energy_level: EnergyLevel = Field(..., description="精力消耗标签")
    duration_tier: DurationTier = Field(..., description="空闲时长标签")
    source_url: str | None = Field(default=None, max_length=2048, description="可选直达链接")
    platform: str | None = Field(default=None, max_length=64, description="可选平台标识")
    play_url: str | None = Field(default=None, max_length=2048, description="可选播放页 / 深链 URL")
    force: bool = Field(
        default=False,
        description="查重命中已存在/已弃坑条目时，用户确认『还是想再看 / 强制添加』标记",
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("作品标题不能为空白字符串")
        return cleaned

    @field_validator("source_url", "platform", "play_url")
    @classmethod
    def normalize_source_url(cls, value: str | None) -> str | None:
        return _strip_or_none(value)


class MediaItemUpdate(BaseModel):
    """库存条目字段部分编辑请求体。"""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    media_type: MediaType | None = None
    source_url: str | None = Field(default=None, max_length=2048)
    platform: str | None = Field(default=None, max_length=64)
    play_url: str | None = Field(default=None, max_length=2048)
    energy_level: EnergyLevel | None = None
    duration_tier: DurationTier | None = None
    progress: str | None = Field(default=None, max_length=255)
    review_note: str | None = Field(default=None, max_length=1000)

    @field_validator("title")
    @classmethod
    def validate_optional_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("作品标题不能为空白字符串")
        return cleaned

    @field_validator("source_url", "platform", "play_url", "progress", "review_note")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_or_none(value)


class DroppedMatchInfo(BaseModel):
    """查重命中 `dropped`（已弃坑）条目的防重踩摘要，突出当初进度与弃坑原因。"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    media_type: MediaType
    progress: str | None = Field(default=None, description="弃坑时记录的进度（如 第 3 集）")
    review_note: str | None = Field(default=None, description="当初记录的弃坑原因")
    updated_at: datetime


class DuplicateCheckResponse(BaseModel):
    """
    标题查重响应体（对应决策 5）：
    - `has_dropped=True`：前端弹出强拦截弹窗，展示 `dropped_items` 的进度与弃坑原因，支持『还是想再看』
    - `has_existing=True`：命中 `backlog / watching / done`，提示『已存在』，默认可手动强加
    """

    query_title: str = Field(..., description="本次检索的标题")
    has_duplicate: bool = Field(default=False, description="是否命中任何既有条目")
    has_dropped: bool = Field(default=False, description="是否命中已弃坑条目（触发防踩坑拦截弹窗）")
    has_existing: bool = Field(default=False, description="是否命中 backlog / watching / done 条目")
    dropped_items: list[DroppedMatchInfo] = Field(
        default_factory=list,
        description="命中的已弃坑条目列表（突出进度与弃坑原因）",
    )
    existing_items: list[MediaItemRead] = Field(
        default_factory=list,
        description="命中的待看/在看/已看条目列表",
    )
    matches: list[MediaItemRead] = Field(
        default_factory=list,
        description="全部命中条目完整列表",
    )


class DrawRequest(BaseModel):
    """
    强制三选一抽签 / 换一批请求体（对应决策 1, 2, 3, 4, 6, 9）：
    - 只按 `energy_level` + `duration_tier` 从 `backlog` 筛选，`media_type` 不参与筛选
    - `relax_duration=True` 时放宽时长限制，仅按 `energy_level` 抽取
    - 只有点击『换一批』时前端才通过 `skipped_ids` 回传上一批未选候选，后端据此对每条 `skip_count + 1`
    """

    energy_level: EnergyLevel = Field(..., description="当前精力状态")
    duration_tier: DurationTier | None = Field(
        default=None,
        description="当前空闲时长标签；当 relax_duration=False 时必填",
    )
    relax_duration: bool = Field(
        default=False,
        description="是否放宽时长限制（库存不足 3 个时用户点击『放宽时长』触发）",
    )
    skipped_ids: list[str] = Field(
        default_factory=list,
        description="『换一批』时由前端回传的上一批未选中候选 ID 列表（触发 skip_count + 1）",
    )
    seen_ids: list[str] = Field(
        default_factory=list,
        description="同一轮抽签内已展示过的候选 ID 列表（优先不重复出现，库存不足才允许重复）",
    )

    @model_validator(mode="after")
    def check_duration_when_strict(self) -> DrawRequest:
        if not self.relax_duration and self.duration_tier is None:
            raise ValueError("未开启放宽时长（relax_duration=False）时，必须提供 duration_tier")
        return self


class DrawResponse(BaseModel):
    """
    抽签响应体（对应决策 1, 2）：
    - `candidates`：最多 3 个候选（不足 3 个时有几给几）
    - `total_matching`：当前筛选条件下符合的 `backlog` 总数（用于提示『当前只剩 N 个符合条件』）
    - `total_backlog`：全局 `backlog` 总库存数（区分筛选为空 vs 全局空状态引导入库）
    - `cleanup_prompts`：本次因 `skip_count >= SKIP_CLEANUP_THRESHOLD` 触发清理询问的条目列表
    """

    candidates: list[MediaItemRead] = Field(
        default_factory=list,
        max_length=3,
        description="抽出的候选卡片列表（最多 3 张，仅来自 backlog）",
    )
    total_matching: int = Field(
        default=0,
        ge=0,
        description="符合当前筛选条件的 backlog 条目总数",
    )
    total_backlog: int = Field(
        default=0,
        ge=0,
        description="全局 backlog 待看总库存数",
    )
    relax_duration_applied: bool = Field(
        default=False,
        description="本次结果是否应用了放宽时长",
    )
    cleanup_prompts: list[MediaItemRead] = Field(
        default_factory=list,
        description="累计跳过次数达到阈值（默认 5 次）、需提示『是否移出库存』的条目列表",
    )


class StartWatchingRequest(BaseModel):
    """抽中开看 / 手动开看请求体（`backlog -> watching`，不增加 `skip_count`）。"""

    progress: str | None = Field(
        default=None,
        max_length=255,
        description="可选初始进度描述（如 第 1 集）",
    )

    @field_validator("progress")
    @classmethod
    def normalize_progress(cls, value: str | None) -> str | None:
        return _strip_or_none(value)


class ProgressUpdateRequest(BaseModel):
    """更新『在看』进度请求体（对应决策 10：自由文本进度，如『第 3 集』『42%』）。"""

    progress: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="当前进度自由文本（如 第 3 集、42%）",
    )

    @field_validator("progress")
    @classmethod
    def validate_progress(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("进度内容不能为空白字符串")
        return cleaned


class FinishItemRequest(BaseModel):
    """看完归档请求体（`watching / backlog -> done`，可选附 1 句短评）。"""

    review_note: str | None = Field(
        default=None,
        max_length=1000,
        description="看完 1 句短评（可选，支持一键看完）",
    )
    progress: str | None = Field(
        default=None,
        max_length=255,
        description="可选最终进度备注",
    )

    @field_validator("review_note", "progress")
    @classmethod
    def normalize_fields(cls, value: str | None) -> str | None:
        return _strip_or_none(value)


class DropItemRequest(BaseModel):
    """弃坑留痕请求体（`watching / backlog -> dropped`，记录进度与弃坑原因以防日后重踩）。"""

    progress: str | None = Field(
        default=None,
        max_length=255,
        description="弃坑时的进度（如 第 3 集、看到第 50 页）",
    )
    review_note: str | None = Field(
        default=None,
        max_length=1000,
        description="弃坑原因（如 节奏太慢、逻辑崩了）",
    )

    @field_validator("progress", "review_note")
    @classmethod
    def normalize_fields(cls, value: str | None) -> str | None:
        return _strip_or_none(value)


class ReviveItemRequest(BaseModel):
    """
    弃坑复活请求体（对应决策 7：`dropped -> backlog`，并将 `skip_count` 清零）。
    全部字段均可选，支持前端空请求体 `{}` 一键复活。
    """

    clear_review_note: bool = Field(
        default=False,
        description="复活回 backlog 时是否清空原弃坑原因",
    )
    reset_progress: bool = Field(
        default=False,
        description="复活回 backlog 时是否清空原进度",
    )
    energy_level: EnergyLevel | None = Field(
        default=None,
        description="可选：复活时重新指定精力标签",
    )
    duration_tier: DurationTier | None = Field(
        default=None,
        description="可选：复活时重新指定时长标签",
    )


class BackupPayload(BaseModel):
    """JSON 备份导出/导入顶层数据结构（对应决策 8：备份/迁移兜底）。"""

    version: str = Field(default="1.0", description="备份格式版本号")
    exported_at: datetime | None = Field(default=None, description="导出时间 (UTC)")
    total: int | None = Field(default=None, ge=0, description="导出条目总数")
    items: list[MediaItemRead] = Field(default_factory=list, description="条目快照列表")


class BackupImportResult(BaseModel):
    """JSON 备份导入执行结果统计。"""

    imported: int = Field(default=0, ge=0, description="新增导入条数")
    updated: int = Field(default=0, ge=0, description="覆盖/合并更新条数")
    skipped: int = Field(default=0, ge=0, description="跳过条数")
    total: int = Field(default=0, ge=0, description="备份文件内总条数")
