from app.database.database import get_connection


def initialize_database():
    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS device_info (
                device_id TEXT PRIMARY KEY,
                device_name TEXT,
                management_ip TEXT,
                mac_address TEXT,
                ssid TEXT,
                vlan_id INTEGER,
                location TEXT,
                device_type TEXT,
                config_version INTEGER DEFAULT 0,
                last_config_update TEXT
            )
        """)

        connection.commit()

    finally:
        connection.close()