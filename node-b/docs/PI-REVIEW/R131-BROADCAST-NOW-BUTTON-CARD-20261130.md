# R131 · 网页“立即播报”按钮

2026-11-30，PI 签发。负责人原话：“网页可以添加一个播报按钮，点击即可实时播报，这样后面排查与展示的时候更方便，不再需要等待某一时间播报。”
**本卡在 R130 部署并复核之后执行，部署需要负责人单独放行**（原话示例见 §4）。

## 1. 功能

- 页面底部软键新增 **“立即播报”**。点击后，云端立即生成一条“当前读数”播报，走现有链路：后端 → `voice/broadcast` → C → 喇叭。网页的“朗读播报”开着时，浏览器也会读出。
- **内容：** 只念快照里 VALID、LIVE、非合成的读数，例如“当前读数：脉率 72 次/分，血氧 98%，体表温度约 30.2 °C，血压 129/76 mmHg。”
  - HR 只在 `MONITOR_BROADCAST_HR=1` 时念（现网关闭，沿用 R65 的决定）；RR 不念。
  - 没有有效读数时念“当前没有有效读数”，可以单独用来测喇叭。
  - 设备文本超过 200 B 时，从最后一项开始去掉。
- **限频：** 10 s 一次，不占用各参数 300 s 的规则限频。网关不在线时不播。
- **权限：**
  - 需要单独的控制令牌 `MONITOR_CONTROL_TOKEN`（≥32 字符，与只读令牌不同）。页面第一次点击时询问，只存在本标签页的 sessionStorage 里。
  - 未配置这个令牌时，后端忽略一切指令，快照也不带 `broadcast_control` 字段，按钮不显示，行为与现网完全相同。
  - 公开查看的访客没有令牌，不能让喇叭发声。
- **通道：**
  - 指令走已建立的监护 WebSocket：`{"action":"broadcast_now","token":…}`，不新增 HTTP 路径，也不改 Nginx。
  - 回执只附在发指令那条连接的一份快照上，字段为 `command_result`，取值 `ok`、`rate_limited`、`bad_token`、`offline`、`disabled`，显示在按钮上 4 s。
- **兼容：** 新页面配旧后端时按钮隐藏；旧页面配新后端，多出的字段被忽略。部署先后顺序不限。

## 2. 代码（`claude/r130-broadcast-expiry`，R130 之后的提交）

- 后端：
  - `broadcast.py`：`readout()`、`BroadcastEngine.announce()`；把 `record()` 从 `emit()` 中拆出来；
  - `hub.py`：`announce()`，快照字段 `broadcast_control`；
  - `main.py`：读取控制令牌，令牌不足 32 字符就拒绝启动；在 `receiver()` 中处理指令。
- 网页：
  - `types.ts`、`model/broadcast.ts`（回执文案）；
  - `transport/monitorSocket.ts`（`send()`）；
  - `ui/monitorView.ts`（按钮）、`ui/broadcastBar.ts`（点击和回执）、`app.ts`。
- **测试：**
  - 后端全套 116 passed、6 skipped；五板档 73 passed。新增内容：
    - 读数文本（只取有效值、HR 开关、200 B 上限、无读数）；
    - 10 s 限频，且不影响 TEMP 的规则播报；
    - WebSocket 指令：未配置时忽略；错误令牌返回 `bad_token`；无网关时返回 `offline`；非 JSON 不回执；
    - 短令牌拒绝启动。
  - 网页 `npm test` 29/29，`npm run build` 通过。

## 3. 部署

**后端（Codex，管理员权限；方法同 R130）：**
1. 在服务器上生成随机控制令牌（≥32 字符）。只交给负责人本人，不写入仓库、回执、截图或聊天。
2. 把现网 `backend.env` **复制**为新文件，只追加 `MONITOR_CONTROL_TOKEN`，属主和权限与原文件相同。回执只写键名。
3. 新建 release `r131-<短SHA>`。只有 `broadcast.py`、`hub.py`、`main.py` 与 R130 release 不同。
4. 新建 drop-in `96-r131.conf`：清空后重写 `WorkingDirectory`、`ExecStart`，加 `EnvironmentFile=`，指向新 env 文件，并写明是叠加还是先清空。只重启 webbackend。
5. 检查：
   - 健康 ok；
   - 无令牌连接 WSS，快照里 `broadcast_control` 为 true；
   - 用错误令牌发指令，回执为 `bad_token`；
   - Mosquitto、Nginx、webai 的 PID 不变。
6. 回退：删除 `96-r131.conf`，`daemon-reload`，重启 webbackend，回到 R130。

**页面（PI 用 `mmpm-control publish-production`，须放行）：**
- 从同一提交执行 `npm ci && npm run build`，打 zip，版本名 `web-20261130-01`。
- 回执写 zip 的 SHA-256，并用 curl 核对正式页面加载的 js 文件名。
- 回退：重新发布 `web-20261112-03`。

## 4. 放行与验证

- 放行原话示例：“放行 R131：部署立即播报（后端与页面）”。
- **现场验证**（C 在线；负责人持有控制令牌）：
  1. 点“立即播报”，按钮显示“已播报”。喇叭应在几秒内读出当前读数，记下听到的时刻。
  2. 10 s 内再点一次，按钮显示“10 秒内只能播一次”。
  3. Codex 用二进制安全录制器通配订阅，`voice/broadcast` 每次成功点击收到 1 帧。

**怎么判：**

| `voice/broadcast` 有帧 | 喇叭 | 结论 |
|---|---|---|
| 有 | 响 | R131 PASS，语音链路正常 |
| 有 | 不响 | 问题在 C 的校验或 TTS/喇叭 → 实机排查（被动监听 C 的 TTS 串口另行放行） |
| 无 | — | 查后端日志里 `broadcast_now result=` 和 `MONITOR_BROADCAST_DEVICE` |
