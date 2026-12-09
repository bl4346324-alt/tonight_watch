"""
模块职责：“强制三选一”抽签与“换一批”防囤积计数服务。

TODO:
- 根据用户当下选择的 `energy_level` 与 `duration_tier` 从 `backlog` 库存中随机抽取最多 3 条候选
- 处理“换一批”反馈：对上一批展示但未被选中的候选条目累加 `skip_count`
- 检查被跳过条目的 `skip_count` 是否达到 `SKIP_CLEANUP_THRESHOLD`，返回需触发“是否移出库存”提示的条目
- 处理“抽中开看”：将选中条目状态切换为 `watching` 并刷新 `updated_at`
"""
