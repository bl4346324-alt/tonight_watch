/**
 * 模块职责：条目入库、标题查重与状态流转 API 调用模块。
 */

import type {
  DropItemRequest,
  DuplicateCheckResponse,
  FinishItemRequest,
  MediaItem,
  MediaItemCreate,
  MediaItemUpdate,
  ReviveItemRequest,
  StartWatchingRequest,
  WatchStatus,
} from '../types/media';
import { apiRequest } from './client';

export interface ListMediaItemsParams {
  status?: WatchStatus;
  keyword?: string;
}

export function checkDuplicateTitle(title: string): Promise<DuplicateCheckResponse> {
  const params = new URLSearchParams({ title });
  return apiRequest<DuplicateCheckResponse>(
    `/items/check-duplicate?${params.toString()}`,
  );
}

export function createMediaItem(payload: MediaItemCreate): Promise<MediaItem> {
  return apiRequest<MediaItem>('/items', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function listMediaItems(params: ListMediaItemsParams = {}): Promise<MediaItem[]> {
  const search = new URLSearchParams();
  if (params.status) {
    search.set('status', params.status);
  }
  if (params.keyword && params.keyword.trim()) {
    search.set('keyword', params.keyword.trim());
  }
  const query = search.toString();
  return apiRequest<MediaItem[]>(query ? `/items?${query}` : '/items');
}

export function getMediaItem(id: string): Promise<MediaItem> {
  return apiRequest<MediaItem>(`/items/${encodeURIComponent(id)}`);
}

export function updateMediaItem(
  id: string,
  payload: MediaItemUpdate,
): Promise<MediaItem> {
  return apiRequest<MediaItem>(`/items/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function startWatchingItem(
  id: string,
  payload?: StartWatchingRequest,
): Promise<MediaItem> {
  return apiRequest<MediaItem>(`/items/${encodeURIComponent(id)}/start`, {
    method: 'POST',
    body: payload ? JSON.stringify(payload) : undefined,
  });
}

export function updateProgress(id: string, progress: string): Promise<MediaItem> {
  return apiRequest<MediaItem>(`/items/${encodeURIComponent(id)}/progress`, {
    method: 'PATCH',
    body: JSON.stringify({ progress }),
  });
}

export function finishMediaItem(
  id: string,
  payload: FinishItemRequest = {},
): Promise<MediaItem> {
  return apiRequest<MediaItem>(`/items/${encodeURIComponent(id)}/finish`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function dropMediaItem(
  id: string,
  payload: DropItemRequest = {},
): Promise<MediaItem> {
  return apiRequest<MediaItem>(`/items/${encodeURIComponent(id)}/drop`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function reviveMediaItem(
  id: string,
  payload: ReviveItemRequest = {},
): Promise<MediaItem> {
  return apiRequest<MediaItem>(`/items/${encodeURIComponent(id)}/revive`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function deleteMediaItem(id: string): Promise<void> {
  return apiRequest<void>(`/items/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });
}
