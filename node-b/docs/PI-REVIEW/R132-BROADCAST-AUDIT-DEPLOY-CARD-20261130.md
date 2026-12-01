# R132 · 立即播报指令审计与成功回执修正

2026-11-30，PI 签发。负责人原话：“三项都做，先补日志审计”。这句话即为本卡的部署放行。由 Codex 部署，方法同 R131。

## 1. 改了什么（与 R131 线上版相比，只改后端三个文件）

1. **审计日志**（`diagnostics.py`、`main.py`）：
   - 每条“立即播报”指令写一条事件，事件名为 `broadcast_now_ok`、`_rate_limited`、`_bad_token`、`_offline` 或 `_disabled`；
   - 成功时附 `issued_ms`，可与 `voice/broadcast` 帧逐条对账；`bad_token` 记为 warning，其余记为 notice；
   - 走现有的 `EventLog`，与 MQTT 事件同一个文件：journald，以及 `MONITOR_LOG_DIR` 下的 `backend.jsonl`，按 5 MB × 7 份轮转；
   - 按 `EventLog` 原有白名单，不记令牌、地址、文本。
   - **防刷（安全审查意见）：** 开放公开查看时，任何人都能发送错误令牌。
     - `bad_token` 全局 10 s 最多记一条，字段 `rejected` 是自上一条以来的累计次数，避免刷掉 MQTT 与 Broker 事件；
     - 同一连接第 4 次发错令牌时，后端断开该连接。
     - 其余结果只有持有正确令牌才能触发，而且受 10 s 播报限频约束。
   - 原来写到 `medical-monitor` 日志器的那两行没有配置处理器，从来没有输出过，已删除。
2. **成功回执被挤掉的缺陷**（`hub.py`、`main.py`）：
   - 原因：R131 播报成功时，后端先推一份快照，占满了发指令连接的单槽队列，随后附带回执的快照放不进去，被丢弃。
   - 后果：页面收不到“已播报”。R131 现场只记录到了限频提示，没有记录到成功文案，与此一致。
   - 修正：成功时不提前推送；回执到达时如果队列已满，就替换掉排队的旧快照。波形批次模式不丢批次，队列满时只放弃这次回执。
3. **测试：** 后端全套 117 passed、6 skipped；五板档（five_node + broadcast + operations）85 passed。WebSocket 指令用例新增：
   - 网关在线时成功，收到 `ok`；
   - 审计依次为 bad_token（warning）、offline、ok，ok 那条带 `issued_ms`，日志里不含令牌。
   - 这个用例在 R131 代码上会失败（收不到 `ok` 回执）；
   - 防刷：两条连接各发 3 次、第三条连接发第 4 次即被断开，10 s 内审计只有 1 行。

## 2. 部署（Codex）

- 代码部署提交：见推送本卡的提交（回执写完整 SHA）。新建 release `r132-<短SHA>`。与 `r131-25d1376` 相比，只能有 `diagnostics.py`、`hub.py`、`main.py` 不同；`main.py` 保持 CRLF。
- 新建 `97-r132.conf`：只换 `WorkingDirectory` 和 `ExecStart`，`EnvironmentFile` 沿用 R131 的新 env，不新建、不修改 env。只重启 webbackend。
- 检查：
  - 健康接口 ok；
  - `systemctl show` 记下 `MONITOR_LOG_DIR` 的实际值（未设置也照实写，这时审计只进 journald）；
  - Mosquitto、Nginx、webai 的 PID 不变。
- 回退：删除 `97-r132.conf`，`daemon-reload`，重启 webbackend，回到 R131。
- 页面不变，仍为 `web-20261130-01`。

## 3. 验证

1. 负责人点一次“立即播报”：页面按钮应显示 **“已播报”**，喇叭读出。
2. 输入一次错误令牌：按钮显示“控制令牌无效”。
3. 在 `backend.jsonl`（或 journald）中找到对应的 `broadcast_now_ok`（带 `issued_ms`）和 `broadcast_now_bad_token`（带 `rejected`）两条。`issued_ms` 应等于 MQTT 录制里那一帧的 `issued_ms`。
4. 回执给出这两条审计行的原文（里面没有敏感字段），以及页面上的文案是否看到。
