import os
import sqlite3

DATABASE_PATH = os.environ.get("DEVICE_DATABASE_PATH", "device.db")


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    return connection