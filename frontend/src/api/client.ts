/**
 * 模块职责：统一 HTTP 请求客户端封装。
 *
 * - Web 浏览器态：沿用 `VITE_API_BASE_URL`（默认 `/api/v1`）与现有代理行为
 * - 原生 Capacitor 态：按请求动态读取 localStorage 中配置的局域网后端地址并拼 `/api/v1`
 * - 封装 `fetch` 的 JSON 序列化、204 空响应处理与轻量错误提取
 */

import { Capacitor } from '@capacitor/core';

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
export const API_BASE_URL = (rawBaseUrl?.trim() || '/api/v1').replace(/\/+$/, '');

/** 设置页与请求层共用的 localStorage 键。 */
export const BACKEND_URL_STORAGE_KEY = 'tonight_watch.backend_url';
export const MISSING_BACKEND_URL_MESSAGE =
  '尚未配置后端地址，请到「设置」页填写局域网后端地址（例如 http://192.168.1.10:8000）后重试。';
export const INVALID_BACKEND_URL_MESSAGE =
  '后端地址格式无效，请到「设置」页填写以 http:// 或 https:// 开头的完整地址（例如 http://192.168.1.10:8000）。';

export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

/** 校验并规范化用户输入的后端地址；非法返回 null。 */
export function normalizeBackendUrl(raw: string | null | undefined): string | null {
  const value = raw?.trim() ?? '';
  if (!value) {
    return null;
  }
  try {
    const parsed = new URL(value);
    if ((parsed.protocol !== 'http:' && parsed.protocol !== 'https:') || !parsed.hostname) {
      return null;
    }
  } catch {
    return null;
  }
  return value.replace(/\/+$/, '');
}

/** 读取已保存的后端地址原值（可能格式非法，交由调用方提示）。 */
export function getStoredBackendUrl(): string {
  try {
    return localStorage.getItem(BACKEND_URL_STORAGE_KEY)?.trim() ?? '';
  } catch {
    return '';
  }
}

export function setStoredBackendUrl(value: string): void {
  localStorage.setItem(BACKEND_URL_STORAGE_KEY, value.trim().replace(/\/+$/, ''));
}

export function clearStoredBackendUrl(): void {
  localStorage.removeItem(BACKEND_URL_STORAGE_KEY);
}

/** 每次请求动态解析：Web 保持原行为；原生读 localStorage 配置并拼 /api/v1。 */
export function resolveApiBaseUrl(): string {
  if (!Capacitor.isNativePlatform()) {
    return API_BASE_URL;
  }
  const raw = getStoredBackendUrl();
  if (!raw) {
    throw new ApiError(MISSING_BACKEND_URL_MESSAGE, 0);
  }
  const normalized = normalizeBackendUrl(raw);
  if (!normalized) {
    throw new ApiError(INVALID_BACKEND_URL_MESSAGE, 0);
  }
  return `${normalized}/api/v1`;
}

function extractErrorMessage(payload: unknown, fallbackStatus: number): string {
  if (payload && typeof payload === 'object' && 'detail' in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
    if (detail && typeof detail === 'object' && 'message' in detail) {
      const msg = (detail as { message: unknown }).message;
      if (typeof msg === 'string' && msg.trim()) {
        return msg;
      }
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: unknown };
      if (typeof first?.msg === 'string') {
        return first.msg;
      }
    }
  }
  return `请求失败 (HTTP ${fallbackStatus})`;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const url = `${resolveApiBaseUrl()}${normalizedPath}`;

  const headers = new Headers(options.headers);
  if (options.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (!headers.has('Accept')) {
    headers.set('Accept', 'application/json');
  }

  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');
  const data: unknown = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    const message = extractErrorMessage(data, response.status);
    throw new ApiError(message, response.status, data);
  }

  return data as T;
}
