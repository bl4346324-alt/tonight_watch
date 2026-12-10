/**
 * 模块职责：首页抽签与“换一批”计数 API 调用模块。
 */

import type {
  DrawRequest,
  DrawResponse,
  MediaItem,
  StartWatchingRequest,
} from '../types/media';
import { apiRequest } from './client';

export function drawCandidates(payload: DrawRequest): Promise<DrawResponse> {
  return apiRequest<DrawResponse>('/draw', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function pickCandidate(
  itemId: string,
  payload?: StartWatchingRequest,
): Promise<MediaItem> {
  return apiRequest<MediaItem>(`/draw/${encodeURIComponent(itemId)}/pick`, {
    method: 'POST',
    body: payload ? JSON.stringify(payload) : undefined,
  });
}
