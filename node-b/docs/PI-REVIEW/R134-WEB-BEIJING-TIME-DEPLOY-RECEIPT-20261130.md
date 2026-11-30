# R134 正式页面北京时间发布回执

2026-11-30。构建使用提交 `7c52827b2902644c37df367098e761e64ec84cb6`，发布依据为同分支后续提交 `8f8593f` 签发的 R134 卡。时刻均为北京时间。

## 发布 PASS

Windows 检出时保留原始换行。构建前将源码 index.html 与固定提交的 Git blob 逐字节比较，通过。执行 npm ci、npm run build，默认时区和 America/Chicago 下分别运行测试，各 31/31 通过。Windows 主机为 China Standard Time，Chicago 测试仅对测试进程设置 TZ。

北京时间 16:39:00，mmpm-control publish-production 将正式页面从 `web-20261130-01` 切换到 `web-20261130-02`。归档 ZIP SHA-256 为 `7c08cd4563c97bb76ddcd0cc81f9aeaf95edf6902465d490ba3fb677c8a52c59`。发布端核对 current 链接和全部文件字节。

北京时间 16:39:47，用 curl 从正式 HTTPS 入口取得 HTML，解析资源引用，并下载实际引用的两个资源。下表哈希同时匹配卡片、dist、服务器 release 和公网响应。

| 文件 | SHA-256 |
|---|---|
| `index.html` | `5578d90b569e4be57f815205a915bdf5a1d4f588330026f9b0a445b533d4c925` |
| `assets/index-Ag1ZQaCY.js` | `1f1181da7466967702b8961a662174d9e69f5ba2814819287abf920386e46b02` |
| `assets/index-DxLjsS5m.css` | `fd89d08715a76227800ecb42feaeeabc2685f7142cfc1d74383dce238e466312` |

回退命令为 `sudo /usr/local/sbin/mmpm-control publish-production --rollback web-20261130-01`。本次只发布静态页面。

## UTC−6 笔记本现场验收

顶栏与手机北京时间对照、一次主动播报的页面时分秒与 R132 issued_ms 对照、同一笔血压的网页测量时间与 E 屏对照（允许相差 2 秒）均待现场回报。截图待附。
