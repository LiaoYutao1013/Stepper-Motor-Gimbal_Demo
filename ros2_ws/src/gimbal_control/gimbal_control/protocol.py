from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class StateFrame:
    yaw_steps: int
    pitch_steps: int
    yaw_busy: bool
    pitch_busy: bool
    enabled: bool


def format_ping() -> str:
    return 'PING\n'


def format_enable(enabled: bool) -> str:
    return f'ENABLE,{1 if enabled else 0}\n'


def format_move(yaw_steps: int, pitch_steps: int, yaw_rate_sps: int, pitch_rate_sps: int) -> str:
    return f'MOVE,{yaw_steps},{pitch_steps},{yaw_rate_sps},{pitch_rate_sps}\n'


def format_status_request() -> str:
    return 'STATUS?\n'


def format_stop() -> str:
    return 'STOP\n'


def parse_state_frame(line: str) -> Optional[StateFrame]:
    parts = [item.strip() for item in line.strip().split(',')]
    if len(parts) != 6 or parts[0].upper() != 'STATE':
        return None

    try:
        return StateFrame(
            yaw_steps=int(parts[1]),
            pitch_steps=int(parts[2]),
            yaw_busy=bool(int(parts[3])),
            pitch_busy=bool(int(parts[4])),
            enabled=bool(int(parts[5])),
        )
    except ValueError:
        return None
