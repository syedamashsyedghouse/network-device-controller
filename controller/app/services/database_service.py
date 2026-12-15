from app.database import device_repository

def get_all_devices():
    devices = device_repository.get_all_devices()

    return {
        "total": len(devices),
        "devices": devices
    }
