/* 主机测试桩：CMSIS-DSP 中 FIR 所需的最小声明，与 CMSIS 的 arm_fir_instance_f32 布局一致。 */
#ifndef HOST_ARM_MATH_H
#define HOST_ARM_MATH_H
#include <stdint.h>
#include <string.h>
typedef float float32_t;
typedef int32_t q31_t;
typedef struct { uint16_t numTaps; float32_t *pState; float32_t *pCoeffs; } arm_fir_instance_f32;
void arm_fir_init_f32(arm_fir_instance_f32 *S, uint16_t numTaps, float32_t *pCoeffs, float32_t *pState, uint32_t blockSize);
void arm_fir_f32(const arm_fir_instance_f32 *S, float32_t *pSrc, float32_t *pDst, uint32_t blockSize);
#endif
