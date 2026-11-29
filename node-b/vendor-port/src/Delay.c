//-----------------------------------------------------------------
// 程序描述:
//     基于程序延时的不同延时时基的程序:2us,10us,250us,1ms,5ms,50ms
// 作    者: 凌智电子
// 开始日期: 2014-01-28
// 完成日期: 2014-01-29
// 修改日期: 2014-04-13
// 当前版本: V2.0.5
// 历史版本:
//   - V2.0: 基于STM32的延时:ns,10us,250us,1ms,5ms,50ms
//   -2.0.1: (2014-02-07)整理格式
//  - 2.0.2: (2014-02-10)实际测试延时长度，修改部分延时参数
//   -2.0.3: (2014-02-15)时钟滴答和手工计算延时分开
//  - 2.0.4: (2014-02-16)头文件中不包含其他头文件
//  - 2.0.5: (2014-04-13)添加2us延时函数
// 调试工具: 凌智STM32核心开发板 、LZE_ST_LINK2
// 说    明:
//     (1)调试使用的系统时钟频率Fsysclk=72MHz;
//     (2) 使用两种延时方式
//              A STM32的时钟滴答精确延时
//              B 使用手工延时函数
//-----------------------------------------------------------------

//-----------------------------------------------------------------
// 头文件包含
//-----------------------------------------------------------------
#include "stm32f4xx.h"
#include "Delay.h"

//-----------------------------------------------------------------
// [移植] 厂家的延时是按 72 MHz、ARMCC -O0 实测调参的空循环；本板 168 MHz、GCC 编译，
// 空循环既不准、在优化时还可能被整段删掉。这里改用 DWT 周期计数器，函数名与延时长度保持厂家原意。
//-----------------------------------------------------------------
static void dwt_cycles(uint32_t cycles)
{
  uint32_t start;
  if ((DWT->CTRL & DWT_CTRL_CYCCNTENA_Msk) == 0)
  {
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT = 0;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
  }
  start = DWT->CYCCNT;
  while ((uint32_t)(DWT->CYCCNT - start) < cycles)
  {
  }
}

static void dwt_us(uint32_t us, uint32_t n)
{
  // 按单位逐次等待，避免长延时时周期数溢出
  while (n--)
    dwt_cycles(us * (SystemCoreClock / 1000000u));
}

void TimingDelay_Decrement(void)
{
}

// 厂家实测 Delay_ns(1) 约 236 ns；本函数未被调用，取每单位 125 ns
void Delay_ns(u8 t)
{
  dwt_cycles((uint32_t)t * (SystemCoreClock / 8000000u));
}

void Delay_1us(u8 t)    { dwt_us(1, t); }
void Delay_2us(u16 t)   { dwt_us(2, t); }
void Delay_10us(u8 t)   { dwt_us(10, t); }
void Delay_250us(u8 t)  { dwt_us(250, t); }
void Delay_882us(void)  { dwt_us(882, 1); }
void Delay_1ms(u8 t)    { dwt_us(1000, t); }
void Delay_5ms(u8 t)    { dwt_us(5000, t); }
void Delay_50ms(u8 t)   { dwt_us(50000, t); }

//-----------------------------------------------------------------
// End Of File
//-----------------------------------------------------------------
