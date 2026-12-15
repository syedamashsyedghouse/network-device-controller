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
