// [移植] 占位头文件。厂家 _usart 例程只 include、不调用液晶驱动（PeripheralInit 中 LCD_Init 已注释），
// 本板没有该液晶，故不移植 lze_lcd.c，仅保留 include 使 main.c 等文件与厂家一致。
#ifndef __LZE_LCD_H
#define __LZE_LCD_H
#endif
