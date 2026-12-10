/**
 * 模块职责：核心首页 —— 状态筛选与强制三选一抽签页。
 *
 * - 顶部：存在 `watching` 条目时显示「继续在看」快捷入口（决策 4）
 * - 中部：`StateSelector` 选精力 + 时长，一键抽最多 3 个候选
 * - 结果区：`CandidateCards` 三选一 / 换一批 / 候选不足放宽时长 / 空状态引导
 * - 弹窗：`StaleCleanupPrompt` 连续跳过 5 次防囤积移出/保留确认
 */

import { Link } from 'react-router-dom';
import { CandidateCards } from '../components/draw/CandidateCards';
import { StaleCleanupPrompt } from '../components/draw/StaleCleanupPrompt';
import { StateSelector } from '../components/draw/StateSelector';
import { useDrawSession } from '../hooks/useDrawSession';
import { openMedia } from '../native/platformLauncher';
import { MEDIA_TYPE_LABELS } from '../types/media';

export function DrawPage() {
  const {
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
  } = useDrawSession();

  const latestWatching = watchingItems[0] ?? null;
  const watchingTarget = latestWatching?.play_url?.trim() || latestWatching?.source_url?.trim() || '';
  const pickedTarget = pickedItem?.play_url?.trim() || pickedItem?.source_url?.trim() || '';

  return (
    <div className="space-y-4">
      {latestWatching && (
        <section
          aria-label="继续在看快捷入口"
          className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3.5"
        >
          <div className="flex items-center justify-between gap-3">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center rounded-md bg-emerald-400/20 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
                  正在追{watchingItems.length > 1 ? ` (${watchingItems.length})` : ''}
                </span>
                <span className="text-xs text-emerald-200/80">
                  {MEDIA_TYPE_LABELS[latestWatching.media_type]}
                </span>
              </div>
              <p className="mt-1 truncate text-sm font-semibold text-zinc-50">
                {latestWatching.title}
              </p>
              {latestWatching.progress && (
                <p className="mt-0.5 truncate text-xs text-emerald-200/80">
                  当前进度：{latestWatching.progress}
                </p>
              )}
            </div>

            <div className="flex shrink-0 items-center gap-2">
              {latestWatching.source_url && (
                <a
                  href={latestWatching.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-xl border border-emerald-400/40 px-3 py-2 text-xs font-medium text-emerald-200 transition hover:bg-emerald-400/15"
                >
                  打开 ↗
                </a>
              )}
              <Link
                to="/library"
                className="rounded-xl bg-emerald-400 px-3 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-300"
              >
                继续在看
              </Link>
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              if (!latestWatching) return;
              void openMedia({
                platform: latestWatching.platform,
                playUrl: latestWatching.play_url,
                fallbackUrl: latestWatching.source_url,
              });
            }}
            disabled={!watchingTarget}
            className="mt-3 w-full rounded-xl bg-emerald-400 px-3 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-300 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {watchingTarget ? '开始观看' : '未填播放链接'}
          </button>
        </section>
      )}

      <StateSelector
        energyLevel={energyLevel}
        durationTier={durationTier}
        loading={loading}
        hasDrawn={hasDrawn}
        onSelectEnergy={selectEnergyLevel}
        onSelectDuration={selectDurationTier}
        onDraw={() => {
          void startDraw();
        }}
      />

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200"
        >
          {error}
        </div>
      )}

      {pickedItem && (
        <section
          aria-label="已选定作品"
          className="rounded-2xl border border-amber-400/40 bg-amber-400/10 p-4"
        >
          <p className="text-xs font-medium text-amber-300">今晚已敲定</p>
          <h2 className="mt-1 text-base font-semibold text-zinc-50">
            《{pickedItem.title}》已移入「在看」
          </h2>
          <p className="mt-1 text-xs text-zinc-300">
            不再纠结，安心享受今晚的放松时刻吧。
          </p>
          <div className="mt-3.5 flex flex-wrap items-center gap-2">
            {pickedItem.source_url && (
              <a
                href={pickedItem.source_url}
                target="_blank"
                rel="noreferrer"
                className="rounded-xl bg-amber-400 px-3.5 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-amber-300"
              >
                直达观看 / 收听 ↗
              </a>
            )}
            <button
              type="button"
              onClick={() => {
                void openMedia({
                  platform: pickedItem.platform,
                  playUrl: pickedItem.play_url,
                  fallbackUrl: pickedItem.source_url,
                });
              }}
              disabled={!pickedTarget}
              className="rounded-xl border border-amber-400/50 bg-amber-400/10 px-3.5 py-2 text-xs font-semibold text-amber-200 transition hover:bg-amber-400/20 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {pickedTarget ? '开始观看' : '未填播放链接'}
            </button>
            <Link
              to="/library"
              className="rounded-xl border border-amber-300/40 px-3.5 py-2 text-xs font-medium text-amber-100 transition hover:bg-amber-400/15"
            >
              去更新在看进度
            </Link>
            <button
              type="button"
              onClick={clearPickedItem}
              className="rounded-xl border border-zinc-700 px-3 py-2 text-xs text-zinc-300 transition hover:border-zinc-600"
            >
              收起提示
            </button>
          </div>
        </section>
      )}

      {hasDrawn && !pickedItem && (
        <CandidateCards
          candidates={candidates}
          totalMatching={totalMatching}
          totalBacklog={totalBacklog}
          relaxDurationApplied={relaxDurationApplied}
          loading={loading}
          pickingId={pickingId}
          onPick={(item) => {
            void confirmPick(item);
          }}
          onReroll={() => {
            void rerollCandidates();
          }}
          onRelaxDuration={() => {
            void relaxDurationDraw();
          }}
        />
      )}

      <StaleCleanupPrompt
        items={cleanupQueue}
        removingId={removingCleanupId}
        onRemove={(itemId) => {
          void removeCleanupItem(itemId);
        }}
        onKeep={keepCleanupItem}
      />
    </div>
  );
}
