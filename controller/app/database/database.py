import os
import sqlite3
from pathlib import Path

DATABASE_PATH = os.environ.get(
    "CONTROLLER_DATABASE_PATH",
    str(Path(__file__).resolve().parents[2] / "controller.db"),
)


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection
