#ifndef SERIAL_PROTOCOL_H
#define SERIAL_PROTOCOL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "gimbal_controller.h"

/*
 * 串口协议层负责：
 * 1. 按字节拼接一行命令。
 * 2. 解析 ASCII 文本。
 * 3. 调用应用层回调。
 * 4. 输出统一格式的 OK / ERR / STATE / PONG。
 *
 * 这样做的好处是：协议改动不会影响步进控制模块。
 */
typedef struct
{
    void *context;
    void (*send_text)(void *context, const char *text);
    bool (*set_enabled)(void *context, bool enabled);
    bool (*move_absolute)(
        void *context,
        int32_t yaw_steps,
        int32_t pitch_steps,
        uint32_t yaw_rate_sps,
        uint32_t pitch_rate_sps);
    void (*stop)(void *context);
    void (*read_status)(void *context, GimbalStatus *status);
} SerialProtocolCallbacks;

typedef struct
{
    char line_buffer[APP_SERIAL_LINE_BUFFER_SIZE];
    uint16_t length;
    SerialProtocolCallbacks callbacks;
} SerialProtocol;

void SerialProtocol_Init(SerialProtocol *protocol, const SerialProtocolCallbacks *callbacks);
void SerialProtocol_ProcessByte(SerialProtocol *protocol, uint8_t byte);

#endif /* SERIAL_PROTOCOL_H */
