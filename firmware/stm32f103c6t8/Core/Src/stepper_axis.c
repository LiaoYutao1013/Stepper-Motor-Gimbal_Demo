#include "stepper_axis.h"

static int32_t ClampInt32(int32_t value, int32_t minimum, int32_t maximum)
{
    if (value < minimum)
    {
        return minimum;
    }

    if (value > maximum)
    {
        return maximum;
    }

    return value;
}

static uint32_t ClampRate(uint32_t rate_sps)
{
    if (rate_sps == 0U)
    {
        return APP_AXIS_DEFAULT_RATE_SPS;
    }

    if (rate_sps > APP_AXIS_MAX_RATE_SPS)
    {
        return APP_AXIS_MAX_RATE_SPS;
    }

    return rate_sps;
}

static void StepperAxis_WriteDirection(const StepperAxis *axis, bool positive_direction)
{
    bool output_high = positive_direction;

    if (axis->pins->direction_inverted)
    {
        output_high = !output_high;
    }

    HAL_GPIO_WritePin(
        axis->pins->dir_port,
        axis->pins->dir_pin,
        output_high ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

static void StepperAxis_WriteEnable(const StepperAxis *axis, bool enabled)
{
    HAL_GPIO_WritePin(
        axis->pins->enable_port,
        axis->pins->enable_pin,
        enabled ? axis->pins->enable_active_state : axis->pins->enable_inactive_state);
}

void StepperAxis_Init(
    StepperAxis *axis,
    const AxisPinMap *pins,
    int32_t soft_min_steps,
    int32_t soft_max_steps)
{
    axis->pins = pins;
    axis->current_steps = 0;
    axis->target_steps = 0;
    axis->rate_sps = APP_AXIS_DEFAULT_RATE_SPS;
    axis->phase_accumulator = 0U;
    axis->pulse_high = 0U;
    axis->enabled = 0U;
    axis->soft_min_steps = soft_min_steps;
    axis->soft_max_steps = soft_max_steps;

    HAL_GPIO_WritePin(axis->pins->step_port, axis->pins->step_pin, GPIO_PIN_RESET);
    StepperAxis_WriteDirection(axis, true);
    StepperAxis_WriteEnable(axis, false);
}

void StepperAxis_SetEnabled(StepperAxis *axis, bool enabled)
{
    axis->enabled = enabled ? 1U : 0U;

    if (!enabled)
    {
        /*
         * 失能时把 STEP 立即拉低，避免某些驱动板在 EN 切换瞬间误触发。
         */
        axis->pulse_high = 0U;
        axis->phase_accumulator = 0U;
        HAL_GPIO_WritePin(axis->pins->step_port, axis->pins->step_pin, GPIO_PIN_RESET);
    }

    StepperAxis_WriteEnable(axis, enabled);
}

bool StepperAxis_IsTargetWithinLimits(const StepperAxis *axis, int32_t target_steps)
{
    return (target_steps >= axis->soft_min_steps) && (target_steps <= axis->soft_max_steps);
}

bool StepperAxis_SetTarget(StepperAxis *axis, int32_t target_steps, uint32_t rate_sps)
{
    if (!StepperAxis_IsTargetWithinLimits(axis, target_steps))
    {
        return false;
    }

    axis->target_steps = ClampInt32(target_steps, axis->soft_min_steps, axis->soft_max_steps);
    axis->rate_sps = ClampRate(rate_sps);
    return true;
}

void StepperAxis_Stop(StepperAxis *axis)
{
    axis->target_steps = axis->current_steps;
    axis->phase_accumulator = 0U;
    axis->pulse_high = 0U;
    HAL_GPIO_WritePin(axis->pins->step_port, axis->pins->step_pin, GPIO_PIN_RESET);
}

bool StepperAxis_IsBusy(const StepperAxis *axis)
{
    return axis->current_steps != axis->target_steps;
}

void StepperAxis_TickIsr(StepperAxis *axis)
{
    if (axis->pulse_high != 0U)
    {
        /*
         * STEP 高电平保持 1 个 tick，随后拉低。
         * 这样可以稳定满足多数驱动器的最小脉宽要求。
         */
        HAL_GPIO_WritePin(axis->pins->step_port, axis->pins->step_pin, GPIO_PIN_RESET);
        axis->pulse_high = 0U;
        return;
    }

    if ((axis->enabled == 0U) || (axis->rate_sps == 0U))
    {
        return;
    }

    if (axis->current_steps == axis->target_steps)
    {
        return;
    }

    {
        bool positive_direction = axis->target_steps > axis->current_steps;
        StepperAxis_WriteDirection(axis, positive_direction);

        axis->phase_accumulator += axis->rate_sps;
        if (axis->phase_accumulator < APP_CONTROL_TICK_HZ)
        {
            return;
        }

        axis->phase_accumulator -= APP_CONTROL_TICK_HZ;
        HAL_GPIO_WritePin(axis->pins->step_port, axis->pins->step_pin, GPIO_PIN_SET);
        axis->pulse_high = 1U;
        axis->current_steps += positive_direction ? 1 : -1;
    }
}
