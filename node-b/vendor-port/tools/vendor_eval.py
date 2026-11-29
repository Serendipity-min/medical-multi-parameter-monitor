"""R129 四格对比判读：两种程序（k5 = 板上冻结固件 R125 K5；v1 = 厂家例程移植版）× 两种贴法（chest = 胸前 R121 §2；
limb = 厂家贴法，右手腕 + 两脚踝），另加回滚后的 K5 胸前复测⑤，用来估计时间漂移。
判据在采集前写定，采集后只填现场记录 JSON，不改本文件。
用法：python3 -s -E vendor_eval.py <现场记录.json>（需 numpy、scipy、gcc）。只读文件，不连接设备。结果写在现场记录旁的 r129_eval.json。

现场记录 JSON（时刻为北京时间 hh:mm:ss，取已校时笔记本的钟表，误差约 ±3 s）：
  date "YYYY-MM-DD"；volunteer 代号；mqtt  MQTT 录制路径（A 的 pr/ppg，B 的 ecg/hr/rr）
  variant  刷入的厂家镜像 "v1"（v0 只有厂家心率，没有 BIO_V2 重放）；serial_dir  v1 段的记录器目录（raw.bin、index.jsonl），没有 v1 段写 null
  segments [{"id": "1".."5", "program": "k5"|"v1", "placement": "chest"|"limb", "t0": 节拍器开始时刻, "count180": T0 起 180 s 呼吸累计数或 null}]
  offcard  卡外动作时刻列表（站起、碰电极或导联线等），没有写 []

每段：判定窗 T0+10 s 到 T0+180 s，每秒一个评分时刻；参照为 A 的 PR（VALID，±1 s 内配对）。
  信号：QRS 峰峰值、稳健 SNR、0.5–5 / 5–25 / 45–55 Hz 幅度（µV），口径同 bottleneck_hr.py（r109_eval.ensemble/bands），
    都算在 BIO_V2 检测带波形上。K5 段取 MQTT 上传波形；v1 段把原始码按增益折算到 K5 的码值（心电 ×4/6、呼吸 ×4/12）
    后离线喂冻结 BIO_V2，取它的检测带输出。两边因此同一算法、同一单位，差别来自寄存器配置、贴法和时间。
  HR（BIO_V2）：有效率 = 有效时刻 / 评分时刻；一致率 = 有效且与 PR 相差 ≤10% / 有效且有配对。
    K5 取板上 HR 帧（2 s 内最近一帧），v1 取离线重放。达标线只作对照：有效率 ≥80% 且一致率 ≥80%。
  HR（厂家，仅 v1 段）：当时显示值（最近一次 C:）与 PR 相差 ≤10% 的比例；厂家没有“无效”，每个时刻都算一次输出。
  RR：T0+45 s 到 T0+180 s，真值 = count180 / 3，缺失则 NOT_EVALUATED。BIO_V2 R1：有效 ≥40% 且 ≥90% 在 ±2 次/分以内。厂家 NOT_PROVIDED。
  前提（不满足则该段 NOT_EVALUATED）：v1 串口样本率 245–255/s，K5 上传心电覆盖 ≥90%；PR 配对覆盖 ≥80%；窗内无 offcard 动作。

对比：比值 = 后者 / 前者，倍数 d = max(比值, 1/比值)。只有一位志愿者、一次测试：
  d < 1.3 → NO_DIFF；1.3 ≤ d < 1.5 → TREND_ONLY（不下结论）；d ≥ 1.5 → DIFF。
  跨过刷写的对比（硬件配置）再与同一指标的漂移倍数（⑤/①）比较：不超过漂移 → WITHIN_DRIFT；没有⑤ → 注明 DRIFT_NOT_MEASURED。
  贴法 ②/①（K5）、③/④（v1）；硬件配置 ④/①（胸前）、③/②（肢体）；漂移 ⑤/①；算法：③④ 段内厂家对 BIO_V2（同一份原始码）。
只记录：厂家显示值中位数与 5/95 分位、削顶帧、导联脱落位、杂字节、v1 序号缺口、按厂家思路补的呼吸率基线。"""
import ctypes as C
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
from scipy.signal import lfilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R98 = ROOT / 'node-b/docs/PI-REVIEW/analysis-r83-r96/scripts/r98'
BIO = ROOT / 'node-b/firmware/biov2/实验固件/HARDWARE/bio_v2.c'
sys.path.insert(0, str(HERE))
import vendor_stream  # noqa: E402
_cwd = os.getcwd(); os.chdir(R98); sys.path.insert(0, str(R98))
import vendor_cmp  # noqa: E402  厂家 LPF 系数、三点峰检复刻、检测带码 → µV
import load2  # noqa: E402  MQTT 读取，与 bottleneck_hr.py 相同
os.chdir(_cwd)
TZ = datetime.timezone(datetime.timedelta(hours=8))
GAIN = {'ch2': 4 / 6, 'ch1': 4 / 12}   # 厂家 CH2SET 0x00 增益 6、CH1SET 0x60 增益 12 → K5 的增益 4
CLIP = 8304721
METRICS = ['qrs_pp_uV', 'snr', 'band_0p5_5_uV', 'band_5_25_uV', 'mains_45_55_uV']
LABEL = {'qrs_pp_uV': 'QRS', 'snr': 'SNR', 'band_0p5_5_uV': '0.5–5Hz', 'band_5_25_uV': '5–25Hz', 'mains_45_55_uV': '工频'}
PAIRS = [('贴法（K5）', '1', '2', False), ('贴法（v1）', '4', '3', False),
         ('硬件配置（胸前）', '1', '4', True), ('硬件配置（肢体）', '2', '3', True), ('时间漂移', '1', '5', False)]


def at(date, hhmmss):
    return int(datetime.datetime.fromisoformat(f'{date}T{hhmmss}').replace(tzinfo=TZ).timestamp() * 1000)


def load_serial(d):
    """字节流 → 样本，并给每个样本估计产生时刻（UTC ms）：
    样本序号 k（V1 用展开后的 seq，V0 用解析顺序）对收到时刻做直线拟合，再把截距下移到残差的 1% 分位（收到总比产生晚）。"""
    d = Path(d)
    data = (d / 'raw.bin').read_bytes()
    idx = [json.loads(x) for x in (d / 'index.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    samples, junk, _ = vendor_stream.parse(data + b'B:')
    ends = np.array([x['offset'] + x['n'] for x in idx]); utc = np.array([x['utc_ns'] / 1e6 for x in idx])
    recv = utc[np.searchsorted(ends, [s['pos'] + 1 for s in samples], side='left').clip(0, len(utc) - 1)]
    if samples and 'seq' in samples[0]:
        k, prev, base = [], None, 0
        for s in samples:
            if prev is not None and s['seq'] < prev:
                base += 0x10000
            prev = s['seq']; k.append(base + s['seq'])
        k = np.array(k)
    else:
        k = np.arange(len(samples))
    slope, icpt = np.polyfit(k, recv, 1)
    res = recv - (slope * k + icpt)
    t = slope * k + icpt + np.percentile(res, 1)
    return samples, k, t, junk, slope


def bio_lib():
    out = ROOT / 'node-b/build/vendor-port-host'; out.mkdir(parents=True, exist_ok=True)
    so = out / 'bio_v2_host.so'
    subprocess.run(['gcc', '-std=c99', '-O2', '-ffp-contract=off', '-shared', '-fPIC', str(BIO), '-o', str(so), '-lm'], check=True)
    lib = C.CDLL(str(so))
    lib.BioV2_Init.argtypes = [C.c_uint32]
    lib.BioV2_Process.argtypes = [C.c_int32, C.c_int32, C.c_uint32, C.c_uint32, C.c_uint8]
    lib.BioV2_GetHeart.argtypes = [C.POINTER(C.c_uint16), C.c_uint32]; lib.BioV2_GetHeart.restype = C.c_uint8
    lib.BioV2_GetResp.argtypes = [C.POINTER(C.c_uint16), C.c_uint32]; lib.BioV2_GetResp.restype = C.c_uint8
    lib.BioV2_EcgWave.restype = C.c_int32
    return lib


def bio_replay(samples, k, t):
    """冻结 BIO_V2（R125 K5 源码，ALC 关、R1 开）离线吃整段 v1 原始码，先按增益折算到 K5 的码值。
    返回逐样本检测带波形（µV），以及每个整秒时刻的 HR、RR：{时刻: (值, 有效)}；整秒时刻读数前，只处理产生时刻不晚于它的样本。"""
    lib = bio_lib(); base = int(t[0]) - 1000
    lib.BioV2_Init(C.c_uint32(int(t[0]) - base))
    hr, rr, wave, r = {}, {}, np.empty(len(samples)), C.c_uint16()
    x = (int(t[0]) // 1000 + 1) * 1000
    for j, s in enumerate(samples):
        while x < t[j]:
            v = lib.BioV2_GetHeart(C.byref(r), C.c_uint32(x - base)); hr[x] = (int(r.value), bool(v))
            v = lib.BioV2_GetResp(C.byref(r), C.c_uint32(x - base)); rr[x] = (int(r.value), bool(v))
            x += 1000
        lib.BioV2_Process(int(round(s['ch2'] * GAIN['ch2'])), int(round(s['ch1'] * GAIN['ch1'])),
                          C.c_uint32(int(t[j]) - base), C.c_uint32(int(k[j]) & 0xFFFFFFFF), 0)
        wave[j] = int(lib.BioV2_EcgWave() * 126877696 / 209715175)   # 显示量 → µV，向零截断，同 canopen/ecg_units.h（K5 上传口径）
    return wave, hr, rr


def baseline_rr(samples, t):
    """按厂家思路补的呼吸率（不是厂家代码）：原始 CH1 → 厂家 2 Hz 低通（float64、不加偏置）→ 三点峰检，极值 32 s 刷新、最小间隔 1.5 s。"""
    y = lfilter(vendor_cmp.LPF, 1.0, np.array([s['ch1'] for s in samples], dtype=np.float64))
    return vendor_cmp.vendor_peaks(t, y, 8000, 1500, integer=False)


def ensemble(t, v, pt, pv, A, B):
    """r109_eval.ensemble 的数组版，同口径：PPG 峰锁定的 ECG 集合平均。返回 (拍数, QRS 峰峰值 µV, 稳健 SNR, 主峰符号) 或 None。"""
    m = (t >= A - 1000) & (t < B + 1000); t, v = t[m], v[m]
    p = (pt >= A) & (pt < B); pt, pv = pt[p], pv[p]
    if len(pt) < 500 or len(t) < 2500:
        return None
    sm = pv - np.convolve(pv, np.ones(51), 'same') / np.convolve(np.ones_like(pv), np.ones(51), 'same'); thr = .5 * sm.std(); last = -1e9
    acc = np.zeros(250); n = 0
    for i in range(1, len(sm) - 1):
        if sm[i] > thr and sm[i] >= sm[i - 1] and sm[i] > sm[i + 1] and pt[i] - last > 400:
            last = pt[i]; i0 = int(np.searchsorted(t, pt[i] - 900))
            if i0 + 250 < len(t) and abs(t[i0 + 249] - (pt[i] - 900 + 996)) < 20:
                acc += v[i0:i0 + 250]; n += 1
    if n < 10:
        return None
    a = acc / n; a -= np.median(a); kk = int(np.argmax(abs(a)))
    blk = [v[(t >= s) & (t < s + 10000)].std() for s in range(A, B - 9999, 10000) if ((t >= s) & (t < s + 10000)).sum() > 2000]
    return n, float(np.ptp(a[max(0, kk - 25):kk + 25])), float(abs(a[kk]) / np.median(blk)) if blk else float('nan'), float(np.sign(a[kk]))


def bands(t, v, A, B):
    """r109_eval.bands 的数组版，同口径：10 s 块 0.5–5、5–25、45–55 Hz 幅度（µV）取中位数。"""
    m = (t >= A) & (t < B); t, v = t[m], v[m]; out = []
    for s in range(A, B - 9999, 10000):
        x = v[(t >= s) & (t < s + 10000)]
        if len(x) < 2000:
            continue
        x = x[:len(x) // 250 * 250]; fr = np.fft.rfftfreq(len(x), 1 / 250); X = abs(np.fft.rfft(x - x.mean())) ** 2 * 2 / len(x) ** 2
        out.append([np.sqrt(X[(fr >= a) & (fr < b)].sum()) for a, b in [(0.5, 5), (5, 25), (45, 55)]])
    return [float(x) for x in np.median(out, axis=0)] if out else [float('nan')] * 3


def signal(t, v, pt, pv, A, B):
    e = ensemble(t, v, pt, pv, A, B); b = bands(t, v, A, B)
    return {'beats': e[0] if e else 0, 'qrs_pp_uV': round(e[1], 1) if e else None, 'snr': round(e[2], 2) if e else None,
            'main_peak': ('正' if e[3] > 0 else '负') if e else None,
            'band_0p5_5_uV': round(b[0], 1), 'band_5_25_uV': round(b[1], 1), 'mains_45_55_uV': round(b[2], 1)}


def held(times, values, x, max_age=None):
    i = np.searchsorted(times, x, side='right') - 1
    return values[i] if i >= 0 and (max_age is None or x - times[i] <= max_age) else None


def pr_ref(pr, x):
    c = [p for p in pr if abs(p[0] - x) <= 1000]
    return min(c, key=lambda p: abs(p[0] - x))[1] if c else None


def hr_score(inst, refs, get, pre):
    val = [x for x in inst if get(x)[1]]; vp = [x for x in val if refs[x]]
    agree = sum(abs(get(x)[0] - refs[x]) <= .1 * refs[x] for x in vp)
    return {'valid': len(val), 'instants': len(inst), 'valid_rate': round(len(val) / len(inst), 3), 'agree_10pct': agree,
            'paired_valid': len(vp), 'agree_rate': round(agree / max(len(vp), 1), 3),
            'verdict': ('PASS' if len(val) >= .8 * len(inst) and vp and agree >= .8 * len(vp) else 'FAIL') if pre else 'NOT_EVALUATED'}


def rr_score(inst, truth, get, pre):
    rv = [x for x in inst if get(x)[1]]; good = sum(abs(get(x)[0] - truth) <= 2 for x in rv) if truth else None
    verdict = 'NOT_EVALUATED' if truth is None or not pre else ('PASS' if len(rv) >= .4 * len(inst) and rv and good >= .9 * len(rv) else 'FAIL')
    return {'valid': len(rv), 'instants': len(inst), 'within_2': good, 'verdict': verdict}


def evaluate_segment(F, seg, M, S):
    date = F['date']; T0 = at(date, seg['t0']); A, B = T0 + 10000, T0 + 180000
    inst = list(range(A, B, 1000)); rr_inst = list(range(T0 + 45000, B, 1000))
    truth = seg['count180'] / 3 if seg.get('count180') else None
    hit = [x for x in F.get('offcard', []) if T0 <= at(date, x) <= B]
    refs = {x: pr_ref(M['pr'], x) for x in inst}; cover = sum(1 for x in inst if refs[x]) / len(inst)
    rep = {'id': seg['id'], 'program': seg['program'], 'placement': seg['placement'], 'T0': seg['t0'], 'window': 'T0+10 s–T0+180 s',
           'pr_coverage': round(cover, 3), 'offcard': hit}
    if seg['program'] == 'k5':
        te, ve = M['ecg']
        rate = int(((te >= A) & (te < B)).sum()) / ((B - A) / 4)
        rep['ecg_upload_coverage'] = round(rate, 3); ok_rate = rate >= .9; why_rate = f'上传心电覆盖 {100 * rate:.0f}%'
        hr_get = lambda x: (lambda f: (f[1], f[2] == 'VALID') if f else (None, False))(held(M['hr_t'], M['hr'], x, 2000))
        rr_get = lambda x: (lambda f: (f[1], f[2] == 'VALID') if f else (None, False))(held(M['rr_t'], M['rr'], x, 2000))
        sig = signal(te, ve, *M['ppg'], A, B)
    else:
        if S is None:
            raise SystemExit('v1 段需要 serial_dir')
        t = S['t']; m = (t >= A) & (t < B)
        rate = m.sum() / ((B - A) / 1000)
        rep['sample_rate'] = round(float(rate), 1); ok_rate = 245 <= rate <= 255; why_rate = f'串口样本率 {rate:.1f}/s'
        sig = signal(t, S['wave'], *M['ppg'], A, B) if S['wave'] is not None else None
        hr_get = lambda x: S['hr'].get(x, (None, False)); rr_get = lambda x: S['rr'].get(x, (None, False))
        w = [s for s, keep in zip(S['samples'], m) if keep]
        rep['raw'] = {'clipped_ch1': sum(abs(s['ch1']) >= CLIP for s in w), 'clipped_ch2': sum(abs(s['ch2']) >= CLIP for s in w)}
        if 'status' in (w[0] if w else {}):
            rep['raw']['lead_off_bits_frac'] = round(float(np.mean([(s['status'] >> 15) & 0x1F != 0 for s in w])), 3)
    pre = ok_rate and cover >= .8 and not hit
    why = [why_rate] if not ok_rate else []
    why += [f'PR 覆盖 {100 * cover:.0f}%'] if cover < .8 else []
    why += [f'卡外动作 {hit}'] if hit else []
    rep['precondition'] = 'OK' if pre else 'NOT_MET: ' + '；'.join(why)
    rep['signal'] = sig
    rep['rr_truth'] = truth
    if seg['program'] == 'v1':
        vend = [(x, held(S['t'], S['c'], x)) for x in inst if refs[x]]
        ok = sum(v is not None and np.isfinite(v) and abs(v - refs[x]) <= .1 * refs[x] for x, v in vend)
        disp = np.array([v for _, v in vend if v is not None and np.isfinite(v)])
        rep['vendor_hr'] = {'instants': len(vend), 'agree_10pct': ok, 'agree_rate': round(ok / max(len(vend), 1), 3),
                            'median': round(float(np.median(disp)), 1) if len(disp) else None,
                            'p5_p95': [round(float(np.percentile(disp, q)), 1) for q in (5, 95)] if len(disp) else None,
                            'verdict': ('PASS' if ok >= .8 * len(vend) else 'FAIL') if pre else 'NOT_EVALUATED'}
        rep['vendor_rr'] = 'NOT_PROVIDED'
        if S['bl']:
            bl = [v for v in (held(S['bl_t'], S['bl_v'], x) for x in rr_inst) if v is not None]
            rep['baseline_rr_record_only'] = {'outputs': len(bl), 'within_2': sum(abs(v - truth) <= 2 for v in bl) if truth else None,
                                              'median': round(float(np.median(bl)), 1) if bl else None}
    if seg['program'] == 'k5' or S['wave'] is not None:
        rep['bio_v2_hr'] = hr_score(inst, refs, hr_get, pre)
        rep['bio_v2_rr'] = rr_score(rr_inst, truth, rr_get, pre)
    return rep


def contrasts(segs):
    by = {s['id']: s for s in segs}
    usable = lambda i: i in by and by[i]['precondition'] == 'OK' and by[i]['signal'] and by[i]['signal']['qrs_pp_uV'] is not None

    def ratio(a, b, k):
        x, y = by[a]['signal'][k], by[b]['signal'][k]
        return y / x if x and y else None

    out = []
    for name, a, b, cross in PAIRS:
        row = {'contrast': name, 'ratio_of': f'{b}/{a}'}
        if not (usable(a) and usable(b)):
            row['result'] = 'NOT_EVALUATED'; out.append(row); continue
        for k in METRICS:
            r = ratio(a, b, k)
            if r is None:
                row[k] = None; continue
            d = max(r, 1 / r); cls = 'NO_DIFF' if d < 1.3 else 'TREND_ONLY' if d < 1.5 else 'DIFF'
            if cross and cls != 'NO_DIFF':
                rd = ratio('1', '5', k) if usable('1') and usable('5') else None
                cls = cls + '；DRIFT_NOT_MEASURED' if rd is None else 'WITHIN_DRIFT' if d <= max(rd, 1 / rd) else cls
            row[k] = {'ratio': round(r, 2), 'class': cls}
        hv = lambda i, f: by[i].get('bio_v2_hr', {}).get(f)
        row['bio_v2_hr_valid_rate'] = [hv(a, 'valid_rate'), hv(b, 'valid_rate')]
        row['bio_v2_hr_agree_rate'] = [hv(a, 'agree_rate'), hv(b, 'agree_rate')]
        out.append(row)
    algo = [{'segment': s['id'], 'placement': s['placement'], 'vendor_agree_rate': s['vendor_hr']['agree_rate'],
             'bio_v2_valid_rate': s.get('bio_v2_hr', {}).get('valid_rate'), 'bio_v2_agree_rate': s.get('bio_v2_hr', {}).get('agree_rate'),
             'precondition': s['precondition']} for s in segs if 'vendor_hr' in s]
    out.append({'contrast': '算法（同一份原始码）', 'segments': algo})
    return out


def table(rep):
    f = lambda v, n=0: '—' if v is None else f'{v:.{n}f}'
    lines = ['段 程序 贴法  前提 | QRS µV  SNR | 0.5–5  5–25  45–55 µV | BIO HR 有效/一致 | 厂家 HR 一致 | R1 有效/±2 | 呼吸真值']
    for s in rep['segments']:
        g = s['signal'] or {}; h = s.get('bio_v2_hr', {}); r = s.get('bio_v2_rr', {})
        lines.append(f"{s['id']}  {s['program']:3s} {s['placement']:5s} {'OK' if s['precondition'] == 'OK' else '× '} | {f(g.get('qrs_pp_uV')):>6} {f(g.get('snr'), 2):>5} | "
                     f"{f(g.get('band_0p5_5_uV')):>5} {f(g.get('band_5_25_uV')):>5} {f(g.get('mains_45_55_uV'), 1):>6} | "
                     f"{f(h.get('valid_rate'), 2):>4}/{f(h.get('agree_rate'), 2):<4} | {f(s.get('vendor_hr', {}).get('agree_rate'), 2):>6} | "
                     f"{r.get('valid', '—')}/{r.get('instants', '—')} ±2:{r.get('within_2', '—')} | {f(s['rr_truth'], 1)}")
    for c in rep['contrasts'][:-1]:
        cells = '  '.join(f"{LABEL[k]}×{c[k]['ratio']}({c[k]['class']})" for k in METRICS if c.get(k))
        lines.append(f"{c['contrast']} {c['ratio_of']}: {cells or c.get('result')}")
    return '\n'.join(lines)


def main():
    path = Path(sys.argv[1]); F = json.load(open(path, encoding='utf-8'))
    w, sc, _ = load2.load(F['mqtt'])
    M = {'pr': [(x[0], x[1]) for x in sc['pr'] if x[2] == 'VALID' and x[1]],
         'ecg': (np.array([x[0] for x in w['ecg']]), np.array([x[1] * 1000 for x in w['ecg']])),
         'ppg': (np.array([x[0] for x in w['ppg']]), np.array([x[1] for x in w['ppg']], float)),
         'hr': sc['hr'], 'hr_t': np.array([x[0] for x in sc['hr']]), 'rr': sc['rr'], 'rr_t': np.array([x[0] for x in sc['rr']])}
    S, serial = None, None
    if any(s['program'] == 'v1' for s in F['segments']):
        samples, k, t, junk, slope = load_serial(F['serial_dir'])
        has_raw = bool(samples) and 'seq' in samples[0]
        if has_raw != (F['variant'] == 'v1'):
            raise SystemExit('VARIANT_MISMATCH：记录里有无 R: 字段与 variant 不符')
        wave, hr, rr = bio_replay(samples, k, t) if has_raw else (None, {}, {})
        bl = baseline_rr(samples, t) if has_raw else []
        S = {'samples': samples, 't': t, 'c': np.array([s['c'] for s in samples]), 'wave': wave, 'hr': hr, 'rr': rr, 'bl': bl,
             'bl_t': np.array([e[0] for e in bl]), 'bl_v': np.array([e[1] for e in bl])}
        serial = {'samples': len(samples), 'junk_bytes': junk, 'v1_seq_gaps': int(np.sum(np.diff(k) != 1)) if has_raw else None,
                  'ms_per_sample_fit': round(float(slope), 5), 'span_s': round(float((t[-1] - t[0]) / 1000), 1) if len(t) else 0}
    segs = [evaluate_segment(F, s, M, S) for s in F['segments']]
    report = {'card': 'R129', 'design': '2 程序 × 2 贴法 + 回滚后复测', 'variant': F.get('variant'), 'volunteer': F['volunteer'],
              'date': F['date'], 'serial': serial, 'segments': segs, 'contrasts': contrasts(segs)}
    out = path.with_name('r129_eval.json')
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                   encoding='utf-8')
    print(table(report))
    print('结果已写入', out)


if __name__ == '__main__':
    main()
