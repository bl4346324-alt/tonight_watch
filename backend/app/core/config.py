"""
模块职责：环境变量与应用全局配置读取。

TODO:
- 读取 SQLite 数据库文件路径（默认 `sqlite:///./data/tonight_watch.db`）
- 读取跨域白名单 `CORS_ORIGINS`
- 配置防囤积清理跳过阈值 `SKIP_CLEANUP_THRESHOLD`（默认连续跳过 5 次触发清理提示）
"""
