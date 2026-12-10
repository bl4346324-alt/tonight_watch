/**
 * 模块职责：平台唤起统一封装。
 *
 * - 原生（Capacitor / Android）：调用 PlatformLauncher 插件，按「平台深链 → 应用选择器 → https → 无」顺序跳转
 * - Web 浏览器：降级为 window.open(targetUrl, '_blank', 'noreferrer')
 */

import { Capacitor, registerPlugin } from '@capacitor/core';

export interface OpenMediaOptions {
  platform: string | null;
  playUrl: string | null;
  fallbackUrl: string | null;
}

export interface OpenMediaResult {
  opened: boolean;
  via: 'deeplink' | 'chooser' | 'https' | 'none';
}

interface PlatformLauncherPlugin {
  openMedia(options: OpenMediaOptions): Promise<OpenMediaResult>;
}

const PlatformLauncher = registerPlugin<PlatformLauncherPlugin>('PlatformLauncher');

export async function openMedia(options: OpenMediaOptions): Promise<OpenMediaResult> {
  const { platform, playUrl, fallbackUrl } = options;

  if (Capacitor.isNativePlatform()) {
    try {
      return await PlatformLauncher.openMedia({ platform, playUrl, fallbackUrl });
    } catch (error) {
      console.warn('[PlatformLauncher] 原生唤起失败，改用浏览器打开', error);
    }
  }

  const targetUrl = playUrl?.trim() || fallbackUrl?.trim() || '';
  if (!targetUrl) {
    return { opened: false, via: 'none' };
  }
  window.open(targetUrl, '_blank', 'noreferrer');
  return { opened: true, via: 'https' };
}
