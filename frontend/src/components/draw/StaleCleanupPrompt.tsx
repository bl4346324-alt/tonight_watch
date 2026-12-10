/**
 * 模块职责：防囤积瘦身确认提示组件（对应决策 2）。
 *
 * - 当 `cleanup_prompts` 非空（某条目累计跳过次数达到 5 次阈值）时弹出确认框
 * - 文案提示：“是不是其实不想看，要移出库存吗？”
 * - 提供「移出库存」与「保留」两项操作，不自动删除用户数据
 */

import { MEDIA_TYPE_LABELS, type MediaItem } from '../../types/media';

export interface StaleCleanupPromptProps {
  items: MediaItem[];
  removingId: string | null;
  onRemove: (itemId: string) => void;
  onKeep: (itemId: string) => void;
}

export function StaleCleanupPrompt({
  items,
  removingId,
  onRemove,
  onKeep,
}: StaleCleanupPromptProps) {
  if (items.length === 0) {
    return null;
  }

  const current = items[0];
  const isRemoving = removingId === current.id;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="stale-cleanup-title"
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/70 p-4 sm:items-center"
    >
      <div className="w-full max-w-md rounded-2xl border border-zinc-800 bg-zinc-900 p-5 shadow-2xl">
        <div className="flex items-center justify-between">
          <span className="rounded-md bg-amber-400/15 px-2.5 py-0.5 text-xs font-medium text-amber-300">
            防囤积提醒 {items.length > 1 ? `(1/${items.length})` : ''}
          </span>
          <span className="text-xs text-zinc-400">
            {MEDIA_TYPE_LABELS[current.media_type]} · 已跳过 {current.skip_count} 次
          </span>
        </div>

        <h3
          id="stale-cleanup-title"
          className="mt-3 text-base font-semibold text-zinc-50"
        >
          《{current.title}》是不是其实不想看，要移出库存吗？
        </h3>
        <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">
          它在抽签中已被连续跳过 {current.skip_count} 次。果断清理“伪想看”，留下的才是真正期待的作品。
        </p>

        <div className="mt-5 grid grid-cols-2 gap-2.5">
          <button
            type="button"
            onClick={() => onKeep(current.id)}
            disabled={isRemoving}
            className="rounded-xl border border-zinc-700 bg-zinc-950/60 px-4 py-2.5 text-sm font-medium text-zinc-200 transition hover:border-zinc-600 disabled:opacity-60"
          >
            保留
          </button>
          <button
            type="button"
            onClick={() => onRemove(current.id)}
            disabled={isRemoving}
            className="rounded-xl bg-rose-500 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-rose-400 disabled:opacity-60"
          >
            {isRemoving ? '正在移出…' : '移出库存'}
          </button>
        </div>
      </div>
    </div>
  );
}
