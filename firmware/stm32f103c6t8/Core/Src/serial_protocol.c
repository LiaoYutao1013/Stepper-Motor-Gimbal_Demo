#include "serial_protocol.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef enum
{
    PROTOCOL_ERR_UNKNOWN_COMMAND = 1,
    PROTOCOL_ERR_BAD_FIELD_COUNT = 2,
    PROTOCOL_ERR_BAD_VALUE = 3,
    PROTOCOL_ERR_OUT_OF_RANGE = 4,
    PROTOCOL_ERR_BUFFER_OVERFLOW = 5,
} ProtocolErrorCode;

static void Protocol_SendText(SerialProtocol *protocol, const char *text)
{
    protocol->callbacks.send_text(protocol->callbacks.context, text);
}

static void Protocol_SendOk(SerialProtocol *protocol, const char *command)
{
    char buffer[32];
    (void)snprintf(buffer, sizeof(buffer), "OK,%s\n", command);
    Protocol_SendText(protocol, buffer);
}

static void Protocol_SendErr(SerialProtocol *protocol, ProtocolErrorCode code, const char *detail)
{
    char buffer[64];
    (void)snprintf(buffer, sizeof(buffer), "ERR,%u,%s\n", (unsigned int)code, detail);
    Protocol_SendText(protocol, buffer);
}

static char *TrimSpaces(char *text)
{
    char *end = NULL;

    while ((*text == ' ') || (*text == '\t'))
    {
        ++text;
    }

    if (*text == '\0')
    {
        return text;
    }

    end = text + strlen(text) - 1U;
    while ((end > text) && ((*end == ' ') || (*end == '\t')))
    {
        *end = '\0';
        --end;
    }

    return text;
}

static size_t SplitCsv(char *line, char *fields[], size_t max_fields)
{
    size_t count = 0U;
    char *cursor = line;

    if ((line == NULL) || (fields == NULL) || (max_fields == 0U))
    {
        return 0U;
    }

    fields[count++] = cursor;
    while (*cursor != '\0')
    {
        if (*cursor == ',')
        {
            *cursor = '\0';
            if (count < max_fields)
            {
                fields[count++] = cursor + 1;
            }
        }
        ++cursor;
    }

    return count;
}

static bool ParseInt32Field(const char *text, int32_t *value)
{
    long parsed_value = 0L;
    char *end_ptr = NULL;

    parsed_value = strtol(text, &end_ptr, 10);
    if ((end_ptr == text) || (*end_ptr != '\0'))
    {
        return false;
    }

    *value = (int32_t)parsed_value;
    return true;
}

static bool ParseUint32Field(const char *text, uint32_t *value)
{
    unsigned long parsed_value = 0UL;
    char *end_ptr = NULL;

    parsed_value = strtoul(text, &end_ptr, 10);
    if ((end_ptr == text) || (*end_ptr != '\0'))
    {
        return false;
    }

    *value = (uint32_t)parsed_value;
    return true;
}

static void Protocol_RespondWithStatus(SerialProtocol *protocol)
{
    GimbalStatus status;
    char buffer[96];

    protocol->callbacks.read_status(protocol->callbacks.context, &status);
    (void)snprintf(
        buffer,
        sizeof(buffer),
        "STATE,%ld,%ld,%u,%u,%u\n",
        (long)status.yaw_steps,
        (long)status.pitch_steps,
        (unsigned int)status.yaw_busy,
        (unsigned int)status.pitch_busy,
        (unsigned int)status.enabled);
    Protocol_SendText(protocol, buffer);
}

static void Protocol_ProcessLine(SerialProtocol *protocol, char *line)
{
    char *fields[6];
    size_t field_count = 0U;

    line = TrimSpaces(line);
    if (*line == '\0')
    {
        return;
    }

    if (strcmp(line, "PING") == 0)
    {
        Protocol_SendText(protocol, "PONG,STM32F103C6T8\n");
        return;
    }

    if (strcmp(line, "STATUS?") == 0)
    {
        Protocol_RespondWithStatus(protocol);
        return;
    }

    if (strcmp(line, "STOP") == 0)
    {
        protocol->callbacks.stop(protocol->callbacks.context);
        Protocol_SendOk(protocol, "STOP");
        return;
    }

    field_count = SplitCsv(line, fields, 6U);
    for (size_t index = 0U; index < field_count; ++index)
    {
        fields[index] = TrimSpaces(fields[index]);
    }

    if (strcmp(fields[0], "ENABLE") == 0)
    {
        int32_t enabled = 0;

        if (field_count != 2U)
        {
            Protocol_SendErr(protocol, PROTOCOL_ERR_BAD_FIELD_COUNT, "BAD_FIELD_COUNT");
            return;
        }

        if (!ParseInt32Field(fields[1], &enabled) || ((enabled != 0) && (enabled != 1)))
        {
            Protocol_SendErr(protocol, PROTOCOL_ERR_BAD_VALUE, "BAD_ENABLE_VALUE");
            return;
        }

        if (!protocol->callbacks.set_enabled(protocol->callbacks.context, enabled != 0))
        {
            Protocol_SendErr(protocol, PROTOCOL_ERR_OUT_OF_RANGE, "ENABLE_FAILED");
            return;
        }

        Protocol_SendOk(protocol, "ENABLE");
        return;
    }

    if (strcmp(fields[0], "MOVE") == 0)
    {
        int32_t yaw_steps = 0;
        int32_t pitch_steps = 0;
        uint32_t yaw_rate_sps = 0U;
        uint32_t pitch_rate_sps = 0U;

        if (field_count != 5U)
        {
            Protocol_SendErr(protocol, PROTOCOL_ERR_BAD_FIELD_COUNT, "BAD_FIELD_COUNT");
            return;
        }

        if (!ParseInt32Field(fields[1], &yaw_steps) ||
            !ParseInt32Field(fields[2], &pitch_steps) ||
            !ParseUint32Field(fields[3], &yaw_rate_sps) ||
            !ParseUint32Field(fields[4], &pitch_rate_sps))
        {
            Protocol_SendErr(protocol, PROTOCOL_ERR_BAD_VALUE, "BAD_NUMERIC_VALUE");
            return;
        }

        if (!protocol->callbacks.move_absolute(
                protocol->callbacks.context,
                yaw_steps,
                pitch_steps,
                yaw_rate_sps,
                pitch_rate_sps))
        {
            Protocol_SendErr(protocol, PROTOCOL_ERR_OUT_OF_RANGE, "OUT_OF_RANGE");
            return;
        }

        Protocol_SendOk(protocol, "MOVE");
        return;
    }

    Protocol_SendErr(protocol, PROTOCOL_ERR_UNKNOWN_COMMAND, "UNKNOWN_COMMAND");
}

void SerialProtocol_Init(SerialProtocol *protocol, const SerialProtocolCallbacks *callbacks)
{
    memset(protocol->line_buffer, 0, sizeof(protocol->line_buffer));
    protocol->length = 0U;
    protocol->callbacks = *callbacks;
}

void SerialProtocol_ProcessByte(SerialProtocol *protocol, uint8_t byte)
{
    if (byte == '\r')
    {
        return;
    }

    if (byte == '\n')
    {
        protocol->line_buffer[protocol->length] = '\0';
        Protocol_ProcessLine(protocol, protocol->line_buffer);
        protocol->length = 0U;
        protocol->line_buffer[0] = '\0';
        return;
    }

    if (protocol->length >= (APP_SERIAL_LINE_BUFFER_SIZE - 1U))
    {
        protocol->length = 0U;
        protocol->line_buffer[0] = '\0';
        Protocol_SendErr(protocol, PROTOCOL_ERR_BUFFER_OVERFLOW, "BUFFER_OVERFLOW");
        return;
    }

    protocol->line_buffer[protocol->length++] = (char)byte;
}
