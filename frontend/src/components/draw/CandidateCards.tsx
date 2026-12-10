/**
 * 模块职责：强制三选一候选结果卡片组组件。
 *
 * 严格遵循 docs/DECISIONS.md 决策 1, 2, 3, 6, 9, 11：
 * - 最多展示 3 张候选卡片（标题、6 类作品类型含 podcast、两维标签、可选外部直达链接）
 * - 每张卡片提供“今晚就看它”主操作（流转至 `watching`，不增加 `skip_count`）
 * - 底部提供“换一批”按钮（把当前批次未选 ID 作为 `skipped_ids` 回传）
 * - 候选不足 3 个时显示“当前只剩 N 个符合条件”，并提供「放宽时长 / 看全部库存」入口
 * - 全局库存完全为空时显示空状态引导去入库
 */

import { Link } from 'react-router-dom';
import { openMedia } from '../../native/platformLauncher';
import {
  DURATION_TIER_LABELS,
  ENERGY_LEVEL_LABELS,
  MEDIA_TYPE_LABELS,
  platformLabel,
  type MediaItem,
} from '../../types/media';

export interface CandidateCardsProps {
  candidates: MediaItem[];
  totalMatching: number;
  totalBacklog: number;
  relaxDurationApplied: boolean;
  loading: boolean;
  pickingId: string | null;
  onPick: (item: MediaItem) => void;
  onReroll: () => void;
  onRelaxDuration: () => void;
}

export function CandidateCards({
  candidates,
  totalMatching,
  totalBacklog,
  relaxDurationApplied,
  loading,
  pickingId,
  onPick,
  onReroll,
  onRelaxDuration,
}: CandidateCardsProps) {
  if (totalBacklog === 0) {
    return (
      <section className="rounded-2xl border border-dashed border-zinc-800 bg-zinc-900/50 p-6 text-center">
        <p className="text-base font-semibold text-zinc-100">
          待看库存还是空的
        </p>
        <p className="mt-1.5 text-sm text-zinc-400">
          平时刷到想看的片子、书或播客，花 3 秒记进来，今晚就不用纠结了。
        </p>
        <div className="mt-4 flex justify-center">
          <Link
            to="/add"
            className="inline-flex items-center justify-center rounded-xl bg-amber-400 px-4 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-amber-300"
          >
            去极速入库
          </Link>
        </div>
      </section>
    );
  }

  const showShortageNotice = totalMatching < 3;

  return (
    <section aria-label="抽签候选结果" className="space-y-3">
      <div className="flex items-center justify-between px-1">
        <h2 className="text-sm font-semibold text-zinc-200">
          今晚候选（三选一）
          {relaxDurationApplied && (
            <span className="ml-2 rounded-md bg-amber-400/15 px-2 py-0.5 text-xs font-normal text-amber-300">
              已放宽时长
            </span>
          )}
        </h2>
        <span className="text-xs text-zinc-400">
          匹配 {totalMatching} / 待看总计 {totalBacklog}
        </span>
      </div>

      {showShortageNotice && (
        <div className="rounded-xl border border-amber-400/30 bg-amber-400/10 p-3.5 text-xs text-amber-100">
          <p className="font-medium">
            当前只剩 {totalMatching} 个符合条件
            {relaxDurationApplied ? '（已包含该精力下全部时长）' : ''}
          </p>
          <div className="mt-2.5 flex flex-wrap items-center gap-2">
            {!relaxDurationApplied && (
              <button
                type="button"
                onClick={onRelaxDuration}
                disabled={loading}
                className="rounded-lg bg-amber-400 px-3 py-1.5 text-xs font-semibold text-zinc-950 transition hover:bg-amber-300 disabled:opacity-60"
              >
                放宽时长
              </button>
            )}
            <Link
              to="/library"
              className="rounded-lg border border-amber-300/40 px-3 py-1.5 text-xs font-medium text-amber-100 transition hover:bg-amber-400/10"
            >
              看全部库存
            </Link>
            {totalMatching === 0 && (
              <Link
                to="/add"
                className="rounded-lg border border-zinc-700 bg-zinc-900/70 px-3 py-1.5 text-xs font-medium text-zinc-200 transition hover:border-zinc-600"
              >
                去入库新作品
              </Link>
            )}
          </div>
        </div>
      )}

      {candidates.length > 0 && (
        <>
          <div className="space-y-3">
            {candidates.map((item, index) => {
              const isPicking = pickingId === item.id;
              const playTarget = item.play_url?.trim() || item.source_url?.trim() || '';
              return (
                <article
                  key={item.id}
                  className="rounded-2xl border border-zinc-800 bg-zinc-900 p-4 transition hover:border-zinc-700"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="inline-flex items-center rounded-md bg-zinc-800 px-2 py-0.5 text-[11px] font-medium text-zinc-300">
                          #{index + 1} · {MEDIA_TYPE_LABELS[item.media_type]}
                        </span>
                        <span className="inline-flex items-center rounded-md bg-zinc-800/70 px-2 py-0.5 text-[11px] text-zinc-400">
                          {ENERGY_LEVEL_LABELS[item.energy_level]}
                        </span>
                        <span className="inline-flex items-center rounded-md bg-zinc-800/70 px-2 py-0.5 text-[11px] text-zinc-400">
                          {DURATION_TIER_LABELS[item.duration_tier]}
                        </span>
                        {platformLabel(item.platform) && (
                          <span className="inline-flex items-center rounded-md bg-amber-400/15 px-2 py-0.5 text-[11px] text-amber-200">
                            {platformLabel(item.platform)}
                          </span>
                        )}
                        {item.skip_count > 0 && (
                          <span className="inline-flex items-center rounded-md bg-zinc-800/50 px-2 py-0.5 text-[11px] text-zinc-500">
                            跳过 {item.skip_count} 次
                          </span>
                        )}
                      </div>

                      <h3 className="mt-2 truncate text-base font-semibold text-zinc-50">
                        {item.title}
                      </h3>
                    </div>

                    {item.source_url && (
                      <a
                        href={item.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="shrink-0 rounded-lg border border-zinc-700 px-2.5 py-1 text-xs text-zinc-300 transition hover:border-zinc-500 hover:text-zinc-100"
                      >
                        直达链接 ↗
                      </a>
                    )}
                  </div>

                  <div className="mt-3.5">
                    <button
                      type="button"
                      onClick={() => onPick(item)}
                      disabled={isPicking || loading}
                      className="w-full rounded-xl bg-zinc-100 px-3.5 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-white active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {isPicking ? '正在标记为在看…' : '今晚就看它'}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        void openMedia({
                          platform: item.platform,
                          playUrl: item.play_url,
                          fallbackUrl: item.source_url,
                        });
                      }}
                      disabled={!playTarget || loading}
                      className="mt-2 w-full rounded-xl border border-amber-400/40 bg-amber-400/10 px-3.5 py-2.5 text-sm font-semibold text-amber-200 transition hover:bg-amber-400/20 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {playTarget ? '开始观看' : '未填播放链接'}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>

          <div className="pt-1">
            <button
              type="button"
              onClick={onReroll}
              disabled={loading || pickingId !== null}
              className="w-full rounded-xl border border-zinc-700 bg-zinc-900/70 px-4 py-2.5 text-sm font-medium text-zinc-200 transition hover:border-zinc-600 hover:bg-zinc-800/70 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? '正在换一批…' : '换一批'}
            </button>
          </div>
        </>
      )}
    </section>
  );
}
