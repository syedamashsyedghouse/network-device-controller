import sqlite3

from fastapi import HTTPException
from grpc import RpcError, StatusCode
from pydantic import ValidationError

from app.database import device_repository
from app.grpc_client import device_client
from app.models.device import DeviceIdentity


def get_all_devices():
    devices = device_repository.get_all_devices()

    return {
        "total": len(devices),
        "devices": devices
    }


def create_device(device):
    management_ip = device["management_ip"]

    if device_repository.device_exists(None, management_ip):
        raise HTTPException(
            status_code=409,
            detail="A device with this management IP is already registered"
        )

    try:
        info = device_client.get_device_info(management_ip)
    except RpcError as error:
        if error.code() == StatusCode.DEADLINE_EXCEEDED:
            raise HTTPException(
                status_code=504,
                detail="The device did not respond before the gRPC timeout"
            ) from error
        raise HTTPException(
            status_code=502,
            detail="Unable to communicate with the device"
        ) from error

    try:
        identity = DeviceIdentity.model_validate(info)
    except (ValidationError, TypeError) as error:
        raise HTTPException(
            status_code=502,
            detail="The device returned invalid identity information"
        ) from error

    if device_repository.device_exists(identity.device_id, management_ip):
        raise HTTPException(
            status_code=409,
            detail="A device with this ID or management IP is already registered"
        )

    registration = {
        **identity.model_dump(),
        "management_ip": management_ip,
        "ssid": None,
        "vlan_id": None,
        "location": None,
    }

    try:
        device_row_id = device_repository.create_device(registration)
    except sqlite3.IntegrityError as error:
        if "unique constraint failed" in str(error).lower():
            raise HTTPException(
                status_code=409,
                detail="A device with this ID or management IP is already registered"
            ) from error
        raise

    return {
        "message": "Device registered successfully",
        "id": device_row_id,
        "device": device_repository.get_device_by_id(device_row_id)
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
        "device_type": device["device_type"],
        "config_version": device["config_version"],
        "applied_config_version": device["applied_config_version"],
        "config_sync_status": device["config_sync_status"],
    }


def update_device_config(device_id, config):
    device = device_repository.get_device_by_id(device_id)

    if device is None:
        return None

    device.update(config)

    device_repository.update_device(device_id, device)

    return get_device_config(device_id)


def record_applied_config_version(
    device_id: int,
    applied_version: int
) -> device_repository.ConfigAckResult:
    return device_repository.record_applied_config_version(
        device_id,
        applied_version
    )


def get_device_summary():
    summary = device_repository.get_device_summary()

    return summary