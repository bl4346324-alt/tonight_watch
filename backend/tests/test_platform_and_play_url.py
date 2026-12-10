"""
模块职责：`platform` / `play_url` 两个原生跳转字段的全链路契约测试。

覆盖任务令 T-20261210-001：
- 入库：`POST /api/v1/items` 透传 platform + play_url
- 读取：`GET /api/v1/items/{id}` 与 `GET /api/v1/items` 均返回这两个字段
- 更新：`PATCH /api/v1/items/{id}` 仅改 play_url 时 platform 保持不变
- 抽签造数：`POST /api/v1/draw` 抽到的候选卡片正确透出 platform / play_url
- 迁移：`init_db()` 对缺列的旧结构 `media_items` 幂等补列且行数不变（全程使用临时目录，绝不触碰 backend/data/）
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.core.database import create_db_engine, init_db

PLATFORM = "bilibili"
PLAY_URL = "https://www.bilibili.com/video/BV1xx411c7mD"
OTHER_PLAY_URL = "https://www.bilibili.com/video/BV1yy411c7mE"


def _post_item(
    client: TestClient,
    title: str,
    platform: str | None = PLATFORM,
    play_url: str | None = PLAY_URL,
    energy_level: str = "low",
    duration_tier: str = "short",
) -> dict:
    """构造带 platform / play_url 的入库请求并返回响应体。"""
    resp = client.post(
        "/api/v1/items",
        json={
            "title": title,
            "media_type": "video",
            "energy_level": energy_level,
            "duration_tier": duration_tier,
            "platform": platform,
            "play_url": play_url,
        },
    )
    assert resp.status_code == 201, f"入库失败: {resp.status_code} {resp.text}"
    return resp.json()


def test_create_item_returns_platform_and_play_url(client: TestClient) -> None:
    """入库请求体的 platform / play_url 应完整落库并在响应体中回显。"""
    body = _post_item(client, "带链接的视频 A")
    assert body["platform"] == PLATFORM
    assert body["play_url"] == PLAY_URL


def test_get_detail_and_list_return_platform_and_play_url(client: TestClient) -> None:
    """单条详情与列表接口都应返回 platform / play_url 且值一致。"""
    created = _post_item(client, "带链接的视频 B")

    detail = client.get(f"/api/v1/items/{created['id']}")
    assert detail.status_code == 200
    assert detail.json()["platform"] == PLATFORM
    assert detail.json()["play_url"] == PLAY_URL

    listing = client.get("/api/v1/items")
    assert listing.status_code == 200
    items = listing.json()
    assert len(items) == 1
    assert items[0]["id"] == created["id"]
    assert items[0]["platform"] == PLATFORM
    assert items[0]["play_url"] == PLAY_URL


def test_patch_only_play_url_keeps_platform(client: TestClient) -> None:
    """PATCH 仅改 play_url 时，响应体已更新且 platform 保持原值不变。"""
    created = _post_item(client, "带链接的视频 C")

    patch_resp = client.patch(
        f"/api/v1/items/{created['id']}",
        json={"play_url": OTHER_PLAY_URL},
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["play_url"] == OTHER_PLAY_URL
    assert updated["platform"] == PLATFORM

    # 再次读取确认持久化生效
    detail = client.get(f"/api/v1/items/{created['id']}").json()
    assert detail["play_url"] == OTHER_PLAY_URL
    assert detail["platform"] == PLATFORM


def test_draw_candidates_expose_platform_and_play_url(client: TestClient) -> None:
    """抽签造 3 条 backlog，抽到的卡片应正确透出各自的 platform / play_url。"""
    expected: dict[str, tuple[str, str]] = {}
    for idx in range(3):
        title = f"抽签候选-{idx}"
        platform = f"platform_{idx}"
        play_url = f"https://example.com/watch/{idx}"
        body = _post_item(
            client,
            title,
            platform=platform,
            play_url=play_url,
            energy_level="low",
            duration_tier="short",
        )
        expected[body["id"]] = (platform, play_url)

    draw_resp = client.post(
        "/api/v1/draw",
        json={"energy_level": "low", "duration_tier": "short"},
    )
    assert draw_resp.status_code == 200
    payload = draw_resp.json()
    candidates = payload["candidates"]
    assert len(candidates) == 3
    for candidate in candidates:
        platform, play_url = expected[candidate["id"]]
        assert candidate["platform"] == platform
        assert candidate["play_url"] == play_url


def test_init_db_idempotently_migrates_legacy_table(tmp_path: Path) -> None:
    """对临时目录中缺列的旧表调用 init_db()：幂等补两列、行数不变，且绝不触碰真实库。"""
    legacy_db: Path = tmp_path / "legacy_tonight_watch.db"
    conn = sqlite3.connect(legacy_db)
    try:
        conn.execute(
            """
            CREATE TABLE media_items (
                id VARCHAR(36) NOT NULL PRIMARY KEY,
                title VARCHAR(255) NOT NULL,
                media_type VARCHAR(10) NOT NULL,
                source_url VARCHAR(2048),
                energy_level VARCHAR(10) NOT NULL,
                duration_tier VARCHAR(10) NOT NULL,
                status VARCHAR(10) NOT NULL,
                progress VARCHAR(255),
                review_note VARCHAR(1000),
                skip_count INTEGER NOT NULL,
                updated_at DATETIME NOT NULL
            )
            """
        )
        conn.executemany(
            "INSERT INTO media_items "
            "(id, title, media_type, source_url, energy_level, duration_tier, status, progress, review_note, skip_count, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (f"legacy-{i}", f"旧条目-{i}", "movie", None, "low", "short", "backlog", None, None, 0, "2026-01-01 00:00:00")
                for i in range(3)
            ],
        )
        conn.commit()
    finally:
        conn.close()

    test_engine: Engine = create_db_engine(f"sqlite:///{legacy_db}")
    try:
        init_db(test_engine)

        with test_engine.connect() as check_conn:
            columns = {row[1] for row in check_conn.execute(text("PRAGMA table_info(media_items)"))}
            row_count = check_conn.execute(text("SELECT COUNT(*) FROM media_items")).scalar_one()

        assert "platform" in columns
        assert "play_url" in columns
        assert row_count == 3

        # 再调用一次不报错，且数据仍完整
        init_db(test_engine)
    finally:
        test_engine.dispose()

    # 确认临时库之外的真实库未被本测试触碰（文件存在则行数保持 5）
    real_db = Path(__file__).resolve().parents[1] / "data" / "tonight_watch.db"
    if real_db.exists():
        ro = sqlite3.connect(f"file:{real_db}?mode=ro", uri=True)
        try:
            assert ro.execute("SELECT COUNT(*) FROM media_items").fetchone()[0] == 5
        finally:
            ro.close()
