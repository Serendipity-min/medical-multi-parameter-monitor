# R132 立即播报审计部署与现场验证回执

2026-11-30。操作与 MQTT 时间使用北京时间；journald 原文保留 UTC 时间戳。

## 后端部署 PASS

- 代码与卡片提交均为 `3b72132b761656bd8142277f3b9a497c58963f59`。卡片 SHA-256 为 6b084107bd9b42b2886fa8aea2432b913b5bcf854fd1bcd44051a091b3270d9b。
- 后端 tar SHA-256 为 498e0b486914a9225cc12ca30ab0439b658fd02bab0140241b82b3a688c68bd7。归档由固定提交生成，排除 tests，逐个校验全部 12 个文件与 Git blob 的字节。
- 现网 R131 全部文件先与 R131 已核清单比较。新 release 为 /opt/medical-monitor-h3/releases/r132-3b72132，与 R131 实际差异如下。

| 文件 | R131 SHA-256 | R132 SHA-256 |
|---|---|---|
| cloud/backend/app/diagnostics.py | acebdd3e2246138812b047dbb9f374e5d5d9105f011e45721aa5cab430602743 | 408fcd354637cb80411eb3f1014c85c513ab2ddff72967049c045341fd6e7fe6 |
| cloud/backend/app/hub.py | c37a6a312fb6cffbe6b1d33d131856eee8680a4a9d5c8cf4ae8113eb5401c47d | 1a2f274ea39bdd41073dd017ea8be4803389bf4be911fc4a47233dc4c36176ae |
| cloud/backend/app/main.py | 2545324e91d1de5a09e6c5d66575bb860be916170a4f294b3fca497ddfdcbf38 | 12c9317ccf46bc44e7aadcc12dd9697c13c751b4aad0f53813f75219f383f06f |

- main.py 保留 CRLF；服务账号在新 release 下导入并构造 create_app() 成功。
- 97-r132.conf 仅覆盖 WorkingDirectory 和 ExecStart。EnvironmentFiles 继续采用 R131 的 backend-r131-25d1376.env，其文件字节在切换前后一致。页面版本仍为 web-20261130-01。
- 15:29:37.268 健康检查为 ok，MQTT 已连接。systemctl show 的 Environment 和运行进程的有效环境均未设置 MONITOR_LOG_DIR，审计从 journald 读取。

| 进程 | 切换前 PID | 切换后 PID |
|---|---:|---:|
| medical-monitor-h3-webbackend.service | 481309 | 489723 |
| medical-monitor-mqtt.service | 3444 | 3444 |
| nginx.service | 332139 | 332139 |
| medical-monitor-h3-webai.service | 3442 | 3442 |
| mosquitto | 3652 | 3652 |

回退命令（本轮未执行）。该脚本核对后删除本轮 97 号 drop-in，执行 daemon-reload 并只重启 webbackend，恢复 R131。

```sh
sudo python3 /opt/medical-monitor/backups/r132-ipclswpk/rollback.py
```

## 现场与日志

负责人确认，正式页面点击「立即播报」后按钮显示「已播报」，网关喇叭出声；输入错误令牌后页面提示令牌无效。按键时刻未由现场单独计时。成功及拒绝的服务端审计时刻分别为北京时间 15:31:05.726、15:31:55.019。

以下为 journald 的 MESSAGE 原文。

```jsonl
{"timestamp":"2026-11-30T07:31:05.726069+00:00","component":"backend","severity":"notice","event":"broadcast_now_ok","issued_ms":1796023865725}
{"timestamp":"2026-11-30T07:31:55.019380+00:00","component":"backend","severity":"warning","event":"broadcast_now_bad_token","rejected":1}
```

| 主动播报审计 issued_ms | 对应 MQTT 帧数 | MQTT 到达（北京时间） | 文本字节 |
|---:|---:|---|---:|
| 1796023865725 | 1 | 15:31:05.729000 | 43 |

通配订阅 mpm/v1/GW-C-001/#，Broker 于 15:29:38.881000 确认。封存于 15:32:35.757000，共 715 条。主动读数帧 1 条，规则播报帧 1 条。核对语音帧的 MPB1 头、版本、TTL、文本长度及 issued_ms。

服务端交付原件：`/home/mmpm-deploy/r83-capture/r132-20261130T072938Z-gateway.jsonl`。本机 EFS 副本与服务端交付件 SHA-256 一致：`6bde28d8bba99dc834df6f4b6b6d7aeda6f853a7b474c1f7e63cc2e69d74fcc2`。

**现场验证 PASS。** 成功审计的 issued_ms 与唯一一帧主动播报完全相同。错误令牌审计记录 rejected=1，未产生额外的主动语音帧。
