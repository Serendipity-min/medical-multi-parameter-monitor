# MMPM 项目知识库（给 Claude 的交接文档）

> 2026-12-02 编写，覆盖到 R136。目的：新会话读完本文，就能掌握项目约 95% 的内容，不必从头读手册。
> 本文随仓库入库（分支 `claude/r136-project-book-revision`）。凭据、IP、SSID、UID、真人原始数据一律不写进来。
> 本文与仓库冲突时以仓库为准。细节出处写成“手册 0x §y”，指 `docs/handbook/0x-*.md`。

## 目录

1. 现状与正在做的事
2. 人、角色与工作方式
3. 规则速记（AGENTS + 负责人偏好）
4. 本机环境与路径
5. 系统总览
6. 硬件与接线
7. 节点 A / D / E
8. 节点 B：采集与算法
9. CANopen
10. 网关 C
11. 云端与网页
12. 构建、烧录、回滚
13. 测试与验收
14. 问题档案摘要
15. 设计决策摘要
16. 时间线
17. 仓库地图与文档索引
18. 项目书（对外交付物）

---

## 1. 现状与正在做的事

- **项目已结项冻结**：main = `26a5329`，冻结标签 `closeout/20261201`，远端只剩 main。其余 43 个分支打了 `archive/20261201/*` 标签后删除；更早的归档是 `archive/20261112/*`。
- **验收**：2026-11-27 通过，附已接受的限制。验收报告 `docs/acceptance/ACCEPTANCE-REPORT.md` §9 **待负责人签认**。
- **本地工作区**：
  - `gateway/` 下有 361 个文件显示为已删除。这是负责人要求保持的状态，不要动；GitHub 上完整。看源码用 `git show HEAD:gateway/...`。
  - 未入库的本地文件：`PROGRESS.md`、`picture/`（现场照片、PDF 副本）、`node-b/Pi-review/`、`出口机 SSH（隧道）/`（内容看起来是 gateway 代码副本，用途未确认）、工程师意见 `新建 RTF 格式.rtf`、充电器照片 `3a114b96…jpg`，以及本文和 `CLAUDE.md`。
- **R136（2026-12-02）：按工程师意见修订项目书，已完成，PI 审计 PASS。**
  - 执行卡 `node-b/docs/PI-REVIEW/R136-PROJECT-BOOK-REVISION-CARD-20261202.md`；回执 `R136-PROJECT-BOOK-REVISION-RECEIPT-20261202.md` 在 Codex 分支上。
  - Codex 分支 `codex/project-book-engineer-review-20261202` @ `5659cb1`，共四个提交，未合并入 main。修订 2 把五个模块小标题正式化为：功能概述 / 接口与配置 / 数据来源 / 传输链路 / 数据去向。
  - 新 PDF 53 页（原 65 页），SHA `6845fb6f…`；本机副本 `picture/五板多参数监护仪项目书-R136修订版.pdf`。框图由 20 张减为 9 张；10 个 ADS 寄存器都附手册出处和红框截图（`build/pdf/img/datasheet/`）；每个模块按五个问题组织；新增技术栈表。
  - 供电写法（负责人确认）：血氧模块和开发板 J5 用 YL-1210；GY-614 用板上 3.3 V；HKB-08B+ 写“由厂家提供的充电器供电”；四屏用板上 5 V。
  - 更正：SY8120 在开发板 U14，ADS 模块内是 ADP150。手册 01 的同一错误由 R137 更正：分支 `codex/handbook-sy8120-fix-20261202` @ `767b20f`，未合并。附录 C 第 4 条因此改了一句，其余部分不变。
  - 合并入 main 需负责人另行授权。
- **Codex 调度方式**：Claude 经 SSH 登上算力机 `vps-20261127`，以 claudedev 用户运行 `codex exec`，在独立工作区 `~/workspaces/mmpm-r136` 执行。Codex 交 bundle，Claude 审计后推送。
- **遗留（不阻塞）**：
  - D 定时帧缺失约 20%（OPEN）；
  - B 镜像仅凭仓库不能复现；
  - PUBACK 停滞源头 UNKNOWN；
  - 断网后 SNTP 慢（已接受）；
  - 24 h 长测 NOT_RUN；
  - 可选：在后端设 `MONITOR_LOG_DIR`（需单独放行）。

## 2. 人、角色与工作方式

| 谁 | 角色 |
|---|---|
| 负责人（用户） | 中文交流，决定一切授权；GitHub 账号 Serendipity-min |
| Claude（我） | PI / 技术负责人 / 审查员：写卡、做离线分析、复核回执、写文档。本机是 VPS，**不能碰实板** |
| Codex CLI（算力机，Windows） | 执行方：Keil 构建、J-Link 刷写、现场录制、云端部署、本次项目书修订。从卡片读任务，在 `codex/rNNN-*` 分支交回执 |
| 工程师 | 外部审阅人，对项目书和算法提意见（例如 R129 想做厂家例程对比、R136 的四条意见） |
| ChatGPT | 11-13 做过一次仓库整理（PR #9/#20）和原因检索（R97） |
| 志愿者 | 甲、乙、丙（最好结果）、丁。真实身份不入库 |

**卡片流程**：
1. Claude 写卡 `node-b/docs/PI-REVIEW/Rnnn-*-CARD-*.md`。卡头写日期、签发、负责人原话；正文是改法、判据（预注册）和停止条件，最后写回执要求。
2. Codex 执行后交 `*-RECEIPT-*`。
3. Claude 写 `Rnnn-PI-REVIEW-*`。

现场动作要有负责人的**放行原话**，例如“放行 R125 写入”“放行 R125 真人，志愿者丙”“同意 R125 回退一次”。

**本轮起的分工**：负责人要求项目书修改全部交给 Codex，Claude 只下指令和审计，意见没提到的部分不改。

## 3. 规则速记

- **授权**（AGENTS.md）：
  - 离线读、改、测、本地提交可以自主做。
  - 以下每项都要单独放行：刷写、sector3、选项字节、ESP 固件、解除保护、共享云配置、ACL、服务、防火墙、真实 B5START 和每一次回滚。
  - 不擅自合并、建 PR、删分支或标签、跑 Security Gate。
  - 推送和建 PR 要当次授权；main 已冻结，新改动从 main 开分支走 PR。
- **STOP_TARGET**：遇到 HALT、停在 ROM、状态未知、异常复位、身份或 Flash 漂移、电气异常时，停止写入，保存原件，不自动复位、Go、重刷，不强设 PC/MSP/VTOR。要 Go 一次，需要 `DEBUG_RESUME_ONCE` 批准。
- **状态词**：PASS / FAIL / NOT_PASS（已接受）/ NOT_EVALUATED / NOT_RUN / UNKNOWN / BLOCKED / OPEN。
- **不能混为一谈**：HALT≠ROM；模拟器≠人体；SEND OK≠服务器收到；PUBACK≠端到端收到；MOCK 不得冒充 LIVE；源码核对≠实板验收。
- **验证方法**：先写判据和脚本，再采集（预注册）。次要分析不改判定。写错了要显式更正，原文划线保留。
- **对外文档用语**（项目书、方案、报告）：
  - 用功能名称（血氧节点、心电呼吸节点、网关、体温节点、血压节点），不用 A–E 代号；
  - 不写 Rxx/P-xx、手册引用、“依据：Rxx”行、“待补/未记录”；
  - 购买链接只保留 id/skuId；封面只放文字；
  - R136 起允许写数据手册出处（文档名、节、页）。
- **内部文档**（卡片、手册）照常用 A–E 和 Rxx。手册的语气中性、口语化。
- **换行陷阱**：`cloud/backend/app/main.py` 和 A 侧（node-a）的许多文件是 **CRLF**，编辑前先查。Python 读写或子代理改写曾两次把它们改成 LF。
- **AGENTS 的小问题记录**：写进被忽略的 `node-b/build/b5-autonomy-journal-private.md`，每个子阶段最多正常 push 一次。
- **答复风格**：负责人喜欢简洁、直接给结论，列出缺什么资料，不要反复确认。

## 4. 本机环境与路径

| 项 | 位置 |
|---|---|
| 主仓库 | `~/workspaces/medical-multi-parameter-monitor`（main） |
| 旧工作树 | `~/workspaces/mmpm-review`（分支 `claude/project-review-v1`，状态停在 11 月中，里面的 CLAUDE.md 已过时；它的 `.venv` 仍在用） |
| 分析用 Python | `/home/claudedev/workspaces/mmpm-review/.venv/bin/python3 -s -E`（有 numpy；跑 r98 脚本不要加 `-I`，否则同目录模块导入失败） |
| Node | `~/.local/bin`，Node 22 / npm 10 |
| ARM 工具链 | `mmpm-review/node-b/build/preflight-pi-2ef8a824/arm-gnu-toolchain-14.2.rel1-…/bin`（14.2.1；系统自带 13.2.1 编出的结果不可比） |
| 本机技能 | `~/.claude/skills/`：`mmpm-rebuild-verify`（复现 C 镜像，命令是旧的 F-P115 开关，WP-AZ 的开关见 §10）、`handoff`（写 PROGRESS.md） |
| 私有笔记 | `~/workspaces/mmpm-private-notes/`：11 号面试手册（不入库）、厂家对照的早期副本 |
| 受限录制 | `mmpm-review/node-b/build/r83-capture/`（真人数据，不入库） |
| 复习网站 | serendipituwpt.art/embedded-c/，命令 `embedded-c`，说明在 `~/workspaces/embedded-c-site/CLAUDE.md`；发布要负责人明确要求 |
| PDF 构建 | 本机有 `/usr/bin/google-chrome`；流程见 §18 |
| 系统包 | 只能用 `sudo -n /usr/local/sbin/claudedev-pkg-install <白名单包>`；不用 sudo pip |

## 5. 系统总览

```
传感器 ──UART/SPI──> 采集节点 A/B/D/E（F407 168 MHz，裸机）
   ──CANopen 500k，两段，GT-246-4 拆成四个约 60 Ω 子段──> 网关 C（F407 8 MHz，coreMQTT）
   ──USART3 115200──> ESP-01S（SSL 透传）──MQTT 3.1.1/TLS 8883──> Mosquitto
   ──> FastAPI 后端（内存 Hub）──WSS 快照每 100 ms──> 浏览器（TS + Canvas）
后端 ──MPB1 播报──> Broker ──> C ──USART2 9600──> TW-TTS 喇叭
C ──SNTP 授时──> CANopen TIME ──> 各节点；四块屏和网页显示北京时间
```

| 节点 | 号 | 段 | 测什么 | 传感器 / 接口 |
|---|---|---|---|---|
| A 血氧节点 | 1 | 段一（C.CAN1） | SpO₂、PR、PPG | AFE4490 方案模块（UNO 输出），UART 57600，17 B 帧 |
| B 心电呼吸节点 | 2 | 段二（C.CAN2） | ECG、HR、RESP、RR | ADS1292R，SPI1，250 SPS |
| C 网关 | 3 | 两段都是 3 | 汇聚、授时、上云、断网保留、语音 | ESP-01S、TW-TTS |
| D 体温节点 | 4 | 段二 | 物表温度（不是体温） | GY-614（手册里写作 GY641），UART 9600，只收 |
| E 血压节点 | 5 | 段一 | SYS/DIA | HKB-08B+，UART 115200，FF C0 帧 |

技术栈：
- **固件**：C、SPL v1.4.0、裸机协作循环、CANopenNode v4.0（`9b8beed`）、coreMQTT v2.3.1；
- **工具链**：A/B/D/E 用 Keil ARMCC 5.06u7，C 用 Arm GNU 14.2.1；
- **模组**：ESP-AT 2.3.0.0；
- **云端**：Mosquitto 2.x，Python 3.12，FastAPI 0.135.1，uvicorn 0.40.0，pydantic 2.12.5，paho-mqtt 2.1.0，websockets 17.4，nginx，systemd；
- **网页**：TypeScript 5.9.3，Vite 7.3.5，Canvas 2D，无框架。

## 6. 硬件与接线（手册 01）

- **开发板**：五块“STM32F4 神舟号”（原理图 V2.0，`node-b/hardware/STM32F407_原理图.pdf`）。芯片 F407ZGT6，1 MiB Flash，192 KiB SRAM（含 64 KiB CCM），设备码 0x413。
- **CAN 硬件**：板载两颗 TJA1050，U3 接 CAN1，U2 接 CAN2。每个插座固定焊 120 Ω（CAN1 为 R7，CAN2 为 R1），没有开关；2 脚 CANH，1 脚 CANL。
- **时钟**：
  - A/B/D/E：HSE 8 MHz → PLL M8/N336/P2 → 168 MHz，APB1 42 MHz；CAN 分频 6、BS1 11、BS2 2，采样点约 85.7%。
  - C：HSE 8 MHz 直接作系统时钟，不开 PLL，APB1 8 MHz；CAN 分频 1、BS1 13、BS2 2，采样点 87.5%。

| 板 | 外设与引脚 |
|---|---|
| A | USART6 PC7 RX 57600（血氧）；USART2 PA2/PA3 115200（屏）；USART1 PA9/PA10 调试；CAN1 PA11/PA12；IWDG 分频 128、重装 625 |
| B | SPI1 PA5 SCLK / PA6 MISO / PA7 MOSI，PA2 软件 CS，模式 1，/128 ≈ 656 kHz；PA0 PWDN；**PG15 START**（PA1 与以太网 PHY 的 REFCLKO 冲突）；PA3 DRDY（EXTI3）；USART1 PA9/PA10 115200（屏）；CAN1；TIM13 PF8 蜂鸣器 |
| C | CAN1 PA11/PA12（段一）；CAN2 PB12/PB13（段二）；USART3 PB10/PB11 115200（ESP）；USART2 PA2/PA3 9600（TTS）；USART1 PA9 115200（日志，只输出）；PF6（第 18 脚）ESP 硬复位，经 GBC_KEY 网络；PC0 检查 ESP 的 GPIO0 |
| D | UART4 只接 PC11 RX 9600，PC10 保持输入、不开发送；USART3 PB10 只发 115200（屏）；CAN1；无看门狗 |
| E | UART5 PC12 TX / PD2 RX 115200（血压）；USART3 PB10/PB11 **9600 + CRC16-MODBUS**（屏）；USART1 调试；CAN1；IWDG |

- **供电**：
  - ADS1292R 用板上 5 V（开发板电源经 SY8120/U14 开关降压，模块内是两颗 ADP150 线性稳压）；TW-TTS 用 C 的 5 V；ESP-01S 用 C 板上 3.3 V 插座；GT 用 24 V（端子 PE | 0V | 24V），人体测试时用移动电源；
  - 2026-12-02 负责人补充：血氧模块和开发板 J5 用 YL-1210 适配器；GY-614 用 3.3 V；HKB-08B+ 用厂家充电器；四块屏用板上 5 V。
- **GT-246-4 拆段**：

  | 子段 | 通道 | 终端 | 接入 |
  |---|---|---|---|
  | S1 | GT CAN1 | ON | C.CAN1 |
  | S2 | GT CAN2 | OFF | A、E |
  | S3 | GT CAN3 | ON | C.CAN2 |
  | S4 | GT CAN4 | OFF | B、D |

  - 转发关系为 CAN1⇄CAN2、CAN3⇄CAN4；无过滤；各通道隔离。
  - 下排 CAN1 端子线序是 GND | CANL | CANH，与上排相反。
  - 拆段只降低电气负载，不降低总线占用率。
  - 验收：R68 杜邦线 FAIL → R73 双绞线 PASS，30 min 各项计数全 0，断电电阻 60.5–60.8 Ω。
- **导联色标（R107 确认）**：
  - **绿 = RA → IN2N，黄 = LA → IN2P，红 = RL → RLD**。
  - 依据有三条：厂家例程注释“红线（RL）黄线（LA）绿线（RA）”、厂家连接照片、模拟器逐夹插拔验证。
  - 早期“红 = RA”是错的。ECG = (ELA − ERA)；呼吸 CH1 用 ERA 和 ELA 两电极。
  - 这套色标与 IEC/AHA 通用色标都不同。
- **现场规则**：
  - 上电顺序：GT → A/B/D/E → C。
  - USB-TTL 只接 RXD→C PA9 和 GND。不用 C 板载 USB，那会漏掉开机约 9 s 的输出，并形成第二条供电路径。
  - 人体测试：全链路用电池，不接市电，拔掉 J-Link，累计接触 ≤30 min，每次都要当次放行。

## 7. 节点 A / D / E（手册 02）

- **镜像怎么拼**：`tools/build_five_node.py A|D|E`。
  - A、E 基于 `node-a/STM32F407_HOSPITAL`（宏 `MP_FIVE_NODE_A/E`），E 再换入 `node-e/main.c` 和 `e_canopen.c`。
  - D 基于 node-b 工程外壳，加 `node-d/`、`node-b/canopen`、`node-b/temperature`。
  - 改 A 的公共文件会影响 E；改 node-b/canopen 会影响 D。
- **A**：
  - 17 B 帧：`0A FA 0A 00 02` + IR(i32 LE) + RED(i32 LE) + SpO₂ + 模块 HR + `00 0B`，**无校验**；
  - 探头在位 = SpO₂≠0。PR 由 F407 对 IR 峰检得到（高通、5 Hz 低通、50 Hz 陷波，门限 0.5 倍幅度，30–240 bpm），不用模块给的 HR；
  - PPG 线性重采样到 50 Hz，不外推，间隔超过 100 ms 就重起网格；
  - 新鲜 = 帧龄 ≤4 s；
  - 看门狗约 2.5 s（注释写的“10 s”不对）。
- **D**：
  - 12 B V3 帧：`A4 03 07 07` + 发射率 + 物温（u16 BE，0.01 °C）+ 环境温 + 体温字段 + 累加和；
  - 有效条件：帧龄 ≤2.5 s、发射率 1–100、物温 ≤100 °C；
  - TEMP×100 放在 0x2120:3，保留字放帧龄；TPDO1/2 禁用；
  - 只收不发，防止误改模块参数。
- **E**：
  - 屏上按键触发测量：0xAA 唤醒 → 20 ms → 0xA0 开始 → 0xAC 结果，0xAD 错误，0xA1 停止（1.5 s 内无应答则强制回空闲），`FF 00` 紧急泄气；
  - 结果有效 90 s，带**代次**；复位后只认新代次；TPDO2 发完成时刻 + SYS/DIA；
  - 陷阱：测量中状态没有超时；CAN 初始化失败会在开看门狗之前死等。

## 8. 节点 B：采集与算法（手册 03）

- **冻结镜像**：K6 `624f6a86…`（44,776 B）= R125 K5（`9619761b…`，44,200 B，源码 `65803a1`）+ R133 屏幕校时。应用上限 49,152 B。
- **ADS 寄存器**（`node-b/firmware/biov2/实验固件/HARDWARE/ads1292.c` 的 `k_regs[]`）：

  | 寄存器 | 值 | 说明 |
  |---|---|---|
  | CONFIG1 | 0x01 | 250 SPS |
  | CONFIG2 | 0xE0 | — |
  | LOFF | 0xF0 | — |
  | CH1SET（RESP） | 0x40 | 增益 4；增益 12 会削顶 |
  | CH2SET（ECG） | 0x40 | 增益 4，±605 mV，约 72 nV/码 |
  | RLD_SENS | 0xEC | RLD 缓冲，只由 CH2 感测 |
  | LOFF_SENS | 0x00 | 6 µA 流过 56 kΩ 会压降 336 mV、顶死通道；`ADS_LOFF_DC=1` 时改为 0x0C |
  | RESP1 | 0xEA | 112.5°；手册示例 0xD5 实为 56.25°，自相矛盾 |
  | RESP2 | 0x03 | 32 kHz |
  | GPIO | 0x0C | — |

  每次写后回读，失败重试一次。
- **采集**：
  - DRDY 中断里读 9 B（3 B 状态 + CH1 RESP + CH2 ECG，24 bit 大端补码），校验状态字 `(b0&0xF0)==0xC0`、`(b1&0x1F)==0`、`b2==0`；
  - 帧入 128 帧 SPSC 队列（约 512 ms）；中断间隔超过 6 ms 的帧打 flags；
  - 主循环 FrameFeed 逐帧调用 `BioV2_Process`。
- **三个时基**：SysTick 10 ms 给屏幕；TIM2 1 ms 给算法和 CAN；DWT 用于延时。
- **断段**：flags、样本间隔超过 100 ms 或序号跳号时，清空 HR 和 R1，从头积累。
- **削顶**：单通道 |码| ≥ 8,304,721（满量程 99%）只重置该通道；RESP 削顶时 R1 窗整体作废。
- **原因位**（本地，只上屏）：1 WARMUP、2 NO_CYCLES、4 UNSTABLE、8 EXPIRED、16 DISCONTINUITY、32 CLIPPED、64 MAINS（>9.6e11 码²）、128 BROADBAND_NOISE。
- **HR**：
  - 滤波：去直流 EMA α=0.01249 → 50/100 Hz 陷波 Q=35 → 5 Hz 高通 → 25 Hz 低通；
  - 峰检门限 max(30, 2.5×带内 RMS)；峰宽 12–160 ms；峰值 ≥1.05×门限；预热 5 s；
  - 需要 5 个间期，首次锁定容差 ±20%，锁定后 ±30%；不应期 273 ms，最长间期 2 s，4 s 无新周期则失效；
  - 漏检桥接：间期为中位数的 1.75–2.25 倍时只前移锚点；
  - 输出 = 60000 / 中位间期；约 12–13 s 出值。
- **RESP 预处理**：去直流 τ≈6 s，0.8 Hz 低通；r = 码×10⁶/2²³（相对量）。定标：≥1.0R 时约 300–330 r/R，0.5R 时 173 r/R。
- **RR 用 R1**：
  - 窗口：32 s，步长 2 s；环形缓冲 1800 点（50 Hz，与上传同点同量化）；插值到 10 Hz 共 320 点，去趋势，加 Hann 窗；
  - Goertzel 计算 k=41..286（共 246 个频点，0.1465k 次/分），每处理一帧只算一个频点，约 1 s 算完；
  - 六道门槛：
    1. 覆盖 ≥1440 点；
    2. 缺口 ≤1 s；
    3. 极差 ≤3×(p95−p5)；
    4. 幅度 ≥60 r；
    5. 估计值在 9.5–39 次/分之间（下限 9.5 是看过 ECG 模式误报 8.9 之后定的）；
    6. 峰值 ±12 频点的功率 ≥50%。
  - 三窗都合格且极差 ≤2 次/分时，取中位数；
  - 时间：上电约 39 s 出值；一次波动后约 37 s 恢复；失效 ≤3 s；呼吸停止 21 s 后判无效。
  - RAM 约 26 KB。
  - `BIO_V2_RR_R1=0` 回到旧 C2 时域法，镜像与 C2 `f81063c9` 逐位相同。
- **上 CAN**：
  - 数值失效后保持 1.1 s，防“有效的 0”；
  - 波形有效位只看信号（新鲜 ≤100 ms、有时间锚、未削顶），与数值有效解耦（R125 修订 1）；
  - 样本超龄 100 ms 丢弃；每轮最多发 1 个样本；发送缓冲占用时不覆盖；
  - 标志一变立即发 TPDO5。
- **构建**：`node-b/tools/build_b4_arm.py` 复制冻结树，改写 `hr_page.c` 和 `main.c`，加 8 个 FrameFeed。`--diag-reason/--diag-cap` **只在 Codex 本地脚本里**，所以仅凭仓库不能复现 B 镜像。
- **C 与 Python 一致性**：R125 共 9,883 窗全部一致。参考实现 `analysis-r83-r96/scripts/r98/resp_r1.py`，默认 RPM_MIN=8，对照时要传 9.5。

## 9. CANopen（手册 04）

- 500 kbit/s，CAN 2.0A；上电直接进入 OPERATIONAL；C 启动时给 1/2/4/5 号节点发 NMT start。不用 SYNC，SDO 不承载业务。
- **OD 厂商区**：

  | 索引 | 内容 |
  |---|---|
  | 0x2100 | 时间锚：epoch 秒 + tick |
  | 0x2110 | 波形 + 采样 tick |
  | 0x2111 | 第二路（B 为 RESP×1000；E 为完成 tick + SYS/DIA） |
  | 0x2120 | 4×u16 标量 |
  | 0x2130 | 标志（bit31 = synthetic）+ 启动代次 |

- **PDO**（COB-ID = 基址 + 节点号）：

  | PDO | 基址 | 内容 |
  |---|---|---|
  | TPDO1 | 0x180 | 波形：A PPG 50 Hz；B ECG 250 Hz |
  | TPDO2 | 0x280 | B RESP 50 Hz；E 完成时刻 1 s |
  | TPDO3 | 0x380 | 标量，1 s |
  | TPDO4 | 0x480 | 时间锚，1 s |
  | TPDO5 | 0x680 | 标志，1 s + 变化即发 |

  其他报文：心跳 0x700+号，500 ms；EMCY 0x80+号；TIME 0x100。
- **段二负载**：约 312 帧/s，约 41 kbit/s，约 8%。
- **标志位**：各节点含义不同。

  | 节点 | 位定义 |
  |---|---|
  | A | 0 PPG、1 SpO₂、2 PR、4 探头、7 波形、8 重采样、9 扩展版本 |
  | B | 0 ECG 波形、1 RESP 波形、2 HR、3 RR |
  | D | 4 TEMP |
  | E | 3 NIBP、5 测量中、6 停止中、9 扩展版本 |

  网关在 `gateway/dual_can/b4_gateway.c` 按节点角色解读，改标志位必须同步改网关。
- **时间**：
  - TIME 帧 6 B：当日 ms + 自 1984-01-01 的天数。C 每 10 s 在两段各发一次。
  - 节点收到后记锚，30 s 没收到则 epoch=0。
  - C 换算 UTC = epoch×1000 + (tick − 锚 tick)。以下情况记为未授时，丢弃不发（seq 已先加 1）：锚超过 1.5 s 未更新、|Δtick| > 2 s、换算结果超出 C 时钟的 [−5 s, +1 s]。
- **VALID 条件**：
  - 标量：锚和标志都在 1.5 s 内收到、心跳在线（1.5 s 超时、NMT=5）、对应位为 1；TEMP 另需帧龄 ≤2.5 s。
  - NIBP：TPDO2 和 TPDO5 都新鲜，bit3 和 bit9 都为 1，年龄在 0–90 s 之间，SYS/DIA 两处一致，同一结果只发一次，时间戳记为完成时刻。
- **NMT 复位**：复位通信只重建协议栈，代次 +1。复位应用：B、D 拒绝；E 关闭 CAN 不再恢复；A 本地重建。
- **驱动差异**（node-b 版对 node-a 版）：TXFP、缓冲占用时 `CO_CANsend` 立即返回、扩展帧和远程帧过滤。D 缺帧的嫌疑在这里，尚未证实。

## 10. 网关 C（手册 05）

- **正式镜像 WP-AZ**：boot `ef85ab63…`，code `9d190246…`，源码 `2c97094`。
  - 构建：`gateway/dual_can/build_arm.py`，开关如下：

    ```text
    --b5 --egress-final --tri --unified --split-flash --five-node --five-appliance --no-audio
    --esp-passthrough --pass-lifecycle --production-diag --outage-retention --tx-integrity-diag
    --link-resilience --formal-cloud --tts-broadcast
    ```

  - Flash 布局：sector0 boot（0x08000000）；sector3 配置（0x0800C000，336 B）；sector4 code（0x08010000，61,228 B，剩余约 4 KB）。
  - 入口是 `gateway/b5/network_main.c`，不是 `mqtt/src/main.c`。
- **sector3**：
  - 记录头 magic `0x32433348`；载荷 312 B，含 minimum_epoch、ssid、wifi_password、host、username、password、client_id；
  - 提交字 `0x54494D43` 写在 0x0800C014，最后写入；
  - 固件不写 Flash；当前配置 SHA `471baff4…`；完整重写在 180 s 内做不完。
- **调度**：
  - `service()` 在一切等待中都会被 `platform_poll()` 调用，每 5 ms 处理一次 CAN；每 10 s 发 TIME，每 10 s SNTP 授时。
  - USART3 逐字节轮询发送，约占 54% 的周期；改进方向是 DMA，不是提主频。
- **数据路径**：
  - CAN RX 中断写入每段 96 帧的环，主循环每段每次取 16 帧，进入 CANopenNode；
  - 波形组批：ECG 100 点（0.4 s），PPG/RESP 50 点；
  - emit 后进 router：实时队列 24、历史 56、CCM 保留环（标量 1,472 + 状态 736，各 28 B，约 240 s），由 egress 序列化成 JSON 发布；
  - UTC 在断网后保持 610 s。
- **MQTT**：
  - Keepalive 15 s，Clean Session；遗嘱写 status=OFFLINE，retain；
  - 波形 QoS0；标量、状态、FAULT 和补传用 QoS1，在途 4 槽，5 s 超时则断开重连；
  - 主题 `mpm/v1/GW-C-001/NODE-x/telemetry|replay/<stream>`，以及 `…/status`、`…/event`、`…/voice/broadcast`；
  - JSON 字段：timestamp、seq、session_id（`can-<网关会话>-<启动号>`）、validity、source、synthetic、unit、value、sample_rate、samples；
  - 正式构建中传感器帧都标 LIVE（模拟器也算 LIVE），状态和 FAULT 帧标 MOCK。
- **ESP 建链**：
  1. ATE0 等初始化 → CWJAP；
  2. 粗授时 SYSTIMESTAMP，最多 15 次；
  3. NTPv4 新鲜样本：RTT ≤1 s，originate 匹配，stratum 1–15；
  4. SSL 配置：校验 CA、CN、SNI；
  5. CIPSTART SSL 8883，进入透传。
  - 冷启动 UART 错误基线约 223（ESP 上电以 74880 输出 ROM 日志），之后一增加就停网。
  - 出站数据禁止出现 `+++`。
- **断链恢复**：
  1. 退出透传：静默 1 s → `+++` → 静默 1 s → AT，最多两次；
  2. 失败则 PF6 硬复位 ESP（拉低 21 ms）；
  3. AT 同步后退避 2 → 4 → 8 → 16 → 30 s，次数不限，稳定 300 s 后清零；
  4. AT 失步则软复位一次，再失败 `GW FAIL LINK`，需要重新上电。
  - R127 实例：PUBACK 停滞，13 s 恢复。
- **语音下行**：
  - MPB1 帧：19 B 头（魔数、版本 1、issued_ms 严格递增、TTL 15000）+ ≤200 B UTF-8；C 侧 3 槽；
  - TTS 帧 `FD lenH lenL 01 04 <文本>`；应答 0x41 收到、0x4E 播放中、0x4F 空闲；停止发 `FD 00 01 02`，查询发 `FD 00 01 21`。
- **读日志**（PA9，115200）：
  - 主要行：`GW OK/FAIL`、`GW PASS_*`、`B5 DIAG`（**只含段二**；段一看 `ABC A_CAN`）、`uart_err`、`q1_puback`、`FIVE RX`（p0–p4 是 TPDO1–5 的计数）；
  - 掉线排查顺序：先看 q1_puback 是否停住，再看 uart_err/TXCHK，再看 txfail，最后看 PASS 序列。

## 11. 云端与网页（手册 06）

- **Broker**：Mosquitto，端口 8883，TLS 1.2，禁止匿名。
  - 用户：`gateway-c` 写 `mpm/v1/GW-C-001/#`（偏宽）；`backend-reader` 只读；`mock-publisher` 写 GW-DEV-001。
  - 生产 ACL 另有语音下行写权限，仓库版缺这一条。
- **后端**：
  - 运行：`uvicorn app.main:app` 监听 127.0.0.1:18765，**只能单 worker**（状态在内存里）；
  - 处理流程：paho 收消息 → 队列 256 → 每轮最多 64 条 → 按主题校验身份 → Pydantic strict → Hub（时间超前 5 s 拒收，同一会话 seq 必须递增）→ 每 100 ms 生成快照；
  - 新鲜期：NIBP 90 s，其余 5 s（接收和采集两个年龄都要满足）；在线判定 15 s；
  - 生产必须设 `MPM_NODE_PROFILE=five`。
- **WSS**：路径 `/ws/v1/monitor`，Origin 白名单；首帧 5 s 内发 `{token, gateway_id}`，令牌 ≥32 字符；最多 32 个订阅者，每客户端队列 1；`MONITOR_PUBLIC_VIEW=1` 时可免令牌。
- **播报**（`broadcast.py`）：
  - 开关：`MONITOR_BROADCAST=1`、`MONITOR_BROADCAST_DEVICE=1`；HR 播报关闭。
  - NIBP：每个新结果播一次。分档：SYS<90 或 DIA<60 偏低；SYS≥140 或 DIA≥90 偏高；SYS≥120 或 DIA≥80 正常高值。
  - TEMP：连续有效 60 s 后播报，新鲜门槛 10 s，只念数不下判断。
  - SpO₂ <90 或 PR 不在 60–100：持续 120 s 后提示。
  - 同一参数 300 s 内最多播一次。R130 起过期只清该参数自己的窗口。
  - 立即播报（R131/R132）：控制令牌 `MONITOR_CONTROL_TOKEN`，限频 10 s；回执 ok / rate_limited / bad_token / offline / disabled；审计写入 journald。
- **WebAI**：确定性规则，按快照回答，**不调用付费模型**（豆包适配器在代码里但未调用）；每分钟 12 次。必须设 `P6_GATEWAY_IDS=GW-C-001` 和 `P6_SNAPSHOT_MODE=MONITOR`（仓库默认 MOCK）。
- **网页**：
  - 页面：`#/overview`、`#/trends`、`#/ai`；
  - 波形扫描显示，默认 8 s 窗；只画 VALID 且非 REPLAY 的数据，否则显示“--”；
  - 本地报警阈值：HR 50–120、SpO₂ ≥90、PR 50–120、RR 8–30、SYS 90–160、DIA 50–90，延迟 10 s；
  - 浏览器朗读需手动开启；R134 起统一显示北京时间。
- **部署**：
  - 生产目录 `/opt/medical-monitor-h3`，服务 `medical-monitor-h3-webbackend` 和 `-webai`；
  - 改动只用 drop-in：`90-closeout`、`95-r130`、`96-r131`、`97-r132`；回退就是删除 drop-in；
  - 后端 release `r132-3b72132`，页面 `web-20261130-02`；
  - 部署由 Codex 执行，PI 本机工具只能查看状态。

## 12. 构建、烧录、回滚（手册 07）

- **复现标准**：
  - A/B/D/E 只能在 Windows Keil 上编；“逐位可复现”指 BIN/HEX 相同，AXF/MAP 不可比。
  - C 可在 VPS 上复现，boot、code、HEX 三个 SHA 都要相同。
- **构建矩阵**：
  - K0：用现装镜像的输入重编，SHA 必须与现装一致，否则说明环境漂移，全部 STOP；
  - K1：开关关闭，应等于旧版；
  - K3/K5：新镜像；
  - 卡上预先算出写后整片的预期 SHA。
- **刷写**：
  - 必须持有授权 JSON：卡 SHA、脚本 SHA、DLL SHA、有效期，一次性使用；
  - 流程：整片读两遍 → Halt 一次 → WriteMem 一次 → 整片读回 → 核对身份、选项字节和范围外扇区 → Go；
  - 每会话 180 s 预算。
- **各板写入范围**：
  - B：sector 0–2（`b4_swd_install.py`）；A：sector 0–2；D、E：sector 0–1；
  - C：只写 sector0 和 sector4（`gateway/microphone/unified_install.py --sector4-approved`）；
  - D、E 的原厂程序没有备份。
- **回退点**：
  - B：R123 K3 `cbbafe29` 或 C2 `f81063c9`；
  - C：WP-AY0（code `125c4b61`）；
  - 各板 R133 恢复包，即 11-27 的身份；
  - 回滚是新的授权对象。

## 13. 测试与验收（手册 08）

- **主机测试**：
  - B 算法：`run_host.py --c1-cases --c2-cases`，R1 构建 61/61，`BIO_V2_RR_R1=0` 时 57/57；
  - `node-b/tools/run_b4.py` 共 14 项（gcc 路径写死为 Windows，Linux 上需在本地副本改）；
  - A：`node-a/tests/run_host.py --phase a1`；
  - 网关：`gateway/mqtt/tests/run_p5_host_tests.py`（42 项）、`gateway/canopen/build_host.py`；
  - 后端：`MONITOR_TESTING=1 pytest cloud/backend/tests`（合并后 117 passed、6 skipped；五板档 85 passed）；
  - WebAI：18 项；网页：31/31。
- **CI**：`phase1.yml` 覆盖后端、MQTT、canopen、WebAI、网页；**不跑**固件主机测试。`security-gate.yml` 只能手动触发，需要授权。
- **判读脚本**：在 `node-b/docs/PI-REVIEW/analysis-r83-r96/scripts/r98/`，包括 `load2.py`、`r122_eval.py`、`r126_sim_eval.py`、`r128_l1_eval.py` 等；结果在 `results/`。
- **合同 14 项**：除 24 h 长测 NOT_RUN 外都 PASS。已接受的 NOT_PASS：SpO₂ 数值合理性、断网恢复时间 551–582 s。
- **最终结果**：
  - 丙 HR 98.7%（154/156），与 PR 一致率 97.4%；RR 86/86，约 12 次/分，由负责人裁定；
  - 1 h 长测七项中六项 PASS：G3 体温覆盖 87.1% 未达 99%；断链 1 次，13 s 恢复；ECG 丢失 1.4–2.6%；NIBP 7/7。
- **模拟器约定**：ECG 60 bpm（R133 现场为 70）；RESP 1.0R，20 → 12 次/分；ECG 模式下 RR 有效帧必须为 0。

## 14. 问题档案摘要（手册 09）

| 编号 | 问题 | 结论 |
|---|---|---|
| P-01 | 主循环读 ADS 丢样 | 改为中断读 + 队列 |
| P-05 | RESP 增益 12 削顶 | 改为增益 4 |
| P-06 | 色标接反 | 改为绿=RA |
| P-07 | 真人 HR 低 | 信号源限制，已接受（单拍 SNR 0.5–3.3；工频来自接触阻抗不平衡，**不是**拍频；厂家算法更差） |
| P-08 | R1 集中计算导致 2 s 周期丢点 | 分摊计算 |
| P-09 | 有效的 0 | 数值保持 1.1 s |
| P-10 | ECG 模式误报 RR 9 | 下限改为 9.5 |
| P-11 | 波形随数值一起消失 | 有效位解耦 |
| P-15 | 仲裁失败不重传 | 打开自动重传 |
| P-16 | 中断早于协议栈就绪 | 推迟中断使能 |
| P-17 | 多邮箱乱序 | TXFP |
| P-18 | 无符号回绕算成 49 天 | 改用有符号差 |
| P-19 | 终端 40 Ω | GT 拆段 |
| **P-20** | **D 缺帧约 20%** | **OPEN**：排除总线负载和 B 挤占；嫌疑在 node-b 驱动；R130 时约 100%，与 E 是否上电有关 |
| P-21 | 出口 8.07 批/s | 改透传后 10.458 |
| P-22 | PUBACK 停滞 | 已缓解，源头 UNKNOWN |
| P-23 | SNTP 零回复 | 已接受 |
| P-24 | 冷启动 UART 错误约 223 | 用基线消除 |
| P-25 | sector3 未提交 | 预算前置，只补写提交字（R51） |
| P-28 | 录制器遇二进制语音帧崩溃 | 换录制器 |
| P-29 | 第一个假设被推翻 | 显式更正 |
| P-31 | 停在 ROM | UNKNOWN，处理方式是停 |

收尾期间（R135）还有：
- 体温不播：清窗规则过粗，R130 已修；
- 立即播报成功回执被快照挤掉，R132 已修；
- 后端日志器从未输出，改用 EventLog；
- 错令牌可刷审计：聚合记录，第 4 次断开；
- CRLF 被改坏两次；
- 现场笔记本在 UTC−6，导致时间显示错位。

## 15. 设计决策摘要（手册 10）

| 编号 | 决策 | 理由或代价 |
|---|---|---|
| D-01 | 用 CANopen | 心跳、TIME、PDO 都有标准语义；代价是驱动层要自写 |
| D-02 | GT 拆段 | 终端阻抗恢复到 60 Ω |
| D-03 | 没有可信时间就不上线 | 时间错的数据比晚到的更难发现 |
| D-04 | ESP SSL 透传 + coreMQTT | 瓶颈是 AT 交互次数，不是线速 |
| D-05 | 波形 QoS0，标量 QoS1 | — |
| D-06 | 断网只保留标量 | 放在 CCM，约 240 s |
| D-07 | C 用 8 MHz | 为何不开 PLL 没有记录 |
| D-08 | 中断读帧、主循环算法 | — |
| D-09 | 逐通道原因位 | — |
| D-10 / D-11 / D-12 | R1 谱峰法、Goertzel 分摊、输入与上传同点 | — |
| D-13 | “有效的 0”在节点侧修 | 只改 B 一个文件 |
| D-14 | 波形有效与数值有效解耦 | — |
| D-15 | 不缩短窗口 | 缩窗会误报 |
| D-16 | 暂不引入 FreeRTOS | 主要问题都不是调度器能解决的 |
| D-17 | 分区存放、可复现构建、读回核对 | — |
| D-18 | 预注册判读 | — |
| D-19 | 宁可无效，不出错误的有效值 | — |
| D-20 | 验收改为 1 h 长测，接受体温覆盖未达标 | 负责人决定 |

## 16. 时间线

| 日期 | 事件 |
|---|---|
| 09-18 | 首次提交 |
| 09-20 | 系统合同 v0.7（验收依据 §14、§17） |
| 10-08 | 固定 coreMQTT 版本 |
| 10-22 | BIO_V2 离线基线 |
| 10-30 | B5 三窗实采 |
| 11-06 | FIVE41 五板首次合体 |
| 11-09 | R1–R14 出口攻关，定型透传 |
| 11-10 – 11-11 | R15–R44 可靠性：断网保留、WP-AW、WP-AX，首次真人五板 |
| 11-12 – 11-13 | R45–R67 正式云与语音（WP-AY0、WP-AZ），第一次收尾 |
| 11-14 – 11-17 | R68–R73 GT 拆段 |
| 11-17 – 11-19 | R74–R97 真人 ECG/RR 攻坚（C1、C2；C3 FAIL） |
| 11-19 – 11-20 | R99–R111：R1 离线方案，色标纠正 |
| 11-22 – 11-23 | R112–R121 真人对照（甲、丙、丁） |
| 11-24 | R123–R125：R1 上板及修复 |
| 11-26 – 11-27 | R126–R128 验收 |
| 11-28 | 维护手册 13 篇；厂家算法对照（结论：瓶颈在信号） |
| 11-29 – 11-30 | R129 准备后取消；R130–R134 播报修正、立即播报、四屏和网页北京时间 |
| 11-30 | 项目书企业版定稿（65 页） |
| 12-01 | PR #25 / #28 / #29 合入，打冻结标签，清理分支 |
| 12-02 | R136 工程师意见，交 Codex 修订项目书 |

## 17. 仓库地图与文档索引

| 路径 | 内容 |
|---|---|
| `README.md` | 总入口：系统组成、冻结版本、目录 |
| `AGENTS.md` | 工作规则 |
| `docs/handbook/00–10、12` | 维护手册。00 索引；01 硬件；02 A/D/E；03 B；04 CANopen；05 网关；06 云端；07 构建烧录；08 测试；09 问题；10 决策；12 数字与时间线。11 面试手册不在仓库 |
| `docs/acceptance/` | 验收报告（§5 是完整 SHA）、验收计划 |
| `docs/project-book/` | 项目书（见 §18） |
| `docs/hardware/GCAN-GT-246-USER-MANUAL.md` | 网桥手册 |
| `docs/issues/D-NODE-TPDO-LOSS.md` | D 缺帧问题 |
| `docs/closeout/` | 11-12 第一次收尾记录；分支清单 `BRANCH-INVENTORY-20261201.json` |
| `node-b/docs/PI-REVIEW/` | 所有卡片、回执、复核（R1–R135）；`R135-RETROSPECTIVE-20261130.md`；`VENDOR-CODE-AND-SIGNAL-BOTTLENECK-20261128.md` |
| `node-b/firmware/biov2/实验固件/` | B 冻结源码（`HARDWARE/ads1292.c`、`bio_v2.c`、`hr_page.c`） |
| `node-b/canopen/` | B、D 共用的 CANopen 应用、OD、驱动、`node_policy.h` |
| `node-b/temperature/` | GY641 驱动 |
| `node-b/vendor-port/` | R129 厂家移植版（未使用） |
| `node-a/STM32F407_HOSPITAL/` | A、E 工程 |
| `node-d/`、`node-e/` | D、E 的主程序和 CANopen 应用 |
| `gateway/` | b5（入口、出口）、dual_can（bxCAN、网关逻辑、构建）、mqtt、storage（router）、voice、canopen、third_party |
| `cloud/` | broker、backend/app（main、hub、models、broadcast）、web、ai、deploy |
| `tools/build_five_node.py` | A/D/E 构建 |
| 厂家资料 | `ADS1292R模块资料V4.1_ECG/`（芯片手册 `芯片手册/ADS1292.pdf`、模块原理图、例程、人体接线照片）、`血氧/AFE4490_library/docs/afe4490-datasheet.pdf`、`血压/HKB-08B+血压传感器V2.2.pdf`、`体温/GY614615V3资料/GY614615V3协议说明.doc`、`M系列串口屏开发包V3.2/…/大彩串口屏指令集V5.1 .pdf`、`node-b/hardware/STM32F407_原理图.pdf`。仓库里**没有** TW-TTS 手册、ESP-01S 引脚图、血氧 UNO 模块协议 |

## 18. 项目书（对外交付物）

- **最终版**：`docs/project-book/五板多参数监护仪项目书.md`（1635 行）和 `.pdf`（65 页）。分篇稿 01–05 和 `项目书.md/.docx` 已被取代，仅保留。
- **结构**：

  | 部分 | 内容 |
  |---|---|
  | 板块一 概述 | 需求、框架图 §4、接线图 §5、指标 |
  | 板块二 硬件 | §0 总览；§1–§13 各模块；§10 导联色标；§15 引脚总表 |
  | 板块三 软件 | 架构、外设、协议、CANopen、网关、云端、网页、算法、时间同步 |
  | 板块四 总结 | 成果、重难点 §2、上下电、烧录、人体测试流程、经验与遗留 |
  | 附录 | A 物料、B 验收与版本、C 安全声明、D 术语 |

  共 20 张 Mermaid 图。
- **PDF 构建**（`docs/project-book/build/pdf/README.md`）：
  1. 在临时目录安装 `@mermaid-js/mermaid-cli@11.4.2`、`marked@12.0.2`、`pagedjs@0.4.3`；
  2. `extract.py` 抽出 Mermaid，`mmdc` 渲染成 SVG；
  3. `build_html.js` 生成 HTML，`print_pdf.js` 用 Chrome 加思源字体打印 PDF。
  - 照片在 `build/pdf/img/`，按二级标题的关键词插入。
  - 写成“**图 x：标题**”的段落会成为紧随其后那张图的图题。
- **R136 修订**：已完成，见 §1。修订版在 Codex 分支上，尚未合入 main；修订版里板块和章节编号有调整（例如板块三 §3 改为技术栈）。
