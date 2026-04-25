from dataclasses import dataclass


@dataclass(frozen=True)
class AxisConversion:
    steps_per_revolution: int
    microsteps: int
    gear_ratio: float
    home_angle_deg: float
    direction_sign: float


def angle_deg_to_steps(angle_deg: float, axis: AxisConversion) -> int:
    effective_gear_ratio = axis.gear_ratio if axis.gear_ratio > 0.0 else 1.0
    motor_angle_deg = (angle_deg - axis.home_angle_deg) * axis.direction_sign * effective_gear_ratio
    steps_per_output_revolution = axis.steps_per_revolution * axis.microsteps
    return int(round(motor_angle_deg / 360.0 * steps_per_output_revolution))


def steps_to_angle_deg(steps: int, axis: AxisConversion) -> float:
    effective_gear_ratio = axis.gear_ratio if axis.gear_ratio > 0.0 else 1.0
    steps_per_output_revolution = axis.steps_per_revolution * axis.microsteps
    motor_angle_deg = steps / float(steps_per_output_revolution) * 360.0
    return motor_angle_deg / effective_gear_ratio * axis.direction_sign + axis.home_angle_deg


def speed_deg_to_steps_per_second(speed_deg_per_second: float, axis: AxisConversion) -> int:
    effective_gear_ratio = axis.gear_ratio if axis.gear_ratio > 0.0 else 1.0
    steps_per_output_revolution = axis.steps_per_revolution * axis.microsteps
    motor_speed_deg_per_second = abs(speed_deg_per_second) * effective_gear_ratio
    return int(round(motor_speed_deg_per_second / 360.0 * steps_per_output_revolution))
