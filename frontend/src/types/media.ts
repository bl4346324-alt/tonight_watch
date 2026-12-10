/**
 * 模块职责：前端书影音数据模型与枚举类型声明（严格镜像户部后端模型与 docs/DECISIONS.md）。
 *
 * - MediaType 6 类：'movie' | 'series' | 'anime' | 'book' | 'video' | 'podcast'（仅作展示分类，不参与抽签筛选）
 * - EnergyLevel 3 档：'low'（无脑下饭）| 'medium'（轻松适中）| 'high'（沉浸烧脑）
 * - DurationTier 3 档：'short'（碎片20分）| 'medium'（1h内）| 'long'（周末长片）
 * - WatchStatus 4 态：'backlog' | 'watching' | 'done' | 'dropped'
 */

export type MediaType =
  | 'movie'
  | 'series'
  | 'anime'
  | 'book'
  | 'video'
  | 'podcast';

export type EnergyLevel = 'low' | 'medium' | 'high';

export type DurationTier = 'short' | 'medium' | 'long';

export type WatchStatus = 'backlog' | 'watching' | 'done' | 'dropped';

export const MEDIA_TYPE_LABELS: Record<MediaType, string> = {
  movie: '电影',
  series: '剧集',
  anime: '动画',
  book: '书籍',
  video: '长视频',
  podcast: '播客/音频',
};

export const ENERGY_LEVEL_OPTIONS: ReadonlyArray<{
  value: EnergyLevel;
  label: string;
  hint: string;
}> = [
  { value: 'low', label: '无脑下饭', hint: '累瘫了，不想动脑' },
  { value: 'medium', label: '轻松适中', hint: '放松但有质感' },
  { value: 'high', label: '沉浸烧脑', hint: '精力充沛，准备投入' },
];

export const DURATION_TIER_OPTIONS: ReadonlyArray<{
  value: DurationTier;
  label: string;
  hint: string;
}> = [
  { value: 'short', label: '碎片20分', hint: '饭点 / 睡前小段' },
  { value: 'medium', label: '1h内', hint: '一集剧 / 一期播客' },
  { value: 'long', label: '周末长片', hint: '完整大片 / 深度阅读' },
];

export const ENERGY_LEVEL_LABELS: Record<EnergyLevel, string> = {
  low: '无脑下饭',
  medium: '轻松适中',
  high: '沉浸烧脑',
};

export const DURATION_TIER_LABELS: Record<DurationTier, string> = {
  short: '碎片20分',
  medium: '1h内',
  long: '周末长片',
};

export const WATCH_STATUS_LABELS: Record<WatchStatus, string> = {
  backlog: '待看',
  watching: '在看',
  done: '已看',
  dropped: '已弃坑',
};

/** 平台标识 -> 中文展示名（未知平台用 other 兜底）。 */
export const PLATFORM_LABELS: Record<string, string> = {
  bilibili: '哔哩哔哩',
  xiaoyuzhou: '小宇宙',
  douban: '豆瓣',
  youtube: 'YouTube',
  iqiyi: '爱奇艺',
  youku: '优酷',
  tencent: '腾讯视频',
  netease: '网易云音乐',
  apple_podcasts: 'Apple 播客',
  other: '其他平台',
};

export function platformLabel(platform: string | null | undefined): string | null {
  if (!platform) {
    return null;
  }
  return PLATFORM_LABELS[platform] ?? platform;
}

export interface MediaItem {
  id: string;
  title: string;
  media_type: MediaType;
  source_url: string | null;
  platform: string | null;
  play_url: string | null;
  energy_level: EnergyLevel;
  duration_tier: DurationTier;
  status: WatchStatus;
  progress: string | null;
  review_note: string | null;
  skip_count: number;
  updated_at: string;
}

export interface MediaItemCreate {
  title: string;
  media_type: MediaType;
  energy_level: EnergyLevel;
  duration_tier: DurationTier;
  source_url?: string | null;
  platform?: string | null;
  play_url?: string | null;
  force?: boolean;
}

export interface MediaItemUpdate {
  title?: string;
  media_type?: MediaType;
  source_url?: string | null;
  platform?: string | null;
  play_url?: string | null;
  energy_level?: EnergyLevel;
  duration_tier?: DurationTier;
  progress?: string | null;
  review_note?: string | null;
}

export interface DroppedMatchInfo {
  id: string;
  title: string;
  media_type: MediaType;
  progress: string | null;
  review_note: string | null;
  updated_at: string;
}

export interface DuplicateCheckResponse {
  query_title: string;
  has_duplicate: boolean;
  has_dropped: boolean;
  has_existing: boolean;
  dropped_items: DroppedMatchInfo[];
  existing_items: MediaItem[];
  matches: MediaItem[];
}

export interface DrawRequest {
  energy_level: EnergyLevel;
  duration_tier?: DurationTier | null;
  relax_duration?: boolean;
  skipped_ids?: string[];
  seen_ids?: string[];
}

export interface DrawResponse {
  candidates: MediaItem[];
  total_matching: number;
  total_backlog: number;
  relax_duration_applied: boolean;
  cleanup_prompts: MediaItem[];
}

export interface StartWatchingRequest {
  progress?: string | null;
}

export interface ProgressUpdateRequest {
  progress: string;
}

export interface FinishItemRequest {
  review_note?: string | null;
  progress?: string | null;
}

export interface DropItemRequest {
  progress?: string | null;
  review_note?: string | null;
}

export interface ReviveItemRequest {
  clear_review_note?: boolean;
  reset_progress?: boolean;
  energy_level?: EnergyLevel | null;
  duration_tier?: DurationTier | null;
}
