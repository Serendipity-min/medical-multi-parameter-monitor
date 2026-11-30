# R130 后端部署与现场验证回执｜2026-11-30

时间为北京时间。现场报时按原精度记录，协议字段 issued_ms 保留毫秒整数。

## 源码与发布包

固定部署提交 `7896c34aaf947d59b2a9224ec86b670441dfaf66`。未压缩 tar 61,440 B，SHA-256 `ca2127e6d77d6e9e106ed562de962ce3c907c2492afae5e19efc096aa7f8f1e8`。用 git archive 只归档 cloud/backend，同时排除 tests。包内每个文件逐字节核对对应 Git blob，解包后在服务器独立复算 SHA-256。

| 文件（cloud/backend 下） | Git blob OID | R130 文件 SHA-256 | 与现网旧 release 对比 |
|---|---|---|---|
| README.md | `e754d8d25840fb15027f47f2881e8c6e05a771ff` | `8b1e96caf76ed21a1b0f1f75a3abd9b96f7d5bec630cce8ac02e9584b8f9f23d` | 相同 |
| app/__init__.py | `115b897d6d3427447078ada7fe8a22c32923417d` | `7d64c3b5396b2c2b66bbb3c300f4a3bbd91332d7814a4d997cd2fe06da6813d7` | 相同 |
| app/adapters.py | `88ac392cc19191dd7c439b150664041c6abd6343` | `f873957f9cac8057b9a65b24d439566895b49f968b60acc0533c7bde9eb219f3` | 相同 |
| app/broadcast.py | `47d47686d63ff64a97274c0a196ecef21f931193` | `a164fa3b4942e109760d78870328a48b2a95c642a3f7c74e5ea4c738823c3bcf` | 有差异，旧 SHA-256 为 `01d7aab2842a28dbb771ba84e650e6dff1a5f1f0434f8247636c0cfd922d1e9b` |
| app/diagnostics.py | `01e8828c2be8dd47e7406e6638d7761314ee9b52` | `acebdd3e2246138812b047dbb9f374e5d5d9105f011e45721aa5cab430602743` | 相同 |
| app/hub.py | `181e19ea3585774fde30ccef445752cbfa0290eb` | `78804baa50394de1e332bc27ef04a4967ddba22ad3d9aa63d3936576f40be5eb` | 有差异，旧 SHA-256 为 `ec4f9419c64156361b715c9f4c949c1b448fae217c1f7b23416c3bf304921a1a` |
| app/main.py | `e8473dbec327e44b58e2cf4889f1e656b6190675` | `8e528f5bfad9d9b1cc3c0fe3d6d0e559086e1cc6be388cdff0893427b6b0e426` | 相同 |
| app/models.py | `c3d7ed0b9983311dd6ea90393b1270dffc23fd82` | `fe739b5d0f2151036f80082a9177ec3a5af87834bfe13cbdd324cf880065a8c9` | 相同 |
| app/mqtt_adapter.py | `36f94f119d8879731e704c795721c6d582afe966` | `c52ec21b4328d436bffdb42566b7a2fd786a603d44acc2f22749c8f94d64ce2d` | 相同 |
| requirements-dev.txt | `9b5d281548b0dc851954a3a325ddcd1346aad576` | `d8051f37f45da475d5b993671bf8c0e87d980a5bcd5ca9aa3e7e3ce99079e1d3` | 相同 |
| requirements.lock | `9b28333ed2bc9a2daf812816a3c95ba0ab63c497` | `f02b1539d396058ec49bb0ef422853be83dc14407b15f21afa45c49c3e311381` | 相同 |
| requirements.txt | `c6a675e9a78c92ec9352389e85741ee5230216a3` | `3e9144dbe9b096e90481f51d944104607b9c7b3fa563e5952b7e65285d332b5e` | 相同 |

## §2 部署检查

| 步骤 | 结果 | 实测证据 |
|---|---|---|
| 1 源码和 tar | PASS | 12 个普通文件，无 tests。归档集合和字节均与固定提交一致。 |
| 2 新 release | PASS | `/opt/medical-monitor-h3/releases/r130-7896c34` 与 `closeout-a5c6dd5` 的后端文件逐一对比，只有 app/broadcast.py 和 app/hub.py 不同。 |
| 3 环境 | PASS | 复用 environments/closeout-a5c6dd5/bin/python。 |
| 4 导入预检 | PASS | 14:31:06.776，medical-ai 使用现网 backend.env，由新目录导入 app.main:create_app 并成功构造应用。 |
| 5 备份与回退准备 | PASS | 14:31:43.498，unit、五份原有 drop-in、backend.env 共 7 个文件逐字节备份并核对，另存原 MainPID。rollback.py 语法检查通过。 |
| 6 切换 | PASS | 14:32:03.518–14:32:05.454，新建 95-r130.conf，清空 ExecStart 后指定新 WorkingDirectory 及与 90 号相同的启动命令；daemon-reload 后仅重启 webbackend。 |
| 7 运行与旁路检查 | PASS | /health 返回 ok、mqtt_connected=true；systemctl 生效的 EnvironmentFiles 指向原 backend.env，运行进程中 MONITOR_BROADCAST=1、MONITOR_BROADCAST_DEVICE=1、MONITOR_BROADCAST_HR 未设。原配置文件 SHA 全部复核。 |
| 8 回退执行 | NOT_RUN | 部署核对通过，快照和下行帧均出现，负责人确认三次均听到，未触发回退。 |

运行源码核对以新 MainPID 的 /proc 工作目录及启动参数定位，使用相同账号、解释器、进程环境和工作目录复验实际导入路径，再从 /proc/<PID>/cwd/app 下复算两文件 SHA-256，与上表一致。

| 进程 | 切换前 PID | 切换后 PID |
|---|---:|---:|
| medical-monitor-h3-webbackend.service | 3443 | 472427 |
| medical-monitor-mqtt.service | 3444 | 3444 |
| nginx.service | 332139 | 332139 |
| medical-monitor-h3-webai.service | 3442 | 3442 |
| mosquitto | 3652 | 3652 |

受限备份目录 `/opt/medical-monitor/backups/r130-xfi7a26i`。回退脚本校验新增 drop-in 的身份后移除它，仅重启 webbackend，再验证原工作目录和 MQTT 健康。

```sh
sudo -n python3 /opt/medical-monitor/backups/r130-xfi7a26i/rollback.py
```

## §3 现场验证

现场负责人报 14:35 上电（分钟精度）。网关首条 MQTT ONLINE 为 14:35:05.711，WSS 首次观察 ONLINE 为 14:35:06.056。负责人在喇叭旁；MQTT 实收 D 的有效 TEMP 821 条；A 的无效血氧、无效脉率各 822 条。

录制编号 `r130-20261130T063247Z`。R127 二进制安全记录器订阅 `mpm/v1/GW-C-001/#`，SUBACK 为 14:33:48.443，计划终点 14:48:48.443，封存 14:48:48.462。共 3,296 行、843,455 B，服务器工作原件、受限交付件和本地 EFS 的 SHA-256 均为 `66c5910484355ae57170e760de010ed5e99fa5189f25f55ad3b28ac8bdd47696`。

WSS 共 934 份快照、0 条连接错误记录；录制文件 SHA-256 `8a883d2e4a19d3ee9978038b67ec890de075208e7bcb511808708fba43751cd7`。共观察到 3 条不同的 TEMP 快照播报，MQTT 实收 voice/broadcast 3 帧，其中体表温度 3 帧。

| 序号 | WSS 快照播报 ts（北京时间） | MQTT issued_ms | MQTT 收到（北京时间） | 文本 UTF-8 字节 / 字符 | 喇叭旁现场记录 |
|---:|---|---:|---|---:|---|
| 1 | 14:36:09.092 | 1796020569092 | 14:36:09.095 | 28 / 12 | 已听到体温播报，未逐条记秒或原话 |
| 2 | 14:41:11.079 | 1796020871079 | 14:41:11.082 | 28 / 12 | 已听到体温播报，未逐条记秒或原话 |
| 3 | 14:46:11.082 | 1796021171082 | 14:46:11.085 | 28 / 12 | 已听到体温播报，未逐条记秒或原话 |

由网关首条 ONLINE 到第一条 TEMP 签发 63.381 s。相邻签发间隔（秒）：301.987、300.003。

现场负责人确认三次均听到详细体温播报，相隔约 5 分钟；没有逐条记录听到的时刻或原话。服务器签发时刻只用于 WSS 和 MQTT 对账。§3 符合“快照有播报、有 MPB1 帧、喇叭响”的现场判据。

14:49:47.341 再查，health 为 ok、MQTT 已连接，五项 PID 与切换后表格一致。MQTT 原件交付至 `/home/mmpm-deploy/r83-capture/r130-20261130T063247Z-gateway.jsonl`。

R130 最终结论交 PI 复核。
