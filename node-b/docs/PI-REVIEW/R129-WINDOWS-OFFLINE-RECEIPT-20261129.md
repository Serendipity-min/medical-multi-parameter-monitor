# R129 Windows 离线回执

基线为 PR #25 的 `59944b5abd8f80ac0a5673d27bee75e6ba836c40`。本次只执行 §4 三项现场前检查。硬件操作次数为 0，S0、S1、S2、S5 均为 NOT_RUN。

## Windows 重编　PASS

用 Arm GNU 14.2.Rel1、STM32F4xx DSP StdPeriph V1.4.0 和卡内原版 `build.py` 编译。三份 BIN 均从磁盘另算 SHA，与签发值逐个核对。选定的 v1 为 23,604 B，SHA-256 为 `9c4050c822ac3a8f2567750078ec08b684d9f2cb692aceb9ea861ec613b18e06`。大小、初始栈指针和复位向量检查全部通过。编译警告来自厂家 printf 的两处格式参数和时钟源文件的一处缩进。

见 [Windows 构建清单](../../vendor-port/results/r129-windows-build.json)。含 72 条命令的原始清单在本工作树 `node-b/build/r129-windows/manifest.json`。Windows 生成的 PORT-DIFF 仅行尾与签发件不同，重编原件另存为同目录 `PORT-DIFF.windows.patch`。

## 安装器现场条件　原版拒绝，修订待 PI 审查

在内存中使用合成备份和实际 v1 文件，复现两次独立拒绝。真实的 R129 接线描述先遇到 `INSTALL_SITE_NOT_READY`。以旧接线夹具隔离第二个条件时，原版对打包器产生的扇区 [0, 1] 返回 `INSTALL_SECTOR_SCOPE`。v1 完全容纳于前 32 KiB，sector 2 位于镜像之外。

候选为 R129 单独绑定 B、v1 的完整 SHA、R125 K5 写后整片 SHA、扇区 [0, 1]。现场字段为 B 电池供电、串口屏与 CAN 插头均拔下、J-Link 接 B、无人接电极。USB-TTL 可填拔下，或 RXD 接 B.PA9、GND 接 B.GND、TXD/VCC 悬空。两种状态按实填写。安装与恢复各用独立 phase 和现场放行。授权样例默认禁用，现场实查、双读、包摘要和时限均待填写。

见 [禁用的 S0 授权样例](../../vendor-port/tools/r129-s0-authorization.example.json)。四项 R129 新用例和 43 项相关原有用例通过，含旧 B/C 范围、保护检查、恢复和整片验证的替身测试。实物接线尚待现场核实。

## 项目虚拟环境与记录器回放　修订版 PASS

Windows 项目 `.venv` 为 Python 3.11.9，已有 pyserial 3.5，本次补装 NumPy 2.3.5、SciPy 1.17.1。`pip check`、三个包的导入和 `scipy.signal.lfilter` 烟测通过。

用 250 个合成 v1 帧（含 16 位序号回绕）馈给 `vendor_serial_log.py --replay`。输入恰好结束在最后一个完整序号。原版保存全部 13,750 B，却只计到 249 帧。修订版在定长 R 字段收全时立即消费，所有切块位置的单元测试通过。项目 venv 重放得到 **250/250 帧、0 杂字节、0 序号缺口**。101 条接收索引连续覆盖整个文件，输入与输出逐字节相同，SHA-256 为 `d63f8c2862c00a512a7b8e169b8e47d928257bceb119ad491db012518268739a`。这是合成回放，实机样本率和 60 bpm 验收留给 S1。

见 [回放摘要](../../vendor-port/results/r129-windows-replay.json)。首次回放和最终回放保存在本工作树 `node-b/build/r129-windows/replay-original` 和 `replay-venv`。
