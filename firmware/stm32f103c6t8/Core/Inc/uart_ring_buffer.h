#ifndef UART_RING_BUFFER_H
#define UART_RING_BUFFER_H

#include <stdbool.h>
#include <stdint.h>

#include "app_config.h"

/*
 * 中断接收缓冲。
 *
 * UART 中断只做一件事：把收到的字节尽快塞进 FIFO。
 * 命令解析和字符串处理全部放到主循环，避免在中断里做重活。
 */
typedef struct
{
    volatile uint16_t head;
    volatile uint16_t tail;
    uint8_t data[APP_UART_RX_FIFO_SIZE];
} UartRingBuffer;

void UartRingBuffer_Init(UartRingBuffer *buffer);
bool UartRingBuffer_PushFromIsr(UartRingBuffer *buffer, uint8_t byte);
bool UartRingBuffer_Pop(UartRingBuffer *buffer, uint8_t *byte);

#endif /* UART_RING_BUFFER_H */
