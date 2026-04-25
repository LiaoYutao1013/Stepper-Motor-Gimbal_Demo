#include "gimbal_controller.h"

#include "app_config.h"
#include "board_pins.h"

static void EnterCriticalSection(void)
{
    __disable_irq();
}

static void ExitCriticalSection(void)
{
    __enable_irq();
}

void GimbalController_Init(GimbalController *controller)
{
    BoardPins_SetSafeOutputState();

    StepperAxis_Init(
        &controller->yaw_axis,
        BoardPins_GetYawAxisMap(),
        APP_YAW_MIN_STEPS,
        APP_YAW_MAX_STEPS);
    StepperAxis_Init(
        &controller->pitch_axis,
        BoardPins_GetPitchAxisMap(),
        APP_PITCH_MIN_STEPS,
        APP_PITCH_MAX_STEPS);

    controller->motors_enabled = 0U;
}

void GimbalController_SetEnabled(GimbalController *controller, bool enabled)
{
    EnterCriticalSection();
    StepperAxis_SetEnabled(&controller->yaw_axis, enabled);
    StepperAxis_SetEnabled(&controller->pitch_axis, enabled);
    controller->motors_enabled = enabled ? 1U : 0U;
    ExitCriticalSection();
}

bool GimbalController_MoveAbsolute(
    GimbalController *controller,
    int32_t yaw_steps,
    int32_t pitch_steps,
    uint32_t yaw_rate_sps,
    uint32_t pitch_rate_sps)
{
    if (!StepperAxis_IsTargetWithinLimits(&controller->yaw_axis, yaw_steps))
    {
        return false;
    }

    if (!StepperAxis_IsTargetWithinLimits(&controller->pitch_axis, pitch_steps))
    {
        return false;
    }

    EnterCriticalSection();
    {
        bool yaw_ok = StepperAxis_SetTarget(&controller->yaw_axis, yaw_steps, yaw_rate_sps);
        bool pitch_ok = StepperAxis_SetTarget(&controller->pitch_axis, pitch_steps, pitch_rate_sps);
        ExitCriticalSection();
        return yaw_ok && pitch_ok;
    }
}

void GimbalController_Stop(GimbalController *controller)
{
    EnterCriticalSection();
    StepperAxis_Stop(&controller->yaw_axis);
    StepperAxis_Stop(&controller->pitch_axis);
    ExitCriticalSection();
}

void GimbalController_TickIsr(GimbalController *controller)
{
    StepperAxis_TickIsr(&controller->yaw_axis);
    StepperAxis_TickIsr(&controller->pitch_axis);
}

void GimbalController_ReadStatus(const GimbalController *controller, GimbalStatus *status)
{
    EnterCriticalSection();
    status->yaw_steps = controller->yaw_axis.current_steps;
    status->pitch_steps = controller->pitch_axis.current_steps;
    status->yaw_busy = StepperAxis_IsBusy(&controller->yaw_axis) ? 1U : 0U;
    status->pitch_busy = StepperAxis_IsBusy(&controller->pitch_axis) ? 1U : 0U;
    status->enabled = controller->motors_enabled;
    ExitCriticalSection();
}
