// R134：页面上给人看的时间统一按北京时间显示，与四块设备屏一致，不随查看电脑的时区变化。
// R133 现场的笔记本时区为 UTC−6，旧页面因此显示 02:21，而设备屏是 16:21。
// 导出的 CSV 和 AI 面板的悬停提示仍用 ISO UTC，供机器读取，不在此列。
const TZ = 'Asia/Shanghai';
const timeFormat = new Intl.DateTimeFormat('zh-CN', { timeZone: TZ, hourCycle: 'h23', hour: '2-digit', minute: '2-digit', second: '2-digit' });
const dateTimeFormat = new Intl.DateTimeFormat('zh-CN', {
  timeZone: TZ, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit',
});
const dayFormat = new Intl.DateTimeFormat('zh-CN', { timeZone: TZ, month: '2-digit', day: '2-digit', weekday: 'short' });

/** 时:分:秒，例如 16:21:09。 */
export const bjTime = (ts: number | Date): string => timeFormat.format(ts);
/** 年/月/日 时:分:秒，例如 2026/11/30 16:21:09。 */
export const bjDateTime = (ts: number | Date): string => dateTimeFormat.format(ts);
/** 月/日星期，例如 11/30周一。 */
export const bjDay = (ts: number | Date): string => dayFormat.format(ts);
