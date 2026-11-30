# R131 正式页面立即播报部署回执

日期 2026-11-30，以下均为北京时间。

## 部署依据

- 代码提交 `25d13760144281aa7992642139228e906cf2ef98`。
- 卡片采用 `cd6b898` 中的版本，SHA-256 为 `6e0824c3ea3db82034b36a09427acaf5cdca186202e2eedca0b6bfc8ba52312c`。
- 部署前页面指向 `web-20261112-03`，后端运行 `r130-7896c34`。

## 后端 PASS

从固定提交执行 git archive，排除 tests。逐成员与 Git blob 按字节核对，12 个文件全部吻合。tar SHA-256 为 `d89bff679a6d7c98a99aa2dce3444265c2f469c1eafca58a328a52b5ca5ce925`。新 release 为 `/opt/medical-monitor-h3/releases/r131-25d1376`。

| 文件（cloud/backend 下） | 对比 R130 | 新 release SHA-256 |
|---|---|---|
| README.md | 一致 | `8b1e96caf76ed21a1b0f1f75a3abd9b96f7d5bec630cce8ac02e9584b8f9f23d` |
| app/__init__.py | 一致 | `7d64c3b5396b2c2b66bbb3c300f4a3bbd91332d7814a4d997cd2fe06da6813d7` |
| app/adapters.py | 一致 | `f873957f9cac8057b9a65b24d439566895b49f968b60acc0533c7bde9eb219f3` |
| app/broadcast.py | 变更 | `44b01256cbe4dcebbf0f18d4009ebb5e0fe52839278aa7aaba5d6ad026b02e87` |
| app/diagnostics.py | 一致 | `acebdd3e2246138812b047dbb9f374e5d5d9105f011e45721aa5cab430602743` |
| app/hub.py | 变更 | `c37a6a312fb6cffbe6b1d33d131856eee8680a4a9d5c8cf4ae8113eb5401c47d` |
| app/main.py | 变更 | `2545324e91d1de5a09e6c5d66575bb860be916170a4f294b3fca497ddfdcbf38` |
| app/models.py | 一致 | `fe739b5d0f2151036f80082a9177ec3a5af87834bfe13cbdd324cf880065a8c9` |
| app/mqtt_adapter.py | 一致 | `c52ec21b4328d436bffdb42566b7a2fd786a603d44acc2f22749c8f94d64ce2d` |
| requirements-dev.txt | 一致 | `d8051f37f45da475d5b993671bf8c0e87d980a5bcd5ca9aa3e7e3ce99079e1d3` |
| requirements.lock | 一致 | `f02b1539d396058ec49bb0ef422853be83dc14407b15f21afa45c49c3e311381` |
| requirements.txt | 一致 | `3e9144dbe9b096e90481f51d944104607b9c7b3fa563e5952b7e65285d332b5e` |

- 保留 main.py 的 CRLF。复用 closeout-a5c6dd5 的 Python 环境，以服务账号导入并构造 create_app()；短控制令牌在 lifespan 初始化时被拒绝。
- 新 env 完整保留旧文件字节，追加的唯一键为 `MONITOR_CONTROL_TOKEN`，沿用原文件属主和 0600 权限。控制令牌由服务器生成，已制作为本机负责人账户可解密的 DPAPI 交付件。
- 备份目录 `/opt/medical-monitor/backups/r131-8ouhd8gq`，含 unit、全部 6 份 drop-in、原 env、原 PID、可独立执行的回退脚本。
- 新增 `96-r131.conf`，WorkingDirectory、ExecStart、EnvironmentFile 均先清空再赋值。daemon-reload 后仅重启 webbackend。
- 15:00:47.070 健康接口返回 ok，MQTT 已连接。公网 WSS 以无令牌首帧取得 broadcast_control=true，错误令牌指令得到 bad_token。

| 进程 | 切换前 PID | 切换后 PID |
|---|---:|---:|
| medical-monitor-h3-webbackend.service | 472427 | 481309 |
| medical-monitor-mqtt.service | 3444 | 3444 |
| nginx.service | 332139 | 332139 |
| medical-monitor-h3-webai.service | 3442 | 3442 |
| mosquitto | 3652 | 3652 |

## 正式页面 PASS

从固定提交运行 npm ci 和 npm run build。Windows 初次检出的入口 HTML 带 CRLF，恢复该源文件的 Git blob 字节并重新构建后，三个产物逐字节满足卡片哈希。

| 文件 | SHA-256 |
|---|---|
| index.html | `72b2288c5208917ef60c65bcf4199d56c9d93f5241df102f02855a8098ef3712` |
| assets/index-_TBLOcYq.js | `69d9cbe418e666e42e949011c86d59edab94d2d7cd089d0388c73995638caa06` |
| assets/index-DxLjsS5m.css | `fd89d08715a76227800ecb42feaeeabc2685f7142cfc1d74383dce238e466312` |

- 15:01:31.485 由 mmpm-control publish-production 发布 `web-20261130-01`。ZIP SHA-256 为 `8f9d9a9f1fc575cd1f34cda93f394cc4522177e902fbc9ef5df3c689724a90f5`。
- 15:02:35.127 从公网用 curl 获取正式路径 `/medical-monitor/` 和其引用的 JS，入口与 `index-_TBLOcYq.js` 的实际响应字节均通过哈希检查。
- 后端回退命令为 `sudo python3 /opt/medical-monitor/backups/r131-8ouhd8gq/rollback.py`。仅撤销本次 96 号 drop-in 并重启 webbackend。
- 前端回退命令为 `sudo /usr/local/sbin/mmpm-control publish-production --rollback web-20261112-03`。本轮未执行回退。

## 现场验证

- 公网 WSS 网关状态 ONLINE（15:02:42.995）。
- 二进制安全 MQTT 录制编号 `r131-20261130T070200Z`；通配订阅 `mpm/v1/GW-C-001/#`，Broker 确认于 15:02:00.955。
- 原件 `/home/mmpm-deploy/r83-capture/r131-20261130T070200Z-gateway.jsonl`，SHA-256 为 `515913333b847066288d9b8096f8d2eb8747854352cdf4dd86e3f551ec2f07f6`。共 1208 条。

| MQTT 签发时刻 | 接收时刻 | 播报类型 | 文本字节 |
|---|---|---|---:|
| 15:04:12.622 | 15:04:12.626 | 主动读数 | 43 |
| 15:04:39.966 | 15:04:39.970 | 主动读数 | 43 |
| 15:05:43.416 | 15:05:43.420 | 主动读数 | 43 |
| 15:05:56.088 | 15:05:56.092 | 主动读数 | 43 |
| 15:06:49.988 | 15:06:49.992 | 规则播报 | 28 |

**现场 PASS。** 负责人报告 4 次成功播报，MQTT 实收 4 帧主动读数，每次成功对应 1 帧。限频验证的两次成功签发相隔 12.672 s，中间再次点击时页面提示需要等待 10 s，期间没有额外的主动帧。另有 1 帧规则播报。5 帧均通过 MPB1 头、版本、TTL 和文本长度检查。服务器交付件与本机 EFS 原件的 SHA-256 一致。

| 操作 | 现场时刻及观察 | 对应主动帧签发时间（北京时间） |
|---|---|---|
| 首次成功 | 15:04:24 播放完毕，负责人听到播报 | 15:04:12.622 |
| 再次成功 | 约 15:04:42，负责人听到播报 | 15:04:39.966 |
| 限频验证，第一次 | 负责人听到体表温度 | 15:05:43.416 |
| 紧接着再次点击 | 页面提示需等 10 s，负责人未逐字抄录；无新增主动帧 | — |
| 等待后点击 | 负责人确认恢复正常播报 | 15:05:56.088 |

现场未记录各次按键的精确秒数，成功回执也未逐字抄录。页面代码中的成功文案为「已播报」，限频文案为「10 秒内只能播一次」。上表毫秒值来自设备播报帧的 issued_ms。最后一次规则播报签发于 15:06:49.988。

后端日志中可核对的主动指令回执：无可用记录。
