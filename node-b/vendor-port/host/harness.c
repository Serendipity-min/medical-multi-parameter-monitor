/* 主机等价测试：厂家 main.c 原样编译（-O0，main 改名为 vendor_main），本线程扮演 DRDY 中断，
 * 按厂家的 flog 握手逐帧注入 24 位原始码：等 flog==0 → 写 ch1/ch2 → point_cnt++ →（V1 递增序号、写 STATUS）→ flog=1。
 * 输入（stdin，每行两个十进制有符号码：CH1 呼吸、CH2 心电）全部注入且主循环处理完后退出。
 * 不模拟中断抢占时序；这里检验的是算法与输出格式，不是实时性。 */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "stm32f4xx.h"

GPIO_TypeDef host_gpioa, host_gpiog;
void GPIO_SetBits(GPIO_TypeDef *g, uint16_t pin) { (void)g; (void)pin; }
void GPIO_ResetBits(GPIO_TypeDef *g, uint16_t pin) { (void)g; (void)pin; }
uint8_t GPIO_ReadInputDataBit(GPIO_TypeDef *g, uint16_t pin) { (void)g; (void)pin; return 0; }
void PeripheralInit(void) {}
void Delay_1us(u8 t) { (void)t; }
u8 SPI1_ReadWriteByte(u8 tx) { (void)tx; return 0; }

extern u32 ch1_data, ch2_data;
extern u8 flog;
extern u16 point_cnt;
#if MMPM_RAW_TAP
extern volatile u32 mmpm_seq, mmpm_status;
#endif
int vendor_main(void);

static void *run_main(void *arg) { (void)arg; vendor_main(); return NULL; }

int main(void)
{
    pthread_t th;
    long a, b;
    setvbuf(stdout, NULL, _IOFBF, 1 << 20);
    flog = 0;
    pthread_create(&th, NULL, run_main, NULL);
    usleep(200000);   /* 厂家 main 开头先执行 flog=0；等它进入主循环再注入，避免冲掉第一帧 */
    while (scanf("%ld %ld", &a, &b) == 2) {
        while (__atomic_load_n(&flog, __ATOMIC_SEQ_CST) != 0) {}
        ch1_data = (u32)a & 0xFFFFFFu;
        ch2_data = (u32)b & 0xFFFFFFu;
        point_cnt++;
#if MMPM_RAW_TAP
        mmpm_status = 0xC00000u;
        mmpm_seq++;
#endif
        __atomic_store_n(&flog, 1, __ATOMIC_SEQ_CST);
    }
    while (__atomic_load_n(&flog, __ATOMIC_SEQ_CST) != 0) {}
    fflush(stdout);
    exit(0);
}
