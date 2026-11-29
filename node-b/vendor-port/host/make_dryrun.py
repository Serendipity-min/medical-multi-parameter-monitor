"""判读流程演练：用 R125 真人 MQTT 录制伪造一次五段“现场记录”，从记录器格式一路跑到 vendor_eval.py。
只检验管线（字节流解析、时间对齐、PR 配对、增益折算、BIO_V2 重放、信号指标、对比归类）能否跑通；输入是已滤波的上传波形，
按厂家增益（心电 6、呼吸 12）换回原始码，不是真正的原始码；五段都取自同一次录制，“贴法”“程序”标签是假的，数字不代表真实结果。
另核对：①段（K5 路径）的信号指标必须与 r109_eval.ensemble/bands（瓶颈分析所用）逐位相同。
需要本地录制（受限、不入库）。输出在 node-b/build/vendor-port-dryrun/。"""
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import run_host_equiv as H  # noqa: E402

CAP = 'r125human-20261127T020900Z-node-ab.jsonl'
OUT = ROOT / 'node-b/build/vendor-port-dryrun'


def main():
    import os
    os.chdir(H.R98)
    w, _ = H.vendor_cmp.load(H.vendor_cmp.CAP + CAP)
    os.chdir(H.cwd)
    a, b = H.vendor_cmp.at(27, '10:27:10'), H.vendor_cmp.at(27, '10:41:00')
    te = np.array([x[0] for x in w['ecg'] if a <= x[0] < b]); ve = np.array([x[1] * 1000 for x in w['ecg'] if a <= x[0] < b])
    tr = np.array([x[0] for x in w['resp']]); vr = np.array([x[1] * H.vendor_cmp.K_RESP for x in w['resp']])
    grid = np.arange(te[0], te[-1], 4.0)                       # 板上是连续 250 SPS；上传缺口在这里线性补齐
    # 上传波形是 K5 增益 4 下的码值，换成厂家增益下的原始码；判读脚本会再折算回来
    ch2 = np.round(np.interp(grid, te, ve) / H.vendor_cmp.UV_PER_CODE * 6 / 4).astype(int)
    ch1 = np.round(np.interp(grid, tr, vr) * 12 / 4).astype(int)
    exe = H.build('v1')
    _, _, stream = H.run(exe, ch1, ch2)
    starts = [i for i in range(len(stream)) if stream.startswith(b'B:', i)]
    serial = OUT / 'serial'; serial.mkdir(parents=True, exist_ok=True)
    (serial / 'raw.bin').write_bytes(stream)
    with open(serial / 'index.jsonl', 'w', encoding='utf-8') as f:
        for j in range(0, len(starts), 64):                     # 每 64 个样本一块，收到时刻 = 块内最后样本时刻 + 20 ms
            end = starts[j + 64] if j + 64 < len(starts) else len(stream)
            f.write(json.dumps({'offset': starts[j], 'n': end - starts[j], 'utc_ns': int((grid[min(j + 63, len(grid) - 1)] + 20) * 1e6),
                                'mono_ns': 0}) + '\n')
    (serial / 'summary.json').write_text(json.dumps({'dryrun': True, 'source': CAP}, ensure_ascii=False) + '\n', encoding='utf-8')
    seg = lambda i, prog, pl, t0: {'id': i, 'program': prog, 'placement': pl, 't0': t0, 'count180': 36}
    # 录制里真人段只到约 10:33，五段互相重叠。④/① 与 ③/② 是同一时段分别走 K5 路径（上传波形）和 v1 路径
    # （伪造原始码 → 增益折算 → 重放）。v1 路径的输入已经是检测带波形，再过一次 BIO_V2 会被二次滤波
    # （2026-11-29 演练：QRS 约 ×0.73、工频约 ×0.1），所以比值不是 1，只说明量级与单位正确；真实原始码不受此影响
    field = {'variant': 'v1', 'date': '2026-11-27', 'serial_dir': str(serial), 'mqtt': str(H.R98 / H.vendor_cmp.CAP / CAP),
             'volunteer': '丙（演练：R125 录制）', 'offcard': [],
             'segments': [seg('1', 'k5', 'chest', '10:27:40'), seg('2', 'k5', 'limb', '10:29:50'), seg('3', 'v1', 'limb', '10:29:50'),
                          seg('4', 'v1', 'chest', '10:27:40'), seg('5', 'k5', 'chest', '10:28:40')]}
    (OUT / 'field-dryrun.json').write_text(json.dumps(field, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    r = subprocess.run([sys.executable, '-s', '-E', str(HERE.parent / 'tools/vendor_eval.py'), str(OUT / 'field-dryrun.json')])
    if r.returncode:
        sys.exit(r.returncode)
    os.chdir(H.R98)
    import r109_eval
    a = H.vendor_cmp.at(27, '10:27:40') + 10000; b = a + 170000
    e, bd = r109_eval.ensemble(CAP, a, b), r109_eval.bands(CAP, a, b)
    os.chdir(H.cwd)
    s1 = json.loads((OUT / 'r129_eval.json').read_text(encoding='utf-8'))['segments'][0]['signal']
    ref = {'qrs_pp_uV': round(e[1], 1), 'snr': round(e[5], 2), 'band_0p5_5_uV': round(float(bd[0]), 1),
           'band_5_25_uV': round(float(bd[1]), 1), 'mains_45_55_uV': round(float(bd[2]), 1)}
    same = all(s1[k] == v for k, v in ref.items())
    print('①段信号指标与 r109_eval 一致' if same else f'①段信号指标与 r109_eval 不一致：{s1} vs {ref}')
    sys.exit(0 if same else 1)


if __name__ == '__main__':
    main()
