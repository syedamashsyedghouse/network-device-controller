import os
import re

import grpc

from app.database.database import get_connection
from app.grpc_server import device_pb2
from app.grpc_server import device_pb2_grpc


def _validate_configuration(config):
    if config.config_version < 0:
        return "Configuration version must not be negative"
    if not config.device_name or len(config.device_name) > 100:
        return "Device name is required and must be at most 100 characters"
    if not re.fullmatch(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", config.mac_address):
        return "MAC address is invalid"
    if not config.ssid or len(config.ssid) > 32:
        return "SSID is required and must be at most 32 characters"
    if not 1 <= config.vlan_id <= 4094:
        return "VLAN ID must be between 1 and 4094"
    if not config.location or len(config.location) > 100:
        return "Location is required and must be at most 100 characters"
    if not config.device_type or len(config.device_type) > 50:
        return "Device type is required and must be at most 50 characters"
    return None


class DeviceService(device_pb2_grpc.DeviceServiceServicer):

    def GetDeviceInfo(self, request, context):

        connection = get_connection()

        try:
            cursor = connection.execute(
                """
                SELECT *
                FROM device_info
                WHERE device_id = ?
                """,
                (os.getenv("DEVICE_ID"),)
            )

            device = cursor.fetchone()

            if device is None:
                context.abort(
                    5,
                    "Device information not found"
                )

            return device_pb2.DeviceInfoResponse(
                device_id=device["device_id"],
                device_name=device["device_name"] or "",
                management_ip=device["management_ip"] or "",
                mac_address=device["mac_address"] or "",
                device_type=device["device_type"] or ""
            )

        finally:
            connection.close()


    def Echo(self, request, context):

        device_id = os.getenv("DEVICE_ID")

        return device_pb2.EchoResponse(
            message="Device is alive",
            device_id=device_id
        )

    def GetConfiguration(self, request, context):

        device_id = os.getenv("DEVICE_ID")

        connection = get_connection()

        try:
            cursor = connection.execute(
                """
                SELECT *
                FROM device_info
                WHERE device_id = ?
                """,
                (device_id,)
            )

            device = cursor.fetchone()

            if device is None:
                context.abort(
                    5,
                    "Device information not found"
                )

            config = device_pb2.DeviceConfiguration(
                device_name=device["device_name"] or "",
                mac_address=device["mac_address"] or "",
                ssid=device["ssid"] or "",
                vlan_id=device["vlan_id"] or 0,
                location=device["location"] or "",
                device_type=device["device_type"] or "",
                config_version=device["config_version"] or 0
            )

            return device_pb2.GetConfigurationResponse(
                config=config
            )

        finally:
            connection.close()

    def ApplyConfiguration(self, request, context):
        if not request.HasField("config"):
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Configuration is required"
            )

        config = request.config
        validation_error = _validate_configuration(config)
        if validation_error:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                validation_error
            )

        connection = get_connection()

        try:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                """
                SELECT
                    device_name,
                    mac_address,
                    ssid,
                    vlan_id,
                    location,
                    device_type,
                    config_version
                FROM device_info
                WHERE device_id = ?
                """,
                (os.getenv("DEVICE_ID"),)
            ).fetchone()

            if current is None:
                connection.rollback()
                context.abort(
                    grpc.StatusCode.NOT_FOUND,
                    "Device information not found"
                )

            current_version = current["config_version"] or 0
            if config.config_version < current_version:
                connection.rollback()
                context.abort(
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "Configuration version is older than the applied version"
                )

            received_values = (
                config.device_name,
                config.mac_address,
                config.ssid,
                config.vlan_id,
                config.location,
                config.device_type,
            )
            current_values = (
                current["device_name"],
                current["mac_address"],
                current["ssid"],
                current["vlan_id"],
                current["location"],
                current["device_type"],
            )

            if config.config_version == current_version:
                if received_values != current_values:
                    connection.rollback()
                    context.abort(
                        grpc.StatusCode.FAILED_PRECONDITION,
                        "Configuration differs from the already applied version"
                    )

                connection.rollback()
                return device_pb2.ApplyConfigurationResponse(
                    success=True,
                    message="Configuration already applied",
                    applied_version=config.config_version
                )

            cursor = connection.execute(
                """
                UPDATE device_info
                SET
                    device_name = ?,
                    mac_address = ?,
                    ssid = ?,
                    vlan_id = ?,
                    location = ?,
                    device_type = ?,
                    config_version = ?,
                    last_config_update = CURRENT_TIMESTAMP
                WHERE device_id = ?
                """,
                (
                    config.device_name,
                    config.mac_address,
                    config.ssid,
                    config.vlan_id,
                    config.location,
                    config.device_type,
                    config.config_version,
                    os.getenv("DEVICE_ID")
                )
            )

            if cursor.rowcount == 0:
                connection.rollback()
                context.abort(
                    grpc.StatusCode.NOT_FOUND,
                    "Device information not found"
                )

            connection.commit()

            return device_pb2.ApplyConfigurationResponse(
                success=True,
                message="Configuration applied successfully",
                applied_version=config.config_version
            )

        finally:
            connection.close()


