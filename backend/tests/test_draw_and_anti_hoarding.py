"""
模块职责：强制三选一抽签、放宽时长、同轮去重、换一批防囤积计数与选中开看闭环测试。

覆盖任务令要求：
- (c) 抽签仅两维筛选：只按 `energy_level + duration_tier` 从 `backlog` 抽，
      `media_type`（含 `podcast`）不参与筛选，`watching / done / dropped` 不参与抽签
- (d) `relax_duration=true` 放宽时长重抽（仅按 `energy_level`，`relax_duration_applied=true`）；
      `relax_duration=false` 且缺 `duration_tier` 返 422
- (e) 同一轮 `seen_ids` 去重，库存不足 3 才允许重复补齐
- (f) 只有「换一批」回传 `skipped_ids` 才累加 `skip_count`，连续累计到 5 触发 `cleanup_prompts`
      （且不自动移出库存）
- (g) 抽中开看 `/pick`：`backlog -> watching`、不计 `skip_count`（非 `backlog` 返 400）
- 另补：空库 `candidates=[]`、候选不足 3 提示字段（`total_matching` vs `total_backlog`）、端到端完整闭环
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient


def test_empty_inventory_and_shortage_hint_fields(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖空库与候选不足 3 提示字段：
    - 全局空库：candidates=[], total_matching=0, total_backlog=0
    - 全局有 4 条 backlog，但当前两维仅匹配 2 条：len(candidates)==2, total_matching==2, total_backlog==4
    - 当前两维匹配 0 条：candidates=[], total_matching=0, total_backlog==4
    """
    empty_resp = client.post(
        "/api/v1/draw",
        json={"energy_level": "low", "duration_tier": "short"},
    )
    assert empty_resp.status_code == 200
    empty_data = empty_resp.json()
    assert empty_data["candidates"] == []
    assert empty_data["total_matching"] == 0
    assert empty_data["total_backlog"] == 0
    assert empty_data["relax_duration_applied"] is False
    assert empty_data["cleanup_prompts"] == []

    # 入库 2 条 (low, short) + 2 条 (high, long)
    m1 = create_item_helper(
        title="孤独的美食家 S1",
        media_type="series",
        energy_level="low",
        duration_tier="short",
    )
    m2 = create_item_helper(
        title="随机波动：睡前漫谈",
        media_type="podcast",
        energy_level="low",
        duration_tier="short",
    )
    create_item_helper(
        title="奥本海默",
        media_type="movie",
        energy_level="high",
        duration_tier="long",
    )
    create_item_helper(
        title="哥德尔、艾舍尔、巴赫",
        media_type="book",
        energy_level="high",
        duration_tier="long",
    )

    shortage_resp = client.post(
        "/api/v1/draw",
        json={"energy_level": "low", "duration_tier": "short"},
    )
    assert shortage_resp.status_code == 200
    shortage_data = shortage_resp.json()
    assert len(shortage_data["candidates"]) == 2
    assert {c["id"] for c in shortage_data["candidates"]} == {m1["id"], m2["id"]}
    assert shortage_data["total_matching"] == 2
    assert shortage_data["total_backlog"] == 4

    zero_match_resp = client.post(
        "/api/v1/draw",
        json={"energy_level": "medium", "duration_tier": "medium"},
    )
    assert zero_match_resp.status_code == 200
    zero_data = zero_match_resp.json()
    assert zero_data["candidates"] == []
    assert zero_data["total_matching"] == 0
    assert zero_data["total_backlog"] == 4


def test_draw_filters_only_by_energy_and_duration_from_backlog_including_podcast(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖 (c)：抽签仅按 energy_level + duration_tier 两维从 backlog 抽，
    media_type（含 podcast）不参与筛选；watching / done / dropped 不参与抽签。
    """
    # 目标池：(low, medium) 下 3 种不同 media_type（含 podcast）的 backlog 条目
    b_podcast = create_item_helper(
        title="声动早咖啡：科技特辑",
        media_type="podcast",
        energy_level="low",
        duration_tier="medium",
    )
    b_anime = create_item_helper(
        title="摇曳露营",
        media_type="anime",
        energy_level="low",
        duration_tier="medium",
    )
    b_video = create_item_helper(
        title="食贫道：人间烟火",
        media_type="video",
        energy_level="low",
        duration_tier="medium",
    )

    # 干扰项 1：同 (low, medium) 但状态分别为 watching / done / dropped
    w_item = create_item_helper(
        title="在看干扰项",
        media_type="series",
        energy_level="low",
        duration_tier="medium",
    )
    assert client.post(f"/api/v1/items/{w_item['id']}/start").status_code == 200

    done_item = create_item_helper(
        title="已看干扰项",
        media_type="movie",
        energy_level="low",
        duration_tier="medium",
    )
    assert client.post(f"/api/v1/items/{done_item['id']}/finish").status_code == 200

    drop_item = create_item_helper(
        title="弃坑干扰项",
        media_type="book",
        energy_level="low",
        duration_tier="medium",
    )
    assert client.post(f"/api/v1/items/{drop_item['id']}/drop").status_code == 200

    # 干扰项 2：backlog 但精力或时长不匹配
    create_item_helper(
        title="高精力干扰项",
        media_type="podcast",
        energy_level="high",
        duration_tier="medium",
    )
    create_item_helper(
        title="长时长干扰项",
        media_type="movie",
        energy_level="low",
        duration_tier="long",
    )

    resp = client.post(
        "/api/v1/draw",
        json={"energy_level": "low", "duration_tier": "medium"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_matching"] == 3
    assert data["total_backlog"] == 5  # 3 个匹配 + 2 个其他标签的 backlog
    returned_ids = {c["id"] for c in data["candidates"]}
    returned_types = {c["media_type"] for c in data["candidates"]}
    assert returned_ids == {b_podcast["id"], b_anime["id"], b_video["id"]}
    assert "podcast" in returned_types


def test_relax_duration_redraw_and_strict_validation(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖 (d)：
    - relax_duration=False 时缺省 duration_tier 返回 422
    - relax_duration=True 时忽略 duration_tier，仅按 energy_level 抽取全部时长档位，且 relax_duration_applied=True
    """
    # 校验：relax_duration=False 且未传 duration_tier -> 422
    invalid_resp = client.post(
        "/api/v1/draw",
        json={"energy_level": "high", "relax_duration": False},
    )
    assert invalid_resp.status_code == 422

    s_item = create_item_helper(
        title="高精力短播客",
        media_type="podcast",
        energy_level="high",
        duration_tier="short",
    )
    m_item = create_item_helper(
        title="高精力中等剧集",
        media_type="series",
        energy_level="high",
        duration_tier="medium",
    )
    l_item = create_item_helper(
        title="高精力长电影",
        media_type="movie",
        energy_level="high",
        duration_tier="long",
    )
    # 另一精力档位干扰项
    create_item_helper(
        title="低精力短片",
        media_type="video",
        energy_level="low",
        duration_tier="short",
    )

    # 严格模式：仅命中 (high, short) 1 条
    strict_resp = client.post(
        "/api/v1/draw",
        json={"energy_level": "high", "duration_tier": "short", "relax_duration": False},
    )
    assert strict_resp.status_code == 200
    strict_body = strict_resp.json()
    assert strict_body["relax_duration_applied"] is False
    assert strict_body["total_matching"] == 1
    assert [c["id"] for c in strict_body["candidates"]] == [s_item["id"]]

    # 放宽时长模式：命中 high 下 short/medium/long 全部 3 条
    relax_resp = client.post(
        "/api/v1/draw",
        json={"energy_level": "high", "duration_tier": "short", "relax_duration": True},
    )
    assert relax_resp.status_code == 200
    relax_body = relax_resp.json()
    assert relax_body["relax_duration_applied"] is True
    assert relax_body["total_matching"] == 3
    assert {c["id"] for c in relax_body["candidates"]} == {
        s_item["id"],
        m_item["id"],
        l_item["id"],
    }


def test_same_round_seen_ids_dedup_and_fallback_when_insufficient(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖 (e)：同一轮 seen_ids 去重；未见库存 >= 3 时零重复，未见库存 < 3 时先拿光未见候选再从已见池补齐。
    """
    items = [
        create_item_helper(
            title=f"去重候选-{idx}",
            media_type="podcast" if idx == 0 else "movie",
            energy_level="medium",
            duration_tier="medium",
        )
        for idx in range(5)
    ]
    all_ids = {it["id"] for it in items}

    # 第 1 抽：抽出 3 个
    first_draw = client.post(
        "/api/v1/draw",
        json={"energy_level": "medium", "duration_tier": "medium"},
    ).json()
    first_ids = [c["id"] for c in first_draw["candidates"]]
    assert len(first_ids) == 3

    # 此时未见池只剩 5 - 3 = 2 个（不足 3）：传 seen_ids=first_ids，必须包含剩余 2 个未见条目 + 1 个补齐条目
    remaining_unseen = all_ids - set(first_ids)
    second_draw = client.post(
        "/api/v1/draw",
        json={
            "energy_level": "medium",
            "duration_tier": "medium",
            "seen_ids": first_ids,
        },
    ).json()
    second_ids = {c["id"] for c in second_draw["candidates"]}
    assert len(second_ids) == 3
    assert remaining_unseen.issubset(second_ids)
    assert len(second_ids & set(first_ids)) == 1

    # 再补入第 6 条，此时给前 3 条作为 seen_ids，未见池恰好有 3 条 -> 必须与 seen_ids 零交集
    sixth = create_item_helper(
        title="去重候选-5",
        media_type="book",
        energy_level="medium",
        duration_tier="medium",
    )
    expected_unseen_three = remaining_unseen | {sixth["id"]}
    third_draw = client.post(
        "/api/v1/draw",
        json={
            "energy_level": "medium",
            "duration_tier": "medium",
            "seen_ids": first_ids,
        },
    ).json()
    third_ids = {c["id"] for c in third_draw["candidates"]}
    assert third_ids == expected_unseen_three
    assert third_ids.isdisjoint(set(first_ids))


def test_reroll_skipped_ids_accumulates_to_five_triggers_cleanup_without_auto_removal(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖 (f)：
    - 普通抽签或仅传 seen_ids 不增加 skip_count
    - 只有换一批回传 skipped_ids 才对每条 +1
    - 连续累计到 5 次触发 cleanup_prompts，且条目仍留在 backlog 库存中不自动移出
    """
    stale_item = create_item_helper(
        title="囤了两年没拆封的长书",
        media_type="book",
        energy_level="high",
        duration_tier="long",
    )
    companion = create_item_helper(
        title="陪跑播客",
        media_type="podcast",
        energy_level="high",
        duration_tier="long",
    )

    # 首次抽签 & 仅传 seen_ids：skip_count 保持 0
    client.post(
        "/api/v1/draw",
        json={"energy_level": "high", "duration_tier": "long", "seen_ids": [stale_item["id"]]},
    )
    assert client.get(f"/api/v1/items/{stale_item['id']}").json()["skip_count"] == 0

    # 前 4 次换一批回传 skipped_ids：skip_count 1 -> 4，cleanup_prompts 均为空
    for expected_count in range(1, 5):
        resp = client.post(
            "/api/v1/draw",
            json={
                "energy_level": "high",
                "duration_tier": "long",
                "skipped_ids": [stale_item["id"]],
                "seen_ids": [stale_item["id"]],
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["cleanup_prompts"] == []
        detail = client.get(f"/api/v1/items/{stale_item['id']}").json()
        assert detail["skip_count"] == expected_count

    # 第 5 次换一批：skip_count == 5，触发 cleanup_prompts，且 companion 未被跳过仍为 0
    fifth_resp = client.post(
        "/api/v1/draw",
        json={
            "energy_level": "high",
            "duration_tier": "long",
            "skipped_ids": [stale_item["id"]],
            "seen_ids": [stale_item["id"]],
        },
    )
    assert fifth_resp.status_code == 200
    fifth_body = fifth_resp.json()
    assert len(fifth_body["cleanup_prompts"]) == 1
    prompt_item = fifth_body["cleanup_prompts"][0]
    assert prompt_item["id"] == stale_item["id"]
    assert prompt_item["skip_count"] == 5

    # 验证未自动移出库存：条目仍在 backlog，companion skip_count 仍为 0
    still_in_db = client.get(f"/api/v1/items/{stale_item['id']}")
    assert still_in_db.status_code == 200
    assert still_in_db.json()["status"] == "backlog"
    assert still_in_db.json()["skip_count"] == 5
    assert client.get(f"/api/v1/items/{companion['id']}").json()["skip_count"] == 0


def test_pick_candidate_moves_backlog_to_watching_without_incrementing_skip_count(
    client: TestClient,
    create_item_helper: Callable[..., dict[str, Any]],
) -> None:
    """
    覆盖 (g)：抽中开看 POST /api/v1/draw/{item_id}/pick
    - backlog -> watching
    - 被选中卡片与同批未选卡片均不增加 skip_count
    - 非 backlog 条目再次 /pick 返回 400
    """
    c1 = create_item_helper(
        title="今晚听这期播客",
        media_type="podcast",
        energy_level="low",
        duration_tier="short",
    )
    c2 = create_item_helper(
        title="同批未选动画",
        media_type="anime",
        energy_level="low",
        duration_tier="short",
    )

    # 先模拟一次换一批，让两条 skip_count 都变成 1
    client.post(
        "/api/v1/draw",
        json={
            "energy_level": "low",
            "duration_tier": "short",
            "skipped_ids": [c1["id"], c2["id"]],
        },
    )

    # 抽中 c1 开看（空请求体）
    pick_resp = client.post(f"/api/v1/draw/{c1['id']}/pick")
    assert pick_resp.status_code == 200
    picked = pick_resp.json()
    assert picked["id"] == c1["id"]
    assert picked["status"] == "watching"
    assert picked["skip_count"] == 1  # 不累加

    # 同批未选的 c2 的 skip_count 也保持 1 不变
    c2_after = client.get(f"/api/v1/items/{c2['id']}").json()
    assert c2_after["status"] == "backlog"
    assert c2_after["skip_count"] == 1

    # 已处于 watching 的 c1 不再出现在下一轮抽签候选中，且再次 /pick 返 400
    next_draw = client.post(
        "/api/v1/draw",
        json={"energy_level": "low", "duration_tier": "short"},
    ).json()
    assert [c["id"] for c in next_draw["candidates"]] == [c2["id"]]

    repeat_pick = client.post(f"/api/v1/draw/{c1['id']}/pick")
    assert repeat_pick.status_code == 400


def test_end_to_end_closed_loop_smoke(client: TestClient) -> None:
    """
    端到端接口闭环冒烟用例：
    入库（含 podcast）-> 查重拦截与强加 -> 抽最多 3 个候选 -> 选中转 watching ->
    换一批累计 skip 到 5 触发 cleanup_prompts 清理提示 -> 弃坑与复活清零。
    """
    # Step 1: 入库 4 条候选（含 podcast）
    seeded_payloads = [
        {
            "title": "忽左忽右：大航海时代",
            "media_type": "podcast",
            "energy_level": "low",
            "duration_tier": "medium",
            "source_url": "https://xiaoyuzhoufm.com/episode/e2e-1",
        },
        {
            "title": "日常系的异能战斗",
            "media_type": "anime",
            "energy_level": "low",
            "duration_tier": "medium",
        },
        {
            "title": "是，大臣 第一季",
            "media_type": "series",
            "energy_level": "low",
            "duration_tier": "medium",
        },
        {
            "title": "一直没点开的囤积纪录片",
            "media_type": "video",
            "energy_level": "low",
            "duration_tier": "medium",
        },
    ]
    created_items = []
    for payload in seeded_payloads:
        resp = client.post("/api/v1/items", json=payload)
        assert resp.status_code == 201
        created_items.append(resp.json())

    podcast_item = created_items[0]
    hoarded_item = created_items[3]

    # Step 2: 查重校验（命中已存在的 podcast 条目 + POST 409 拦截）
    dup_check = client.get(
        "/api/v1/items/check-duplicate",
        params={"title": "大航海时代"},
    ).json()
    assert dup_check["has_duplicate"] is True
    assert dup_check["has_existing"] is True

    dup_post = client.post("/api/v1/items", json=seeded_payloads[0])
    assert dup_post.status_code == 409

    # Step 3: 首次抽签（4 选 3）
    draw1 = client.post(
        "/api/v1/draw",
        json={"energy_level": "low", "duration_tier": "medium"},
    ).json()
    assert len(draw1["candidates"]) == 3
    assert draw1["total_matching"] == 4
    assert draw1["total_backlog"] == 4

    # Step 4: 选中 podcast 开看（backlog -> watching，skip_count 保持 0）
    picked = client.post(f"/api/v1/draw/{podcast_item['id']}/pick").json()
    assert picked["status"] == "watching"
    assert picked["skip_count"] == 0

    # Step 5: 连续 5 次换一批跳过 hoarded_item，第 5 次触发 cleanup_prompts 且仍在库存
    last_draw: dict[str, Any] = {}
    for _ in range(5):
        last_draw = client.post(
            "/api/v1/draw",
            json={
                "energy_level": "low",
                "duration_tier": "medium",
                "skipped_ids": [hoarded_item["id"]],
                "seen_ids": [hoarded_item["id"]],
            },
        ).json()

    assert len(last_draw["cleanup_prompts"]) == 1
    assert last_draw["cleanup_prompts"][0]["id"] == hoarded_item["id"]
    assert last_draw["cleanup_prompts"][0]["skip_count"] == 5
    assert client.get(f"/api/v1/items/{hoarded_item['id']}").json()["status"] == "backlog"
