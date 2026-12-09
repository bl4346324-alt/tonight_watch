"""
模块职责：条目 CRUD、入库实时查重及看后反馈/弃坑接口。

规划端点（TODO）：
- `GET /items/check-duplicate`：输入标题时检索历史库（拦截已弃坑或重复条目）
- `POST /items`：极速录入新待看条目
- `GET /items`：按状态（`backlog` / `watching` / `done` / `dropped`）及关键字查询列表
- `PATCH /items/{item_id}/progress`：更新“在看”进度
- `POST /items/{item_id}/finish`：看完归档（写 1 句短评）
- `POST /items/{item_id}/drop`：半途弃坑（记录进度 + 弃坑原因）
- `DELETE /items/{item_id}`：移出库存 / 删除条目
"""
