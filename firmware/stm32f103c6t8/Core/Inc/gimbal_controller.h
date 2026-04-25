#ifndef GIMBAL_CONTROLLER_H
#define GIMBAL_CONTROLLER_H

#include <stdbool.h>
#include <stdint.h>

#include "stepper_axis.h"

/*
 * 云台状态快照，用于串口协议层读取。
 */
typedef struct
{
    int32_t yaw_steps;
    int32_t pitch_steps;
    uint8_t yaw_busy;
    uint8_t pitch_busy;
    uint8_t enabled;
} GimbalStatus;

/*
 * 双轴云台控制器。
 *
 * 该模块只负责组织两根 StepperAxis，不处理串口收发和命令文本解析。
 */
typedef struct
{
    StepperAxis yaw_axis;
    StepperAxis pitch_axis;
    volatile uint8_t motors_enabled;
} GimbalController;

void GimbalController_Init(GimbalController *controller);
void GimbalController_SetEnabled(GimbalController *controller, bool enabled);
bool GimbalController_MoveAbsolute(
    GimbalController *controller,
    int32_t yaw_steps,
    int32_t pitch_steps,
    uint32_t yaw_rate_sps,
    uint32_t pitch_rate_sps);
void GimbalController_Stop(GimbalController *controller);
void GimbalController_TickIsr(GimbalController *controller);
void GimbalController_ReadStatus(const GimbalController *controller, GimbalStatus *status);

#endif /* GIMBAL_CONTROLLER_H */
