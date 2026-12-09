"""
模块职责：本地 SQLite 数据库引擎、表初始化与请求级会话管理。

TODO:
- 创建 SQLite Engine（开启 `check_same_thread=False` 及 WAL 模式配置）
- 提供数据库表结构初始化入口
- 提供 FastAPI 依赖注入使用的数据库 Session 生成器
"""
