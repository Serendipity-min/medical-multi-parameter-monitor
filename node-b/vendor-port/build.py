"""厂家 F103 `_usart` 例程移植到 B 板（STM32F407）的离线构建：只编译，不连接任何设备。
V0 = 厂家原样（只含芯片/板级必要改动）；V1 = V0 + 原始码旁路（R: 字段，230400 波特）。
用法：python3 -s -E node-b/vendor-port/build.py [--out 目录]
工具链与 SDK 用环境变量 P5_ARM_TOOLCHAIN_BIN、P5_STM32F4_SDK_ROOT 指定（与 C 板构建相同），缺省为 node-b/build 下的本地副本。
输出：每个变体的 ELF/BIN/HEX/MAP 与 manifest.json（BIN SHA、源码 SHA、工具链版本、完整命令），以及 PORT-DIFF.patch。"""
import argparse
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOLCHAIN = Path(os.environ.get('P5_ARM_TOOLCHAIN_BIN', str(
    ROOT / 'node-b/build/preflight-pi-2ef8a824/arm-gnu-toolchain-14.2.rel1-x86_64-arm-none-eabi/bin')))
SDK = Path(os.environ.get('P5_STM32F4_SDK_ROOT', str(
    ROOT / 'node-b/build/firmware-handoff-20261109/STM32F4xx_DSP_StdPeriph_Lib_V1.4.0')))
EXE = '.exe' if os.name == 'nt' else ''
GCC, OBJCOPY, SIZE = (TOOLCHAIN / (n + EXE) for n in ('arm-none-eabi-gcc', 'arm-none-eabi-objcopy', 'arm-none-eabi-size'))
VENDOR = ROOT / 'ADS1292R模块资料V4.1_ECG/测试程序/STM32F103/STM32F103_FIR_ADS1292_usart/User'
BOARD = ROOT / 'node-b/firmware/biov2/实验固件'          # 本板已验证的 8 MHz HSE → 168 MHz 时钟配置与 StdPeriph V1.4.0
SRC = HERE / 'src'
APP = ['main.c', 'ADS1292.c', 'spi.c', 'EXTInterrupt.c', 'PeripheralInit.c', 'usart.c', 'Delay.c', 'LED.c', 'stm32f4xx_it.c']
PERIPH = ['misc.c', 'stm32f4xx_rcc.c', 'stm32f4xx_gpio.c', 'stm32f4xx_exti.c', 'stm32f4xx_syscfg.c', 'stm32f4xx_spi.c', 'stm32f4xx_usart.c']
DSP = ['arm_fir_f32.c', 'arm_fir_init_f32.c']
APP_LIMIT = 49152
CPU = ['-mcpu=cortex-m4', '-mthumb', '-mfpu=fpv4-sp-d16', '-mfloat-abi=hard']
# 厂家 Keil 工程宏：STM32F10X_HD,USE_STDPERIPH_DRIVER,ARM_MATH_CM3,ARM_MATH_MATRIX_CHECK,ARM_MATH_ROUNDING；换成 F4 对应项
DEFS = ['-DSTM32F40_41xxx', '-DUSE_STDPERIPH_DRIVER', '-DHSE_VALUE=8000000', '-DARM_MATH_CM4', '-D__FPU_PRESENT=1',
        '-DARM_MATH_MATRIX_CHECK', '-DARM_MATH_ROUNDING']
VARIANTS = {'v0': [], 'v1': ['-DMMPM_RAW_TAP=1', '-DMMPM_UART_BAUD=230400'],
            # 应急：现场读不到 ID 0x73 时才考虑，需单独放行
            'v1s': ['-DMMPM_RAW_TAP=1', '-DMMPM_UART_BAUD=230400', '-DMMPM_SPI_PRESCALER=SPI_BaudRatePrescaler_128']}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(cmd, log):
    log.append([str(c).replace(str(ROOT), '.') for c in cmd])   # 回执里只记相对仓库根的路径
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit(f'BUILD_FAILED exit={r.returncode}: {cmd[0]}')
    return r.stdout + r.stderr


def port_diff():
    """厂家原文件（GB18030 转 UTF-8）与移植版逐文件统一 diff，便于审查每处改动。"""
    out = []
    for name in sorted(p.name for p in SRC.iterdir()):
        orig = VENDOR / name.replace('stm32f4xx_it', 'stm32f10x_it')
        a = orig.read_bytes().decode('gb18030').replace('\r\n', '\n').splitlines(keepends=True) if orig.exists() else []
        b = (SRC / name).read_text(encoding='utf-8').splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'vendor/' + orig.name if orig.exists() else '/dev/null', 'port/' + name)
    return ''.join(out)


def build(variant, out, log):
    d = out / variant
    d.mkdir(parents=True, exist_ok=True)
    inc = ['-I' + str(p) for p in (SRC, BOARD / 'USER', BOARD / 'FWLIB/inc', SDK / 'Libraries/CMSIS/Include')]
    common = CPU + DEFS + VARIANTS[variant] + inc + ['-std=gnu99', '-ffunction-sections', '-fdata-sections', '-Wall',
                                                    '-ffile-prefix-map=' + str(ROOT) + '=.', '-g']
    objs, warnings = [], []
    units = ([(SRC / n, '-O0') for n in APP] +                      # 厂家工程 Optim=Level 0；flog 未声明 volatile，依赖 -O0
             [(BOARD / 'USER/system_stm32f4xx.c', '-O0')] +
             [(BOARD / 'FWLIB/src' / n, '-O0') for n in PERIPH] +
             [(SDK / 'Libraries/CMSIS/DSP_Lib/Source/FilteringFunctions' / n, '-O2') for n in DSP])  # 对应 Keil 预编译的优化 DSP 库
    for src, opt in units:
        obj = d / (src.stem + '.o')
        w = run([GCC, *common, opt, '-c', src, '-o', obj], log)
        if w.strip():
            warnings.append(w.strip().replace(str(ROOT), '.'))
        objs.append(obj)
    startup = SDK / 'Libraries/CMSIS/Device/ST/STM32F4xx/Source/Templates/gcc_ride7/startup_stm32f40_41xxx.s'
    obj = d / 'startup.o'
    run([GCC, *CPU, '-c', startup, '-o', obj], log)
    objs.append(obj)
    elf = d / 'vendor_port.elf'
    run([GCC, *CPU, *objs, '-T', HERE / 'f407_48k.ld', '--specs=nano.specs', '--specs=nosys.specs', '-u', '_printf_float',
         '-Wl,--gc-sections', '-Wl,-Map=' + str(d / 'vendor_port.map'), '-o', elf, '-lm'], log)
    run([OBJCOPY, '-O', 'binary', elf, d / 'vendor_port.bin'], log)
    run([OBJCOPY, '-O', 'ihex', elf, d / 'vendor_port.hex'], log)
    size = run([SIZE, '-A', elf], log)
    image = (d / 'vendor_port.bin').read_bytes()
    sp, pc = int.from_bytes(image[:4], 'little'), int.from_bytes(image[4:8], 'little')
    checks = {'size_ok': len(image) <= APP_LIMIT,
              'stack_in_ram': 0x20000000 < sp <= 0x20020000 and sp % 8 == 0,
              'reset_in_image': bool(pc & 1) and 0x08000000 <= (pc & ~1) < 0x08000000 + len(image)}
    if not all(checks.values()):
        raise SystemExit(f'IMAGE_CHECK_FAILED {variant} {checks}')
    return {'variant': variant, 'bin_bytes': len(image), 'bin_sha256': sha(d / 'vendor_port.bin'),
            'hex_sha256': sha(d / 'vendor_port.hex'), 'initial_sp': hex(sp), 'reset_vector': hex(pc), 'checks': checks,
            'flags': VARIANTS[variant], 'compiler_warnings': warnings, 'size_A': size}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = a.out or ROOT / 'node-b/build' / ('vendor-port-' + stamp)
    log = []
    version = subprocess.run([str(GCC), '--version'], capture_output=True, text=True).stdout.splitlines()[0]
    results = [build(v, out, log) for v in VARIANTS]
    diff = port_diff()
    (HERE / 'PORT-DIFF.patch').write_text(diff, encoding='utf-8')
    sources = {str(p.relative_to(ROOT)): sha(p) for p in sorted(SRC.iterdir())}
    sources.update({str(p.relative_to(ROOT)): sha(p) for p in (HERE / 'f407_48k.ld', Path(__file__))})
    manifest = {'scope': 'OFFLINE_BUILD_ONLY_NO_DEVICE', 'utc': stamp, 'gcc': version, 'toolchain_dir': str(TOOLCHAIN).replace(str(ROOT), '.'),
                'sdk': str(SDK).replace(str(ROOT), '.'), 'board_files': {str(p.relative_to(ROOT)): sha(p) for p in
                                                 (BOARD / 'USER/stm32f4xx.h', BOARD / 'USER/system_stm32f4xx.c', BOARD / 'USER/stm32f4xx_conf.h')},
                'sources': sources, 'port_diff_sha256': sha(HERE / 'PORT-DIFF.patch'), 'variants': results, 'commands': log}
    (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if '14.2.1' not in version:
        print('警告：编译器不是 Arm GNU 14.2.1，SHA 与卡上不可比', file=sys.stderr)
    for r in results:
        print(f"{r['variant']}: {r['bin_bytes']} B  SHA-256 {r['bin_sha256']}  警告 {len(r['compiler_warnings'])} 条")
    print('输出目录', out)


if __name__ == '__main__':
    main()
