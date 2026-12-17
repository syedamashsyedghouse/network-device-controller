import os

from app.database.init_db import initialize_database
from app.database.device_repository import initialize_device
from app.grpc_server.server import serve


DEVICE_ID = os.getenv("DEVICE_ID")

if not DEVICE_ID:
    raise RuntimeError("DEVICE_ID environment variable is missing")


initialize_database()
initialize_device(DEVICE_ID)

print(f"Device started: {DEVICE_ID}")

serve()