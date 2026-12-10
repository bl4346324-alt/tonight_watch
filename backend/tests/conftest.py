"""
模块职责：Pytest 测试夹具配置。

- 强制测试期默认 `DATABASE_URL=sqlite:///:memory:`，杜绝模块导入或生命周期钩子触碰 `backend/data/` 本地库
- 每个测试用例独享独立的内存 SQLite Engine (`StaticPool`) 与表结构，用例间 100% 隔离
- 通过 `app.dependency_overrides[get_session]` 与 `monkeypatch` 覆盖全局 `engine`，提供开箱即用的 `TestClient`
"""

from __future__ import annotations

import os
from collections.abc import Callable, Generator
from typing import Any

# 在导入 app.* 之前锁定默认连接串为内存库，防止模块级 create_db_engine() 指向 backend/data/
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlmodel import Session

import app.core.database as db_module
from app.core.database import create_db_engine, get_session, init_db
from app.main import app


@pytest.fixture()
def db_engine(monkeypatch: pytest.MonkeyPatch) -> Generator[Engine, None, None]:
    """为单个测试用例创建隔离的内存 SQLite 引擎并初始化表结构。"""
    test_engine = create_db_engine("sqlite:///:memory:")
    init_db(test_engine)
    # 同步替换 database.engine，防止 FastAPI lifespan 调用无参 init_db() 时落盘到 backend/data/
    monkeypatch.setattr(db_module, "engine", test_engine)
    try:
        yield test_engine
    finally:
        test_engine.dispose()


@pytest.fixture()
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    """提供绑定到当前测试内存库的 SQLModel Session。"""
    with Session(db_engine) as session:
        yield session


@pytest.fixture()
def client(db_engine: Engine) -> Generator[TestClient, None, None]:
    """提供覆盖了 `get_session` 依赖的 FastAPI TestClient。"""

    def _override_get_session() -> Generator[Session, None, None]:
        with Session(db_engine) as session:
            yield session

    app.dependency_overrides[get_session] = _override_get_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def create_item_helper(client: TestClient) -> Callable[..., dict[str, Any]]:
    """便捷极速入库辅助函数（默认创建一个 backlog 条目并返回 JSON dict）。"""

    def _create(
        title: str = "默认测试作品",
        media_type: str = "movie",
        energy_level: str = "low",
        duration_tier: str = "short",
        source_url: str | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "title": title,
            "media_type": media_type,
            "energy_level": energy_level,
            "duration_tier": duration_tier,
            "force": force,
        }
        if source_url is not None:
            payload["source_url"] = source_url
        resp = client.post("/api/v1/items", json=payload)
        assert resp.status_code == 201, f"入库失败: {resp.status_code} {resp.text}"
        return resp.json()

    return _create
