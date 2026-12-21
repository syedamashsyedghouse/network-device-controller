import grpc

from concurrent import futures

from app.grpc_server import device_pb2_grpc
from app.grpc_server.device_service import DeviceService
from app.settings import settings


def serve():

    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    device_pb2_grpc.add_DeviceServiceServicer_to_server(
        DeviceService(),
        server
    )

    server.add_insecure_port(f"[::]:{settings.grpc_port}")

    server.start()

    print(f"Device gRPC server started on port {settings.grpc_port}")

    server.wait_for_termination()