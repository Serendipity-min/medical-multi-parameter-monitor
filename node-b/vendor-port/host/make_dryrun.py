"""判读流程演练：用 R125 真人 MQTT 录制伪造一次“现场记录”，从记录器格式一路跑到 vendor_eval.py。
只检验管线（字节流解析、时间对齐、PR 配对、BIO_V2 重放、判据计算）能否跑通；输入是已滤波的上传波形，不是原始码，数字不代表真实结果。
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
    ch2 = np.round(np.interp(grid, te, ve) / H.vendor_cmp.UV_PER_CODE).astype(int)
    ch1 = np.round(np.interp(grid, tr, vr)).astype(int)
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
    field = {'variant': 'v1', 'date': '2026-11-27', 'serial_dir': str(serial),
             'mqtt': str(H.R98 / H.vendor_cmp.CAP / CAP), 'volunteer': '丙（演练：R125 录制）', 'placement': 'chest',
             't0': '10:27:40', 'paced': {'start': '10:27:40', 'dur': 180, 'rate': 15, 'count180': 36}, 'offcard': []}
    (OUT / 'field-dryrun.json').write_text(json.dumps(field, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    r = subprocess.run([sys.executable, '-s', '-E', str(HERE.parent / 'tools/vendor_eval.py'), str(OUT / 'field-dryrun.json')])
    sys.exit(r.returncode)


if __name__ == '__main__':
    main()
