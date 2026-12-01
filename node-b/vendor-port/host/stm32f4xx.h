/* 主机测试桩：只提供厂家 main.c 及其头文件编译所需的类型和 GPIO 接口，没有任何硬件行为。 */
#ifndef HOST_STM32F4XX_H
#define HOST_STM32F4XX_H
#include <stdint.h>
typedef uint32_t u32;
typedef uint16_t u16;
typedef uint8_t u8;
#define __IO volatile
typedef struct { int dummy; } GPIO_TypeDef;
extern GPIO_TypeDef host_gpioa, host_gpiog;
#define GPIOA (&host_gpioa)
#define GPIOG (&host_gpiog)
#define GPIO_Pin_0 0x0001u
#define GPIO_Pin_1 0x0002u
#define GPIO_Pin_2 0x0004u
#define GPIO_Pin_3 0x0008u
#define GPIO_Pin_15 0x8000u
void GPIO_SetBits(GPIO_TypeDef *g, uint16_t pin);
void GPIO_ResetBits(GPIO_TypeDef *g, uint16_t pin);
uint8_t GPIO_ReadInputDataBit(GPIO_TypeDef *g, uint16_t pin);
#endif
