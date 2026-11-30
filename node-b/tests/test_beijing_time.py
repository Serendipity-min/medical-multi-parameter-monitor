"""屏幕北京时间校时的主机测试：UTC->UTC+8 换算、EE 81 帧 BCD、校时节拍。不连接硬件。"""
import ctypes as C
import datetime as dt
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEADER = ROOT / 'node-b/canopen/beijing_time.h'
COPY = ROOT / 'node-a/STM32F407_HOSPITAL/HARDWARE/CANopen/beijing_time.h'
HARNESS = r'''
#include "beijing_time.h"
void conv(uint32_t utc, uint16_t *o) { BjTime t; bj_from_utc(utc, &t);
    o[0]=t.year;o[1]=t.mon;o[2]=t.day;o[3]=t.hour;o[4]=t.min;o[5]=t.sec;o[6]=t.week; }
void frame(uint32_t utc, uint8_t *f) { BjTime t; bj_from_utc(utc, &t); bj_dacai_frame(&t, f); }
static BjSync s;
void sync_reset(void) { s.last = 0; s.done = 0; }
/* 返回 0 不校；否则返回应写入的北京时间对应的 UTC+8 秒（用 conv 回查太绕，直接给年月日时分秒） */
int poll(uint32_t now, uint32_t epoch, uint32_t anchor, uint16_t *o) { BjTime t;
    if (!bj_sync_poll(&s, now, epoch, anchor, &t)) return 0;
    o[0]=t.year;o[1]=t.mon;o[2]=t.day;o[3]=t.hour;o[4]=t.min;o[5]=t.sec;o[6]=t.week; return 1; }
'''


def utc(*a):
    return int(dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp())


class BeijingTime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / 'h.c').write_text(HARNESS)
        so = d / 'h.so'
        r = subprocess.run(['gcc', '-std=c99', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', '-I', str(HEADER.parent),
                            str(d / 'h.c'), '-o', str(so)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        cls.lib = C.CDLL(str(so))
        cls.lib.conv.argtypes = [C.c_uint32, C.POINTER(C.c_uint16)]
        cls.lib.frame.argtypes = [C.c_uint32, C.POINTER(C.c_uint8)]
        cls.lib.poll.argtypes = [C.c_uint32, C.c_uint32, C.c_uint32, C.POINTER(C.c_uint16)]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def conv(self, u):
        o = (C.c_uint16 * 7)()
        self.lib.conv(u, o)
        return tuple(o)

    def frame(self, u):
        f = (C.c_uint8 * 13)()
        self.lib.frame(u, f)
        return bytes(f)

    def test_copies_identical(self):
        self.assertEqual(HEADER.read_bytes(), COPY.read_bytes())

    def test_matches_python_oracle_over_2020_2100(self):
        beijing = dt.timezone(dt.timedelta(hours=8))
        for u in list(range(1577836800, 4102444800, 86399 * 7 + 5)) + [1577836800, 4102444799]:
            t = dt.datetime.fromtimestamp(u, beijing)
            self.assertEqual(self.conv(u), (t.year, t.month, t.day, t.hour, t.minute, t.second, (t.weekday() + 1) % 7), u)

    def test_utc_1600_day_rollover(self):
        self.assertEqual(self.conv(utc(2026, 11, 30, 15, 59, 59))[1:6], (11, 30, 23, 59, 59))
        self.assertEqual(self.conv(utc(2026, 11, 30, 16, 0, 0))[1:6], (12, 1, 0, 0, 0))

    def test_year_rollover(self):
        self.assertEqual(self.conv(utc(2026, 12, 31, 15, 59, 59))[:6], (2026, 12, 31, 23, 59, 59))
        self.assertEqual(self.conv(utc(2026, 12, 31, 16, 0, 0))[:6], (2027, 1, 1, 0, 0, 0))

    def test_leap_years(self):
        self.assertEqual(self.conv(utc(2024, 2, 28, 16, 0, 0))[:3], (2024, 2, 29))   # 闰年
        self.assertEqual(self.conv(utc(2024, 2, 29, 16, 0, 0))[:3], (2024, 3, 1))
        self.assertEqual(self.conv(utc(2100, 2, 27, 16, 0, 0))[:3], (2100, 2, 28))   # 2100 不是闰年
        self.assertEqual(self.conv(utc(2100, 2, 28, 16, 0, 0))[:3], (2100, 3, 1))
        self.assertEqual(self.conv(utc(2000, 2, 28, 16, 0, 0))[:3], (2000, 2, 29))   # 能被 400 整除

    def test_weekday_sunday_is_zero(self):
        self.assertEqual(self.conv(utc(2026, 11, 28, 16, 0, 0))[6], 0)   # 北京 2026-11-29 周日
        self.assertEqual(self.conv(utc(2026, 11, 29, 16, 0, 0))[6], 1)   # 周一
        self.assertEqual(self.conv(utc(2026, 11, 29, 15, 59, 59))[6], 0)

    def test_frame_bcd_bytes(self):
        # 北京 2026-11-29 23:59:58 周日：EE 81 秒 分 时 日 星期 月 年 FF FC FF FF
        self.assertEqual(self.frame(utc(2026, 11, 29, 15, 59, 58)).hex(),
                         'ee815859232900' '1126' 'fffcffff'.replace(' ', ''))
        # 北京 2027-01-01 00:00:00 周五
        self.assertEqual(self.frame(utc(2026, 12, 31, 16, 0, 0)).hex(), 'ee810000000105' '0127' 'fffcffff')
        # 年份取后两位：2100 -> 00
        self.assertEqual(self.frame(utc(2100, 1, 1, 0, 0, 0))[8], 0x00)

    def poll(self, now, epoch, anchor):
        o = (C.c_uint16 * 7)()
        return tuple(o) if self.lib.poll(now, epoch, anchor, o) else None

    def test_sync_cadence_and_invalid(self):
        self.lib.sync_reset()
        e = utc(2026, 11, 30, 4, 0, 0)
        self.assertIsNone(self.poll(1000, 0, 1000))                     # 无效时间不校
        self.assertIsNone(self.poll(2000, 0, 2000))
        self.assertIsNotNone(self.poll(3000, e, 3000))                  # 首次有效立即校
        self.assertIsNone(self.poll(3001, e, 3000))
        self.assertIsNone(self.poll(3000 + 599999, e + 599, 3000))      # 10 分钟内不再校
        self.assertIsNone(self.poll(3000 + 600000, 0, 3000))            # 到期但时间已失效：不写
        self.assertIsNotNone(self.poll(3000 + 600000, e + 600, 3000))   # 到期且有效：再校
        self.assertIsNone(self.poll(3000 + 600001, e + 600, 3000))

    def test_sync_tick_wrap_and_half_second_rounding(self):
        self.lib.sync_reset()
        e = utc(2026, 11, 30, 4, 0, 0)
        near = 0xFFFFFF00
        self.assertEqual(self.poll(near + 499, e, near)[5], 0)          # <500 ms 截断
        self.lib.sync_reset()
        self.assertEqual(self.poll(near + 500, e, near)[5], 1)          # >=500 ms 进位
        self.assertIsNone(self.poll((near + 500 + 600000) & 0xFFFFFFFF, 0, near))
        self.assertIsNotNone(self.poll((near + 500 + 600000) & 0xFFFFFFFF, e + 600, near))  # tick 回绕后仍按差值判期


if __name__ == '__main__':
    unittest.main()
