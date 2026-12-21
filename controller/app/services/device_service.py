import asyncio
import logging
import sqlite3
import threading
from datetime import datetime

from fastapi import HTTPException
from grpc import RpcError, StatusCode
from pydantic import ValidationError

from app.database import device_repository
from app.grpc_client import device_client
from app.models.device import DeviceIdentity
from app.settings import settings

logger = logging.getLogger(__name__)
ECHO_INTERVAL_SECONDS = settings.monitor_interval_seconds
_configuration_retry_locks = {}
_configuration_retry_locks_guard = threading.Lock()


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
        "device_id": identity.device_id,
        "device_name": None,
        "management_ip": management_ip,
        "mac_address": None,
        "ssid": None,
        "vlan_id": None,
        "location": None,
        "device_type": None,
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


def get_device_status_history(device_id, limit, offset):
    history = device_repository.get_device_status_history(
        device_id,
        limit,
        offset,
    )
    if history is None:
        return None

    return {
        **history,
        "limit": limit,
        "offset": offset,
    }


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


def get_actual_device_configuration(device_id):
    device = device_repository.get_device_by_id(device_id)

    if device is None:
        return None

    try:
        actual = device_client.get_device_configuration(
            device["management_ip"]
        )
    except RpcError as error:
        logger.warning(
            "Could not retrieve actual configuration for device %s",
            device["device_id"]
        )
        if error.code() == StatusCode.DEADLINE_EXCEEDED:
            raise HTTPException(
                status_code=504,
                detail="Device did not respond before the gRPC timeout"
            ) from error
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve actual configuration from the device"
        ) from error
    except ValueError as error:
        logger.warning(
            "Device %s returned an invalid configuration response",
            device["device_id"]
        )
        raise HTTPException(
            status_code=502,
            detail="Device returned an invalid configuration response"
        ) from error

    logger.info(
        "Retrieved actual configuration for device %s",
        device["device_id"]
    )
    return {
        "device_id": device["device_id"],
        **actual,
        "applied_config_version": actual["config_version"],
    }


def update_device_config(device_id, config):
    device = device_repository.get_device_by_id(device_id)

    if device is None:
        return None

    device.update(config)
    device_repository.update_device(device_id, device)

    desired = device_repository.get_device_by_id(device_id)

    if desired is None:
        return None

    desired_config = {
        key: desired[key]
        for key in (
            "device_name",
            "mac_address",
            "ssid",
            "vlan_id",
            "location",
            "device_type",
            "config_version",
        )
    }

    try:
        response = device_client.apply_device_configuration(
            desired["management_ip"],
            desired_config
        )
    except RpcError as error:
        if error.code() == StatusCode.DEADLINE_EXCEEDED:
            delivery = {
                "success": False,
                "message": "Device did not respond before the gRPC timeout",
            }
        elif error.code() == StatusCode.UNAVAILABLE:
            delivery = {
                "success": False,
                "message": "Device is unavailable",
            }
        else:
            delivery = {
                "success": False,
                "message": "Configuration delivery failed",
            }
    else:
        if not response["success"]:
            delivery = {
                "success": False,
                "message": "Device rejected the configuration",
            }
        elif response["applied_version"] != desired_config["config_version"]:
            delivery = {
                "success": False,
                "message": "Device acknowledged an unexpected configuration version",
            }
        else:
            acknowledgment = record_applied_config_version(
                device_id,
                response["applied_version"]
            )
            delivery = {
                "success": acknowledgment == device_repository.ConfigAckResult.RECORDED,
                "message": (
                    "Device acknowledged the desired configuration"
                    if acknowledgment == device_repository.ConfigAckResult.RECORDED
                    else f"Device acknowledgment was not accepted: {acknowledgment.value}"
                ),
                "applied_version": response["applied_version"],
            }

    final_config = get_device_config(device_id)
    if final_config is None:
        return None

    if delivery["success"] and final_config["config_sync_status"] == "synced":
        message = "Desired configuration saved and synchronized successfully"
    elif delivery["success"]:
        message = "Configuration was applied, but a newer desired version remains out of sync"
    else:
        message = f"Desired configuration saved; {delivery['message']}"

    return {
        "message": message,
        "config": final_config,
        "delivery": delivery,
    }


def record_applied_config_version(
    device_id: int,
    applied_version: int
) -> device_repository.ConfigAckResult:
    return device_repository.record_applied_config_version(
        device_id,
        applied_version
    )


def _record_echo_failure(device):
    try:
        result = device_repository.record_echo_failure(device["id"])
    except Exception:
        logger.exception(
            "Could not record Echo failure for device %s",
            device["device_id"]
        )
        return

    if result is None:
        return

    logger.warning(
        "Echo failed for device %s; consecutive failures: %s",
        device["device_id"],
        result["consecutive_failures"]
    )
    if (
        result["status"] == "offline"
        and result["previous_status"] != "offline"
    ):
        logger.warning("Device %s is now offline", device["device_id"])


def _get_configuration_retry_lock(device_id):
    with _configuration_retry_locks_guard:
        return _configuration_retry_locks.setdefault(
            device_id,
            threading.Lock(),
        )


def _retry_unsynced_configuration(device_id):
    retry_lock = _get_configuration_retry_lock(device_id)
    if not retry_lock.acquire(blocking=False):
        logger.debug(
            "Skipping configuration retry for device row %s; "
            "a retry is already in progress",
            device_id,
        )
        return

    try:
        device = device_repository.get_device_by_id(device_id)
        if device is None or device["config_sync_status"] != "out_of_sync":
            return

        desired_config = {
            key: device[key]
            for key in (
                "device_name",
                "mac_address",
                "ssid",
                "vlan_id",
                "location",
                "device_type",
                "config_version",
            )
        }

        try:
            response = device_client.apply_device_configuration(
                device["management_ip"],
                desired_config,
            )
        except RpcError as error:
            status_code = error.code()
            details = error.details() if hasattr(error, "details") else str(error)
            logger.warning(
                "Automatic configuration retry failed for device %s (%s): %s",
                device["device_id"],
                status_code.name if status_code else "UNKNOWN",
                details,
            )
            return
        except Exception:
            logger.exception(
                "Automatic configuration retry failed for device %s",
                device["device_id"],
            )
            return

        if not response["success"]:
            logger.warning(
                "Automatic configuration retry was rejected by device %s: %s",
                device["device_id"],
                response.get("message") or "Device rejected the configuration",
            )
            return

        if response["applied_version"] != desired_config["config_version"]:
            logger.warning(
                "Automatic configuration retry for device %s acknowledged "
                "version %s instead of desired version %s",
                device["device_id"],
                response["applied_version"],
                desired_config["config_version"],
            )
            return

        acknowledgment = record_applied_config_version(
            device_id,
            response["applied_version"],
        )
        if acknowledgment != device_repository.ConfigAckResult.RECORDED:
            logger.warning(
                "Automatic configuration retry acknowledgement for device %s "
                "was not accepted: %s",
                device["device_id"],
                acknowledgment.value,
            )
            return

        latest_device = device_repository.get_device_by_id(device_id)
        if latest_device and latest_device["config_sync_status"] == "synced":
            logger.info(
                "Automatically synchronized configuration for device %s "
                "at version %s",
                device["device_id"],
                response["applied_version"],
            )
        else:
            logger.info(
                "Applied configuration version %s for device %s; "
                "a newer desired version remains out of sync",
                response["applied_version"],
                device["device_id"],
            )
    except Exception:
        logger.exception(
            "Could not complete automatic configuration retry for device row %s",
            device_id,
        )
    finally:
        retry_lock.release()


def _print_monitoring_summary(devices, echo_results):
    try:
        latest_devices = device_repository.get_all_devices()
    except Exception:
        logger.exception("Could not load latest device state for monitoring summary")
        latest_devices = devices

    cycle_device_ids = {device["id"] for device in devices}
    rows = [
        device
        for device in latest_devices
        if device["id"] in cycle_device_ids
    ]
    headers = (
        "Device ID",
        "Management IP",
        "Status",
        "Consecutive Failures",
        "Last Seen",
        "Echo Result",
    )
    display_rows = [
        (
            device["device_id"],
            device["management_ip"] or "-",
            (device["status"] or "unknown").upper(),
            str(device["consecutive_failures"]),
            device["last_seen"] or "-",
            echo_results.get(device["id"], "FAILED"),
        )
        for device in rows
    ]
    widths = [
        max(
            [len(header)]
            + [len(str(row[index])) for row in display_rows]
        )
        for index, header in enumerate(headers)
    ]
    border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    def format_row(values):
        return "| " + " | ".join(
            str(value).ljust(width)
            for value, width in zip(values, widths)
        ) + " |"

    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    print(f"\nDEVICE HEALTH MONITORING SUMMARY - {timestamp}")
    print(border)
    print(format_row(headers))
    print(border)
    if display_rows:
        for row in display_rows:
            print(format_row(row))
    else:
        print(format_row(("No registered devices", "-", "-", "-", "-", "-")))
    print(border)


async def monitor_devices_once():
    devices = device_repository.get_all_devices()
    logger.info("Starting Echo monitoring cycle for %s devices", len(devices))
    echo_results = {}

    for device in devices:
        try:
            response = await asyncio.to_thread(
                device_client.echo_device,
                device["management_ip"]
            )
        except RpcError as error:
            status_code = error.code()
            logger.warning(
                "Echo failed for device %s (%s)",
                device["device_id"],
                status_code.name if status_code else "UNKNOWN"
            )
            echo_results[device["id"]] = "FAILED"
            _record_echo_failure(device)
            continue
        except Exception:
            logger.exception(
                "Unexpected Echo error for device %s",
                device["device_id"]
            )
            echo_results[device["id"]] = "FAILED"
            _record_echo_failure(device)
            continue

        if response["device_id"] != device["device_id"]:
            logger.warning(
                "Echo identity mismatch for device %s",
                device["device_id"]
            )
            echo_results[device["id"]] = "FAILED"
            _record_echo_failure(device)
            continue

        echo_results[device["id"]] = "SUCCESS"
        try:
            result = device_repository.record_echo_success(device["id"])
        except Exception:
            logger.exception(
                "Could not record Echo success for device %s",
                device["device_id"]
            )
            continue

        if result is None:
            continue

        logger.info("Echo succeeded for device %s", device["device_id"])
        if result["previous_status"] == "offline":
            logger.info("Device %s has recovered and is online", device["device_id"])
        await asyncio.to_thread(
            _retry_unsynced_configuration,
            device["id"],
        )

    _print_monitoring_summary(devices, echo_results)
    logger.info("Completed Echo monitoring cycle")


async def monitor_devices(stop_event):
    while not stop_event.is_set():
        try:
            await monitor_devices_once()
        except Exception:
            logger.exception("Echo monitoring cycle failed")

        try:
            await asyncio.wait_for(
                stop_event.wait(),
                timeout=ECHO_INTERVAL_SECONDS
            )
        except asyncio.TimeoutError:
            pass


def get_device_summary():
    summary = device_repository.get_device_summary()

    return summary