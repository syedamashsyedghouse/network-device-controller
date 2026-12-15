from app.database.database import get_connection


def initialize_database():
    connection = get_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS devices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT UNIQUE,
            device_name TEXT,
            management_ip TEXT UNIQUE,
            mac_address TEXT,
            ssid TEXT,
            vlan_id INTEGER,
            location TEXT,
            device_type TEXT,
            status TEXT DEFAULT 'unknown'
        )
    """)

    connection.commit()
    connection.close()
