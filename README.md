# 今晚看点啥 (Tonight Watch)

> 一款克制的私人书影音防囤积选择器 —— 解决下班后和周末“想放松却陷入选择困难”的真实瞬间。

完整产品需求与数据模型说明见 [docs/PRD.md](./docs/PRD.md)。

---

## 技术栈选型

- **前端 (`frontend/`)**：React + TypeScript + Vite + Tailwind CSS + PWA（手机端优先，支持添加到主屏幕，同时兼顾桌面端粘贴链接快速入库）
- **后端 (`backend/`)**：Python + FastAPI + SQLite（单表轻量本地持久化，方便电脑入库与手机抽签共享同一份数据）

---

## 目录结构概览

```text
tonight_watch/
├── docs/
│   └── PRD.md                          # 产品定位、MVP 功能流转与单表模型文档
├── backend/                            # Python FastAPI + SQLite 后端
│   ├── pyproject.toml                  # Python 项目配置与依赖声明
│   ├── data/                           # 本地 SQLite 数据库文件存放目录
│   ├── app/
│   │   ├── main.py                     # FastAPI 应用入口、生命周期与中间件挂载
│   │   ├── core/
│   │   │   ├── config.py               # 环境变量与业务阈值配置（如跳过清理阈值）
│   │   │   └── database.py             # SQLite 连接引擎与会话管理
│   │   ├── models/
│   │   │   └── media_item.py           # 单主表 media_items 数据模型与枚举定义
│   │   ├── schemas/
│   │   │   └── media_item.py           # 请求/响应 DTO（录入、查重、抽签、状态流转、备份）
│   │   ├── services/
│   │   │   ├── item_service.py         # 极速录入、弃坑查重拦截与状态流转逻辑
│   │   │   ├── draw_service.py         # 状态筛选、强制三选一随机抽签与 skip_count 累计
│   │   │   └── backup_service.py       # JSON / Markdown 一键导出与 JSON 导入逻辑
│   │   └── api/
│   │       ├── router.py               # API v1 路由汇总
│   │       └── endpoints/
│   │           ├── items.py            # 条目 CRUD、实时标题查重、状态变更接口
│   │           ├── draw.py             # 三选一抽签、换一批与防囤积移除接口
│   │           └── backup.py           # 数据导入与导出接口
│   └── tests/
│       └── conftest.py                 # 内存 SQLite 测试夹具占位
└── frontend/                           # React + TypeScript + Vite + Tailwind PWA 前端
    ├── package.json                    # 前端依赖与脚本声明
    ├── tsconfig.json                   # TypeScript 编译配置
    ├── vite.config.ts                  # Vite 构建、API 代理与 PWA 插件配置占位
    ├── index.html                      # 移动端视口与 PWA 入口 HTML
    ├── public/
    │   ├── manifest.webmanifest        # PWA 应用清单
    │   └── icons/                      # PWA 桌面图标目录
    └── src/
        ├── main.tsx                    # 前端渲染入口
        ├── App.tsx                     # 根布局与页面路由切换骨架
        ├── styles/
        │   └── index.css               # Tailwind CSS 样式入口
        ├── types/
        │   └── media.ts                # 核心条目字段与枚举类型占位
        ├── api/
        │   ├── client.ts               # 基础 HTTP 请求封装占位
        │   ├── items.ts                # 条目入库、查重与状态更新请求占位
        │   ├── draw.ts                 # 抽签与换一批请求占位
        │   └── backup.ts               # JSON / Markdown 导入导出请求占位
        ├── hooks/
        │   ├── useDrawSession.ts       # 抽签会话状态与连续跳过清理提示状态管理占位
        │   └── useDuplicateCheck.ts    # 入库标题防抖查重与弃坑预警钩子占位
        ├── components/
        │   ├── layout/
        │   │   └── MobileShell.tsx     # 手机端优先页面容器与底部导航占位
        │   ├── draw/
        │   │   ├── StateSelector.tsx       # 精力消耗 × 空闲时长选择器占位
        │   │   ├── CandidateCards.tsx      # 强制三选一候选卡片组占位
        │   │   └── StaleCleanupPrompt.tsx  # 多次跳过“伪想看”清理确认框占位
        │   ├── intake/
        │   │   ├── QuickAddForm.tsx        # 3 秒极速录入与两维打标表单占位
        │   │   └── DroppedWarningAlert.tsx # 历史已弃坑原因拦截提醒组件占位
        │   └── feedback/
        │       ├── FinishArchiveModal.tsx  # 看完 1 句短评归档弹窗占位
        │       └── DropRecordModal.tsx     # 半途弃坑进度与原因记录弹窗占位
        └── pages/
            ├── DrawPage.tsx            # 核心首页：选当下状态 -> 强制三选一抽签
            ├── QuickAddPage.tsx        # 极速入库页：标题查重 + 两维极简打标
            ├── LibraryPage.tsx         # 在看与待看库：进度更新、归档与弃坑操作
            ├── HistoryPage.tsx         # 避雷墙与已看归档：检索弃坑原因与历史短评
            └── SettingsPage.tsx        # 数据备份页：JSON / Markdown 导入导出与 PWA 指引
```

---

## 后续开发启动指引

> 当前仓库仅包含工程骨架与模块职责说明，尚未安装依赖或编写具体业务代码。

1. **配置环境变量**：复制 `.env.example` 为 `.env`。
2. **后端准备 (`backend/`)**：创建 Python 虚拟环境，按 `pyproject.toml` 安装依赖，实现 `app/` 下各占位模块后通过 `uvicorn app.main:app --reload` 启动。
3. **前端准备 (`frontend/`)**：安装 `package.json` 依赖，实现 `src/` 下各占位组件后通过 `npm run dev`（或 `pnpm dev`）启动联调。
