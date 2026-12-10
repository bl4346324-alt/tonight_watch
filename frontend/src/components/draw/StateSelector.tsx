/**
 * 模块职责：首页当下状态选择器（精力消耗 × 空闲时长）。
 *
 * - 只按「精力 + 时长」两维筛选，不暴露 media_type 筛选开关（决策 6）
 * - 支持一键触发“帮我选 3 个”抽签动作
 */

import {
  DURATION_TIER_OPTIONS,
  ENERGY_LEVEL_OPTIONS,
  type DurationTier,
  type EnergyLevel,
} from '../../types/media';

export interface StateSelectorProps {
  energyLevel: EnergyLevel;
  durationTier: DurationTier;
  loading: boolean;
  hasDrawn: boolean;
  onSelectEnergy: (level: EnergyLevel) => void;
  onSelectDuration: (tier: DurationTier) => void;
  onDraw: () => void;
}

export function StateSelector({
  energyLevel,
  durationTier,
  loading,
  hasDrawn,
  onSelectEnergy,
  onSelectDuration,
  onDraw,
}: StateSelectorProps) {
  return (
    <section
      aria-label="当下状态选择"
      className="rounded-2xl border border-zinc-800 bg-zinc-900/80 p-4 shadow-sm"
    >
      <div className="space-y-4">
        <div>
          <p className="mb-2 text-xs font-medium tracking-wide text-zinc-400">
            1. 此刻精力如何？
          </p>
          <div className="grid grid-cols-3 gap-2">
            {ENERGY_LEVEL_OPTIONS.map((option) => {
              const active = energyLevel === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => onSelectEnergy(option.value)}
                  aria-pressed={active}
                  className={`flex flex-col items-start rounded-xl border px-3 py-2.5 text-left transition ${
                    active
                      ? 'border-amber-400/80 bg-amber-400/15 text-amber-200'
                      : 'border-zinc-800 bg-zinc-950/60 text-zinc-300 hover:border-zinc-700'
                  }`}
                >
                  <span className="text-sm font-semibold">{option.label}</span>
                  <span className="mt-0.5 text-[11px] leading-tight text-zinc-400">
                    {option.hint}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <div>
          <p className="mb-2 text-xs font-medium tracking-wide text-zinc-400">
            2. 有多少空闲时间？
          </p>
          <div className="grid grid-cols-3 gap-2">
            {DURATION_TIER_OPTIONS.map((option) => {
              const active = durationTier === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => onSelectDuration(option.value)}
                  aria-pressed={active}
                  className={`flex flex-col items-start rounded-xl border px-3 py-2.5 text-left transition ${
                    active
                      ? 'border-amber-400/80 bg-amber-400/15 text-amber-200'
                      : 'border-zinc-800 bg-zinc-950/60 text-zinc-300 hover:border-zinc-700'
                  }`}
                >
                  <span className="text-sm font-semibold">{option.label}</span>
                  <span className="mt-0.5 text-[11px] leading-tight text-zinc-400">
                    {option.hint}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <button
          type="button"
          onClick={onDraw}
          disabled={loading}
          className="w-full rounded-xl bg-amber-400 px-4 py-3 text-sm font-semibold text-zinc-950 shadow-sm transition hover:bg-amber-300 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading
            ? '正在从待看库存抽签…'
            : hasDrawn
              ? '按当前状态重新抽签'
              : '帮我选 3 个'}
        </button>
      </div>
    </section>
  );
}
