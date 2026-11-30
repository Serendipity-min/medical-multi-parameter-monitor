# R130 · 播报窗口过期规则修正与后端部署卡

2026-11-30，PI 签发。负责人原话：“先做方向A，同意部署到云端，如果无法找到，我们再做实机排查。” PI 的 `mmpm-deploy` 账号不能写 `/opt/medical-monitor-h3` 和 systemd（R66），所以由 Codex 用管理员权限执行。**执行后交回执，PI 复核后判定 PASS。**

## 0. 问题与证据

- **现象（R129 现场）：** D 在线、TEMP 读数正常，但一条体温播报都没有。PI 的 WSS 看到 TEMP 每 8–20 s 变成 STALE 约 1 s。
- **实录（`codex/r129-temp-triage@f5f0ea1`，15 分钟）：**
  - D 的 TEMP 收到 685 条（应约 900）；相邻时间戳差为 0 s 87 次、1 s 407 次、2 s 116 次、3 s 38 次、4 s 32 次、5 s 4 次；
  - 到达时龄最大 2.588 s；
  - 按 5 s 门槛，最近一条 TEMP 有 69 次超时，最长连续新鲜区间只有 42.9 s。
- **原因（代码）：** `broadcast.py` 有两处会清空所有参数的窗口：
  - `expire_windows()`：任一窗口超过 5 s，清空全部；
  - `ingest()`：收到任一 STALE/OFFLINE 或超龄标量，清空全部。
  - A 的 SpO₂/PR 即使无效也每秒到达一次，每次都会触发这项检查。TEMP 只要偶尔超 5 s，计时就归零，60 s 永远攒不满。
  - 同一机制也会清掉 SpO₂/PR 的窗口。这两项要 60 s 中位数加 120 s 持续，D 在线时很可能同样触发不了（据代码推断，未实测）。
- **历史：** “数据过期时清空所有窗口”是 R54 卡的设计门禁。R65 时 TEMP 30 分钟 1,779/1,779 全部有效，这条规则从未被触发过。

## 1. 修改（`claude/r130-broadcast-expiry`，基于 main `bf9df58`）

改 `cloud/backend/app/broadcast.py` 和 `cloud/backend/app/hub.py`：
1. **按参数过期：** 某参数超龄、STALE、OFFLINE 或 INVALID，只删除该参数自己的窗口。网关掉线、换会话、Broker 断开仍由 `sync_gateway` 清空全部，这一点不变。
2. **TEMP 新鲜门槛 10 s**（其余标量仍为 5 s）。依据：实录时间戳差最大 5 s，加到达时龄约 2.6 s，最老约 7.6 s；10 s 留出余量。超过 10 s 没有新的 TEMP，仍然重新计时。
3. **节点掉线只清该节点的窗口**（`hub.py`）：原来任一节点状态不是 ONLINE 时，只要它有窗口，就清空全部窗口；现在只删除该节点自己参数的窗口。
4. 60 s 准备、300 s 限频、NIBP 规则、播报文本、MPB1 编码、下发主题都不变。

**不改的部分：**
- `hub.py` 快照的 5 s 新鲜期不变，网页上 TEMP 仍会偶尔闪 “--”。是否放宽另行决定。
- D 只发约 80% 帧的根因（R128，L-17）另案处理。

**测试**（项目 venv，`MONITOR_TESTING=1`）：
- 后端全套 111 passed、6 skipped；五板档 `test_five_node.py` + `test_broadcast.py` 68 passed。
- 新增和改写的用例：
  - `test_expired_scalar_clears_only_its_own_window_and_invalid_temp_breaks_continuity`：SpO₂ 停发不再拖累 TEMP；
  - `test_temp_survives_r129_timestamp_gaps_and_unrelated_invalid_scalars`：按 R129 节律（时间戳差 0–5 s、到达晚 2 s、PR 每秒一条 INVALID），TEMP 在首条到达后 60 s 播出；
  - `test_temp_gap_of_ten_seconds_restarts_the_minute`：TEMP 断 10 s 后重新计时；
  - `test_offline_node_clears_only_its_own_windows`：温度节点掉线后，SpO₂ 仍在 180 s 播出。
- 用旧代码跑第 1、2、4 条用例，都失败；用新代码都通过。

## 2. 部署（只动后端服务）

**禁止：** 改 ACL；重启或 SIGHUP Broker；改 Nginx；动 WebAI；发布网页；改原有 release、环境、env 或 drop-in（只新建）；回执中写出令牌或口令原文。

1. **源码身份：** 取本卡所在提交（回执写完整 SHA）。执行 `git archive <SHA> cloud/backend`，去掉 `cloud/backend/tests`，做成未压缩 tar。回执写 tar 的 SHA-256，并逐成员与 Git blob 核对。
2. **Release：** 新建 `releases/r130-<短SHA>/`，解包后逐文件重算 SHA。只有 `cloud/backend/app/broadcast.py`、`hub.py` 与现网 `closeout-a5c6dd5` 不同，其余文件必须逐字节相同，回执列出对比结果。
3. **环境：** 沿用 `environments/closeout-a5c6dd5`，依赖不变，不新建 venv。
4. **切换前检查：** 用该环境、以服务账号身份导入新 release 的 `app.main:create_app`，加载现网 `backend.env` 不报错。失败即停止。
5. **备份：** 备份到 `/opt/medical-monitor/backups/r130-<随机>/`，内容为 webbackend 的 unit、全部 drop-in、env 和切换前 MainPID。写 `rollback.py`，先做语法检查。
6. **切换：** 新增 drop-in `95-r130.conf`。先写空的 `ExecStart=`，再写新的 `WorkingDirectory`（新 release 的 `cloud/backend`）和 `ExecStart`（参数与 90 号相同：`<closeout 环境 python> -m uvicorn app.main:app --host 127.0.0.1 --port 18785 --no-access-log`）。执行 `daemon-reload`，**只重启 webbackend**。
7. **切换后检查：**
   - `systemctl show`：`MONITOR_BROADCAST=1`、`MONITOR_BROADCAST_DEVICE=1`、HR 键未设；
   - 健康接口返回 ok，MQTT 已连接；
   - 进程实际加载的 `broadcast.py`、`hub.py` 的 SHA-256 等于 Git blob；
   - Mosquitto、Nginx、webai 的 PID 切换前后不变。
8. **回退：** 任一检查失败，删除 `95-r130.conf`，`daemon-reload`，只重启 webbackend，即回到 `closeout-a5c6dd5`。回执写明是否触发回退。

## 3. 现场验证（部署通过后；负责人在场）

1. 负责人上电 GT、A、C、D；B、E 可选。D 的探头测室温即可。A 的指夹不戴人，用来检验“A 无效数据不再拖累 TEMP”。
2. Codex 开 R129 用过的二进制安全录制器，通配订阅 `mpm/v1/GW-C-001/#`，录 15 分钟。负责人在喇叭旁听。
3. **期望：** 网关上线后约 60–70 s 出现第一条体温播报，之后每 300 s 一条，15 分钟内 3 条左右。
4. **记录：**
   - 每条体温播报 WSS 快照的 `ts`；
   - `voice/broadcast` 实收帧的 `issued_ms` 和文本长度；
   - 负责人听到的时刻和内容（“未听到”也照实记）。

**怎么判：**

| 快照有播报 | `voice/broadcast` 有帧 | 喇叭 | 结论 |
|---|---|---|---|
| 有 | 有 | 响 | R130 PASS，语音链路正常 |
| 有 | 有 | 不响 | 后端已修好，问题在 C 的校验或 TTS/喇叭，转实机排查（被动监听 C 的 TTS 串口需另行放行） |
| 有 | 无 | — | 后端下发开关或发布环节有问题，查 `MONITOR_BROADCAST_DEVICE` 和后端日志 |
| 无 | — | — | 修正未生效，回退并交回 PI |

## 4. 回执（`R130-…-RECEIPT-…md`）

- 源码 SHA、tar SHA、成员核对；
- release 与现网的逐文件对比；
- §2 每一项的 PASS/FAIL/NOT_RUN；
- PID 表；备份路径和回退命令；
- §3 的录制 SHA、播报时刻表和听到与否；
- 时间用北京时间。

不写令牌、口令、真实 IP。
