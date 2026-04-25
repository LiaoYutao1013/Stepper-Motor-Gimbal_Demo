#ifndef STEPPER_AXIS_H
#define STEPPER_AXIS_H

#include <stdbool.h>
#include <stdint.h>

#include "board_pins.h"

/*
 * 单轴步进执行器。
 *
 * 设计目标：
 * 1. 只关注“一根轴”的状态，不感知云台另外一轴。
 * 2. 主循环可更新目标位置与步频，中断负责稳定地产生脉冲。
 * 3. 把所有与 GPIO 打交道的细节封装在模块内部。
 */
typedef struct
{
    const AxisPinMap *pins;

    volatile int32_t current_steps;
    volatile int32_t target_steps;
    volatile uint32_t rate_sps;
    volatile uint32_t phase_accumulator;
    volatile uint8_t pulse_high;
    volatile uint8_t enabled;

    int32_t soft_min_steps;
    int32_t soft_max_steps;
} StepperAxis;

void StepperAxis_Init(
    StepperAxis *axis,
    const AxisPinMap *pins,
    int32_t soft_min_steps,
    int32_t soft_max_steps);

void StepperAxis_SetEnabled(StepperAxis *axis, bool enabled);
bool StepperAxis_SetTarget(StepperAxis *axis, int32_t target_steps, uint32_t rate_sps);
void StepperAxis_Stop(StepperAxis *axis);
bool StepperAxis_IsBusy(const StepperAxis *axis);
bool StepperAxis_IsTargetWithinLimits(const StepperAxis *axis, int32_t target_steps);
void StepperAxis_TickIsr(StepperAxis *axis);

#endif /* STEPPER_AXIS_H */
