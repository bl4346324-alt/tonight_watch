"""
模块职责：单主表 `media_items` ORM 模型与核心枚举定义。

数据字段规范（参考 docs/PRD.md）：
- `id`: 唯一标识 (string / UUID)
- `title`: 作品名称（剧集 / 电影 / 书籍 / 长视频）
- `media_type`: 作品类型枚举 (`movie` / `series` / `anime` / `book` / `video`)
- `source_url`: 可选直达链接（豆瓣、B 站或播放页）
- `energy_level`: 精力消耗标签枚举（无脑下饭 / 轻松适中 / 沉浸烧脑）
- `duration_tier`: 空闲时长标签枚举（碎片 20 分钟 / 1 小时内 / 周末长片）
- `status`: 状态枚举 (`backlog` 待看 / `watching` 在看 / `done` 已看 / `dropped` 已弃坑)
- `progress`: 可选当前进度描述（如 `第 3 集`、`看到 40%`）
- `review_note`: 可选短评或弃坑原因（`done` 时存 1 句短评；`dropped` 时存弃坑原因）
- `skip_count`: 抽签出现后被跳过的累计次数（默认 0，用于识别“伪想看”）
- `updated_at`: 最近状态更新时间 (timestamp)

TODO:
- 定义上述枚举类型与 `media_items` 主表模型
- 为 `title`、`status`、`(energy_level, duration_tier)` 建立轻量查询索引
"""
