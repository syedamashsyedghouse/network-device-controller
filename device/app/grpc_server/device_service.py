import os

from app.database.database import get_connection
from app.grpc_server import device_pb2
from app.grpc_server import device_pb2_grpc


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

        config = request.config

        connection = get_connection()

        try:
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
                    5,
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


