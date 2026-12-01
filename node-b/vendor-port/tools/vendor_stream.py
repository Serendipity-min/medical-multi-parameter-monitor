"""厂家例程串口输出解析：每样本一组 `B: %8d` `A: %8d` `C: %6.2f`，无分隔符、无换行；V1 追加 `R:` + STATUS/CH1/CH2（各 6 位十六进制）+ 序号（4 位）。
解析只认完整的一组；组之间的其他字节（上电的 "ERROR ID:xx" 行、截断的半组）计入 junk，不猜测、不修补。"""
import re

GROUP = re.compile(rb'B: *(-?\d+)A: *(-?\d+)C: *(-?(?:\d+\.\d+|inf|nan))'
                   rb'(?:R:([0-9A-F]{6})([0-9A-F]{6})([0-9A-F]{6})([0-9A-F]{4}))?')


def s24(v):
    return v - (1 << 24) if v & 0x800000 else v


def parse(data, offset=0):
    """返回 (样本列表, junk 字节数, 已消费到的偏移)。样本为 dict：pos（组起点字节偏移）、b、a、c、以及 V1 的 status/ch1/ch2/seq。
    最后一组若可能被截断（到缓冲末尾才结束），不消费，留给下一块数据。"""
    out, junk, pos = [], 0, offset
    for m in GROUP.finditer(data, offset):
        rest = data[m.end():m.end() + 24]
        # V1 的 R 段定长；序号最后一位到齐即可消费，包括文件的最后一帧。
        if m.group(4) is None and (m.end() == len(data) or (rest.startswith(b'R') and len(rest) < 24)):
            break   # 组尾或 R: 段可能尚未收全，留到下一块
        junk += m.start() - pos
        s = {'pos': m.start(), 'b': int(m.group(1)), 'a': int(m.group(2)), 'c': float(m.group(3))}
        if m.group(4):
            s.update(status=int(m.group(4), 16), ch1=s24(int(m.group(5), 16)), ch2=s24(int(m.group(6), 16)),
                     seq=int(m.group(7), 16))
        out.append(s)
        pos = m.end()
    return out, junk, pos
