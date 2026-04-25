#include "board_pins.h"

/*
 * 默认引脚映射与开发文档保持一致：
 * - Yaw STEP  : PA0
 * - Pitch STEP: PA1
 * - Yaw DIR   : PA2
 * - Pitch DIR : PA3
 * - Yaw EN    : PA4
 * - Pitch EN  : PA5
 *
 * 如果你在 CubeMX 中改了引脚，请同步修改这里。
 */
static const AxisPinMap k_yaw_axis_map = {
    .step_port = GPIOA,
    .step_pin = GPIO_PIN_0,
    .dir_port = GPIOA,
    .dir_pin = GPIO_PIN_2,
    .enable_port = GPIOA,
    .enable_pin = GPIO_PIN_4,
    .direction_inverted = false,
    .enable_active_state = APP_DRIVER_ENABLE_ACTIVE_STATE,
    .enable_inactive_state = APP_DRIVER_ENABLE_INACTIVE_STATE,
};

static const AxisPinMap k_pitch_axis_map = {
    .step_port = GPIOA,
    .step_pin = GPIO_PIN_1,
    .dir_port = GPIOA,
    .dir_pin = GPIO_PIN_3,
    .enable_port = GPIOA,
    .enable_pin = GPIO_PIN_5,
    .direction_inverted = false,
    .enable_active_state = APP_DRIVER_ENABLE_ACTIVE_STATE,
    .enable_inactive_state = APP_DRIVER_ENABLE_INACTIVE_STATE,
};

const AxisPinMap *BoardPins_GetYawAxisMap(void)
{
    return &k_yaw_axis_map;
}

const AxisPinMap *BoardPins_GetPitchAxisMap(void)
{
    return &k_pitch_axis_map;
}

void BoardPins_SetSafeOutputState(void)
{
    /* 上电时先把 STEP 拉低，DIR 给默认方向，EN 拉到失能态。 */
    HAL_GPIO_WritePin(k_yaw_axis_map.step_port, k_yaw_axis_map.step_pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(k_pitch_axis_map.step_port, k_pitch_axis_map.step_pin, GPIO_PIN_RESET);

    HAL_GPIO_WritePin(k_yaw_axis_map.dir_port, k_yaw_axis_map.dir_pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(k_pitch_axis_map.dir_port, k_pitch_axis_map.dir_pin, GPIO_PIN_RESET);

    HAL_GPIO_WritePin(
        k_yaw_axis_map.enable_port,
        k_yaw_axis_map.enable_pin,
        k_yaw_axis_map.enable_inactive_state);
    HAL_GPIO_WritePin(
        k_pitch_axis_map.enable_port,
        k_pitch_axis_map.enable_pin,
        k_pitch_axis_map.enable_inactive_state);
}
