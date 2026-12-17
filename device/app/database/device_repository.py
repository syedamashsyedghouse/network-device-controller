from app.database.database import get_connection


def initialize_device(device_id):
    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT OR IGNORE INTO device_info (device_id)
            VALUES (?)
            """,
            (device_id,)
        )

        connection.commit()

    finally:
        connection.close()