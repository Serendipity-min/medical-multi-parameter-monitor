# 厂家例程移植版（F103 `_usart` → B 板 STM32F407）

用于 R129 真人测试：在 B 板上运行厂家（凌智）ADS1292 例程的原有算法，与我们的 K5 在两种贴法下做四格对比。测试卡见 `node-b/docs/PI-REVIEW/R129-VENDOR-PORT-HUMAN-CARD-20261129.md`。

## 原则

厂家的处理逻辑一行不改：寄存器取值、FIR 系数、三点峰检、`flog` 交接、输出格式都照搬。只改芯片和本板强制要求的地方，每一处在源码里都标有 `[移植]`，逐行差异见 `PORT-DIFF.patch`（由 `build.py` 生成）。

| 改动 | 原因 |
|---|---|
| 头文件 `stm32f10x.h` → `stm32f4xx.h`，`stm32f10x_it.c` 改名 `stm32f4xx_it.c` | 换芯片 |
| START：PA1 → **PG15**；PA1 不驱动 | 本板 PA1 接以太网 PHY，模块 START 线实接 PG15（09 P-02） |
| GPIO、复用、EXTI 的 F1 写法 → F4 写法（AHB1 时钟、`GPIO_Mode_AF` + `GPIO_PinAFConfig`、`SYSCFG_EXTILineConfig`） | 库函数不同，电气行为保持一致 |
| 延时函数改用 DWT 周期计数器，函数名与时长不变 | 厂家的空循环按 72 MHz、ARMCC 调参，168 MHz 下不准，GCC 还可能删掉空循环 |
| `fputc` 保留；GCC 下加 `_write` 逐字节调用它，并关闭 stdout 缓冲 | newlib 的 printf 经 `_write` 输出，默认还带缓冲；厂家是逐字节立即发送 |
| `GPIO_LED_Configuration` 置空 | 厂家 LED 在 PE4/PE5，本板这两个脚的用途未核对；`_usart` 例程本来也不用 LED |
| `lze_lcd.h` 为占位头文件 | 厂家只 include、不调用液晶驱动 |
| 时钟：沿用 B 板已验证的 `system_stm32f4xx.c`（8 MHz HSE → 168 MHz） | 板子不同 |
| CMSIS-DSP：用 STM32F4 DSP 库 V1.4.0 的 `arm_fir_f32.c`、`arm_fir_init_f32.c` 源码编译 | 厂家 Keil 工程用的是预编译库，GCC 不能直接链接 |

SPI 保持厂家的 32 分频（APB2 84 MHz，约 2.6 MHz）。

## 三个镜像

| 变体 | 内容 | 波特率 | 用途 |
|---|---|---|---|
| `v0` | 厂家原样 | 115200 | 工程师要求“一行都不加”时使用 |
| **`v1`（建议）** | v0 + 原始码旁路：每样本在厂家三组输出后追加 `R:` + STATUS/CH1/CH2（各 6 位十六进制）+ 序号（4 位） | 230400 | 同一份原始码离线重放 BIO_V2，配对比较；序号可发现丢帧 |
| `v1s` | v1，SPI 改为 128 分频 | 230400 | 应急：现场读不到 ID 0x73 时才考虑，需单独放行 |

- v1 每样本 55 字节，250 样本/秒合计 13,750 B/s。115200 只能传约 11,520 B/s，放不下，所以改用 230400。
- 旁路只读不写：在中断里多记序号和 STATUS，主循环在厂家的 `printf` 之后多打一段 `R:`。厂家的滤波、峰检和前三组输出完全不变，已由主机测试验证（见下）。

## 构建（离线，可逐位复现）

```
python3 -s -E node-b/vendor-port/build.py [--out 目录]
```

- **工具链**：Arm GNU 14.2.1，与 C 板相同。用环境变量 `P5_ARM_TOOLCHAIN_BIN`、`P5_STM32F4_SDK_ROOT` 指定位置，缺省为 `node-b/build/` 下的本地副本。
- **编译选项**：厂家源码按其 Keil 工程用 -O0 编译。厂家的 `flog` 没有声明 `volatile`，主循环能看到中断的写入，依赖的就是 -O0。DSP 源码用 -O2，对应 Keil 的预编译优化库。
- **链接**：Flash 限定 48 KiB（sector 0–2），构建时检查初始栈指针和复位向量。
- **2026-11-29 在 VPS 上构建两次，SHA 相同**（Arm GNU 14.2.1，`results/build_manifest.json`）：

| 变体 | BIN 字节 | SHA-256 |
|---|---|---|
| v0 | 23,492 | `4e8b48ccb2bd0ec595e644234b63f4c3a2011e999aaeddf9372e9ec5b39034fa` |
| v1 | 23,604 | `9c4050c822ac3a8f2567750078ec08b684d9f2cb692aceb9ea861ec613b18e06` |
| v1s | 23,604 | `fb8e7af2bc54b39747da4bf2f154fdd942653d16c4bcf598553c7034681deceb` |

## 主机等价测试

```
python3 -s -E node-b/vendor-port/host/run_host_equiv.py
```

- **做法**：移植版 `main.c` 原样编进主机程序，一个线程按厂家的 `flog` 握手逐帧注入数据，再与离线复刻（`scripts/r98/vendor_cmp.py`）比较。
- **输入**：合成心电（60、100 bpm）。本地有 MQTT 录制时，另跑 R127 模拟器段和 R125 真人段。
- **2026-11-29 结果**：四组全部 PASS（`results/host_equiv.txt`）。
  - **检测逻辑**：把 C 版自己的滤波输出交给复刻峰检，四组逐样本心率 100% 相同。
  - **端到端**：复刻用 float64 滤波，C 版用 float32，滤波输出最多差 2 个码。合成和模拟器数据 100% 相同，真人数据 99.80% 相同。
  - **V1**：预热之后与 V0 的输出逐组相同；`R:` 能还原注入的原始码，序号连续。
  - **预热段差异**：V0 和 V1 在开头约 2000 点内可能不同，因为厂家 `main` 的 `Peak`、`BPM_LH`、`BPM` 是未初始化的局部变量，两个镜像的栈残留不同。这是厂家代码本身的缺陷，现场开机后约 8 s 内的心率显示值没有意义（演练中见过 357 bpm）。

## 现场工具（Windows，项目 venv 需有 pyserial、numpy、scipy）

| 文件 | 作用 |
|---|---|
| `tools/vendor_serial_log.py` | 只收不发的串口记录器：`raw.bin` + `index.jsonl`（每块收到时刻）+ `summary.json`；每 5 s 显示样本率、当前心率和序号缺口 |
| `tools/vendor_stream.py` | 厂家输出解析（记录器、判读、主机测试共用） |
| `tools/vendor_eval.py` | R129 判读，判据写在文件头。五段（K5/v1 × 胸前/肢体，加 K5 复测）各算信号指标、HR、RR，再按事先写定的倍数归类对比。采集后只填现场 JSON |
| `host/make_dryrun.py` | 用 R125 录制伪造一次五段现场记录，走通“记录器格式 → 判读”，并核对 K5 路径的信号指标与 `r109_eval` 逐位相同。结果在 `results/dryrun_eval_r125.json`，只说明管线可用，不代表真实结果 |
