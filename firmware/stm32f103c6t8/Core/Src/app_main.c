#include "app_main.h"

#include <stdio.h>
#include <string.h>

/*
 * 这一层是“固件应用入口”：
 * - 负责把 UART / TIM 外设回调接入业务模块。
 * - 负责把协议层与云台控制层连起来。
 * - 不直接做底层寄存器配置，便于与 CubeMX 生成代码配合。
 */

static void AppMain_SendText(void *context, const char *text)
{
    AppMainContext *app = (AppMainContext *)context;
    size_t length = strlen(text);

    (void)HAL_UART_Transmit(app->uart, (uint8_t *)text, (uint16_t)length, 50U);
}

static bool AppMain_SetEnabled(void *context, bool enabled)
{
    AppMainContext *app = (AppMainContext *)context;
    GimbalController_SetEnabled(&app->gimbal, enabled);
    return true;
}

static bool AppMain_MoveAbsolute(
    void *context,
    int32_t yaw_steps,
    int32_t pitch_steps,
    uint32_t yaw_rate_sps,
    uint32_t pitch_rate_sps)
{
    AppMainContext *app = (AppMainContext *)context;
    return GimbalController_MoveAbsolute(
        &app->gimbal,
        yaw_steps,
        pitch_steps,
        yaw_rate_sps,
        pitch_rate_sps);
}

static void AppMain_Stop(void *context)
{
    AppMainContext *app = (AppMainContext *)context;
    GimbalController_Stop(&app->gimbal);
}

static void AppMain_ReadStatus(void *context, GimbalStatus *status)
{
    AppMainContext *app = (AppMainContext *)context;
    GimbalController_ReadStatus(&app->gimbal, status);
}

static void AppMain_StartUartReceive(AppMainContext *app)
{
    (void)HAL_UART_Receive_IT(app->uart, &app->uart_rx_byte, 1U);
}

void AppMain_Init(AppMainContext *app, UART_HandleTypeDef *uart, TIM_HandleTypeDef *tick_timer)
{
    SerialProtocolCallbacks callbacks;

    app->uart = uart;
    app->tick_timer = tick_timer;
    app->uart_rx_byte = 0U;
    app->rx_overflow_latched = 0U;

    GimbalController_Init(&app->gimbal);
    UartRingBuffer_Init(&app->rx_fifo);

    callbacks.context = app;
    callbacks.send_text = AppMain_SendText;
    callbacks.set_enabled = AppMain_SetEnabled;
    callbacks.move_absolute = AppMain_MoveAbsolute;
    callbacks.stop = AppMain_Stop;
    callbacks.read_status = AppMain_ReadStatus;

    SerialProtocol_Init(&app->protocol, &callbacks);

    (void)HAL_TIM_Base_Start_IT(app->tick_timer);
    AppMain_StartUartReceive(app);
}

void AppMain_RunOnce(AppMainContext *app)
{
    uint8_t byte = 0U;

    while (UartRingBuffer_Pop(&app->rx_fifo, &byte))
    {
        SerialProtocol_ProcessByte(&app->protocol, byte);
    }

    if (app->rx_overflow_latched != 0U)
    {
        app->rx_overflow_latched = 0U;
        AppMain_SendText(app, "ERR,5,RX_FIFO_OVERFLOW\n");
    }
}

void AppMain_OnTimerElapsedIsr(AppMainContext *app, TIM_HandleTypeDef *htim)
{
    if (htim == app->tick_timer)
    {
        GimbalController_TickIsr(&app->gimbal);
    }
}

void AppMain_OnUartRxCompleteIsr(AppMainContext *app, UART_HandleTypeDef *huart)
{
    if (huart == app->uart)
    {
        if (!UartRingBuffer_PushFromIsr(&app->rx_fifo, app->uart_rx_byte))
        {
            app->rx_overflow_latched = 1U;
        }

        AppMain_StartUartReceive(app);
    }
}

void AppMain_OnUartErrorIsr(AppMainContext *app, UART_HandleTypeDef *huart)
{
    if (huart == app->uart)
    {
        __HAL_UART_CLEAR_OREFLAG(app->uart);
        AppMain_StartUartReceive(app);
    }
}
