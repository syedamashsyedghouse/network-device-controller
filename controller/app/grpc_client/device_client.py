import ipaddress

import grpc

from app.grpc_client import device_pb2
from app.grpc_client import device_pb2_grpc


def get_device_info(device_ip: str):
    try:
        parsed_ip = ipaddress.ip_address(device_ip)
        target_ip = f"[{parsed_ip}]" if parsed_ip.version == 6 else str(parsed_ip)
    except ValueError:
        target_ip = device_ip

    channel = grpc.insecure_channel(
        f"{target_ip}:8080"
    )

    stub = device_pb2_grpc.DeviceServiceStub(channel)

    try:
        response = stub.GetDeviceInfo(
            device_pb2.DeviceInfoRequest(
                requested_by="Controller"
            ),
            timeout=5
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
