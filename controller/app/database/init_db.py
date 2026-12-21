from app.database.database import get_connection


DEVICE_COLUMNS = (
    "id",
    "device_id",
    "device_name",
    "management_ip",
    "mac_address",
    "ssid",
    "vlan_id",
    "location",
    "device_type",
    "status",
    "config_version",
    "applied_config_version",
    "config_sync_status",
    "consecutive_failures",
    "last_seen",
)


def _unique_single_columns(connection):
    unique_columns = set()
    indexes = connection.execute("PRAGMA index_list(devices)").fetchall()

    for index in indexes:
        if not index["unique"] or index["partial"]:
            continue
        index_name = index["name"].replace('"', '""')
        columns = connection.execute(
            f'PRAGMA index_info("{index_name}")'
        ).fetchall()
        if len(columns) == 1:
            unique_columns.add(columns[0]["name"])

    return unique_columns


def _migrate_identity_constraints(connection):
    table_info = {
        row["name"]: row
        for row in connection.execute("PRAGMA table_info(devices)")
    }
    unique_columns = _unique_single_columns(connection)
    identity_is_constrained = all(
        table_info[field]["notnull"] and field in unique_columns
        for field in ("device_id", "management_ip")
    )
    if identity_is_constrained:
        return

    invalid_identity = connection.execute(
        """
        SELECT id FROM devices
        WHERE device_id IS NULL OR trim(device_id) = ''
           OR management_ip IS NULL OR trim(management_ip) = ''
        LIMIT 1
        """
    ).fetchone()
    if invalid_identity is not None:
        raise RuntimeError(
            "Cannot require Device ID and management IP: "
            f"device row {invalid_identity['id']} has a missing identity"
        )

    duplicate_device_id = connection.execute(
        """
        SELECT device_id FROM devices
        GROUP BY device_id
        HAVING COUNT(*) > 1
        LIMIT 1
        """
    ).fetchone()
    duplicate_management_ip = connection.execute(
        """
        SELECT management_ip FROM devices
        GROUP BY management_ip
        HAVING COUNT(*) > 1
        LIMIT 1
        """
    ).fetchone()
    if duplicate_device_id is not None or duplicate_management_ip is not None:
        raise RuntimeError(
            "Cannot enforce unique Device IDs and management IPs: "
            "duplicate identities exist"
        )

    existing_migration_table = connection.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'devices_migration'
        """
    ).fetchone()
    if existing_migration_table is not None:
        raise RuntimeError(
            "Cannot migrate device identity constraints: "
            "devices_migration table already exists"
        )

    custom_schema_objects = connection.execute(
        """
        SELECT sql FROM sqlite_master
        WHERE tbl_name = 'devices'
          AND type IN ('index', 'trigger')
          AND sql IS NOT NULL
        ORDER BY type, name
        """
    ).fetchall()
    sequence_row = connection.execute(
        "SELECT seq FROM sqlite_sequence WHERE name = 'devices'"
    ).fetchone()
    column_list = ", ".join(DEVICE_COLUMNS)

    connection.execute("""
        CREATE TABLE devices_migration (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL UNIQUE,
            device_name TEXT,
            management_ip TEXT NOT NULL UNIQUE,
            mac_address TEXT,
            ssid TEXT,
            vlan_id INTEGER,
            location TEXT,
            device_type TEXT,
            status TEXT DEFAULT 'unknown',
            config_version INTEGER NOT NULL DEFAULT 0,
            applied_config_version INTEGER NOT NULL DEFAULT 0,
            config_sync_status TEXT NOT NULL DEFAULT 'out_of_sync'
                CHECK (config_sync_status IN ('synced', 'out_of_sync')),
            consecutive_failures INTEGER NOT NULL DEFAULT 0,
            last_seen TEXT
        )
    """)
    connection.execute(
        f"""
        INSERT INTO devices_migration ({column_list})
        SELECT {column_list} FROM devices
        """
    )
    connection.execute("DROP TABLE devices")
    connection.execute(
        "ALTER TABLE devices_migration RENAME TO devices"
    )

    for schema_object in custom_schema_objects:
        connection.execute(schema_object["sql"])

    if sequence_row is not None:
        current_sequence = connection.execute(
            "SELECT seq FROM sqlite_sequence WHERE name = 'devices'"
        ).fetchone()
        if current_sequence is None:
            connection.execute(
                "INSERT INTO sqlite_sequence (name, seq) VALUES ('devices', ?)",
                (sequence_row["seq"],)
            )
        elif sequence_row["seq"] > current_sequence["seq"]:
            connection.execute(
                "UPDATE sqlite_sequence SET seq = ? WHERE name = 'devices'",
                (sequence_row["seq"],)
            )


def initialize_database():
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL UNIQUE,
                device_name TEXT,
                management_ip TEXT NOT NULL UNIQUE,
                mac_address TEXT,
                ssid TEXT,
                vlan_id INTEGER,
                location TEXT,
                device_type TEXT,
                status TEXT DEFAULT 'unknown',
                config_version INTEGER NOT NULL DEFAULT 0,
                applied_config_version INTEGER NOT NULL DEFAULT 0,
                config_sync_status TEXT NOT NULL DEFAULT 'out_of_sync'
                    CHECK (config_sync_status IN ('synced', 'out_of_sync')),
                consecutive_failures INTEGER NOT NULL DEFAULT 0,
                last_seen TEXT
            )
        """)

        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(devices)")
        }
        migrations = {
            "config_version": "INTEGER NOT NULL DEFAULT 0",
            "applied_config_version": "INTEGER NOT NULL DEFAULT 0",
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

        _migrate_identity_constraints(connection)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS device_status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL
                    REFERENCES devices(device_id) ON DELETE CASCADE,
                previous_status TEXT,
                new_status TEXT NOT NULL,
                changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reason TEXT
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_device_status_history_device_changed
            ON device_status_history (device_id, changed_at DESC, id DESC)
        """)
        connection.execute("""
            INSERT INTO device_status_history (
                device_id, previous_status, new_status, reason
            )
            SELECT
                device_id,
                NULL,
                COALESCE(NULLIF(status, ''), 'unknown'),
                'Status history initialized from existing device record'
            FROM devices
            WHERE NOT EXISTS (
                SELECT 1
                FROM device_status_history
                WHERE device_status_history.device_id = devices.device_id
            )
        """)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
