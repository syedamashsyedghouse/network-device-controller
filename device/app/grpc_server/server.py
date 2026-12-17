import grpc

from concurrent import futures

from app.grpc_server import device_pb2_grpc
from app.grpc_server.device_service import DeviceService


def serve():

    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    device_pb2_grpc.add_DeviceServiceServicer_to_server(
        DeviceService(),
        server
    )

    server.add_insecure_port("[::]:8080")

    server.start()

    print("Device gRPC server started on port 8080")

    server.wait_for_termination()