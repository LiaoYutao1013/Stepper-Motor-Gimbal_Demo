/*
 * 这是一个“接线式示例”，演示如何把 app_main 模块挂进 CubeMX 生成的工程。
 *
 * 使用方法：
 * 1. 在 CubeMX 中生成 USART1、TIM3、PA0~PA5 GPIO 输出的基础工程。
 * 2. 把 firmware/stm32f103c6t8/Core 目录下的 Inc / Src 文件拷贝到 CubeMX 工程对应位置。
 * 3. 在 CubeMX 生成的 main.c 中加入下面这些调用。
 *
 * 注意：
 * - 这个文件不是完整可编译 main.c。
 * - 真正的 SystemClock_Config / MX_GPIO_Init / MX_USART1_UART_Init / MX_TIM3_Init
 *   仍应由 CubeMX 生成。
 */

#include "app_main.h"

extern UART_HandleTypeDef huart1;
extern TIM_HandleTypeDef htim3;

static AppMainContext g_app;

void UserMain_InitAfterPeripherals(void)
{
    AppMain_Init(&g_app, &huart1, &htim3);
}

void UserMain_LoopBody(void)
{
    AppMain_RunOnce(&g_app);
}

void UserMain_OnTimerElapsed(TIM_HandleTypeDef *htim)
{
    AppMain_OnTimerElapsedIsr(&g_app, htim);
}

void UserMain_OnUartRxComplete(UART_HandleTypeDef *huart)
{
    AppMain_OnUartRxCompleteIsr(&g_app, huart);
}

void UserMain_OnUartError(UART_HandleTypeDef *huart)
{
    AppMain_OnUartErrorIsr(&g_app, huart);
}
