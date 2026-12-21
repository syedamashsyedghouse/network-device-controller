from fastapi import APIRouter, HTTPException, Query
from app.services import device_service
from app.models.device import (
    DeviceConfigUpdate,
    DeviceOnboardingRequest,
    DeviceUpdate,
)

router = APIRouter()


@router.get("/devices")
def get_devices():
    return device_service.get_all_devices()


@router.post("/devices")
def create_device(device: DeviceOnboardingRequest):
    return device_service.create_device(device.model_dump(mode="json"))


@router.get("/devices/{device_id}")
def get_device_by_id(device_id: int):
    device = device_service.get_device_by_id(device_id)

    if device is None:
        raise HTTPException(
            status_code=404,
            detail="Device not found"
        )
    return device


@router.get("/devices/{device_id}/history")
def get_device_status_history(
    device_id: int,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    history = device_service.get_device_status_history(
        device_id,
        limit,
        offset,
    )
    if history is None:
        raise HTTPException(
            status_code=404,
            detail="Device not found"
        )
    return history


@router.put("/devices/{device_id}")
def update_device(device_id: int, device: DeviceUpdate):
    updated_device = device_service.update_device(
        device_id,
        device.model_dump(mode="json")
    )

    if updated_device is None:
        raise HTTPException(
            status_code=404,
            detail="Device not found"
        )

    return {
        "message": "Device updated successfully",
        "device": updated_device
    }


@router.delete("/devices/{device_id}")
def delete_device(device_id: int):

    deleted = device_service.delete_device(device_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Device not found"
        )

    return {
        "message": "Device deleted successfully"
    }

@router.get("/devices/{device_id}/config")
def get_device_config(device_id: int):
    config = device_service.get_device_config(device_id)

    if config is None:
        raise HTTPException(
            status_code=404,
            detail="Device not found"
        )

    return config


@router.get("/devices/{device_id}/config/actual")
def get_actual_device_configuration(device_id: int):
    config = device_service.get_actual_device_configuration(device_id)

    if config is None:
        raise HTTPException(
            status_code=404,
            detail="Device not found"
        )

    return config


@router.put("/devices/{device_id}/config")
def update_device_config(device_id: int, config: DeviceConfigUpdate):
    updated_config = device_service.update_device_config(
        device_id,
        config.model_dump(mode="json")
    )

    if updated_config is None:
        raise HTTPException(
            status_code=404,
            detail="Device not found"
        )

    return updated_config


@router.get("/summary")
def get_device_summary():
    summary = device_service.get_device_summary()

    return summary


