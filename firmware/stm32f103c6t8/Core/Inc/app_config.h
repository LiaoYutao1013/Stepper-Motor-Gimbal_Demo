#ifndef APP_CONFIG_H
#define APP_CONFIG_H

#include "stm32f1xx_hal.h"

/*
 * 全局应用配置。
 *
 * 这些宏只放“系统级常量”，例如控制时基频率、串口缓冲长度、步频上限。
 * 机械参数、零位、限位等如果后续需要动态修改，建议迁移到 EEPROM / Flash 参数区。
 */

#define APP_DEVICE_NAME "STM32F103C6T8"

/* 步进控制 ISR 频率。20 kHz 代表每 50 us 进入一次定时器中断。 */
#define APP_CONTROL_TICK_HZ 20000U

/* 当前软件脉冲输出策略要求：STEP 高电平保持 1 个 tick，下一 tick 拉低。 */
#define APP_AXIS_MAX_RATE_SPS (APP_CONTROL_TICK_HZ / 2U)
#define APP_AXIS_DEFAULT_RATE_SPS 800U

/* 串口协议缓冲区。 */
#define APP_SERIAL_LINE_BUFFER_SIZE 96U
#define APP_UART_RX_FIFO_SIZE 128U

/* 两轴软件限位，单位为“电机步数”。 */
#define APP_YAW_MIN_STEPS (-64000)
#define APP_YAW_MAX_STEPS (64000)
#define APP_PITCH_MIN_STEPS (-32000)
#define APP_PITCH_MAX_STEPS (32000)

/*
 * 驱动使能极性必须在驱动板到货后按实物确认。
 *
 * 如果 D36A 为低电平使能，请把 ACTIVE/INACTIVE 对调。
 */
#define APP_DRIVER_ENABLE_ACTIVE_STATE GPIO_PIN_SET
#define APP_DRIVER_ENABLE_INACTIVE_STATE GPIO_PIN_RESET

#endif /* APP_CONFIG_H */
