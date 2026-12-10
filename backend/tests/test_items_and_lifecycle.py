"""
模块职责：系统路由契约、极速入库（含 podcast 第 6 类）、查重防重踩、列表过滤与状态生命周期流转测试。

覆盖任务令要求：
- 健康检查与 OpenAPI 路由契约断言（使用 `app.openapi()['paths']`）
- 内存库隔离性核验（不污染 `backend/data/`）
- (a) 极速入库含 `podcast`（第 6 类，audio）及全部 6 类枚举成功，默认 `status='backlog'`, `skip_count=0`
- (b) 查重：命中 `dropped` -> 409 拦截且 `detail` 带 `has_dropped` 与进度/弃坑原因；`force=True` 可强加；
      命中 `backlog / done` -> `has_existing` 提示（含 `GET /check-duplicate` 与 `POST /items` 409）
- (h) 弃坑复活 `/revive`：`dropped -> backlog` 且 `skip_count` 清零（非 `dropped` 返 400）
- 基础与边界用例：自由文本进度更新、`start -> watching`、`finish -> done`、`drop -> dropped`、
  `GET /items` 状态与关键字过滤及 `updated_at` 倒序、`PATCH /items/{id}`、`DELETE /items/{id}`、404/422 边界
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import BACKEND_DIR
from app.main import app


def test_health_and_openapi_route_contract(client: TestClient) -> None:
    """核验 /health 响应以及 app.openapi()['paths'] 暴露完整 REST 契约，且不污染 backend/data/。"""
    # 真实库污染防护：测试前后比对 backend/data/tonight_watch.db 的 mtime 与条目数。
    # 真库可能已存在（用户真实数据），因此不假设其不存在，只断言测试未写入/未清空它。
    local_db_file = BACKEND_DIR / "data" / "tonight_watch.db"

    def _real_db_snapshot() -> tuple[int, int] | None:
        if not local_db_file.exists():
            return None
        mtime_ns = local_db_file.stat().st_mtime_ns
        # 只读方式打开，避免产生 WAL/SHM 或任何写入；不触碰用户真实数据。
        conn = sqlite3.connect(f"file:{local_db_file}?mode=ro", uri=True)
        try:
            row_count = conn.execute("SELECT COUNT(*) FROM media_items").fetchone()[0]
        finally:
            conn.close()
        return mtime_ns, int(row_count)

    before = _real_db_snapshot()

    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "tonight-watch-backend"}

    paths = set(app.openapi()["paths"].keys())
    expected_paths = {
        "/health",
        "/api/v1/items/check-duplicate",
        "/api/v1/items",
        "/api/v1/items/{item_id}",
        "/api/v1/items/{item_id}/start",
        "/api/v1/items/{item_id}/progress",
        "/api/v1/items/{item_id}/finish",
        "/api/v1/items/{item_id}/drop",
        "/api/v1/items/{item_id}/revive",
        "/api/v1/draw",
        "/api/v1/draw/{item_id}/pick",
    }
    assert expected_paths.issubset(paths)

    # 确认内存库隔离生效：测试前后真实库的 mtime 与条目数均未变化。
    after = _real_db_snapshot()
    if before is None:
        assert after is None, "测试不应在 backend/data/ 下创建 tonight_watch.db"
    else:
        assert after == before, "测试不得污染真实库（mtime 或 media_items 条目数发生变化）"


def test_quick_add_podcast_and_all_six_media_types(client: TestClient) -> None:
    """
    覆盖 (a)：极速入库含 podcast（第 6 类音频）及全部 6 类作品枚举成功，
    默认 status='backlog'、skip_count=0；不支持的非法类型（如单曲 music）返 422。
    """
    podcast_resp = client.post(
        "/api/v1/items",
        json={
            "title": "  故事FM：深夜电台特辑  ",
            "media_type": "podcast",
            "energy_level": "low",
            "duration_tier": "medium",
            "source_url": "  https://xiaoyuzhoufm.com/episode/demo-001  ",
        },
    )
    assert podcast_resp.status_code == 201
    podcast = podcast_resp.json()
    assert podcast["title"] == "故事FM：深夜电台特辑"
    assert podcast["media_type"] == "podcast"
    assert podcast["energy_level"] == "low"
    assert podcast["duration_tier"] == "medium"
    assert podcast["source_url"] == "https://xiaoyuzhoufm.com/episode/demo-001"
    assert podcast["status"] == "backlog"
    assert podcast["skip_count"] == 0
    assert podcast["progress"] is None
    assert podcast["review_note"] is None
    assert podcast["id"] and podcast["updated_at"]

    # 验证其余 5 类均正常入库
    for media_type in ("movie", "series", "anime", "book", "video"):
        resp = client.post(
            "/api/v1/items",
            json={
                "title": f"类型核验-{media_type}",
                "media_type": media_type,
                "energy_level": "medium",
                "duration_tier": "short",
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["media_type"] == media_type
        assert body["status"] == "backlog"
        assert body["skip_count"] == 0

    # 决策 11：不收录单曲/音乐专辑等未定稿枚举
    invalid_resp = client.post(
        "/api/v1/items",
        json={
            "title": "某张音乐专辑",
            "media_type": "music",
            "energy_level": "low",
            "duration_tier": "short",
        },
    )
    assert invalid_resp.status_code == 422


def test_duplicate_check_dropped_409_and_force_override(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖 (b) 前半：
    - 录入后弃坑（记录进度与弃坑原因）
    - GET /check-duplicate 命中 dropped，返回 has_dropped=True 及进度/弃坑原因
    - POST /items 同名且 force=False 返回 409 拦截，detail 带 has_dropped 与进度/弃坑原因
    - POST /items 传 force=True 放行成功入库
    """
    item = create_item_helper(
        title="黑暗荣耀",
        media_type="series",
        energy_level="high",
        duration_tier="medium",
    )
    drop_resp = client.post(
        f"/api/v1/items/{item['id']}/drop",
        json={"progress": "第 3 集 18:40", "review_note": "前几集铺垫太压抑，当时没看下去"},
    )
    assert drop_resp.status_code == 200
    assert drop_resp.json()["status"] == "dropped"

    # 1. 输入实时查重接口
    dup_resp = client.get("/api/v1/items/check-duplicate", params={"title": "黑暗荣耀"})
    assert dup_resp.status_code == 200
    dup_body = dup_resp.json()
    assert dup_body["has_duplicate"] is True
    assert dup_body["has_dropped"] is True
    assert dup_body["has_existing"] is False
    assert len(dup_body["dropped_items"]) == 1
    assert dup_body["dropped_items"][0]["id"] == item["id"]
    assert dup_body["dropped_items"][0]["progress"] == "第 3 集 18:40"
    assert dup_body["dropped_items"][0]["review_note"] == "前几集铺垫太压抑，当时没看下去"

    # 2. 直接提交入库（force=False）被 409 拦截
    conflict_resp = client.post(
        "/api/v1/items",
        json={
            "title": "黑暗荣耀",
            "media_type": "series",
            "energy_level": "medium",
            "duration_tier": "medium",
            "force": False,
        },
    )
    assert conflict_resp.status_code == 409
    detail = conflict_resp.json()["detail"]
    assert detail["has_dropped"] is True
    assert detail["has_duplicate"] is True
    assert detail["dropped_items"][0]["progress"] == "第 3 集 18:40"
    assert detail["dropped_items"][0]["review_note"] == "前几集铺垫太压抑，当时没看下去"

    # 3. 用户确认「还是想再看」传 force=True 放行
    forced_resp = client.post(
        "/api/v1/items",
        json={
            "title": "黑暗荣耀",
            "media_type": "series",
            "energy_level": "medium",
            "duration_tier": "medium",
            "force": True,
        },
    )
    assert forced_resp.status_code == 201
    forced_item = forced_resp.json()
    assert forced_item["id"] != item["id"]
    assert forced_item["status"] == "backlog"
    assert forced_item["skip_count"] == 0


def test_duplicate_check_existing_backlog_and_done(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖 (b) 后半：
    - 命中 backlog / done 条目 -> GET /check-duplicate 返回 has_existing=True, has_dropped=False
    - POST /items 同名且 force=False 返回 409（detail.has_existing=True），force=True 可手动强加
    - 验证 LIKE 通配符 `%` 转义，不误匹配无关条目
    """
    backlog_item = create_item_helper(
        title="Severance",
        media_type="series",
        energy_level="high",
        duration_tier="medium",
    )
    done_item = create_item_helper(
        title="首尔之春",
        media_type="movie",
        energy_level="high",
        duration_tier="long",
    )
    finish_resp = client.post(
        f"/api/v1/items/{done_item['id']}/finish",
        json={"review_note": "节奏窒息感拉满"},
    )
    assert finish_resp.status_code == 200

    # 命中 backlog（大小写无关模糊查重）
    check_backlog = client.get("/api/v1/items/check-duplicate", params={"title": "severance"})
    assert check_backlog.status_code == 200
    cb_data = check_backlog.json()
    assert cb_data["has_duplicate"] is True
    assert cb_data["has_existing"] is True
    assert cb_data["has_dropped"] is False
    assert cb_data["existing_items"][0]["id"] == backlog_item["id"]

    # 命中 done
    check_done = client.get("/api/v1/items/check-duplicate", params={"title": "首尔"})
    assert check_done.status_code == 200
    cd_data = check_done.json()
    assert cd_data["has_duplicate"] is True
    assert cd_data["has_existing"] is True
    assert cd_data["has_dropped"] is False
    assert cd_data["existing_items"][0]["id"] == done_item["id"]
    assert cd_data["existing_items"][0]["status"] == "done"

    # 通配符 `%` 不应误命中全表
    check_wildcard = client.get("/api/v1/items/check-duplicate", params={"title": "%"})
    assert check_wildcard.status_code == 200
    assert check_wildcard.json()["has_duplicate"] is False

    # POST /items 对同名 done 默认 409 提示 has_existing，force=True 放行
    conflict_done = client.post(
        "/api/v1/items",
        json={
            "title": "首尔之春",
            "media_type": "movie",
            "energy_level": "high",
            "duration_tier": "long",
        },
    )
    assert conflict_done.status_code == 409
    assert conflict_done.json()["detail"]["has_existing"] is True
    assert conflict_done.json()["detail"]["has_dropped"] is False

    force_done = client.post(
        "/api/v1/items",
        json={
            "title": "首尔之春",
            "media_type": "movie",
            "energy_level": "high",
            "duration_tier": "long",
            "force": True,
        },
    )
    assert force_done.status_code == 201


def test_revive_dropped_item_resets_skip_count_to_zero(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖 (h)：弃坑复活 /revive
    - 先通过换一批把某条目 skip_count 累加到 3，再弃坑（-> dropped）
    - POST /api/v1/items/{id}/revive（无请求体或空 JSON）将其恢复为 backlog，且 skip_count 强制清零
    - 非 dropped 状态调用 /revive 返回 400
    """
    item = create_item_helper(
        title="百年孤独（有声书）",
        media_type="podcast",
        energy_level="medium",
        duration_tier="long",
    )
    # 累计跳过 3 次
    for _ in range(3):
        draw_resp = client.post(
            "/api/v1/draw",
            json={
                "energy_level": "medium",
                "duration_tier": "long",
                "skipped_ids": [item["id"]],
            },
        )
        assert draw_resp.status_code == 200

    before_drop = client.get(f"/api/v1/items/{item['id']}").json()
    assert before_drop["skip_count"] == 3

    # 弃坑
    drop_resp = client.post(
        f"/api/v1/items/{item['id']}/drop",
        json={"progress": "第 5 集", "review_note": "人名太多听混了"},
    )
    assert drop_resp.status_code == 200
    assert drop_resp.json()["status"] == "dropped"

    # 空请求体一键复活
    revive_resp = client.post(f"/api/v1/items/{item['id']}/revive")
    assert revive_resp.status_code == 200
    revived = revive_resp.json()
    assert revived["status"] == "backlog"
    assert revived["skip_count"] == 0

    # 已在 backlog 的条目再次调用 /revive 应返 400
    bad_revive = client.post(f"/api/v1/items/{item['id']}/revive", json={})
    assert bad_revive.status_code == 400


@pytest.mark.parametrize("progress_text", ["第 3 集", "42%", "看到第 128 页 · 第二卷开头"])
def test_free_text_progress_and_finish_drop_transitions(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
    progress_text: str,
) -> None:
    """
    覆盖基础状态流转与边界：
    - start -> watching -> 自由文本 progress 更新 -> finish -> done
    - watching -> drop -> dropped
    - 非法状态机跳转（done 再 drop、dropped 直接 finish、done 更新进度）均返 400
    """
    item = create_item_helper(title=f"流转作品-{progress_text}", media_type="anime")

    # start -> watching（无请求体）
    start_resp = client.post(f"/api/v1/items/{item['id']}/start")
    assert start_resp.status_code == 200
    assert start_resp.json()["status"] == "watching"

    # 更新自由文本进度
    prog_resp = client.patch(
        f"/api/v1/items/{item['id']}/progress",
        json={"progress": f"  {progress_text}  "},
    )
    assert prog_resp.status_code == 200
    assert prog_resp.json()["progress"] == progress_text

    # 空白进度校验返 422
    blank_prog = client.patch(
        f"/api/v1/items/{item['id']}/progress",
        json={"progress": "   "},
    )
    assert blank_prog.status_code == 422

    # finish -> done
    finish_resp = client.post(
        f"/api/v1/items/{item['id']}/finish",
        json={"review_note": "制作精良，值得重刷"},
    )
    assert finish_resp.status_code == 200
    finished = finish_resp.json()
    assert finished["status"] == "done"
    assert finished["review_note"] == "制作精良，值得重刷"
    assert finished["progress"] == progress_text

    # 已看条目不可更新在看进度、不可直接弃坑、不可重新 start
    assert (
        client.patch(
            f"/api/v1/items/{item['id']}/progress",
            json={"progress": "第 4 集"},
        ).status_code
        == 400
    )
    assert client.post(f"/api/v1/items/{item['id']}/drop").status_code == 400
    assert client.post(f"/api/v1/items/{item['id']}/start").status_code == 400

    # 另建一条测试 drop -> dropped 后直接 finish 返 400
    item2 = create_item_helper(title=f"弃坑作品-{progress_text}", media_type="book")
    dropped_resp = client.post(
        f"/api/v1/items/{item2['id']}/drop",
        json={"progress": progress_text, "review_note": "叙事太散"},
    )
    assert dropped_resp.status_code == 200
    assert dropped_resp.json()["status"] == "dropped"
    assert client.post(f"/api/v1/items/{item2['id']}/finish").status_code == 400


def test_list_items_filtering_ordering_patch_and_delete(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖 GET /api/v1/items 状态与关键字过滤、updated_at 倒序，以及 PATCH / DELETE / 404。
    """
    first = create_item_helper(title="葬送的芙莉莲", media_type="anime")
    time.sleep(0.01)
    second = create_item_helper(title="迷宫饭", media_type="anime")
    time.sleep(0.01)
    third = create_item_helper(title="忽左忽右：城市史播客", media_type="podcast")

    # 将 second 转为 watching，令其 updated_at 最新
    time.sleep(0.01)
    assert client.post(f"/api/v1/items/{second['id']}/start").status_code == 200

    # 1. 全量列表按 updated_at 倒序，最新更新的 second 排第一
    all_items = client.get("/api/v1/items").json()
    assert [it["id"] for it in all_items] == [second["id"], third["id"], first["id"]]

    # 2. 按 status 过滤
    watching_list = client.get("/api/v1/items", params={"status": "watching"}).json()
    assert [it["id"] for it in watching_list] == [second["id"]]

    backlog_list = client.get("/api/v1/items", params={"status": "backlog"}).json()
    assert [it["id"] for it in backlog_list] == [third["id"], first["id"]]

    # 3. 按 keyword 过滤
    kw_list = client.get("/api/v1/items", params={"keyword": "播客"}).json()
    assert len(kw_list) == 1
    assert kw_list[0]["id"] == third["id"]

    # 4. PATCH 部分更新
    patch_resp = client.patch(
        f"/api/v1/items/{first['id']}",
        json={"energy_level": "medium", "source_url": "https://bgm.tv/subject/400602"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["energy_level"] == "medium"
    assert patch_resp.json()["source_url"] == "https://bgm.tv/subject/400602"

    # 5. DELETE 删除后返回 204，再次查询返 404
    del_resp = client.delete(f"/api/v1/items/{first['id']}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/v1/items/{first['id']}").status_code == 404
    assert client.delete("/api/v1/items/non-existent-id").status_code == 404
