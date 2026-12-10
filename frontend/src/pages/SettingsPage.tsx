/**
 * 模块职责：本地设置页 —— 原生环境配置局域网后端地址并测试连通性。
 *
 * - 地址存于 localStorage（键与 api/client 共用），原生请求按请求动态读取
 * - Web 浏览器环境仍走 VITE_API_BASE_URL / `/api/v1` 代理，无需配置
 * - JSON / Markdown 备份与 PWA 指引保持原有骨架文案
 */

import { useState } from 'react';
import {
  clearStoredBackendUrl,
  getStoredBackendUrl,
  normalizeBackendUrl,
  setStoredBackendUrl,
} from '../api/client';

interface ConnectivityResult {
  ok: boolean;
  text: string;
}

export function SettingsPage() {
  const [backendUrl, setBackendUrl] = useState<string>(() => getStoredBackendUrl());
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<ConnectivityResult | null>(null);

  const effectiveUrl = normalizeBackendUrl(backendUrl);

  function handleChange(value: string) {
    setBackendUrl(value);
    setStoredBackendUrl(value);
    setResult(null);
  }

  function handleRestoreDefault() {
    clearStoredBackendUrl();
    setBackendUrl('');
    setResult(null);
  }

  async function handleTestConnectivity() {
    setTesting(true);
    setResult(null);
    const target = normalizeBackendUrl(backendUrl);
    if (!target) {
      setResult({
        ok: false,
        text: '地址格式无效，请填写以 http:// 或 https:// 开头的完整地址（例如 http://192.168.1.10:8000）。',
      });
      setTesting(false);
      return;
    }
    try {
      const response = await fetch(`${target}/health`, {
        headers: { Accept: 'application/json' },
      });
      setResult({
        ok: response.ok,
        text: response.ok
          ? `连通正常（HTTP ${response.status}）`
          : `连通失败：HTTP ${response.status}`,
      });
    } catch (error) {
      setResult({
        ok: false,
        text: `连通失败：${error instanceof Error ? error.message : '网络不可达'}`,
      });
    } finally {
      setTesting(false);
    }
  }

  return (
    <div className="space-y-4">
      <section className="rounded-2xl border border-zinc-800 bg-zinc-900 p-4">
        <h2 className="text-sm font-semibold text-zinc-100">后端地址</h2>
        <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">
          Android 安装包通过局域网访问后端；浏览器里仍走原有 /api/v1 代理，可不填。
        </p>

        <label className="mt-3 block text-xs font-medium text-zinc-300" htmlFor="backend-url">
          局域网后端地址
        </label>
        <input
          id="backend-url"
          type="url"
          inputMode="url"
          autoComplete="off"
          spellCheck={false}
          value={backendUrl}
          onChange={(event) => handleChange(event.target.value)}
          placeholder="http://192.168.1.10:8000"
          className="mt-1.5 w-full rounded-xl border border-zinc-700 bg-zinc-950 px-3 py-2.5 text-sm text-zinc-100 outline-none transition placeholder:text-zinc-600 focus:border-amber-400/70"
        />

        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              void handleTestConnectivity();
            }}
            disabled={testing}
            className="rounded-xl bg-amber-400 px-3.5 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-amber-300 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {testing ? '正在测试…' : '测试连通性'}
          </button>
          <button
            type="button"
            onClick={handleRestoreDefault}
            className="rounded-xl border border-zinc-700 px-3.5 py-2 text-xs font-medium text-zinc-300 transition hover:border-zinc-600"
          >
            恢复默认
          </button>
        </div>

        {result && (
          <p
            role="status"
            className={`mt-3 rounded-xl border px-3 py-2 text-xs leading-relaxed ${
              result.ok
                ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
                : 'border-rose-500/40 bg-rose-500/10 text-rose-200'
            }`}
          >
            {result.text}
          </p>
        )}

        <p className="mt-3 text-[11px] leading-relaxed text-zinc-500">
          当前地址：
          {effectiveUrl ? (
            <span className="break-all text-zinc-300">{effectiveUrl}</span>
          ) : (
            <span className="text-zinc-500">未配置（原生环境需在上方填写）</span>
          )}
        </p>
      </section>

      <section className="rounded-2xl border border-dashed border-zinc-800 bg-zinc-900/60 p-4 text-center">
        <h2 className="text-sm font-semibold text-zinc-200">备份与 PWA</h2>
        <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">
          JSON / Markdown 导入导出备份与 PWA 添加主屏幕指引保持骨架。
        </p>
      </section>
    </div>
  );
}

export default SettingsPage;
