from app.database.database import get_connection


def initialize_database():
    connection = get_connection()

    try:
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
                status TEXT DEFAULT 'unknown',
                config_version INTEGER NOT NULL DEFAULT 0,
                applied_config_version INTEGER NOT NULL DEFAULT 0,
                config_sync_status TEXT NOT NULL DEFAULT 'out_of_sync'
                    CHECK (config_sync_status IN ('synced', 'out_of_sync'))
            )
        """)

        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(devices)")
        }
        migrations = {
            "config_version": (
                "INTEGER NOT NULL DEFAULT 0"
            ),
            "applied_config_version": (
                "INTEGER NOT NULL DEFAULT 0"
            ),
            "config_sync_status": (
                "TEXT NOT NULL DEFAULT 'out_of_sync' "
                "CHECK (config_sync_status IN ('synced', 'out_of_sync'))"
            ),
            "consecutive_failures": "INTEGER NOT NULL DEFAULT 0",
            "last_seen": "TEXT",
        }

        for column, definition in migrations.items():
            if column not in columns:
                connection.execute(
                    f"ALTER TABLE devices ADD COLUMN {column} {definition}"
                )

        connection.commit()

    finally:
        connection.close()
