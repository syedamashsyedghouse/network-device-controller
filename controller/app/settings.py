import math
import os
from dataclasses import dataclass


def _read_port(environ, name, default):
    value = environ.get(name)
    if value is None:
        return default

    try:
        port = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be an integer from 1 to 65535.") from error

    if not 1 <= port <= 65535:
        raise ValueError(f"{name} must be an integer from 1 to 65535.")
    return port


def _read_positive_seconds(environ, name, default):
    value = environ.get(name)
    if value is None:
        return default

    try:
        seconds = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be a positive number of seconds.") from error

    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"{name} must be a positive number of seconds.")
    return seconds


@dataclass(frozen=True)
class ControllerSettings:
    device_grpc_port: int
    echo_timeout_seconds: float
    monitor_interval_seconds: float


def load_settings(environ=None):
    environ = os.environ if environ is None else environ
    return ControllerSettings(
        device_grpc_port=_read_port(
            environ,
            "CONTROLLER_DEVICE_GRPC_PORT",
            8080,
        ),
        echo_timeout_seconds=_read_positive_seconds(
            environ,
            "CONTROLLER_ECHO_TIMEOUT_SECONDS",
            5,
        ),
        monitor_interval_seconds=_read_positive_seconds(
            environ,
            "CONTROLLER_MONITOR_INTERVAL_SECONDS",
            60,
        ),
    )


settings = load_settings()
