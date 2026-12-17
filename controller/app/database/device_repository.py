from app.database.database import get_connection


def create_device(device):
    connection = get_connection()

    try:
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
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                "unknown"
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


def update_device(device_id, device):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE devices
            SET
                device_name = ?,
                management_ip = ?,
                mac_address = ?,
                ssid = ?,
                vlan_id = ?,
                location = ?,
                device_type = ?
            WHERE id = ?
            """,
            (
                device["device_name"],
                device["management_ip"],
                device["mac_address"],
                device["ssid"],
                device["vlan_id"],
                device["location"],
                device["device_type"],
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
            WHERE device_id = ? OR management_ip = ?
            """,
            (device_id, management_ip)
        )

        return cursor.fetchone() is not None

    finally:
        connection.close()