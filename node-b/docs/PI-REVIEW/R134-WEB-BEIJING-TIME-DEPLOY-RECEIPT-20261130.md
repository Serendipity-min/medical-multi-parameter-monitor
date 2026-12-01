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

## 现场验收

| 项目 | 结果 | 依据 |
|---|---|---|
| 页面顶栏时钟 | PASS（负责人现场判定） | 顶栏为 16:41:13、11/30 周一，Windows 任务栏为 16:41、2026/11/30，两者在任务栏显示的分钟精度上一致。截图未显示系统时区设置或手机读数。 |
| 主动播报时间 | PASS | 页面播报条显示 16:41:11，按钮显示“已播报”。R132 成功审计的 issued_ms 为 1796028071005，换算为北京时间 2026-11-30 16:41:11.005，与页面显示到秒一致。 |
| NIBP 与 E 屏测量时间 | 未验证 | 截图中 NIBP 显示“本次会话暂无测量”，没有可与 E 屏配对的测量时刻。 |

以下两处为同一张现场截图的原像素裁片。原图已留存于受限目录，SHA-256 为 `1ad125581cc669d50dbe0a960bc46bcaa38d05a1a04ff5dd177d93f356edafdf`。

![页面顶栏和播报条](R134-EVIDENCE-20261130/164113-header.png)

![同屏 Windows 日期和时间](R134-EVIDENCE-20261130/164113-windows-clock.png)
