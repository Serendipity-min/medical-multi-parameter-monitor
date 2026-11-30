# R133 A 板北京时间校时写入回执

日期 2026-11-30，现场时刻使用北京时间。卡片与固件源提交为 `b1c8e52883a5b2b9d43bf60989a27fe7af7c5a5c`。

## 写入与启动 PASS

负责人指定通过 J-Link 刷写 A 板北京时间；现场确认 A 已上电、无人接触、GT 和 C 在线。

- 单次 J-Link 会话从 16:07:59.479 至 16:08:57.470；实板身份、保护状态和现装整片与已验证归档一致。
- 现装复现镜像为 33,444 B，SHA-256 为 `b20bfdb877aa89576ee12abaabeb8b9b8ef425135b6061392475096bb2fbe5d0`。实测写前整片 SHA-256 为 `47cde6b842ac3bb92f8e4771f62387fa4c316a8b8338920acd21afcab5726d1a`。
- R133 应用为 34,688 B，SHA-256 为 `20c707c0df5602a41fcc25b9b59c4e01cd3d20624191ca052bdadcaa2ffc2134`。写入 sector 0–2（0x08000000 至 0x0800BFFF）。
- 实测写后 1 MiB SHA-256 为 `a246a8d7f6ef6e6aa7a410c6a6589410cb20420c71013f84a9ba52de29f2f4da`，与离线预期逐字节相同。sector 3 至片末字节、保护选项与身份核对一致。
- 启动向量及运行态检查通过，看门狗调试冻结设置已恢复。J-Link 会话已关闭，Halt、BeginDownload、WriteMem、EndDownload、Reset、Go 各 1 次。

## 联机与屏显观察

五板版本以 MP_FIVE_NODE_A 编译。A 的 main.c 跳过血压子系统的 app_init() 和 app_loop()，注册血氧屏；血压屏的发送回调未注册时直接返回。bp_clock_set_net() 同时更新软时钟并调用 spo2_rtc_set() 写血氧屏。卡片列出的两页需按实物可见情况记录，E 板血压屏独立验收。

公网 WSS 于 16:09:31.592 显示网关 ONLINE、NODE-A ONLINE。

现场屏显、与手机的秒差和手动改时后的周期回校尚待回报。
