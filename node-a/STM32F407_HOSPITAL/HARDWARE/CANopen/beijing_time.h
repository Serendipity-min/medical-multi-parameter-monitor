#ifndef BEIJING_TIME_H
#define BEIJING_TIME_H
#include <stdint.h>
/* 屏幕校时：把网关 CANopen TIME 的 UTC 秒换成北京时间（UTC+8，无夏令时），
 * 并生成大彩 EE 81 设置 RTC 帧。纯函数，无硬件依赖，可在主机上直接测试。
 * 本文件在 node-b/canopen 与 node-a/.../HARDWARE/CANopen 各存一份，内容必须一致。 */
typedef struct { uint16_t year; uint8_t mon, day, hour, min, sec, week; } BjTime;

/* UTC 秒（node_clock 已限定 2020~2100）-> 北京年月日时分秒，week：0=周日 .. 6=周六。 */
static inline void bj_from_utc(uint32_t utc, BjTime *t) {
    uint32_t s = utc + 8u * 3600u, days = s / 86400u, sod = s % 86400u;
    uint32_t z = days + 719468u, era = z / 146097u, doe = z % 146097u;
    uint32_t yoe = (doe - doe / 1460u + doe / 36524u - doe / 146096u) / 365u;
    uint32_t doy = doe - (365u * yoe + yoe / 4u - yoe / 100u), mp = (5u * doy + 2u) / 153u;
    uint32_t m = mp < 10u ? mp + 3u : mp - 9u;
    t->year = (uint16_t)(yoe + era * 400u + (m <= 2u));
    t->mon = (uint8_t)m; t->day = (uint8_t)(doy - (153u * mp + 2u) / 5u + 1u);
    t->hour = (uint8_t)(sod / 3600u); t->min = (uint8_t)(sod / 60u % 60u); t->sec = (uint8_t)(sod % 60u);
    t->week = (uint8_t)((days + 4u) % 7u); /* 1970-01-01 是周四 */
}

#define BJ_FRAME_LEN 13u
static inline uint8_t bj_bcd(uint8_t v) { return (uint8_t)((v / 10u << 4) | (v % 10u)); }
/* EE 81 秒 分 时 日 星期 月 年(2位)（全部 BCD） FF FC FF FF，共 13 字节；DACAI 不开 CRC 的屏用。 */
static inline void bj_dacai_frame(const BjTime *t, uint8_t f[BJ_FRAME_LEN]) {
    f[0] = 0xEE; f[1] = 0x81; f[2] = bj_bcd(t->sec); f[3] = bj_bcd(t->min); f[4] = bj_bcd(t->hour);
    f[5] = bj_bcd(t->day); f[6] = bj_bcd(t->week); f[7] = bj_bcd(t->mon); f[8] = bj_bcd((uint8_t)(t->year % 100u));
    f[9] = 0xFF; f[10] = 0xFC; f[11] = 0xFF; f[12] = 0xFF;
}
/* 逐字节经 tx（如 SendChar）发出；阻塞约 13 字节时间（115200 时约 1.1 ms）。 */
static inline void bj_dacai_send(const BjTime *t, void (*tx)(unsigned char)) {
    uint8_t f[BJ_FRAME_LEN]; unsigned i;
    bj_dacai_frame(t, f);
    for (i = 0; i < BJ_FRAME_LEN; i++) tx(f[i]);
}

/* 校时节拍：网络时间有效后立刻校一次，之后每 10 分钟一次。
 * 10 分钟的依据：屏内 RTC 晶振漂移约 20~50 ppm（10 分钟 <0.03 s），足够；周期校时同时覆盖屏掉电后 RTC 复位。
 * 周期太短只会无谓占用 UART（B/D 为阻塞发送）。 */
#define BJ_SYNC_PERIOD_MS 600000u
typedef struct { uint32_t last; uint8_t done; } BjSync;
/* epoch/anchor 为 node_clock_read 的输出；epoch==0（无效或超 30 s 未授时）一律不校，保持屏原有时间。
 * 返回 1 时 *out 为应写入的北京时间。epoch 是整秒截断值，已过半秒则进位，使屏与真实时间误差 <=0.5 s。 */
static inline int bj_sync_poll(BjSync *s, uint32_t now, uint32_t epoch, uint32_t anchor, BjTime *out) {
    if (epoch == 0u) return 0;
    if (s->done && (uint32_t)(now - s->last) < BJ_SYNC_PERIOD_MS) return 0;
    s->done = 1; s->last = now;
    bj_from_utc(epoch + ((uint32_t)(now - anchor) >= 500u ? 1u : 0u), out);
    return 1;
}
#endif
