import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import grpc
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.database import database, device_repository
from app.database.device_repository import ConfigAckResult
from app.database.init_db import initialize_database
from app.models.device import DeviceOnboardingRequest, DeviceUpdate
from app.services import device_service


class FakeRpcError(grpc.RpcError):
    def __init__(self, status):
        self.status = status

    def code(self):
        return self.status


class DeviceOnboardingTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        database_path = os.path.join(
            self.temporary_directory.name,
            "controller.db"
        )
        connection = sqlite3.connect(database_path)
        connection.execute("""
            CREATE TABLE devices (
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
        connection.execute("""
            INSERT INTO devices (device_id, device_name, management_ip)
            VALUES ('legacy-device', 'Existing Device', '192.0.2.1')
        """)
        connection.commit()
        connection.close()

        self.database_path_patch = patch.object(
            database,
            "DATABASE_PATH",
            database_path
        )
        self.database_path_patch.start()
        initialize_database()
        from app.main import app

        self.client = TestClient(app)

    def tearDown(self):
        self.database_path_patch.stop()
        self.temporary_directory.cleanup()

    def device_identity(self, device_id="new-device"):
        return {
            "device_id": device_id,
            "device_name": "New Device",
            "management_ip": "203.0.113.99",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "device_type": "AP",
        }

    def set_config_versions(
        self,
        device_id,
        config_version,
        applied_config_version
    ):
        connection = database.get_connection()
        try:
            connection.execute(
                """
                UPDATE devices
                SET
                    config_version = ?,
                    applied_config_version = ?,
                    config_sync_status = 'out_of_sync'
                WHERE id = ?
                """,
                (config_version, applied_config_version, device_id)
            )
            connection.commit()
        finally:
            connection.close()

    def onboard(self, management_ip, identity=None):
        with patch.object(
            device_service.device_client,
            "get_device_info",
            return_value=identity or self.device_identity()
        ):
            return device_service.create_device(
                {"management_ip": management_ip}
            )["device"]

    def test_migration_preserves_existing_device_and_adds_sync_defaults(self):
        device = device_repository.get_device_by_id(1)

        self.assertEqual(device["device_id"], "legacy-device")
        self.assertEqual(device["device_name"], "Existing Device")
        self.assertEqual(device["management_ip"], "192.0.2.1")
        self.assertEqual(device["config_version"], 0)
        self.assertEqual(device["applied_config_version"], 0)
        self.assertEqual(device["config_sync_status"], "out_of_sync")

        connection = database.get_connection()
        try:
            indexes = connection.execute(
                "PRAGMA index_list(devices)"
            ).fetchall()
            unique_columns = {
                tuple(
                    row["name"]
                    for row in connection.execute(
                        f"PRAGMA index_info({index['name']})"
                    )
                )
                for index in indexes
                if index["unique"]
            }
        finally:
            connection.close()

        self.assertIn(("device_id",), unique_columns)
        self.assertIn(("management_ip",), unique_columns)

    def test_onboarding_uses_request_ip_and_rejects_duplicate_identity(self):
        request = DeviceOnboardingRequest(
            management_ip="198.51.100.10"
        ).model_dump(mode="json")
        device = self.onboard(request["management_ip"])

        self.assertEqual(device["device_id"], "new-device")
        self.assertEqual(device["management_ip"], "198.51.100.10")
        self.assertEqual(device["config_sync_status"], "out_of_sync")

        with self.assertRaises(HTTPException) as duplicate_id:
            self.onboard(
                "198.51.100.11",
                identity=self.device_identity()
            )
        self.assertEqual(duplicate_id.exception.status_code, 409)

        with patch.object(
            device_service.device_client,
            "get_device_info"
        ) as get_device_info:
            with self.assertRaises(HTTPException) as duplicate_ip:
                device_service.create_device(
                    {"management_ip": "198.51.100.10"}
                )
        self.assertEqual(duplicate_ip.exception.status_code, 409)
        get_device_info.assert_not_called()

    def test_api_returns_conflict_for_duplicate_ip_or_device_id(self):
        created = self.onboard("198.51.100.15")

        with patch.object(
            device_service.device_client,
            "get_device_info"
        ) as get_device_info:
            duplicate_ip = self.client.post(
                "/api/devices",
                json={"management_ip": "198.51.100.15"}
            )
        self.assertEqual(duplicate_ip.status_code, 409)
        get_device_info.assert_not_called()

        with patch.object(
            device_service.device_client,
            "get_device_info",
            return_value=self.device_identity(created["device_id"])
        ):
            duplicate_id = self.client.post(
                "/api/devices",
                json={"management_ip": "198.51.100.16"}
            )
        self.assertEqual(duplicate_id.status_code, 409)
        self.assertEqual(len(device_repository.get_all_devices()), 2)

    def test_concurrent_duplicate_device_id_creates_only_one_record(self):
        barrier = threading.Barrier(2)
        create_device = device_repository.create_device

        def get_identity(management_ip):
            self.assertIn(
                management_ip,
                ("198.51.100.21", "198.51.100.22")
            )
            barrier.wait(timeout=2)
            return self.device_identity()

        def create_after_both_checks(device):
            barrier.wait(timeout=2)
            return create_device(device)

        def register(management_ip):
            try:
                return device_service.create_device(
                    {"management_ip": management_ip}
                )
            except HTTPException as error:
                return error

        with patch.object(
            device_service.device_client,
            "get_device_info",
            side_effect=get_identity
        ), patch.object(
            device_repository,
            "create_device",
            side_effect=create_after_both_checks
        ):
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(
                    register,
                    ("198.51.100.21", "198.51.100.22")
                ))

        successes = [
            result for result in results
            if isinstance(result, dict)
        ]
        conflicts = [
            result for result in results
            if isinstance(result, HTTPException)
        ]
        self.assertEqual(len(successes), 1)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0].status_code, 409)
        self.assertEqual(len(device_repository.get_all_devices()), 2)

    def test_concurrent_duplicate_management_ip_creates_only_one_record(self):
        barrier = threading.Barrier(2)
        insert_barrier = threading.Barrier(2)
        lock = threading.Lock()
        identity_number = 0
        create_device = device_repository.create_device

        def get_identity(management_ip):
            nonlocal identity_number
            self.assertEqual(management_ip, "198.51.100.23")
            with lock:
                identity_number += 1
                current_number = identity_number
            barrier.wait(timeout=2)
            return self.device_identity(f"new-device-{current_number}")

        def create_after_both_checks(device):
            insert_barrier.wait(timeout=2)
            return create_device(device)

        def register():
            try:
                return device_service.create_device(
                    {"management_ip": "198.51.100.23"}
                )
            except HTTPException as error:
                return error

        with patch.object(
            device_service.device_client,
            "get_device_info",
            side_effect=get_identity
        ), patch.object(
            device_repository,
            "create_device",
            side_effect=create_after_both_checks
        ):
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(lambda _: register(), range(2)))

        successes = [
            result for result in results
            if isinstance(result, dict)
        ]
        conflicts = [
            result for result in results
            if isinstance(result, HTTPException)
        ]
        self.assertEqual(len(successes), 1)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0].status_code, 409)
        self.assertEqual(len(device_repository.get_all_devices()), 2)

    def test_failed_or_timed_out_rpc_does_not_register_device(self):
        for grpc_status, expected_http_status in (
            (grpc.StatusCode.UNAVAILABLE, 502),
            (grpc.StatusCode.DEADLINE_EXCEEDED, 504),
        ):
            with self.subTest(grpc_status=grpc_status):
                with patch.object(
                    device_service.device_client,
                    "get_device_info",
                    side_effect=FakeRpcError(grpc_status)
                ):
                    with self.assertRaises(HTTPException) as error:
                        device_service.create_device(
                            {"management_ip": "198.51.100.20"}
                        )

                self.assertEqual(error.exception.status_code, expected_http_status)
                self.assertEqual(len(device_repository.get_all_devices()), 1)

    def test_grpc_client_closes_channel_after_rpc_failure(self):
        from app.grpc_client import device_client

        class FakeChannel:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

        channel = FakeChannel()

        with (
            patch.object(
                device_client.grpc,
                "insecure_channel",
                return_value=channel
            ),
            patch.object(
                device_client.device_pb2_grpc,
                "DeviceServiceStub"
            ) as stub_type
        ):
            stub_type.return_value.GetDeviceInfo.side_effect = FakeRpcError(
                grpc.StatusCode.UNAVAILABLE
            )
            with self.assertRaises(FakeRpcError):
                device_client.get_device_info("192.0.2.20")

        self.assertTrue(channel.closed)
        stub_type.return_value.GetDeviceInfo.assert_called_once()
        self.assertEqual(
            stub_type.return_value.GetDeviceInfo.call_args.kwargs["timeout"],
            5
        )

    def test_invalid_device_identity_does_not_register_device(self):
        identity = self.device_identity()
        identity["mac_address"] = "not-a-mac"

        with patch.object(
            device_service.device_client,
            "get_device_info",
            return_value=identity
        ):
            with self.assertRaises(HTTPException) as error:
                device_service.create_device(
                    {"management_ip": "198.51.100.25"}
                )

        self.assertEqual(error.exception.status_code, 502)
        self.assertEqual(len(device_repository.get_all_devices()), 1)

    def test_updates_keep_management_ip_and_track_configuration_ack(self):
        device = self.onboard("198.51.100.30")
        update = dict(device)
        update.update({
            "device_name": "Updated Device",
            "management_ip": "192.0.2.200",
        })

        self.assertTrue(
            device_repository.update_device(device["id"], update)
        )
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["management_ip"], "198.51.100.30")
        self.assertEqual(saved["config_version"], 1)
        self.assertEqual(saved["applied_config_version"], 0)
        self.assertEqual(saved["config_sync_status"], "out_of_sync")

        self.assertTrue(
            device_repository.update_device(device["id"], update)
        )
        self.assertEqual(
            device_repository.get_device_by_id(
                device["id"]
            )["config_version"],
            1
        )

        self.assertEqual(
            device_repository.record_applied_config_version(
                device["id"],
                0
            ),
            ConfigAckResult.RECORDED
        )
        self.assertEqual(
            device_repository.get_device_by_id(
                device["id"]
            )["config_sync_status"],
            "out_of_sync"
        )
        self.assertEqual(
            device_repository.record_applied_config_version(
                device["id"],
                1
            ),
            ConfigAckResult.RECORDED
        )
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["applied_config_version"], 1)
        self.assertEqual(saved["config_sync_status"], "synced")

        changed = dict(saved)
        changed["ssid"] = "Updated SSID"
        device_repository.update_device(device["id"], changed)
        self.assertEqual(
            device_repository.get_device_by_id(
                device["id"]
            )["config_version"],
            2
        )
        self.assertEqual(
            device_repository.record_applied_config_version(
                device["id"],
                1
            ),
            ConfigAckResult.RECORDED
        )
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["applied_config_version"], 1)
        self.assertEqual(saved["config_sync_status"], "out_of_sync")

        self.assertEqual(
            device_repository.record_applied_config_version(
                device["id"],
                2
            ),
            ConfigAckResult.RECORDED
        )
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["applied_config_version"], 2)
        self.assertEqual(saved["config_sync_status"], "synced")

    def test_acknowledgment_results_reject_stale_and_future_versions(self):
        device = self.onboard("198.51.100.33")

        self.set_config_versions(device["id"], 4, 3)
        stale = device_service.record_applied_config_version(
            device["id"],
            2
        )
        self.assertEqual(stale, ConfigAckResult.STALE)
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["applied_config_version"], 3)
        self.assertEqual(saved["config_sync_status"], "out_of_sync")

        equal_current = device_service.record_applied_config_version(
            device["id"],
            3
        )
        self.assertEqual(equal_current, ConfigAckResult.RECORDED)
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["applied_config_version"], 3)
        self.assertEqual(saved["config_sync_status"], "out_of_sync")

        future = device_service.record_applied_config_version(
            device["id"],
            5
        )
        self.assertEqual(future, ConfigAckResult.INVALID_FUTURE)
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["config_version"], 4)
        self.assertEqual(saved["applied_config_version"], 3)
        self.assertEqual(saved["config_sync_status"], "out_of_sync")

        current = device_service.record_applied_config_version(
            device["id"],
            4
        )
        self.assertEqual(current, ConfigAckResult.RECORDED)
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["applied_config_version"], 4)
        self.assertEqual(saved["config_sync_status"], "synced")

    def test_acknowledgment_for_missing_device_returns_not_found(self):
        result = device_service.record_applied_config_version(999, 1)

        self.assertEqual(result, ConfigAckResult.NOT_FOUND)

    def test_concurrent_acknowledgments_cannot_regress_applied_version(self):
        device = self.onboard("198.51.100.34")
        self.set_config_versions(device["id"], 4, 2)
        barrier = threading.Barrier(2)

        def record_acknowledgment(version):
            barrier.wait(timeout=2)
            return device_service.record_applied_config_version(
                device["id"],
                version
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(
                record_acknowledgment,
                (3, 4)
            ))

        self.assertIn(ConfigAckResult.RECORDED, results)
        self.assertTrue(
            all(
                result in (
                    ConfigAckResult.RECORDED,
                    ConfigAckResult.STALE
                )
                for result in results
            )
        )
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["applied_config_version"], 4)
        self.assertEqual(saved["config_sync_status"], "synced")

    def test_device_and_config_put_endpoints_cannot_change_management_ip(self):
        device = self.onboard("198.51.100.31")
        payload = {
            "device_id": device["device_id"],
            "device_name": "API Updated Device",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "ssid": "Staff",
            "vlan_id": 100,
            "location": "Office",
            "device_type": "AP",
            "management_ip": "192.0.2.200",
        }

        updated_device = self.client.put(
            f"/api/devices/{device['id']}",
            json=payload
        )
        self.assertEqual(updated_device.status_code, 200)
        self.assertEqual(
            updated_device.json()["device"]["management_ip"],
            "198.51.100.31"
        )

        payload["ssid"] = "Guest"
        updated_config = self.client.put(
            f"/api/devices/{device['id']}/config",
            json=payload
        )
        self.assertEqual(updated_config.status_code, 200)
        self.assertEqual(
            device_repository.get_device_by_id(
                device["id"]
            )["management_ip"],
            "198.51.100.31"
        )

    def test_database_persists_records_across_reinitialization(self):
        device = self.onboard("198.51.100.32")
        environment = os.environ.copy()
        environment["CONTROLLER_TEST_DATABASE_PATH"] = database.DATABASE_PATH
        environment["CONTROLLER_TEST_DEVICE_ID"] = str(device["id"])
        environment["CONTROLLER_TEST_EXPECTED_IP"] = "198.51.100.32"
        subprocess.run(
            [
                sys.executable,
                "-c",
                """
import os
from app.database import database
database.DATABASE_PATH = os.environ["CONTROLLER_TEST_DATABASE_PATH"]
from app.main import app
from app.database.device_repository import get_device_by_id
device = get_device_by_id(int(os.environ["CONTROLLER_TEST_DEVICE_ID"]))
assert device["device_id"] == "new-device"
assert device["management_ip"] == os.environ["CONTROLLER_TEST_EXPECTED_IP"]
assert device["config_version"] == 0
assert device["applied_config_version"] == 0
assert device["config_sync_status"] == "out_of_sync"
""",
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=environment,
            check=True,
            capture_output=True,
            text=True,
        )

        update_model = DeviceUpdate(
            device_id=device["device_id"],
            device_name="Updated Device",
            mac_address=device["mac_address"],
            ssid="Staff",
            vlan_id=100,
            location="Office",
            device_type="AP",
            management_ip="192.0.2.201",
        )
        self.assertNotIn("management_ip", update_model.model_dump())


if __name__ == "__main__":
    unittest.main()
