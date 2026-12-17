import grpc

from app.grpc_server import device_pb2
from app.grpc_server import device_pb2_grpc


channel = grpc.insecure_channel("localhost:8080")

stub = device_pb2_grpc.DeviceServiceStub(channel)


# Test 1: Get Device Info

response = stub.GetDeviceInfo(
    device_pb2.DeviceInfoRequest(
        requested_by="Controller"
    )
)

print("DEVICE INFO:")
print(response)


# Test 2: Echo

response = stub.Echo(
    device_pb2.EchoRequest(
        message="Are you alive?"
    )
)

print("ECHO:")
print(response)


# Test 3: Apply Configuration

config = device_pb2.DeviceConfiguration(
    device_name="Office Router",
    mac_address="AA:BB:CC:DD:EE:FF",
    ssid="Office_WiFi",
    vlan_id=100,
    location="Chennai",
    device_type="Router",
    config_version=1
)

response = stub.ApplyConfiguration(
    device_pb2.ApplyConfigurationRequest(
        config=config
    )
)

print("APPLY CONFIGURATION:")
print(response)


# Test 4: Get Configuration

response = stub.GetConfiguration(
    device_pb2.GetConfigurationRequest()
)

print("GET CONFIGURATION:")
print(response)


channel.close()