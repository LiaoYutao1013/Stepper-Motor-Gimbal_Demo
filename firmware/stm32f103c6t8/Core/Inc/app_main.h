#ifndef APP_MAIN_H
#define APP_MAIN_H

#include <stdbool.h>
#include <stdint.h>

#include "gimbal_controller.h"
#include "serial_protocol.h"
#include "uart_ring_buffer.h"

/*
 * 顶层应用对象。
 *
 * 这个结构体把“串口”、“协议解析”、“云台控制”连接起来，供 CubeMX 工程调用。
 */
typedef struct
{
    UART_HandleTypeDef *uart;
    TIM_HandleTypeDef *tick_timer;

    GimbalController gimbal;
    UartRingBuffer rx_fifo;
    SerialProtocol protocol;

    uint8_t uart_rx_byte;
    volatile uint8_t rx_overflow_latched;
} AppMainContext;

void AppMain_Init(AppMainContext *app, UART_HandleTypeDef *uart, TIM_HandleTypeDef *tick_timer);
void AppMain_RunOnce(AppMainContext *app);
void AppMain_OnTimerElapsedIsr(AppMainContext *app, TIM_HandleTypeDef *htim);
void AppMain_OnUartRxCompleteIsr(AppMainContext *app, UART_HandleTypeDef *huart);
void AppMain_OnUartErrorIsr(AppMainContext *app, UART_HandleTypeDef *huart);

#endif /* APP_MAIN_H */
