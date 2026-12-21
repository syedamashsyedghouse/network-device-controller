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


@dataclass(frozen=True)
class DeviceSettings:
    grpc_port: int


def load_settings(environ=None):
    environ = os.environ if environ is None else environ
    return DeviceSettings(
        grpc_port=_read_port(environ, "DEVICE_GRPC_PORT", 8080),
    )


settings = load_settings()
