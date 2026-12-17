
from app.grpc_client.device_client import get_device_info

device_ip = "localhost"

try:
    device_info = get_device_info(device_ip)

    print("DEVICE INFORMATION RECEIVED BY CONTROLLER:")
    print(device_info)

except Exception as error:
    print("Failed to communicate with device:")
    print(error)
