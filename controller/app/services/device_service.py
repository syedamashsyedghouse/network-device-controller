from app.database import device_repository
from fastapi import HTTPException

def get_all_devices():
    devices = device_repository.get_all_devices()

    return {
        "total": len(devices),
        "devices": devices
    }


def create_device(device):

    exists = device_repository.device_exists(
        device["device_id"],
        device["management_ip"]
    )

    if exists:
        raise HTTPException(
            status_code=409,
            detail="Device with this ID or management IP already exists"
        )

    device_id = device_repository.create_device(device)
    return{
        "message": "Device registered successfully",
        "id": device_id
    }


def get_device_by_id(device_id):

    device = device_repository.get_device_by_id(device_id)

    if device is None:
        return None

    return device 


def update_device(device_id,device):

    updated = device_repository.update_device(device_id,device)

    if not updated:
        return None

    return device_repository.get_device_by_id(device_id)


def delete_device(device_id):
    deleted = device_repository.delete_device(device_id)

    if not deleted:
        return False

    return True

def get_device_config(device_id):
    device = device_repository.get_device_by_id(device_id)

    if device is None:
        return None

    return {
        "device_id": device["device_id"],
        "device_name": device["device_name"],
        "mac_address": device["mac_address"],
        "ssid": device["ssid"],
        "vlan_id": device["vlan_id"],
        "location": device["location"],
        "device_type": device["device_type"]
    }

def update_device_config(device_id, config):
    device = device_repository.get_device_by_id(device_id)

    if device is None:
        return None

    device.update(config)

    device_repository.update_device(device_id, device)

    return get_device_config(device_id)

def get_device_summary():
    summary = device_repository.get_device_summary()

    return summary