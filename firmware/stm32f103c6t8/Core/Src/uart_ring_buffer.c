#include "uart_ring_buffer.h"

void UartRingBuffer_Init(UartRingBuffer *buffer)
{
    buffer->head = 0U;
    buffer->tail = 0U;
}

bool UartRingBuffer_PushFromIsr(UartRingBuffer *buffer, uint8_t byte)
{
    uint16_t next_head = (uint16_t)((buffer->head + 1U) % APP_UART_RX_FIFO_SIZE);

    if (next_head == buffer->tail)
    {
        return false;
    }

    buffer->data[buffer->head] = byte;
    buffer->head = next_head;
    return true;
}

bool UartRingBuffer_Pop(UartRingBuffer *buffer, uint8_t *byte)
{
    if (buffer->head == buffer->tail)
    {
        return false;
    }

    *byte = buffer->data[buffer->tail];
    buffer->tail = (uint16_t)((buffer->tail + 1U) % APP_UART_RX_FIFO_SIZE);
    return true;
}
