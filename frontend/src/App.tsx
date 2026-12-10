/**
 * 模块职责：根布局与顶层视图路由骨架。
 *
 * 严格保持 5 个核心路由（铁律 4）：
 * - `/` (`DrawPage`)：核心首页 —— 按当下状态筛选并强制三选一抽签
 * - `/add` (`QuickAddPage` 路由骨架)：3 秒极速入库与查重防踩坑
 * - `/library` (`LibraryPage` 路由骨架)：在看进度管理与待看库存列表
 * - `/history` (`HistoryPage` 路由骨架)：避雷历史（弃坑墙）与已看短评归档
 * - `/settings` (`SettingsPage` 路由骨架)：JSON / Markdown 导入导出备份与 PWA 指引
 */

import {
  BrowserRouter,
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
} from 'react-router-dom';
import { DrawPage } from './pages/DrawPage';

interface RoutePlaceholderProps {
  title: string;
  subtitle: string;
}

function RoutePlaceholder({ title, subtitle }: RoutePlaceholderProps) {
  return (
    <section className="rounded-2xl border border-dashed border-zinc-800 bg-zinc-900/60 p-6 text-center">
      <h2 className="text-base font-semibold text-zinc-100">{title}</h2>
      <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">{subtitle}</p>
      <div className="mt-4">
        <Link
          to="/"
          className="inline-flex items-center justify-center rounded-xl bg-amber-400 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-amber-300"
        >
          返回抽签首页
        </Link>
      </div>
    </section>
  );
}

const NAV_ITEMS = [
  { to: '/', label: '抽签', end: true },
  { to: '/add', label: '入库', end: false },
  { to: '/library', label: '在看/库存', end: false },
  { to: '/history', label: '避雷/历史', end: false },
] as const;

export function App() {
  return (
    <BrowserRouter>
      <div className="mx-auto flex min-h-dvh w-full max-w-md flex-col bg-zinc-950 text-zinc-50">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-zinc-900 bg-zinc-950/90 px-4 py-3 backdrop-blur">
          <div>
            <h1 className="text-base font-bold tracking-tight text-zinc-50">
              今晚看点啥
            </h1>
            <p className="text-[11px] text-zinc-400">
              按精力与时长，三选一终结纠结
            </p>
          </div>
          <NavLink
            to="/settings"
            className={({ isActive }) =>
              `rounded-xl border px-3 py-1.5 text-xs font-medium transition ${
                isActive
                  ? 'border-amber-400/70 bg-amber-400/15 text-amber-200'
                  : 'border-zinc-800 bg-zinc-900 text-zinc-300 hover:border-zinc-700'
              }`
            }
          >
            设置
          </NavLink>
        </header>

        <main className="flex-1 px-4 py-4 pb-24">
          <Routes>
            <Route path="/" element={<DrawPage />} />
            <Route
              path="/add"
              element={
                <RoutePlaceholder
                  title="极速入库（路由骨架）"
                  subtitle="3 秒极速入库与弃坑防重踩查重页面将在下一批接入，后端 POST /api/v1/items 与查重接口已就绪。"
                />
              }
            />
            <Route
              path="/library"
              element={
                <RoutePlaceholder
                  title="在看与库存（路由骨架）"
                  subtitle="在看进度更新、看完归档与待看库存列表页面将在下一批接入，后端状态流转接口已就绪。"
                />
              }
            />
            <Route
              path="/history"
              element={
                <RoutePlaceholder
                  title="避雷墙与已看历史（路由骨架）"
                  subtitle="弃坑记录复活与已看短评回顾页面将在下一批接入，后端 POST /api/v1/items/{id}/revive 已就绪。"
                />
              }
            />
            <Route
              path="/settings"
              element={
                <RoutePlaceholder
                  title="备份与设置（路由骨架）"
                  subtitle="JSON / Markdown 导入导出备份与 PWA 添加主屏幕指引保持骨架。"
                />
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>

        <nav
          aria-label="底部主导航"
          className="fixed right-0 bottom-0 left-0 z-20 border-t border-zinc-900 bg-zinc-950/95 backdrop-blur"
        >
          <div className="mx-auto grid max-w-md grid-cols-4 gap-1 px-2 py-2">
            {NAV_ITEMS.map((nav) => (
              <NavLink
                key={nav.to}
                to={nav.to}
                end={nav.end}
                className={({ isActive }) =>
                  `flex items-center justify-center rounded-xl py-2 text-xs font-medium transition ${
                    isActive
                      ? 'bg-amber-400/15 font-semibold text-amber-300'
                      : 'text-zinc-400 hover:text-zinc-200'
                  }`
                }
              >
                {nav.label}
              </NavLink>
            ))}
          </div>
        </nav>
      </div>
    </BrowserRouter>
  );
}

export default App;
