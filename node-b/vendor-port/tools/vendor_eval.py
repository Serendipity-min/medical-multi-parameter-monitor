"""厂家例程真人测试判读（R129）。判据在采集前写定，采集后只填现场记录 JSON，不改本文件。
用法：python3 -s -E vendor_eval.py <现场记录.json>（需 numpy、scipy、gcc）。只读文件，不连接设备。

现场记录 JSON 字段（时刻为北京时间 hh:mm:ss，现场报告值，误差约 ±3 s）：
  variant      "v0" | "v1"（与刷入的镜像一致）
  date         "YYYY-MM-DD"
  serial_dir   记录器输出目录（raw.bin、index.jsonl、summary.json）
  mqtt         MQTT 录制文件路径（需含 NODE-A 的 pr）
  volunteer    代号；placement "vendor"（两脚+右手）| "chest"
  t0           电极贴好、手脚放稳的时刻
  paced        {"start": 节拍器开始, "dur": 段长秒（缺省 180）, "rate": 15, "count180": 180 s 连续累计数（缺失写 null）}
  segments     可选，第二段贴法：[{"placement": "chest", "t0": ..., "paced": {...}}]
  offcard      卡外动作时刻列表（站起、碰电极或导联线等），没有写 []

判据（R129 §5，与 R125 §5 同口径）：
  H 心率：判定窗 T0+10 s 到 T0+180 s，每秒一个评分时刻，参照为 A 的 PR（VALID，±1 s 内配对）。
    厂家：显示值（最近一次 C:）与 PR 相差 ≤10% 的比例；厂家没有“无效”，每个时刻都算一次输出。
    BIO_V2（仅 V1，离线重放同一份原始码）：有效率 = 有效时刻 / 评分时刻；一致率 = 有效且 ≤10% / 有效且有配对。
    达标线（只作对照，不改变结论用语）：有效率 ≥80% 且一致率 ≥80%。
  R 呼吸率：节拍段 start+45 s 到 start+dur，真值 = count180 / 3；count180 缺失 → NOT_EVALUATED。
    厂家：不提供呼吸率，记 NOT_PROVIDED。
    BIO_V2 R1（仅 V1）：有效率与 ±2 次/分以内的比例。按厂家思路补的峰计数基线（仅 V1，非厂家代码）只记录。
  前提（不满足则相应项 NOT_EVALUATED）：判定窗内串口样本率 245–255/s；PR 配对覆盖 ≥80% 评分时刻；窗内无 offcard 动作。
只记录：厂家显示值的中位数与 5/95 分位、逐拍心率、杂字节、V1 序号缺口、BIO_V2 削顶与原因。"""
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
import vendor_cmp  # noqa: E402  厂家 LPF 系数、MQTT 读取、三点峰检复刻
os.chdir(_cwd)
TZ = datetime.timezone(datetime.timedelta(hours=8))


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
    return lib


def bio_replay(samples, k, t, instants):
    """冻结 BIO_V2（R125 K5 源码，ALC 关、R1 开）离线吃同一份原始码；在每个评分时刻读 HR/RR 及有效位。"""
    lib = bio_lib(); base = int(t[0]) - 1000
    lib.BioV2_Init(C.c_uint32(int(t[0]) - base))
    hr, rr, j, r = {}, {}, 0, C.c_uint16()
    for x in sorted(instants):
        while j < len(samples) and t[j] <= x:
            s = samples[j]
            lib.BioV2_Process(s['ch2'], s['ch1'], C.c_uint32(int(t[j]) - base), C.c_uint32(int(k[j]) & 0xFFFFFFFF), 0)
            j += 1
        v = lib.BioV2_GetHeart(C.byref(r), C.c_uint32(int(x) - base)); hr[x] = (int(r.value), bool(v))
        v = lib.BioV2_GetResp(C.byref(r), C.c_uint32(int(x) - base)); rr[x] = (int(r.value), bool(v))
    clip = sum(abs(s['ch1']) >= 8304721 or abs(s['ch2']) >= 8304721 for s in samples)
    return hr, rr, clip


def baseline_rr(samples, t):
    """按厂家思路补的呼吸率（不是厂家代码）：原始 CH1 → 厂家 2 Hz 低通（float64、不加偏置）→ 三点峰检，极值 32 s 刷新、最小间隔 1.5 s。"""
    y = lfilter(vendor_cmp.LPF, 1.0, np.array([s['ch1'] for s in samples], dtype=np.float64))
    return vendor_cmp.vendor_peaks(t, y, 8000, 1500, integer=False)


def held_at(times, values, x):
    i = np.searchsorted(times, x, side='right') - 1
    return values[i] if i >= 0 else None


def pr_ref(pr, x):
    c = [p for p in pr if abs(p[0] - x) <= 1000]
    return min(c, key=lambda p: abs(p[0] - x))[1] if c else None


def evaluate_segment(F, seg, samples, k, t, pr, bio_needed):
    date = F['date']; T0 = at(date, seg['t0']); A, B = T0 + 10000, T0 + 180000
    inst = list(range(A, B, 1000))
    hit = [x for x in F.get('offcard', []) if T0 <= at(date, x) <= B]
    m = (t >= A) & (t < B); rate = m.sum() / ((B - A) / 1000)
    ct = t; cv = np.array([s['c'] for s in samples])
    refs = {x: pr_ref(pr, x) for x in inst}; paired = [x for x in inst if refs[x]]
    cover = len(paired) / len(inst)
    pre = 245 <= rate <= 255 and cover >= .8 and not hit
    why = [] if pre else [f'样本率 {rate:.1f}/s' if not 245 <= rate <= 255 else '', f'PR 覆盖 {100 * cover:.0f}%' if cover < .8 else '',
                          f'卡外动作 {hit}' if hit else '']
    vend = [(x, held_at(ct, cv, x)) for x in paired]
    ok = sum(v is not None and np.isfinite(v) and abs(v - refs[x]) <= .1 * refs[x] for x, v in vend)
    disp = np.array([v for _, v in vend if v is not None and np.isfinite(v)])
    rep = {'placement': seg['placement'], 'T0': seg['t0'], 'window': f'T0+10 s–T0+180 s', 'sample_rate': round(float(rate), 1),
           'pr_coverage': round(cover, 3), 'offcard': hit, 'precondition': 'OK' if pre else 'NOT_MET: ' + '；'.join(w for w in why if w)}
    rep['vendor_hr'] = {'instants': len(paired), 'agree_10pct': ok, 'agree_rate': round(ok / max(len(paired), 1), 3),
                        'median': round(float(np.median(disp)), 1) if len(disp) else None,
                        'p5_p95': [round(float(np.percentile(disp, 5)), 1), round(float(np.percentile(disp, 95)), 1)] if len(disp) else None,
                        'verdict': ('PASS' if ok >= .8 * len(paired) else 'FAIL') if pre else 'NOT_EVALUATED'}
    P = seg.get('paced') or {}
    pa = pb = 0; truth = None
    if P:
        pa = at(date, P['start']) + 45000; pb = at(date, P['start']) + P.get('dur', 180) * 1000
        truth = P['count180'] / 3 if P.get('count180') else None
        rep['rr'] = {'window': f'{P["start"]}+45 s–+{P.get("dur", 180)} s', 'truth': truth, 'vendor': 'NOT_PROVIDED'}
    if bio_needed:
        rr_inst = list(range(pa, pb, 1000)) if P else []
        hr, rr, clip = bio_replay(samples, k, t, inst + rr_inst)
        val = [x for x in inst if hr[x][1]]; agree = sum(1 for x in val if refs.get(x) and abs(hr[x][0] - refs[x]) <= .1 * refs[x])
        vp = sum(1 for x in val if refs.get(x))
        rep['bio_v2_hr'] = {'valid': len(val), 'instants': len(inst), 'valid_rate': round(len(val) / len(inst), 3),
                            'agree_10pct': agree, 'paired_valid': vp, 'agree_rate': round(agree / max(vp, 1), 3),
                            'verdict': ('PASS' if len(val) >= .8 * len(inst) and vp and agree >= .8 * vp else 'FAIL') if pre else 'NOT_EVALUATED',
                            'clipped_frames_total': int(clip)}
        if P:
            rv = [x for x in rr_inst if rr[x][1]]
            good = sum(abs(rr[x][0] - truth) <= 2 for x in rv) if truth else None
            rep['rr']['bio_v2_r1'] = {'valid': len(rv), 'instants': len(rr_inst), 'within_2': good,
                                      'verdict': 'NOT_EVALUATED' if truth is None else ('PASS' if len(rv) >= .4 * len(rr_inst) and rv and good >= .9 * len(rv) else 'FAIL')}
            ev = baseline_rr(samples, t); et = np.array([e[0] for e in ev]); evv = np.array([e[1] for e in ev])
            bl = [held_at(et, evv, x) for x in rr_inst] if len(ev) else []
            bl = [v for v in bl if v is not None]
            rep['rr']['baseline_record_only'] = {'outputs': len(bl), 'within_2': sum(abs(v - truth) <= 2 for v in bl) if truth else None,
                                                 'median': round(float(np.median(bl)), 1) if bl else None}
    return rep


def main():
    F = json.load(open(sys.argv[1], encoding='utf-8'))
    samples, k, t, junk, slope = load_serial(F['serial_dir'])
    w, sc = vendor_cmp.load(F['mqtt'])
    pr = [(x[0], x[1]) for x in sc['pr'] if x[2] and x[1]]
    v1 = F['variant'] == 'v1'
    if v1 != ('seq' in (samples[0] if samples else {})):
        raise SystemExit('VARIANT_MISMATCH：记录里有无 R: 字段与 variant 不符')
    gaps = int(np.sum(np.diff(k) != 1)) if v1 else None
    segs = [{'placement': F['placement'], 't0': F['t0'], 'paced': F.get('paced')}] + F.get('segments', [])
    report = {'card': 'R129', 'variant': F['variant'], 'volunteer': F['volunteer'], 'date': F['date'],
              'serial': {'samples': len(samples), 'junk_bytes': junk, 'v1_seq_gaps': gaps, 'ms_per_sample_fit': round(float(slope), 5),
                         'span_s': round(float((t[-1] - t[0]) / 1000), 1) if len(t) else 0},
              'segments': [evaluate_segment(F, s, samples, k, t, pr, v1) for s in segs]}
    out = Path(F['serial_dir']) / 'r129_eval.json'
    text = json.dumps(report, ensure_ascii=False, indent=2, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    out.write_text(text + '\n', encoding='utf-8')
    print(text)
    print('结果已写入', out)


if __name__ == '__main__':
    main()
