from enum import Enum

from app.database.database import get_connection


class ConfigAckResult(str, Enum):
    RECORDED = "recorded"
    STALE = "stale"
    INVALID_FUTURE = "invalid_future"
    NOT_FOUND = "not_found"

OFFLINE_FAILURE_THRESHOLD = 2


def create_device(device):
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute(
            """
            INSERT INTO devices (
                device_id,
                device_name,
                management_ip,
                mac_address,
                ssid,
                vlan_id,
                location,
                device_type,
                status,
                config_version,
                applied_config_version,
                config_sync_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                device["device_id"],
                device["device_name"],
                device["management_ip"],
                device["mac_address"],
                device["ssid"],
                device["vlan_id"],
                device["location"],
                device["device_type"],
                "unknown",
                0,
                0,
                "out_of_sync"
            )
        )
        connection.execute(
            """
            INSERT INTO device_status_history (
                device_id, previous_status, new_status, reason
            )
            VALUES (?, NULL, 'unknown', ?)
            """,
            (
                device["device_id"],
                "Device registered with initial status unknown",
            )
        )

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()



def get_all_devices():
    connection = get_connection()

    try:
        cursor = connection.execute("SELECT * FROM devices")
        rows = cursor.fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


def get_device_by_id(device_id):
    connection = get_connection()

    try:
        cursor = connection.execute(
            "SELECT * FROM devices WHERE id = ?",
            (device_id,)
        )

        row = cursor.fetchone()

        return dict(row) if row else None

    finally:
        connection.close()


def record_echo_success(device_id):
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        previous = connection.execute(
            """
            SELECT status, consecutive_failures
            FROM devices
            WHERE id = ?
            """,
            (device_id,)
        ).fetchone()

        if previous is None:
            connection.rollback()
            return None

        connection.execute(
            """
            UPDATE devices
            SET
                status = 'online',
                consecutive_failures = 0,
                last_seen = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (device_id,)
        )
        if previous["status"] != "online":
            connection.execute(
                """
                INSERT INTO device_status_history (
                    device_id, previous_status, new_status, reason
                )
                SELECT device_id, ?, 'online', 'Echo response received'
                FROM devices
                WHERE id = ?
                """,
                (previous["status"], device_id)
            )
        connection.commit()

        return {
            "previous_status": previous["status"],
            "status": "online",
            "consecutive_failures": 0,
            "last_seen": connection.execute(
                "SELECT last_seen FROM devices WHERE id = ?",
                (device_id,)
            ).fetchone()["last_seen"],
        }

    finally:
        connection.close()


def record_echo_failure(device_id):
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        previous = connection.execute(
            """
            SELECT status, consecutive_failures
            FROM devices
            WHERE id = ?
            """,
            (device_id,)
        ).fetchone()

        if previous is None:
            connection.rollback()
            return None

        failure_count = previous["consecutive_failures"] + 1
        status = (
            "offline"
            if failure_count >= OFFLINE_FAILURE_THRESHOLD
            else previous["status"]
        )
        connection.execute(
            """
            UPDATE devices
            SET
                status = ?,
                consecutive_failures = ?
            WHERE id = ?
            """,
            (status, failure_count, device_id)
        )
        if previous["status"] != status:
            connection.execute(
                """
                INSERT INTO device_status_history (
                    device_id, previous_status, new_status, reason
                )
                SELECT device_id, ?, ?, ?
                FROM devices
                WHERE id = ?
                """,
                (
                    previous["status"],
                    status,
                    f"Echo failed {failure_count} consecutive times",
                    device_id,
                )
            )
        connection.commit()

        return {
            "previous_status": previous["status"],
            "status": status,
            "consecutive_failures": failure_count,
        }

    finally:
        connection.close()


def get_device_status_history(device_id, limit, offset):
    connection = get_connection()

    try:
        device = connection.execute(
            "SELECT device_id FROM devices WHERE id = ?",
            (device_id,)
        ).fetchone()
        if device is None:
            return None

        total = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM device_status_history
            WHERE device_id = ?
            """,
            (device["device_id"],)
        ).fetchone()["total"]
        rows = connection.execute(
            """
            SELECT id, previous_status, new_status, changed_at, reason
            FROM device_status_history
            WHERE device_id = ?
            ORDER BY changed_at DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            (device["device_id"], limit, offset)
        ).fetchall()
        return {
            "device_id": device["device_id"],
            "total": total,
            "history": [dict(row) for row in rows],
        }

    finally:
        connection.close()


def update_device(device_id, device):
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT * FROM devices WHERE id = ?",
            (device_id,)
        ).fetchone()

        if existing is None:
            return False

        configuration_fields = (
            "device_name",
            "mac_address",
            "ssid",
            "vlan_id",
            "location",
            "device_type",
        )
        configuration_changed = any(
            existing[field] != device[field]
            for field in configuration_fields
        )

        cursor = connection.execute(
            """
            UPDATE devices
            SET
                device_name = ?,
                mac_address = ?,
                ssid = ?,
                vlan_id = ?,
                location = ?,
                device_type = ?,
                config_version = config_version + ?,
                config_sync_status = CASE
                    WHEN ? THEN 'out_of_sync'
                    ELSE config_sync_status
                END
            WHERE id = ?
            """,
            (
                device["device_name"],
                device["mac_address"],
                device["ssid"],
                device["vlan_id"],
                device["location"],
                device["device_type"],
                int(configuration_changed),
                int(configuration_changed),
                device_id
            )
        )

        connection.commit()

        return cursor.rowcount > 0

    finally:
        connection.close()


def delete_device(device_id):
    connection = get_connection()

    try:
        cursor = connection.execute(
            "DELETE FROM devices WHERE id = ?",
            (device_id,)
        )

        connection.commit()

        return cursor.rowcount > 0

    finally:
        connection.close()


def get_device_summary():
    connection = get_connection()

    try:
        cursor = connection.execute("""
            SELECT
                COUNT(*) AS total_devices,
                SUM(CASE WHEN status = 'online' THEN 1 ELSE 0 END) AS online,
                SUM(CASE WHEN status = 'offline' THEN 1 ELSE 0 END) AS offline,
                SUM(CASE WHEN status = 'unknown' THEN 1 ELSE 0 END) AS unknown
            FROM devices
        """)

        summary = dict(cursor.fetchone())

        return summary

    finally:
        connection.close()


def device_exists(device_id, management_ip):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            SELECT 1 FROM devices
            WHERE (? IS NOT NULL AND device_id = ?)
                OR (? IS NOT NULL AND management_ip = ?)
            """,
            (device_id, device_id, management_ip, management_ip)
        )

        return cursor.fetchone() is not None

    finally:
        connection.close()


def record_applied_config_version(device_id, applied_version):
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        device = connection.execute(
            """
            SELECT config_version, applied_config_version
            FROM devices
            WHERE id = ?
            """,
            (device_id,)
        ).fetchone()

        if device is None:
            connection.rollback()
            return ConfigAckResult.NOT_FOUND

        if applied_version > device["config_version"]:
            connection.rollback()
            return ConfigAckResult.INVALID_FUTURE

        if applied_version < device["applied_config_version"]:
            connection.rollback()
            return ConfigAckResult.STALE

        cursor = connection.execute(
            """
            UPDATE devices
            SET
                applied_config_version = ?,
                config_sync_status = ?
            WHERE id = ?
            """,
            (
                applied_version,
                "synced"
                if applied_version == device["config_version"]
                else "out_of_sync",
                device_id
            )
        )

        connection.commit()
        return (
            ConfigAckResult.RECORDED
            if cursor.rowcount > 0
            else ConfigAckResult.NOT_FOUND
        )

    finally:
        connection.close()
