"""
模块职责：本地 SQLite 数据库引擎、表初始化与请求级会话管理。

铁律保障：
- 开启 `check_same_thread=False` 以适配 FastAPI 多线程依赖注入
- 连接建立时启用 SQLite `WAL` 日志模式与 `foreign_keys=ON`
- 自动创建 `backend/data/` 父目录，但绝不删除或覆盖用户既有数据库文件
- `init_db()` 仅执行 `CREATE TABLE / INDEX IF NOT EXISTS`，幂等安全
"""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, event, text
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import settings


def _ensure_sqlite_parent_dir(resolved_url: str) -> None:
    """若为文件型 SQLite，确保父目录（如 `backend/data/`）存在，不触碰已有库文件。"""
    if not resolved_url.startswith("sqlite:///") or ":memory:" in resolved_url:
        return
    # `sqlite:////abs/path.db` -> `/abs/path.db`；`sqlite:///rel/path.db` -> `rel/path.db`
    file_part = resolved_url[len("sqlite:///") :]
    if not file_part:
        return
    db_path = Path(file_part)
    db_path.parent.mkdir(parents=True, exist_ok=True)


def _configure_sqlite_pragmas(target_engine: Engine) -> None:
    """在每条 SQLite 物理连接建立时启用 WAL 模式。"""

    @event.listens_for(target_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
        finally:
            cursor.close()


def create_db_engine(database_url: str | None = None) -> Engine:
    """
    创建 SQLite Engine。
    支持默认落盘库（`backend/data/tonight_watch.db`）以及测试用内存库（`sqlite:///:memory:`）。
    """
    resolved_url = settings.resolve_sqlite_url(database_url)
    if not resolved_url.startswith("sqlite"):
        return create_engine(resolved_url)

    _ensure_sqlite_parent_dir(resolved_url)

    engine_kwargs: dict[str, Any] = {
        "connect_args": {"check_same_thread": False},
    }
    if ":memory:" in resolved_url:
        engine_kwargs["poolclass"] = StaticPool

    db_engine = create_engine(resolved_url, **engine_kwargs)
    _configure_sqlite_pragmas(db_engine)
    return db_engine


engine: Engine = create_db_engine()


def _migrate_media_items_columns(active_engine: Engine) -> None:
    """对既有 SQLite `media_items` 表执行幂等列补齐（仅 ADD COLUMN，不删改既有数据）。"""
    if active_engine.dialect.name != "sqlite":
        return

    with active_engine.begin() as conn:
        rows = conn.execute(text("PRAGMA table_info(media_items)")).fetchall()
        if not rows:
            return
        existing_columns = {row[1] for row in rows}
        if "platform" not in existing_columns:
            conn.execute(text("ALTER TABLE media_items ADD COLUMN platform VARCHAR(64)"))
        if "play_url" not in existing_columns:
            conn.execute(text("ALTER TABLE media_items ADD COLUMN play_url VARCHAR(2048)"))


def init_db(target_engine: Engine | None = None) -> None:
    """
    初始化数据库表结构与索引（幂等 `CREATE IF NOT EXISTS` + 平滑补列，绝不覆盖既有数据）。
    """
    # 确保模型元数据在建表前已注册到 SQLModel.metadata
    import app.models.media_item as _media_item_model  # noqa: F401

    active_engine = target_engine or engine
    SQLModel.metadata.create_all(active_engine)
    _migrate_media_items_columns(active_engine)


def get_session() -> Generator[Session, None, None]:
    """FastAPI 请求级数据库会话依赖注入生成器。"""
    with Session(engine) as session:
        yield session
