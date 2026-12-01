"""厂家例程串口记录器（只收不发）：原样保存字节流和每块的收到时刻，供 vendor_eval.py 判读。
- 不调用任何写操作；USB-TTL 只接 RXD←PA9 与 GND，TXD、VCC 不接。
- 输出目录：raw.bin（原始字节）、index.jsonl（每块：偏移、字节数、UTC ns、单调 ns）、summary.json（时长、字节数、样本数、SHA）。
- 每 5 s 打印：样本率（应约 250/s）、当前心率 C、杂字节；V1 另报序号缺口。到时或 Ctrl+C 结束，文件都会落盘。
用法（Windows，项目 venv 需有 pyserial）：
  python -s -E vendor_serial_log.py --port COM18 --baud 230400 --seconds 900 --out <受限目录>\\<标签>
离线自测：--replay <raw.bin> 分块回放已有字节流（速率约 150 样本/秒，只用于检验解析与落盘），不打开串口。"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vendor_stream  # noqa: E402


def open_source(a):
    if a.replay:
        data = Path(a.replay).read_bytes()
        state = {'pos': 0, 't': time.perf_counter()}

        def read():
            # 每 10 ms 吐出约 2.5 个样本的字节（按平均组长估算）；sleep 有开销，实际速率低于 250/s
            time.sleep(0.01)
            n = int(len(data) / max(1, data.count(b'B:')) * 2.5) or 1
            chunk = data[state['pos']:state['pos'] + n]
            state['pos'] += len(chunk)
            return chunk if chunk else None
        return read, lambda: None
    import serial
    port = serial.Serial(port=a.port, baudrate=a.baud, bytesize=8, parity='N', stopbits=1, timeout=0.05)
    port.reset_input_buffer()

    def read():
        return port.read(4096)
    return read, port.close


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port')
    ap.add_argument('--baud', type=int, required=True, choices=(115200, 230400))
    ap.add_argument('--seconds', type=float, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--replay', help='离线自测：回放字节文件，不打开串口')
    a = ap.parse_args()
    if not a.replay and not a.port:
        ap.error('需要 --port 或 --replay')
    a.out.mkdir(parents=True, exist_ok=False)   # 不覆盖已有记录
    read, close = open_source(a)
    raw = open(a.out / 'raw.bin', 'wb')
    idx = open(a.out / 'index.jsonl', 'w', encoding='utf-8')
    start_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    t0 = time.monotonic()
    total, buf, parsed, junk, last_seq, seq_gaps, samples_total = 0, b'', 0, 0, None, 0, 0
    last_print, last_c = t0, None
    try:
        while time.monotonic() - t0 < a.seconds:
            chunk = read()
            if chunk is None:
                break
            if not chunk:
                continue
            idx.write(json.dumps({'offset': total, 'n': len(chunk), 'utc_ns': time.time_ns(),
                                  'mono_ns': time.monotonic_ns()}) + '\n')
            raw.write(chunk)
            total += len(chunk)
            buf += chunk
            got, j, used = vendor_stream.parse(buf)
            buf = buf[used:]
            if len(buf) > 65536:          # 长时间没有完整组（波特率不对或接错线）：丢弃积压，只计数，原始字节已在 raw.bin
                junk += len(buf)
                buf = b''
            junk += j
            for s in got:
                if 'seq' in s:
                    if last_seq is not None and s['seq'] != (last_seq + 1) & 0xFFFF:
                        seq_gaps += 1
                    last_seq = s['seq']
                last_c = s['c']
            parsed += len(got)
            samples_total += len(got)
            now = time.monotonic()
            if now - last_print >= 5:
                rate = parsed / (now - last_print)
                extra = f'，序号缺口 {seq_gaps}' if last_seq is not None else ''
                print(f'{now - t0:6.0f} s  样本率 {rate:6.1f}/s  当前心率 C={last_c}  杂字节 {junk}{extra}', flush=True)
                parsed, last_print = 0, now
    except KeyboardInterrupt:
        print('手动结束')
    finally:
        close()
        raw.close()
        idx.close()
    summary = {'start_utc': start_utc, 'end_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'seconds': round(time.monotonic() - t0, 3), 'port': a.port, 'baud': a.baud, 'replay': a.replay,
               'bytes': total, 'samples_parsed': samples_total, 'junk_bytes': junk, 'v1_seq_gaps': seq_gaps if last_seq is not None else None,
               'raw_sha256': hashlib.sha256((a.out / 'raw.bin').read_bytes()).hexdigest(),
               'logger_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (a.out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
