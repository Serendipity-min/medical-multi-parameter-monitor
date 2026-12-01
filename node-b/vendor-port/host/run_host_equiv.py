"""主机等价测试：移植版厂家 main.c（原样，-O0）+ CMSIS arm_fir_f32 在主机上运行，与离线复刻 vendor_cmp.py 逐样本比较。
检验三件事：
  1. 移植没有改变厂家算法：C 输出的心率（C:）与 Python 复刻逐样本相同（预热之后）；滤波输出 A: 只允许浮点舍入级差异；
  2. V1 旁路不影响厂家输出：V1 的 A/B/C 与 V0 逐字节相同；
  3. V1 的 R: 字段能还原注入的原始码，序号连续。
输入：合成心电（总能运行）；若本地有 MQTT 录制（../../docs/PI-REVIEW/analysis-r83-r96/r83-capture/，受限、不入库），另跑 R127 模拟器段与 R125 真人段。
用法：python3 -s -E node-b/vendor-port/host/run_host_equiv.py（需 gcc、numpy、scipy）。不连接任何设备。"""
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
from scipy.signal import lfilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SDK = Path(os.environ.get('P5_STM32F4_SDK_ROOT', str(ROOT / 'node-b/build/firmware-handoff-20261109/STM32F4xx_DSP_StdPeriph_Lib_V1.4.0')))
R98 = ROOT / 'node-b/docs/PI-REVIEW/analysis-r83-r96/scripts/r98'
OUT = ROOT / 'node-b/build/vendor-port-host'
sys.path.insert(0, str(HERE.parent / 'tools'))
import vendor_stream  # noqa: E402

cwd = os.getcwd(); os.chdir(R98); sys.path.insert(0, str(R98))
import vendor_cmp  # noqa: E402  厂家 FIR 系数从厂家 main.c 读取，路径相对 r98 目录
os.chdir(cwd)
WARM = 2001          # 厂家 Peak/BPM_LH/BPM 未初始化，第 2001 点刷新极值之后状态才确定


def build(variant):
    OUT.mkdir(parents=True, exist_ok=True)
    exe = OUT / ('harness_' + variant)
    dsp = SDK / 'Libraries/CMSIS/DSP_Lib/Source/FilteringFunctions'
    flags = ['-DMMPM_RAW_TAP=1'] if variant == 'v1' else []
    inc = ['-I', str(HERE), '-I', str(HERE.parent / 'src')]
    objs = []
    for src, opt, extra in ((HERE.parent / 'src/main.c', '-O0', ['-Dmain=vendor_main']), (HERE / 'harness.c', '-O0', []),
                            (dsp / 'arm_fir_f32.c', '-O2', []), (dsp / 'arm_fir_init_f32.c', '-O2', [])):
        obj = OUT / f'{variant}_{src.stem}.o'
        subprocess.run(['gcc', '-std=gnu99', opt, '-ffp-contract=off', '-w', *flags, *extra, *inc, '-c', str(src), '-o', str(obj)], check=True)
        objs.append(str(obj))
    subprocess.run(['gcc', *objs, '-o', str(exe), '-lpthread', '-lm'], check=True)
    return exe


def run(exe, ch1, ch2):
    data = ''.join(f'{a} {b}\n' for a, b in zip(ch1, ch2)).encode()
    import time; time.sleep(0)
    r = subprocess.run([str(exe)], input=data, capture_output=True, check=True, timeout=900)
    samples, junk, _ = vendor_stream.parse(r.stdout + b'B:')   # 补一个组头，让最后一组被消费
    return samples, junk, r.stdout


def reference(ch2):
    """vendor_cmp 的复刻：offset-binary → float32 → FIR → float32；峰检用 t=4k ms（无缺口时等于厂家的 point_cnt×4）。"""
    x = (np.asarray(ch2, dtype=np.int64) + 8388608).astype(np.float32).astype(np.float64)
    y = lfilter(vendor_cmp.BPF, 1.0, x).astype(np.float32)
    t = np.arange(len(y)) * 4.0
    ev = vendor_cmp.vendor_peaks(t, y, 2000)
    return y, ev


def compare(name, ch1, ch2, exe0, exe1):
    s0, junk0, raw0 = run(exe0, ch1, ch2)
    s1, junk1, raw1 = run(exe1, ch1, ch2)
    n = len(ch2)
    ok_count = len(s0) == n and len(s1) == n and junk0 == 0 and junk1 == 0
    y, ev = reference(ch2)
    # 逐样本：厂家每样本打印“当前 BPM”；复刻在检测时刻更新、其余保持
    k_ev = [int(round(e[0] / 4)) for e in ev]
    first = next((i for i, k in enumerate(k_ev) if k > WARM), None)
    start = k_ev[first + 1] if first is not None and first + 1 < len(k_ev) else n
    held, j = np.full(n, np.nan), 0
    for k in range(n):
        while j < len(k_ev) and k_ev[j] <= k:
            j += 1
        if j:
            held[k] = ev[j - 1][1]
    c = np.array([s['c'] for s in s0[:n]])
    a_c = np.array([s['a'] for s in s0[:n]], dtype=np.int64)
    a_py = y[:len(a_c)].astype(np.int64)
    sel = np.arange(start, min(n, len(c)))
    bpm_same = int(np.sum(np.round(held[sel], 2) == np.round(c[sel], 2)))
    # 拆开两种来源：把 C 自己的滤波输出 A 交给复刻峰检，检查检测逻辑本身是否逐样本一致
    ev_c = vendor_cmp.vendor_peaks(np.arange(len(a_c)) * 4.0, a_c.astype(np.float64), 2000)
    k_c = [int(round(e[0] / 4)) for e in ev_c]
    f2 = next((i for i, k in enumerate(k_c) if k > WARM), None)
    start2 = k_c[f2 + 1] if f2 is not None and f2 + 1 < len(k_c) else n
    held2, j = np.full(n, np.nan), 0
    for k in range(n):
        while j < len(k_c) and k_c[j] <= k:
            j += 1
        if j:
            held2[k] = ev_c[j - 1][1]
    sel2 = np.arange(start2, min(n, len(c)))
    logic_same = int(np.sum(np.round(held2[sel2], 2) == np.round(c[sel2], 2)))
    a_diff = np.abs(a_c[WARM:] - a_py[WARM:len(a_c)])
    # 厂家 Peak/BPM_LH/BPM 未初始化，两个构建的栈残留不同，只能比较预热之后（第二次检出起）
    v1_same = [(x['a'], x['b'], x['c']) for x in s0[start2:]] == [(x['a'], x['b'], x['c']) for x in s1[start2:]]
    v1_warm_diff = sum((x['a'], x['b'], x['c']) != (y['a'], y['b'], y['c']) for x, y in zip(s0[:start2], s1[:start2]))
    rt = all(x.get('ch1') == int(p) and x.get('ch2') == int(q) for x, p, q in zip(s1, ch1, ch2))
    seq_ok = [x.get('seq') for x in s1] == [(i + 1) & 0xFFFF for i in range(len(s1))]
    bpm_vals = c[sel][np.isfinite(c[sel])]
    print(f'== {name}：{n} 样本（{n / 250:.0f} s）')
    print(f'  组数 V0 {len(s0)}、V1 {len(s1)}，杂字节 {junk0}/{junk1} → {"OK" if ok_count else "FAIL"}')
    print(f'  检测逻辑：复刻峰检吃 C 的滤波输出，第 {start2} 点起逐样本心率相同 {logic_same}/{len(sel2)}')
    print(f'  端到端（复刻用 float64 滤波）：第 {start} 点起相同 {bpm_same}/{len(sel)}（{100 * bpm_same / max(len(sel), 1):.2f}%）；C 心率中位 {np.median(bpm_vals) if len(bpm_vals) else float("nan"):.2f}')
    print(f'  滤波输出 A：|C−复刻| 最大 {a_diff.max() if len(a_diff) else 0} 码，非零 {int(np.sum(a_diff > 0))}/{len(a_diff)}（浮点舍入级）')
    print(f'  V1 的 A/B/C 与 V0 相同（预热后）→ {"OK" if v1_same else "FAIL"}（预热段不同 {v1_warm_diff} 组，来自未初始化变量）；R: 还原原始码 → {"OK" if rt else "FAIL"}；序号连续 → {"OK" if seq_ok else "FAIL"}')
    # 判定：检测逻辑必须逐样本相同；端到端只允许滤波舍入造成的少量差异（≥99%）
    passed = (ok_count and v1_same and rt and seq_ok and logic_same == len(sel2)
              and bpm_same >= .99 * len(sel) and (len(a_diff) == 0 or a_diff.max() <= 2))
    print(f'  → {"PASS" if passed else "FAIL"}')
    return passed


def synthetic(seconds=120, bpm=60.0, seed=1):
    """合成：CH2 心电（每拍一个 QRS 高斯峰 + T 波 + 白噪声，按增益 6 约 20.8 码/µV），CH1 呼吸 0.25 Hz 正弦 + 直流。"""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * 250)) / 250.0
    ph = (t * bpm / 60.0) % 1.0
    ecg_uv = 1000 * np.exp(-((ph - 0.3) / 0.012) ** 2) + 250 * np.exp(-((ph - 0.6) / 0.05) ** 2) + rng.normal(0, 15, len(t))
    ch2 = np.round(ecg_uv * 20.8).astype(int)
    ch1 = np.round(300000 + 20000 * np.sin(2 * np.pi * 0.25 * t)).astype(int)
    return ch1, ch2


def recording(f, day, start, end):
    """MQTT 录制段：心电 µV → 码（与 vendor_cmp 相同的换算）；呼吸 50 Hz 线性插值到 250 Hz。缺口不补，直接拼接（两边输入相同即可）。"""
    os.chdir(R98)
    try:
        w, _ = vendor_cmp.load(vendor_cmp.CAP + f)
    finally:
        os.chdir(cwd)
    a, b = vendor_cmp.at(day, start), vendor_cmp.at(day, end)
    e = [(t, v) for t, v in w['ecg'] if a <= t < b]
    te = np.array([x[0] for x in e]); ch2 = np.round(np.array([x[1] * 1000 for x in e]) / vendor_cmp.UV_PER_CODE).astype(int)
    tr = np.array([x[0] for x in w['resp']]); vr = np.array([x[1] * vendor_cmp.K_RESP for x in w['resp']])
    ch1 = np.round(np.interp(te, tr, vr)).astype(int)
    return ch1, ch2


def main():
    exe0, exe1 = build('v0'), build('v1')
    results = [compare('合成 60 bpm', *synthetic(), exe0, exe1), compare('合成 100 bpm', *synthetic(bpm=100.0, seed=2), exe0, exe1)]
    if (R98 / '../../r83-capture').exists():
        results.append(compare('R127 模拟器 60 bpm（14:30–14:40）', *recording('r127l1-20261127T062553Z-gateway.jsonl', 27, '14:30:00', '14:40:00'), exe0, exe1))
        results.append(compare('R125 真人（10:27:10–10:41:00）', *recording('r125human-20261127T020900Z-node-ab.jsonl', 27, '10:27:10', '10:41:00'), exe0, exe1))
    else:
        print('（无本地录制，只跑合成输入）')
    print('总判定 →', 'PASS' if all(results) else 'FAIL')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
