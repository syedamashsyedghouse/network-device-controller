import ipaddress

import grpc

from app.grpc_client import device_pb2
from app.grpc_client import device_pb2_grpc

RPC_TIMEOUT_SECONDS = 5


def _create_channel(device_ip: str):
    try:
        parsed_ip = ipaddress.ip_address(device_ip)
        target_ip = f"[{parsed_ip}]" if parsed_ip.version == 6 else str(parsed_ip)
    except ValueError:
        target_ip = device_ip

    return grpc.insecure_channel(f"{target_ip}:8080")


def get_device_info(device_ip: str):
    channel = _create_channel(device_ip)

    try:
        stub = device_pb2_grpc.DeviceServiceStub(channel)
        response = stub.GetDeviceInfo(
            device_pb2.DeviceInfoRequest(
                requested_by="Controller"
            ),
            timeout=RPC_TIMEOUT_SECONDS
        )

        return {
            "device_id": response.device_id,
            "device_name": response.device_name,
            "management_ip": response.management_ip,
            "mac_address": response.mac_address,
            "device_type": response.device_type
        }

    finally:
        channel.close()


def apply_device_configuration(device_ip: str, config: dict):
    channel = _create_channel(device_ip)

    try:
        stub = device_pb2_grpc.DeviceServiceStub(channel)
        response = stub.ApplyConfiguration(
            device_pb2.ApplyConfigurationRequest(
                config=device_pb2.DeviceConfiguration(
                    device_name=config["device_name"],
                    mac_address=config["mac_address"],
                    ssid=config["ssid"],
                    vlan_id=config["vlan_id"],
                    location=config["location"],
                    device_type=config["device_type"],
                    config_version=config["config_version"],
                )
            ),
            timeout=RPC_TIMEOUT_SECONDS
        )

        return {
            "success": response.success,
            "message": response.message,
            "applied_version": response.applied_version,
        }

    finally:
        channel.close()


def get_device_configuration(device_ip: str):
    channel = _create_channel(device_ip)

    try:
        stub = device_pb2_grpc.DeviceServiceStub(channel)
        response = stub.GetConfiguration(
            device_pb2.GetConfigurationRequest(),
            timeout=RPC_TIMEOUT_SECONDS
        )

        if not response.HasField("config"):
            raise ValueError("Device returned no configuration")

        config = response.config
        return {
            "device_name": config.device_name,
            "mac_address": config.mac_address,
            "ssid": config.ssid,
            "vlan_id": config.vlan_id,
            "location": config.location,
            "device_type": config.device_type,
            "config_version": config.config_version,
        }

    finally:
        channel.close()


def echo_device(device_ip: str):
    channel = _create_channel(device_ip)

    try:
        stub = device_pb2_grpc.DeviceServiceStub(channel)
        response = stub.Echo(
            device_pb2.EchoRequest(
                message="Controller health check"
            ),
            timeout=RPC_TIMEOUT_SECONDS
        )

        if not response.device_id.strip() or not response.message.strip():
            raise ValueError("Device returned an invalid Echo response")

        return {
            "device_id": response.device_id,
            "message": response.message,
        }

    finally:
        channel.close()
