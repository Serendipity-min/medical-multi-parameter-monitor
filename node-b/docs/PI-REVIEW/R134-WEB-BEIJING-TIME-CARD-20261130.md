# R134 · 云端页面统一显示北京时间

2026-11-30，PI 签发。负责人原话：“R134 做吧”，即为本卡的发布放行。只发布页面，后端不动。

## 1. 问题

R133 现场截图中，页面时钟、AI 播报时刻、NIBP 测量时刻都显示 02:2x，而同一时刻 E 屏显示 16:21。原因是现场笔记本的时区为 UTC−6，页面又按浏览器本地时区格式化时间（`toLocaleTimeString`，没有指定 `timeZone`）。

## 2. 改动（提交 `7c52827b2902644c37df367098e761e64ec84cb6`，分支 `claude/r130-broadcast-expiry`）

- 新增 `cloud/web/src/model/beijingTime.ts`：用 `Intl.DateTimeFormat` 按 `Asia/Shanghai`、`h23` 格式化。以下位置统一改用它：
  - 顶栏时钟和日期；
  - 数值区更新时刻；
  - 会话视图；
  - 播报条；
  - 视图模型里的“最后采集时间”和补传标签；
  - AI 面板的事实行。
- 不改的：CSV 导出和 AI 面板的悬停提示仍用 ISO UTC，供机器读取，时区明确。
- **测试：** 新增 `tests/time.test.ts`，覆盖 R133 同一时刻、零点显示为 00 而不是 24、跨年。网页 31/31，在默认时区和 `TZ=America/Chicago` 下各跑一次都通过；生产构建通过。

## 3. 发布（Codex，`mmpm-control publish-production`）

- 在 `7c52827` 的 `cloud/web` 下执行 `npm ci && npm run build`，版本名 `web-20261130-02`。PI 从干净检出构建，`dist/` 的 SHA-256 应为：
  - `index.html`　`5578d90b569e4be57f815205a915bdf5a1d4f588330026f9b0a445b533d4c925`
  - `assets/index-Ag1ZQaCY.js`　`1f1181da7466967702b8961a662174d9e69f5ba2814819287abf920386e46b02`
  - `assets/index-DxLjsS5m.css`　`fd89d08715a76227800ecb42feaeeabc2685f7142cfc1d74383dce238e466312`（不变）
- Windows 检出要保证 `index.html` 为 Git blob 的原始字节（R131 遇到过 CRLF 问题）。
- 用 curl 核对正式页面加载 `index-Ag1ZQaCY.js`。
- 回退：重新发布 `web-20261130-01`。

## 4. 验证

在**时区不是北京时间的电脑**上验证（例如 R133 用的 UTC−6 笔记本，不改它的时区）：

1. 打开正式页面，顶栏时钟应与手机北京时间一致，日期显示“11/30周一”这种格式。
2. 点一次“立即播报”，播报条上的时刻应为北京时间，与 R132 审计 `issued_ms` 换算出的北京时间一致。
3. NIBP 测量时刻与 E 屏时间一致（相差 ≤ 2 s）。
4. 截图入回执。
