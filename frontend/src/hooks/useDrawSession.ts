/**
 * 模块职责：管理首页“状态筛选 -> 三选一抽签 -> 换一批 -> 防囤积提示”的会话状态 Hook。
 *
 * 严格遵循 docs/DECISIONS.md 决策 1, 2, 3, 4, 6, 9：
 * - 维护当前选中的 `energyLevel` 与 `durationTier`
 * - 首次抽签不传 `skipped_ids`；仅点击“换一批”时将当前展示批次未选 ID 作为 `skipped_ids` 回传，并累积 `seen_ids`
 * - 点击“今晚就看它”调用 `POST /draw/{id}/pick`，绝不触发 `skip_count` 累加
 * - 接收 `cleanup_prompts` 驱动防囤积确认队列（支持移出库存或保留）
 * - 加载当前 `watching` 列表，供首页顶部“继续在看”快捷入口展示
 */

import { useCallback, useEffect, useState } from 'react';
import { drawCandidates, pickCandidate } from '../api/draw';
import { deleteMediaItem, listMediaItems } from '../api/items';
import type {
  DurationTier,
  EnergyLevel,
  MediaItem,
} from '../types/media';

export interface UseDrawSessionResult {
  energyLevel: EnergyLevel;
  durationTier: DurationTier;
  candidates: MediaItem[];
  totalMatching: number;
  totalBacklog: number;
  relaxDurationApplied: boolean;
  hasDrawn: boolean;
  watchingItems: MediaItem[];
  cleanupQueue: MediaItem[];
  pickedItem: MediaItem | null;
  loading: boolean;
  pickingId: string | null;
  removingCleanupId: string | null;
  error: string | null;
  selectEnergyLevel: (level: EnergyLevel) => void;
  selectDurationTier: (tier: DurationTier) => void;
  startDraw: () => Promise<void>;
  rerollCandidates: () => Promise<void>;
  relaxDurationDraw: () => Promise<void>;
  confirmPick: (item: MediaItem) => Promise<void>;
  removeCleanupItem: (itemId: string) => Promise<void>;
  keepCleanupItem: (itemId: string) => void;
  clearPickedItem: () => void;
}

function mergeCleanupPrompts(
  existingQueue: MediaItem[],
  incoming: MediaItem[],
): MediaItem[] {
  if (incoming.length === 0) {
    return existingQueue;
  }
  const map = new Map<string, MediaItem>();
  for (const item of existingQueue) {
    map.set(item.id, item);
  }
  for (const item of incoming) {
    map.set(item.id, item);
  }
  return Array.from(map.values());
}

export function useDrawSession(): UseDrawSessionResult {
  const [energyLevel, setEnergyLevel] = useState<EnergyLevel>('low');
  const [durationTier, setDurationTier] = useState<DurationTier>('medium');

  const [candidates, setCandidates] = useState<MediaItem[]>([]);
  const [seenIds, setSeenIds] = useState<string[]>([]);
  const [totalMatching, setTotalMatching] = useState<number>(0);
  const [totalBacklog, setTotalBacklog] = useState<number>(0);
  const [relaxDurationApplied, setRelaxDurationApplied] = useState<boolean>(false);
  const [hasDrawn, setHasDrawn] = useState<boolean>(false);

  const [watchingItems, setWatchingItems] = useState<MediaItem[]>([]);
  const [cleanupQueue, setCleanupQueue] = useState<MediaItem[]>([]);
  const [pickedItem, setPickedItem] = useState<MediaItem | null>(null);

  const [loading, setLoading] = useState<boolean>(false);
  const [pickingId, setPickingId] = useState<string | null>(null);
  const [removingCleanupId, setRemovingCleanupId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    listMediaItems({ status: 'watching' })
      .then((items) => {
        if (!cancelled) {
          setWatchingItems(items);
        }
      })
      .catch(() => {
        // 顶部快捷入口静默降级，不阻塞抽签主界面加载
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const selectEnergyLevel = useCallback((level: EnergyLevel) => {
    setEnergyLevel(level);
    setRelaxDurationApplied(false);
    setSeenIds([]);
  }, []);

  const selectDurationTier = useCallback((tier: DurationTier) => {
    setDurationTier(tier);
    setRelaxDurationApplied(false);
    setSeenIds([]);
  }, []);

  const startDraw = useCallback(async () => {
    setLoading(true);
    setError(null);
    setPickedItem(null);
    try {
      const response = await drawCandidates({
        energy_level: energyLevel,
        duration_tier: durationTier,
        relax_duration: false,
        skipped_ids: [],
        seen_ids: [],
      });
      setCandidates(response.candidates);
      setSeenIds(response.candidates.map((item) => item.id));
      setTotalMatching(response.total_matching);
      setTotalBacklog(response.total_backlog);
      setRelaxDurationApplied(response.relax_duration_applied);
      setCleanupQueue((prev) => mergeCleanupPrompts(prev, response.cleanup_prompts));
      setHasDrawn(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : '抽签请求失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  }, [energyLevel, durationTier]);

  const rerollCandidates = useCallback(async () => {
    setLoading(true);
    setError(null);
    const currentBatchIds = candidates.map((item) => item.id);
    const nextSeenInput = Array.from(new Set([...seenIds, ...currentBatchIds]));

    try {
      const response = await drawCandidates({
        energy_level: energyLevel,
        duration_tier: durationTier,
        relax_duration: relaxDurationApplied,
        skipped_ids: currentBatchIds,
        seen_ids: nextSeenInput,
      });
      const updatedSeen = Array.from(
        new Set([...nextSeenInput, ...response.candidates.map((item) => item.id)]),
      );
      setCandidates(response.candidates);
      setSeenIds(updatedSeen);
      setTotalMatching(response.total_matching);
      setTotalBacklog(response.total_backlog);
      setRelaxDurationApplied(response.relax_duration_applied);
      setCleanupQueue((prev) => mergeCleanupPrompts(prev, response.cleanup_prompts));
      setHasDrawn(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : '换一批失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  }, [candidates, seenIds, energyLevel, durationTier, relaxDurationApplied]);

  const relaxDurationDraw = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await drawCandidates({
        energy_level: energyLevel,
        duration_tier: durationTier,
        relax_duration: true,
        skipped_ids: [],
        seen_ids: seenIds,
      });
      const updatedSeen = Array.from(
        new Set([...seenIds, ...response.candidates.map((item) => item.id)]),
      );
      setCandidates(response.candidates);
      setSeenIds(updatedSeen);
      setTotalMatching(response.total_matching);
      setTotalBacklog(response.total_backlog);
      setRelaxDurationApplied(response.relax_duration_applied);
      setCleanupQueue((prev) => mergeCleanupPrompts(prev, response.cleanup_prompts));
      setHasDrawn(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : '放宽时长重抽失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  }, [energyLevel, durationTier, seenIds]);

  const confirmPick = useCallback(async (item: MediaItem) => {
    setPickingId(item.id);
    setError(null);
    try {
      const updated = await pickCandidate(item.id);
      setPickedItem(updated);
      setWatchingItems((prev) => [
        updated,
        ...prev.filter((existing) => existing.id !== updated.id),
      ]);
      setCandidates((prev) => prev.filter((candidate) => candidate.id !== item.id));
      setTotalBacklog((prev) => Math.max(0, prev - 1));
      setTotalMatching((prev) => Math.max(0, prev - 1));
    } catch (err) {
      setError(err instanceof Error ? err.message : '确认开看失败，请稍后重试');
    } finally {
      setPickingId(null);
    }
  }, []);

  const removeCleanupItem = useCallback(
    async (itemId: string) => {
      setRemovingCleanupId(itemId);
      setError(null);
      const targetItem =
        cleanupQueue.find((item) => item.id === itemId) ??
        candidates.find((item) => item.id === itemId);

      try {
        await deleteMediaItem(itemId);
        setCleanupQueue((prev) => prev.filter((item) => item.id !== itemId));
        setCandidates((prev) => prev.filter((item) => item.id !== itemId));
        setSeenIds((prev) => prev.filter((id) => id !== itemId));
        setTotalBacklog((prev) => Math.max(0, prev - 1));

        if (targetItem && targetItem.energy_level === energyLevel) {
          const matchesDuration =
            relaxDurationApplied || targetItem.duration_tier === durationTier;
          if (matchesDuration) {
            setTotalMatching((prev) => Math.max(0, prev - 1));
          }
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : '移出库存失败，请稍后重试');
      } finally {
        setRemovingCleanupId(null);
      }
    },
    [cleanupQueue, candidates, energyLevel, durationTier, relaxDurationApplied],
  );

  const keepCleanupItem = useCallback((itemId: string) => {
    setCleanupQueue((prev) => prev.filter((item) => item.id !== itemId));
  }, []);

  const clearPickedItem = useCallback(() => {
    setPickedItem(null);
  }, []);

  return {
    energyLevel,
    durationTier,
    candidates,
    totalMatching,
    totalBacklog,
    relaxDurationApplied,
    hasDrawn,
    watchingItems,
    cleanupQueue,
    pickedItem,
    loading,
    pickingId,
    removingCleanupId,
    error,
    selectEnergyLevel,
    selectDurationTier,
    startDraw,
    rerollCandidates,
    relaxDurationDraw,
    confirmPick,
    removeCleanupItem,
    keepCleanupItem,
    clearPickedItem,
  };
}
