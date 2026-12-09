/**
 * 模块职责：首页抽签与“换一批”计数 API 调用模块。
 *
 * TODO:
 * - `drawCandidates(energyLevel, durationTier, skippedIds)`：请求至多 3 张随机候选卡片，并上报上一批被跳过的卡片 ID 以累加 `skip_count`
 * - `pickCandidate(id)`：确认“今晚就看它”，将条目状态切为 `watching`
 */
