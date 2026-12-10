"""
模块职责：单主表 `media_items` ORM 模型与核心枚举定义。

严格遵循 docs/DECISIONS.md（11 条产品决策 + podcast 收录口径）：
- `MediaType` 6 类：`movie` / `series` / `anime` / `book` / `video` / `podcast`
  （其中 `podcast` 为第 6 类音频内容，与其余类型一样仅作展示分类，不参与抽签筛选）
- `EnergyLevel` 3 档：`low`（无脑下饭）/ `medium`（轻松适中）/ `high`（沉浸烧脑）
- `DurationTier` 3 档：`short`（碎片20分）/ `medium`（1h内）/ `long`（周末长片）
- `WatchStatus` 4 态：`backlog`（待看）/ `watching`（在看）/ `done`（已看）/ `dropped`（已弃坑）
- 索引：`title`、`status`、`(energy_level, duration_tier)` 联合索引
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy import Index
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    """生成带 UTC 时区的当前时间戳。"""
    return datetime.now(UTC)


def _str_enum_type(enum_cls: type[StrEnum]) -> sa.Enum:
    """确保 SQLite 落盘值为枚举的小写字符串 `.value`，而非成员名 `.name`。"""
    return sa.Enum(
        enum_cls,
        values_callable=lambda cls: [member.value for member in cls],
        native_enum=False,
        validate_strings=True,
    )


class MediaType(StrEnum):
    """作品类型枚举（6 类；仅作展示分类，不参与抽签筛选）。"""

    MOVIE = "movie"  # 电影
    SERIES = "series"  # 剧集
    ANIME = "anime"  # 动画 / 番剧
    BOOK = "book"  # 书籍
    VIDEO = "video"  # 长视频
    PODCAST = "podcast"  # 音频（播客单集/栏目、有声书、音频节目；不收单曲/音乐专辑）


class EnergyLevel(StrEnum):
    """精力消耗标签枚举。"""

    LOW = "low"  # 无脑下饭
    MEDIUM = "medium"  # 轻松适中
    HIGH = "high"  # 沉浸烧脑


class DurationTier(StrEnum):
    """空闲时长标签枚举（对 podcast 同样沿用三档）。"""

    SHORT = "short"  # 碎片20分
    MEDIUM = "medium"  # 1h内
    LONG = "long"  # 周末长片


class WatchStatus(StrEnum):
    """条目生命周期流转状态枚举。"""

    BACKLOG = "backlog"  # 待看（唯一参与抽签的池子）
    WATCHING = "watching"  # 在看（不参与抽签，首页顶部展示快捷入口）
    DONE = "done"  # 已看（归档 + 1 句短评）
    DROPPED = "dropped"  # 已弃坑（记录进度 + 弃坑原因，支持复活回 backlog）


class MediaItem(SQLModel, table=True):
    """单主表 `media_items` ORM 模型。"""

    __tablename__ = "media_items"
    __table_args__ = (
        Index("ix_media_items_energy_duration", "energy_level", "duration_tier"),
    )

    id: str = Field(
        default_factory=lambda: str(uuid4()),
        primary_key=True,
        max_length=36,
        description="唯一标识 (UUID v4 字符串)",
    )
    title: str = Field(
        min_length=1,
        max_length=255,
        index=True,
        description="作品名称",
    )
    media_type: MediaType = Field(
        sa_type=_str_enum_type(MediaType),
        description="作品类型（6 类，仅展示分类）",
    )
    source_url: str | None = Field(
        default=None,
        max_length=2048,
        description="可选直达链接（豆瓣、B 站、小宇宙或播放页）",
    )
    platform: str | None = Field(
        default=None,
        max_length=64,
        description="平台标识，如 bilibili / xiaoyuzhou / douban / youtube / iqiyi / youku / tencent / netease / apple_podcasts / other",
    )
    play_url: str | None = Field(
        default=None,
        max_length=2048,
        description="播放页 / 深链 URL，用于原生 Intent 跳转平台 App",
    )
    energy_level: EnergyLevel = Field(
        sa_type=_str_enum_type(EnergyLevel),
        description="精力消耗标签",
    )
    duration_tier: DurationTier = Field(
        sa_type=_str_enum_type(DurationTier),
        description="空闲时长标签",
    )
    status: WatchStatus = Field(
        default=WatchStatus.BACKLOG,
        index=True,
        sa_type=_str_enum_type(WatchStatus),
        description="流转状态（默认 backlog）",
    )
    progress: str | None = Field(
        default=None,
        max_length=255,
        description="当前进度自由文本（如 第 3 集、42%）",
    )
    review_note: str | None = Field(
        default=None,
        max_length=1000,
        description="已看 1 句短评或弃坑原因",
    )
    skip_count: int = Field(
        default=0,
        ge=0,
        description="抽签『换一批』未被选中时的累计跳过次数",
    )
    updated_at: datetime = Field(
        default_factory=utc_now,
        sa_type=sa.DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utc_now},
        description="最近状态更新时间 (UTC timestamp)",
    )
