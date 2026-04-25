# STM32F103C6T8 固件说明

## 1. 固件职责

本工程默认由 `STM32F103C6T8` 负责以下任务：

- 接收电脑串口命令。
- 管理两轴目标步数和运动状态。
- 产生稳定的 `STEP` 脉冲。
- 控制 `DIR` 与 `EN`。
- 返回当前估计步数与忙闲状态。

## 2. 代码结构

当前已经补充了一套按模块拆分的参考固件代码，目录位于：

- `firmware/stm32f103c6t8/Core/Inc`
- `firmware/stm32f103c6t8/Core/Src`

各文件职责如下：

- `app_config.h`：系统级常量，例如控制时基频率、缓冲区大小、软件限位。
- `board_pins.h/.c`：引脚映射与安全上电状态。
- `stepper_axis.h/.c`：单轴步进执行器，负责 `STEP/DIR/EN` 输出。
- `gimbal_controller.h/.c`：双轴云台控制器，组织水平轴和俯仰轴。
- `uart_ring_buffer.h/.c`：UART 中断接收 FIFO。
- `serial_protocol.h/.c`：ASCII 串口协议解析。
- `app_main.h/.c`：把串口、协议和云台控制拼起来的应用入口。
- `cubemx_integration_example.c`：如何接入 CubeMX 生成工程的示例。

## 3. 推荐外设映射

| 功能 | 引脚 | 备注 |
| --- | --- | --- |
| Yaw STEP | `PA0` | 推荐绑定定时器输出 |
| Pitch STEP | `PA1` | 推荐绑定定时器输出 |
| Yaw DIR | `PA2` | GPIO |
| Pitch DIR | `PA3` | GPIO |
| Yaw EN | `PA4` | GPIO |
| Pitch EN | `PA5` | GPIO |
| UART1 TX | `PA9` | 串口发 |
| UART1 RX | `PA10` | 串口收 |
| SWDIO | `PA13` | 下载调试 |
| SWCLK | `PA14` | 下载调试 |

## 4. 与 CubeMX 集成方式

推荐做法：

1. 用 `STM32CubeMX` 新建 `STM32F103C6T8` 工程。
2. 使能：
   - `USART1`
   - 一个基础定时器中断，例如 `TIM3`
   - `PA0~PA5` 作为普通推挽输出
3. 让 `TIM3` 更新中断频率配置为 `20 kHz`。
4. 把本目录下 `Core/Inc` 与 `Core/Src` 的文件加入工程。
5. 参考 `cubemx_integration_example.c`，在生成的 `main.c` 和 HAL 回调中接入：
   - `AppMain_Init`
   - `AppMain_RunOnce`
   - `AppMain_OnTimerElapsedIsr`
   - `AppMain_OnUartRxCompleteIsr`
   - `AppMain_OnUartErrorIsr`

这样做的原因是：

- 底层初始化继续交给 CubeMX，后续改引脚和时钟更方便。
- 控制逻辑保持独立，不会和自动生成代码混在一起。

## 5. 固件最小功能集

建议先实现最小闭环，不要一开始就引入复杂加减速规划。

第一阶段必须具备：

1. `PING`
2. `ENABLE,0/1`
3. `MOVE,<yaw_steps>,<pitch_steps>,<yaw_rate_sps>,<pitch_rate_sps>`
4. `STATUS?`
5. `STATE,...`

## 6. 执行策略建议

基础版本可采用：

- 主循环解析串口命令。
- 周期定时器中断更新两轴步进执行器。
- 每轴维护：
  - `current_steps`
  - `target_steps`
  - `max_rate_sps`
  - `busy`

推荐控制策略：

- 先实现恒速逼近目标。
- 稳定后再增加梯形加减速。

当前参考代码采用的软件脉冲策略是：

- 定时器中断频率固定为 `20 kHz`
- `STEP` 高电平保持 `1 tick`
- 下一 tick 自动拉低
- 用相位累加器把目标步频转换为脉冲输出

优点：

- 实现简单，行为清晰
- 便于先打通整链路
- 后续容易替换成硬件定时器 PWM 或更高阶运动规划

## 7. 必须保留的软件保护

- 目标步数限位。
- 最大步频上限。
- 指令字段数量检查。
- 串口缓存溢出保护。
- 急停命令 `STOP`。

## 8. 调试顺序

1. 先仅调一轴。
2. 确认 `DIR` 极性和 `EN` 极性。
3. 再扩展到双轴同步运动。
4. 最后联调 ROS2。

## 9. 后续扩展

后续建议加入：

- 零位开关
- 机械限位输入
- 加减速规划
- 丢包超时保护
- 看门狗
