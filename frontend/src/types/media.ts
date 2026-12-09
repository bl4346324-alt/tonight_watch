/**
 * 模块职责：前端书影音数据模型与枚举类型声明（与后端单主表模型严格对齐）。
 *
 * TODO:
 * - 定义作品类型 `MediaType`: 'movie' | 'series' | 'anime' | 'book' | 'video'
 * - 定义精力消耗枚举 `EnergyLevel`（无脑下饭 / 轻松适中 / 沉浸烧脑）
 * - 定义空闲时长枚举 `DurationTier`（碎片 20 分钟 / 1 小时内 / 周末长片）
 * - 定义流转状态枚举 `WatchStatus`: 'backlog' | 'watching' | 'done' | 'dropped'
 * - 定义单表条目结构 `MediaItem`（id, title, media_type, source_url, energy_level, duration_tier, status, progress, review_note, skip_count, updated_at）
 * - 定义查重预警响应结构与三选一抽签响应结构
 */
