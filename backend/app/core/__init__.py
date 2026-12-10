"""核心基础设施层（配置管理与数据库连接）。"""

from app.core.config import BACKEND_DIR, PROJECT_ROOT, Settings, get_settings, settings
from app.core.database import create_db_engine, engine, get_session, init_db

__all__ = [
    "BACKEND_DIR",
    "PROJECT_ROOT",
    "Settings",
    "create_db_engine",
    "engine",
    "get_session",
    "get_settings",
    "init_db",
    "settings",
]
