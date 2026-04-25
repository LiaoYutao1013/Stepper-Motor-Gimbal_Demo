#ifndef BOARD_PINS_H
#define BOARD_PINS_H

#include <stdbool.h>
#include <stdint.h>

#include "app_config.h"

/*
 * 单轴控制引脚映射。
 *
 * 这里把每一轴的 STEP / DIR / EN 集中到一个结构体里，避免在业务代码中散落 GPIO 常量。
 */
typedef struct
{
    GPIO_TypeDef *step_port;
    uint16_t step_pin;
    GPIO_TypeDef *dir_port;
    uint16_t dir_pin;
    GPIO_TypeDef *enable_port;
    uint16_t enable_pin;
    bool direction_inverted;
    GPIO_PinState enable_active_state;
    GPIO_PinState enable_inactive_state;
} AxisPinMap;

const AxisPinMap *BoardPins_GetYawAxisMap(void);
const AxisPinMap *BoardPins_GetPitchAxisMap(void);
void BoardPins_SetSafeOutputState(void);

#endif /* BOARD_PINS_H */
