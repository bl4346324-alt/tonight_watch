/**
 * 模块职责：条目入库、标题查重与状态流转 API 调用模块。
 *
 * TODO:
 * - `checkDuplicateTitle(title)`：输入标题时检索历史库（重点拦截已弃坑条目）
 * - `createMediaItem(payload)`：提交极速录入表单
 * - `listMediaItems(params)`：按状态或关键字获取条目列表
 * - `updateProgress(id, progress)`：更新在看进度
 * - `finishMediaItem(id, reviewNote)`：看完写 1 句短评归档 (`watching -> done`)
 * - `dropMediaItem(id, progress, reason)`：半途弃坑留痕 (`watching -> dropped`)
 * - `deleteMediaItem(id)`：将连续跳过不想看的“伪想看”移出库存
 */
