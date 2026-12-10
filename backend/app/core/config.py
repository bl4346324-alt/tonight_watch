"""
模块职责：环境变量与应用全局配置读取。

遵循 docs/DECISIONS.md 决策 8：
- 后端 SQLite 单一数据源（默认 `sqlite:///./data/tonight_watch.db`，支持 `.env` 覆盖）
- 跨域白名单 `CORS_ORIGINS`（兼容逗号分隔字符串与 JSON 数组格式）
- 防囤积跳过阈值 `SKIP_CLEANUP_THRESHOLD`（默认连续跳过 5 次触发清理提示）
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# backend/ 目录绝对路径（无论从项目根目录还是 backend/ 启动均稳定定位）
BACKEND_DIR: Path = Path(__file__).resolve().parents[2]
PROJECT_ROOT: Path = BACKEND_DIR.parent


class Settings(BaseSettings):
    """应用全局配置（支持环境变量与项目根/后端目录 `.env` 覆盖）。"""

    model_config = SettingsConfigDict(
        env_file=(
            str(PROJECT_ROOT / ".env"),
            str(BACKEND_DIR / ".env"),
            ".env",
        ),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    BACKEND_HOST: str = Field(default="0.0.0.0", description="后端监听地址（支持局域网手机访问）")
    BACKEND_PORT: int = Field(default=8000, ge=1, le=65535, description="后端监听端口")
    DATABASE_URL: str = Field(
        default="sqlite:///./data/tonight_watch.db",
        description="SQLite 连接串，相对路径相对于 backend/ 目录解析",
    )
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"],
        description="允许跨域访问的前端源列表（支持逗号分隔字符串或 JSON 数组）",
    )
    SKIP_CLEANUP_THRESHOLD: int = Field(
        default=5,
        ge=1,
        description="防囤积跳过阈值：累计被跳过达到该次数时提示移出库存",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        """兼容 `.env` 中的逗号分隔写法（如 `http://localhost:5173,http://192.168.1.5:5173`）与 JSON 数组。"""
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        raise ValueError(f"无法解析 CORS_ORIGINS: {value!r}")

    def resolve_sqlite_url(self, database_url: str | None = None) -> str:
        """
        将相对 SQLite URL（`sqlite:///./...`）锚定到 `backend/` 目录下，
        确保无论工作目录在仓库根还是 `backend/`，数据文件始终落在 `backend/data/`。
        内存库 `sqlite:///:memory:` 原样保留。
        """
        raw_url = (database_url or self.DATABASE_URL).strip()
        if raw_url == "sqlite:///:memory:" or ":memory:" in raw_url:
            return raw_url
        rel_prefix = "sqlite:///./"
        if raw_url.startswith(rel_prefix):
            rel_part = raw_url[len(rel_prefix) :]
            abs_db_path = (BACKEND_DIR / rel_part).resolve()
            return f"sqlite:///{abs_db_path}"
        return raw_url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """获取全局单例配置。"""
    return Settings()


settings: Settings = get_settings()
