import asyncio
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import grpc
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.database import database, device_repository
from app.database.device_repository import ConfigAckResult
from app.database.init_db import initialize_database
from app.models.device import DeviceOnboardingRequest, DeviceUpdate
from app.grpc_client import device_client, device_pb2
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
            VALUES (
                'legacy-device',
                'Existing Device',
                '192.0.2.1'
            )
        """)
        connection.execute("""
            UPDATE devices
            SET
                mac_address = 'AA:BB:CC:DD:EE:FF',
                ssid = 'Existing SSID',
                vlan_id = 20,
                location = 'Existing Location',
                device_type = 'AP'
            WHERE device_id = 'legacy-device'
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

        self.app = app
        self.client = TestClient(self.app)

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

    def config_payload(self, device):
        return {
            "device_id": device["device_id"],
            "device_name": "Updated Device",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "ssid": "Office",
            "vlan_id": 100,
            "location": "Chennai",
            "device_type": "AP",
        }

    def set_desired_configuration(self, device, device_name="Updated Device"):
        config = self.config_payload(device)
        config["device_name"] = device_name
        device_repository.update_device(device["id"], config)
        return device_repository.get_device_by_id(device["id"])

    def mark_configuration_synced(self, device):
        desired = device_repository.get_device_by_id(device["id"])
        return device_repository.record_applied_config_version(
            device["id"],
            desired["config_version"],
        )

    def run_monitoring_cycle(self):
        with redirect_stdout(StringIO()):
            asyncio.run(device_service.monitor_devices_once())

    def test_migration_preserves_existing_device_and_adds_sync_defaults(self):
        device = device_repository.get_device_by_id(1)

        self.assertEqual(device["device_id"], "legacy-device")
        self.assertEqual(device["device_name"], "Existing Device")
        self.assertEqual(device["management_ip"], "192.0.2.1")
        self.assertEqual(device["mac_address"], "AA:BB:CC:DD:EE:FF")
        self.assertEqual(device["ssid"], "Existing SSID")
        self.assertEqual(device["vlan_id"], 20)
        self.assertEqual(device["location"], "Existing Location")
        self.assertEqual(device["device_type"], "AP")
        self.assertEqual(device["config_version"], 0)
        self.assertEqual(device["applied_config_version"], 0)
        self.assertEqual(device["config_sync_status"], "out_of_sync")

        connection = database.get_connection()
        try:
            columns = {
                row["name"]: row
                for row in connection.execute("PRAGMA table_info(devices)")
            }
            indexes = connection.execute(
                "PRAGMA index_list(devices)"
            ).fetchall()
            unique_columns = {
                tuple(
                    row["name"]
                    for row in connection.execute(
                        f'PRAGMA index_info("{index["name"]}")'
                    )
                )
                for index in indexes
                if index["unique"]
            }
        finally:
            connection.close()

        self.assertIn(("device_id",), unique_columns)
        self.assertIn(("management_ip",), unique_columns)
        self.assertEqual(device["consecutive_failures"], 0)
        self.assertIsNone(device["last_seen"])
        self.assertTrue(columns["device_id"]["notnull"])
        self.assertTrue(columns["management_ip"]["notnull"])
        self.assertFalse(columns["device_name"]["notnull"])
        self.assertFalse(columns["mac_address"]["notnull"])
        self.assertFalse(columns["ssid"]["notnull"])
        self.assertFalse(columns["vlan_id"]["notnull"])
        self.assertFalse(columns["location"]["notnull"])
        self.assertFalse(columns["device_type"]["notnull"])

    def test_status_history_migration_backfills_existing_devices_once(self):
        history = device_repository.get_device_status_history(1, 50, 0)
        self.assertEqual(history["total"], 1)
        self.assertIsNone(history["history"][0]["previous_status"])
        self.assertEqual(history["history"][0]["new_status"], "unknown")

        initialize_database()

        history = device_repository.get_device_status_history(1, 50, 0)
        self.assertEqual(history["total"], 1)
        self.assertEqual(
            history["history"][0]["reason"],
            "Status history initialized from existing device record",
        )

    def test_migration_refuses_missing_legacy_identity_without_losing_data(self):
        database_path = os.path.join(
            self.temporary_directory.name,
            "invalid-legacy.db"
        )
        connection = sqlite3.connect(database_path)
        connection.execute("""
            CREATE TABLE devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT UNIQUE,
                management_ip TEXT UNIQUE
            )
        """)
        connection.execute(
            "INSERT INTO devices (device_id, management_ip) VALUES (NULL, NULL)"
        )
        connection.commit()
        connection.close()

        with patch.object(database, "DATABASE_PATH", database_path):
            with self.assertRaisesRegex(RuntimeError, "missing identity"):
                initialize_database()

        connection = sqlite3.connect(database_path)
        try:
            row = connection.execute(
                "SELECT device_id, management_ip FROM devices"
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(row, (None, None))

    def test_identity_migration_preserves_config_versions_and_monitoring_state(self):
        database_path = os.path.join(
            self.temporary_directory.name,
            "configured-legacy.db"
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
                status TEXT DEFAULT 'unknown',
                config_version INTEGER NOT NULL DEFAULT 0,
                applied_config_version INTEGER NOT NULL DEFAULT 0,
                config_sync_status TEXT NOT NULL DEFAULT 'out_of_sync',
                consecutive_failures INTEGER NOT NULL DEFAULT 0,
                last_seen TEXT
            )
        """)
        connection.execute(
            """
            INSERT INTO devices (
                device_id, device_name, management_ip, mac_address, ssid,
                vlan_id, location, device_type, status, config_version,
                applied_config_version, config_sync_status,
                consecutive_failures, last_seen
            )
            VALUES (
                'configured-legacy', 'Legacy AP', '192.0.2.9',
                'AA:BB:CC:DD:EE:FF', 'Legacy SSID', 30, 'Office', 'AP',
                'online', 7, 6, 'out_of_sync', 1, '2026-01-02 03:04:05'
            )
            """
        )
        connection.commit()
        connection.close()

        with patch.object(database, "DATABASE_PATH", database_path):
            initialize_database()
            device = device_repository.get_device_by_id(1)

        self.assertEqual(device["device_id"], "configured-legacy")
        self.assertEqual(device["device_name"], "Legacy AP")
        self.assertEqual(device["management_ip"], "192.0.2.9")
        self.assertEqual(device["ssid"], "Legacy SSID")
        self.assertEqual(device["config_version"], 7)
        self.assertEqual(device["applied_config_version"], 6)
        self.assertEqual(device["config_sync_status"], "out_of_sync")
        self.assertEqual(device["status"], "online")
        self.assertEqual(device["consecutive_failures"], 1)
        self.assertEqual(device["last_seen"], "2026-01-02 03:04:05")

    def test_onboarding_accepts_only_discovered_device_id(self):
        with patch.object(
            device_service.device_client,
            "get_device_info",
            return_value={"device_id": "unconfigured-device"}
        ):
            response = self.client.post(
                "/api/devices",
                json={"management_ip": "198.51.100.10"}
            )
        self.assertEqual(response.status_code, 200)
        device = response.json()["device"]

        self.assertEqual(device["device_id"], "unconfigured-device")
        self.assertEqual(device["management_ip"], "198.51.100.10")
        self.assertIsNone(device["device_name"])
        self.assertIsNone(device["mac_address"])
        self.assertIsNone(device["ssid"])
        self.assertIsNone(device["vlan_id"])
        self.assertIsNone(device["location"])
        self.assertIsNone(device["device_type"])
        self.assertEqual(device["config_version"], 0)
        self.assertEqual(device["applied_config_version"], 0)
        self.assertEqual(device["config_sync_status"], "out_of_sync")

    def test_missing_or_empty_discovered_device_id_is_rejected(self):
        for identity in ({}, {"device_id": None}, {"device_id": ""}, {"device_id": "  "}):
            with self.subTest(identity=identity):
                with patch.object(
                    device_service.device_client,
                    "get_device_info",
                    return_value=identity
                ):
                    with self.assertRaises(HTTPException) as error:
                        device_service.create_device(
                            {"management_ip": "198.51.100.19"}
                        )

                self.assertEqual(error.exception.status_code, 502)
                self.assertEqual(len(device_repository.get_all_devices()), 1)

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

    def test_invalid_configuration_fields_do_not_block_identity_discovery(self):
        identity = self.device_identity()
        identity["mac_address"] = "not-a-mac"

        with patch.object(
            device_service.device_client,
            "get_device_info",
            return_value=identity
        ):
            result = device_service.create_device(
                {"management_ip": "198.51.100.25"}
            )

        self.assertEqual(result["device"]["device_id"], "new-device")
        self.assertIsNone(result["device"]["mac_address"])
        self.assertEqual(len(device_repository.get_all_devices()), 2)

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

    def test_actual_configuration_endpoint_reads_device_without_changing_desired(self):
        device = self.onboard("198.51.100.39")
        payload = self.config_payload(device)

        with patch.object(
            device_client,
            "apply_device_configuration",
            return_value={
                "success": True,
                "message": "Configuration applied",
                "applied_version": 1,
            }
        ):
            updated = self.client.put(
                f"/api/devices/{device['id']}/config",
                json=payload
            )
        self.assertEqual(updated.status_code, 200)
        desired_before = device_repository.get_device_by_id(device["id"])
        actual_from_device = {
            "device_name": "Actual Device Name",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "ssid": "Device SSID",
            "vlan_id": 200,
            "location": "Device location",
            "device_type": "AP",
            "config_version": 1,
        }

        with patch.object(
            device_client,
            "get_device_configuration",
            return_value=actual_from_device
        ) as get_configuration:
            response = self.client.get(
                f"/api/devices/{device['id']}/config/actual"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["device_name"],
            "Actual Device Name"
        )
        self.assertEqual(response.json()["ssid"], "Device SSID")
        self.assertEqual(response.json()["config_version"], 1)
        self.assertEqual(response.json()["applied_config_version"], 1)
        get_configuration.assert_called_once_with("198.51.100.39")
        self.assertEqual(
            device_repository.get_device_by_id(device["id"]),
            desired_before
        )

    def test_actual_configuration_endpoint_handles_missing_or_unreachable_device(self):
        with patch.object(
            device_client,
            "get_device_configuration"
        ) as get_configuration:
            missing = self.client.get("/api/devices/999/config/actual")

        self.assertEqual(missing.status_code, 404)
        get_configuration.assert_not_called()

        device = self.onboard("198.51.100.40")
        for status, expected_status in (
            (grpc.StatusCode.UNAVAILABLE, 502),
            (grpc.StatusCode.DEADLINE_EXCEEDED, 504),
        ):
            with self.subTest(status=status):
                with patch.object(
                    device_client,
                    "get_device_configuration",
                    side_effect=FakeRpcError(status)
                ):
                    response = self.client.get(
                        f"/api/devices/{device['id']}/config/actual"
                    )

                self.assertEqual(response.status_code, expected_status)

    def test_config_put_delivers_complete_desired_configuration_and_records_ack(self):
        device = self.onboard("198.51.100.35")
        payload = self.config_payload(device)

        with patch.object(
            device_client,
            "apply_device_configuration",
            return_value={
                "success": True,
                "message": "Configuration applied successfully",
                "applied_version": 1,
            }
        ) as apply_configuration:
            response = self.client.put(
                f"/api/devices/{device['id']}/config",
                json=payload
            )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["config"]["config_version"], 1)
        self.assertEqual(body["config"]["applied_config_version"], 1)
        self.assertEqual(body["config"]["config_sync_status"], "synced")
        self.assertTrue(body["delivery"]["success"])
        apply_configuration.assert_called_once_with(
            "198.51.100.35",
            {
                "device_name": "Updated Device",
                "mac_address": "AA:BB:CC:DD:EE:FF",
                "ssid": "Office",
                "vlan_id": 100,
                "location": "Chennai",
                "device_type": "AP",
                "config_version": 1,
            }
        )

    def test_initial_configuration_for_unconfigured_device_syncs_and_matches_actual(self):
        device = self.onboard(
            "198.51.100.41",
            identity={"device_id": "unconfigured-device"}
        )
        payload = self.config_payload(device)
        actual_configuration = {
            "device_name": payload["device_name"],
            "mac_address": payload["mac_address"],
            "ssid": payload["ssid"],
            "vlan_id": payload["vlan_id"],
            "location": payload["location"],
            "device_type": payload["device_type"],
            "config_version": 1,
        }

        with patch.object(
            device_client,
            "apply_device_configuration",
            return_value={
                "success": True,
                "message": "Configuration applied successfully",
                "applied_version": 1,
            }
        ), patch.object(
            device_client,
            "get_device_configuration",
            return_value=actual_configuration
        ):
            update_response = self.client.put(
                f"/api/devices/{device['id']}/config",
                json=payload
            )
            actual_response = self.client.get(
                f"/api/devices/{device['id']}/config/actual"
            )

        self.assertEqual(update_response.status_code, 200)
        self.assertTrue(update_response.json()["delivery"]["success"])
        self.assertEqual(update_response.json()["config"]["config_version"], 1)
        self.assertEqual(
            update_response.json()["config"]["applied_config_version"],
            1
        )
        self.assertEqual(
            update_response.json()["config"]["config_sync_status"],
            "synced"
        )
        self.assertEqual(actual_response.status_code, 200)
        for field in (
            "device_name",
            "mac_address",
            "ssid",
            "vlan_id",
            "location",
            "device_type",
        ):
            self.assertEqual(
                update_response.json()["config"][field],
                actual_response.json()[field]
            )
        self.assertEqual(actual_response.json()["config_version"], 1)

    def test_configuration_grpc_client_sends_all_fields_and_closes_channel(self):
        class FakeChannel:
            closed = False

            def close(self):
                self.closed = True

        channel = FakeChannel()
        response = device_pb2.ApplyConfigurationResponse(
            success=True,
            message="Applied",
            applied_version=7
        )
        config = {
            "device_name": "Device",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "ssid": "Office",
            "vlan_id": 10,
            "location": "Lab",
            "device_type": "AP",
            "config_version": 7,
        }

        with patch.object(
            device_client.grpc,
            "insecure_channel",
            return_value=channel
        ) as channel_factory, patch.object(
            device_client.device_pb2_grpc,
            "DeviceServiceStub"
        ) as stub_type:
            stub_type.return_value.ApplyConfiguration.return_value = response
            result = device_client.apply_device_configuration(
                "2001:db8::1",
                config
            )

        self.assertEqual(result["success"], True)
        self.assertEqual(result["applied_version"], 7)
        channel_factory.assert_called_with(
            "[2001:db8::1]:8080"
        )
        request = stub_type.return_value.ApplyConfiguration.call_args.args[0]
        self.assertEqual(request.config.device_name, "Device")
        self.assertEqual(request.config.mac_address, "AA:BB:CC:DD:EE:FF")
        self.assertEqual(request.config.ssid, "Office")
        self.assertEqual(request.config.vlan_id, 10)
        self.assertEqual(request.config.location, "Lab")
        self.assertEqual(request.config.device_type, "AP")
        self.assertEqual(request.config.config_version, 7)
        self.assertEqual(
            stub_type.return_value.ApplyConfiguration.call_args.kwargs["timeout"],
            5
        )
        self.assertTrue(channel.closed)

    def test_configuration_grpc_client_closes_channel_after_rpc_error(self):
        class FakeChannel:
            closed = False

            def close(self):
                self.closed = True

        channel = FakeChannel()
        config = {
            "device_name": "Device",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "ssid": "Office",
            "vlan_id": 10,
            "location": "Lab",
            "device_type": "AP",
            "config_version": 7,
        }

        with patch.object(
            device_client.grpc,
            "insecure_channel",
            return_value=channel
        ), patch.object(
            device_client.device_pb2_grpc,
            "DeviceServiceStub"
        ) as stub_type:
            stub_type.return_value.ApplyConfiguration.side_effect = FakeRpcError(
                grpc.StatusCode.UNAVAILABLE
            )
            with self.assertRaises(FakeRpcError):
                device_client.apply_device_configuration(
                    "192.0.2.40",
                    config
                )

        self.assertTrue(channel.closed)

    def test_actual_configuration_grpc_client_returns_applied_config_and_closes(self):
        class FakeChannel:
            closed = False

            def close(self):
                self.closed = True

        channel = FakeChannel()
        response = device_pb2.GetConfigurationResponse(
            config=device_pb2.DeviceConfiguration(
                device_name="Router",
                mac_address="AA:BB:CC:DD:EE:FF",
                ssid="Actual",
                vlan_id=42,
                location="Lab",
                device_type="Router",
                config_version=8,
            )
        )

        with patch.object(
            device_client.grpc,
            "insecure_channel",
            return_value=channel
        ) as channel_factory, patch.object(
            device_client.device_pb2_grpc,
            "DeviceServiceStub"
        ) as stub_type:
            stub_type.return_value.GetConfiguration.return_value = response
            actual = device_client.get_device_configuration("192.0.2.41")

        self.assertEqual(actual["ssid"], "Actual")
        self.assertEqual(actual["config_version"], 8)
        channel_factory.assert_called_once_with("192.0.2.41:8080")
        self.assertEqual(
            stub_type.return_value.GetConfiguration.call_args.kwargs["timeout"],
            5
        )
        self.assertTrue(channel.closed)

    def test_echo_client_validates_response_and_uses_five_second_timeout(self):
        class FakeChannel:
            closed = False

            def close(self):
                self.closed = True

        channel = FakeChannel()
        response = device_pb2.EchoResponse(
            message="Device is alive",
            device_id="device-1"
        )

        with patch.object(
            device_client.grpc,
            "insecure_channel",
            return_value=channel
        ) as channel_factory, patch.object(
            device_client.device_pb2_grpc,
            "DeviceServiceStub"
        ) as stub_type:
            stub_type.return_value.Echo.return_value = response
            echo = device_client.echo_device("2001:db8::2")

        self.assertEqual(echo, {
            "message": "Device is alive",
            "device_id": "device-1",
        })
        channel_factory.assert_called_once_with("[2001:db8::2]:8080")
        request = stub_type.return_value.Echo.call_args.args[0]
        self.assertEqual(request.message, "Controller health check")
        self.assertEqual(
            stub_type.return_value.Echo.call_args.kwargs["timeout"],
            5
        )
        self.assertTrue(channel.closed)
        self.assertEqual(device_client.RPC_TIMEOUT_SECONDS, 5)

    def test_delivery_failures_keep_desired_configuration_out_of_sync(self):
        device = self.onboard("198.51.100.36")

        for status, expected_message in (
            (grpc.StatusCode.UNAVAILABLE, "Device is unavailable"),
            (
                grpc.StatusCode.DEADLINE_EXCEEDED,
                "Device did not respond before the gRPC timeout"
            ),
            (
                grpc.StatusCode.INTERNAL,
                "Configuration delivery failed"
            ),
        ):
            with self.subTest(status=status):
                with patch.object(
                    device_client,
                    "apply_device_configuration",
                    side_effect=FakeRpcError(status)
                ):
                    response = self.client.put(
                        f"/api/devices/{device['id']}/config",
                        json=self.config_payload(device)
                    )

                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertFalse(body["delivery"]["success"])
                self.assertEqual(body["delivery"]["message"], expected_message)
                self.assertEqual(body["config"]["config_version"], 1)
                self.assertEqual(body["config"]["applied_config_version"], 0)
                self.assertEqual(
                    body["config"]["config_sync_status"],
                    "out_of_sync"
                )
                self.assertEqual(body["config"]["ssid"], "Office")

    def test_rejected_or_unexpected_acknowledgment_does_not_update_applied_version(self):
        device = self.onboard("198.51.100.37")

        for result in (
            {
                "success": False,
                "message": "Device rejected",
                "applied_version": 0,
            },
            {
                "success": True,
                "message": "Stale version",
                "applied_version": 0,
            },
            {
                "success": True,
                "message": "Unexpected version",
                "applied_version": 2,
            },
        ):
            with self.subTest(result=result):
                with patch.object(
                    device_client,
                    "apply_device_configuration",
                    return_value=result
                ):
                    response = self.client.put(
                        f"/api/devices/{device['id']}/config",
                        json=self.config_payload(device)
                    )

                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertFalse(body["delivery"]["success"])
                self.assertEqual(body["config"]["config_version"], 1)
                self.assertEqual(body["config"]["applied_config_version"], 0)
                self.assertEqual(
                    body["config"]["config_sync_status"],
                    "out_of_sync"
                )

    def test_unchanged_configuration_does_not_increment_version(self):
        device = self.onboard("198.51.100.38")
        payload = self.config_payload(device)
        applied = {
            "success": True,
            "message": "Configuration applied",
            "applied_version": 1,
        }

        with patch.object(
            device_client,
            "apply_device_configuration",
            return_value=applied
        ) as apply_configuration:
            first = self.client.put(
                f"/api/devices/{device['id']}/config",
                json=payload
            )
            second = self.client.put(
                f"/api/devices/{device['id']}/config",
                json=payload
            )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["config"]["config_version"], 1)
        self.assertEqual(second.json()["config"]["applied_config_version"], 1)
        self.assertEqual(
            second.json()["config"]["config_sync_status"],
            "synced"
        )
        self.assertEqual(apply_configuration.call_count, 2)

    def test_echo_monitoring_marks_online_and_resets_failures(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.41")
        device_repository.record_echo_failure(device["id"])
        device_repository.record_echo_failure(device["id"])
        self.mark_configuration_synced(device)
        before = device_repository.get_device_by_id(device["id"])

        with patch.object(
            device_client,
            "echo_device",
            return_value={
                "device_id": device["device_id"],
                "message": "Device is alive",
            }
        ):
            asyncio.run(device_service.monitor_devices_once())

        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["status"], "online")
        self.assertEqual(saved["consecutive_failures"], 0)
        self.assertIsNotNone(saved["last_seen"])
        self.assertEqual(saved["config_version"], before["config_version"])
        self.assertEqual(
            saved["applied_config_version"],
            before["applied_config_version"]
        )
        self.assertEqual(
            saved["config_sync_status"],
            before["config_sync_status"]
        )

    def test_echo_monitoring_offlines_after_two_failures_and_recovers(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.42")
        device_repository.record_echo_success(device["id"])
        self.mark_configuration_synced(device)
        sync_status = device_repository.get_device_by_id(
            device["id"]
        )["config_sync_status"]

        for expected_failures, expected_status in (
            (1, "online"),
            (2, "offline"),
        ):
            with patch.object(
                device_client,
                "echo_device",
                side_effect=FakeRpcError(grpc.StatusCode.UNAVAILABLE)
            ):
                asyncio.run(device_service.monitor_devices_once())

            saved = device_repository.get_device_by_id(device["id"])
            self.assertEqual(
                saved["consecutive_failures"],
                expected_failures
            )
            self.assertEqual(saved["status"], expected_status)
            self.assertEqual(saved["config_sync_status"], sync_status)

        with patch.object(
            device_client,
            "echo_device",
            return_value={
                "device_id": device["device_id"],
                "message": "Device is alive",
            }
        ):
            asyncio.run(device_service.monitor_devices_once())

        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["status"], "online")
        self.assertEqual(saved["consecutive_failures"], 0)
        self.assertEqual(saved["config_sync_status"], sync_status)

    def test_successful_echo_retries_and_records_out_of_sync_configuration(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.55")
        desired = self.set_desired_configuration(device)

        with patch.object(
            device_client,
            "echo_device",
            return_value={
                "device_id": device["device_id"],
                "message": "Device is alive",
            },
        ), patch.object(
            device_client,
            "apply_device_configuration",
            return_value={
                "success": True,
                "message": "Configuration applied",
                "applied_version": desired["config_version"],
            },
        ) as apply_configuration:
            self.run_monitoring_cycle()

        apply_configuration.assert_called_once_with(
            device["management_ip"],
            {
                "device_name": desired["device_name"],
                "mac_address": desired["mac_address"],
                "ssid": desired["ssid"],
                "vlan_id": desired["vlan_id"],
                "location": desired["location"],
                "device_type": desired["device_type"],
                "config_version": desired["config_version"],
            },
        )
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["applied_config_version"], 1)
        self.assertEqual(saved["config_sync_status"], "synced")

    def test_successful_echo_does_not_retry_synced_configuration(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.56")
        self.set_desired_configuration(device)
        self.mark_configuration_synced(device)

        with patch.object(
            device_client,
            "echo_device",
            return_value={
                "device_id": device["device_id"],
                "message": "Device is alive",
            },
        ), patch.object(
            device_client,
            "apply_device_configuration",
        ) as apply_configuration:
            self.run_monitoring_cycle()

        apply_configuration.assert_not_called()

    def test_failed_echo_does_not_retry_configuration(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.57")
        self.set_desired_configuration(device)

        with patch.object(
            device_client,
            "echo_device",
            side_effect=FakeRpcError(grpc.StatusCode.UNAVAILABLE),
        ), patch.object(
            device_client,
            "apply_device_configuration",
        ) as apply_configuration:
            self.run_monitoring_cycle()

        apply_configuration.assert_not_called()
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["config_sync_status"], "out_of_sync")

    def test_retry_failure_stays_out_of_sync_and_next_echo_retries(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.58")
        desired = self.set_desired_configuration(device)

        with patch.object(
            device_client,
            "echo_device",
            return_value={
                "device_id": device["device_id"],
                "message": "Device is alive",
            },
        ), patch.object(
            device_client,
            "apply_device_configuration",
            side_effect=[
                FakeRpcError(grpc.StatusCode.UNAVAILABLE),
                {
                    "success": True,
                    "message": "Configuration applied",
                    "applied_version": desired["config_version"],
                },
            ],
        ) as apply_configuration:
            self.run_monitoring_cycle()
            failed = device_repository.get_device_by_id(device["id"])
            self.assertEqual(failed["config_sync_status"], "out_of_sync")
            self.assertEqual(failed["applied_config_version"], 0)

            self.run_monitoring_cycle()

        self.assertEqual(apply_configuration.call_count, 2)
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["config_sync_status"], "synced")
        self.assertEqual(saved["applied_config_version"], 1)

    def test_retry_fetches_latest_configuration_after_echo(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.59")
        self.set_desired_configuration(device, "First desired version")

        def echo(_management_ip):
            self.set_desired_configuration(device, "Latest desired version")
            return {
                "device_id": device["device_id"],
                "message": "Device is alive",
            }

        def apply(_management_ip, config):
            return {
                "success": True,
                "message": "Configuration applied",
                "applied_version": config["config_version"],
            }

        with patch.object(
            device_client,
            "echo_device",
            side_effect=echo,
        ), patch.object(
            device_client,
            "apply_device_configuration",
            side_effect=apply,
        ) as apply_configuration:
            self.run_monitoring_cycle()

        applied_config = apply_configuration.call_args.args[1]
        self.assertEqual(applied_config["device_name"], "Latest desired version")
        self.assertEqual(applied_config["config_version"], 2)
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["config_sync_status"], "synced")
        self.assertEqual(saved["applied_config_version"], 2)

    def test_older_retry_acknowledgment_leaves_newer_desired_version_out_of_sync(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.60")
        self.set_desired_configuration(device, "Version one")

        def apply(_management_ip, config):
            self.set_desired_configuration(device, "Version two")
            return {
                "success": True,
                "message": "Older configuration applied",
                "applied_version": config["config_version"],
            }

        with patch.object(
            device_client,
            "echo_device",
            return_value={
                "device_id": device["device_id"],
                "message": "Device is alive",
            },
        ), patch.object(
            device_client,
            "apply_device_configuration",
            side_effect=apply,
        ):
            self.run_monitoring_cycle()

        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["config_version"], 2)
        self.assertEqual(saved["applied_config_version"], 1)
        self.assertEqual(saved["config_sync_status"], "out_of_sync")

    def test_concurrent_monitoring_does_not_duplicate_configuration_retry(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.61")
        desired = self.set_desired_configuration(device)
        apply_started = threading.Event()
        release_apply = threading.Event()

        def apply(_management_ip, _config):
            apply_started.set()
            if not release_apply.wait(timeout=5):
                raise TimeoutError("Test did not release configuration retry")
            return {
                "success": True,
                "message": "Configuration applied",
                "applied_version": desired["config_version"],
            }

        async def run_concurrent_cycles():
            first = asyncio.create_task(device_service.monitor_devices_once())
            self.assertTrue(await asyncio.to_thread(apply_started.wait, 2))
            second = asyncio.create_task(device_service.monitor_devices_once())
            try:
                await asyncio.wait_for(second, timeout=2)
            finally:
                release_apply.set()
            await first

        try:
            with patch.object(
                device_client,
                "echo_device",
                return_value={
                    "device_id": device["device_id"],
                    "message": "Device is alive",
                },
            ), patch.object(
                device_client,
                "apply_device_configuration",
                side_effect=apply,
            ) as apply_configuration, redirect_stdout(StringIO()):
                asyncio.run(run_concurrent_cycles())
        finally:
            release_apply.set()

        self.assertEqual(apply_configuration.call_count, 1)
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["config_sync_status"], "synced")

    def test_retry_failure_for_one_device_does_not_interrupt_other_devices(self):
        device_repository.delete_device(1)
        first = self.onboard(
            "198.51.100.62",
            self.device_identity("retry-failure-device"),
        )
        second = self.onboard(
            "198.51.100.63",
            self.device_identity("retry-success-device"),
        )
        self.set_desired_configuration(first)
        self.set_desired_configuration(second)

        def echo(management_ip):
            device = first if management_ip == first["management_ip"] else second
            return {
                "device_id": device["device_id"],
                "message": "Device is alive",
            }

        def apply(management_ip, config):
            if management_ip == first["management_ip"]:
                raise FakeRpcError(grpc.StatusCode.UNAVAILABLE)
            return {
                "success": True,
                "message": "Configuration applied",
                "applied_version": config["config_version"],
            }

        with patch.object(
            device_client,
            "echo_device",
            side_effect=echo,
        ), patch.object(
            device_client,
            "apply_device_configuration",
            side_effect=apply,
        ):
            self.run_monitoring_cycle()

        first_saved = device_repository.get_device_by_id(first["id"])
        second_saved = device_repository.get_device_by_id(second["id"])
        self.assertEqual(first_saved["config_sync_status"], "out_of_sync")
        self.assertEqual(second_saved["config_sync_status"], "synced")

    def test_status_history_tracks_echo_transitions_without_duplicates(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.51")
        self.mark_configuration_synced(device)

        def run_cycle(echo_result):
            mock_options = (
                {"side_effect": echo_result}
                if isinstance(echo_result, BaseException)
                else {"return_value": echo_result}
            )
            with patch.object(
                device_client,
                "echo_device",
                **mock_options,
            ):
                with redirect_stdout(StringIO()):
                    asyncio.run(device_service.monitor_devices_once())

        run_cycle({
            "device_id": device["device_id"],
            "message": "Device is alive",
        })
        run_cycle(FakeRpcError(grpc.StatusCode.UNAVAILABLE))
        run_cycle(FakeRpcError(grpc.StatusCode.UNAVAILABLE))
        run_cycle(FakeRpcError(grpc.StatusCode.UNAVAILABLE))
        run_cycle({
            "device_id": device["device_id"],
            "message": "Device is alive",
        })

        response = self.client.get(f"/api/devices/{device['id']}/history")
        self.assertEqual(response.status_code, 200)
        history = response.json()
        self.assertEqual(history["total"], 4)
        self.assertEqual(
            [
                (event["previous_status"], event["new_status"])
                for event in history["history"]
            ],
            [
                ("offline", "online"),
                ("online", "offline"),
                ("unknown", "online"),
                (None, "unknown"),
            ],
        )
        self.assertTrue(all(event["changed_at"] for event in history["history"]))
        self.assertEqual(
            history["history"][1]["reason"],
            "Echo failed 2 consecutive times",
        )

        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["status"], "online")
        self.assertEqual(saved["consecutive_failures"], 0)
        self.assertIsNotNone(saved["last_seen"])

    def test_status_history_api_paginates_newest_first_and_validates_inputs(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.52")
        device_repository.record_echo_success(device["id"])
        device_repository.record_echo_failure(device["id"])
        device_repository.record_echo_failure(device["id"])
        device_repository.record_echo_success(device["id"])

        all_events = self.client.get(
            f"/api/devices/{device['id']}/history"
        ).json()
        self.assertEqual(all_events["total"], 4)
        self.assertEqual(all_events["limit"], 50)
        self.assertEqual(all_events["offset"], 0)
        self.assertEqual(
            [event["new_status"] for event in all_events["history"]],
            ["online", "offline", "online", "unknown"],
        )
        page = self.client.get(
            f"/api/devices/{device['id']}/history?limit=2&offset=1"
        )
        self.assertEqual(page.status_code, 200)
        self.assertEqual(
            [event["id"] for event in page.json()["history"]],
            [event["id"] for event in all_events["history"][1:3]],
        )

        for query in ("limit=0", "limit=101", "offset=-1"):
            with self.subTest(query=query):
                response = self.client.get(
                    f"/api/devices/{device['id']}/history?{query}"
                )
                self.assertEqual(response.status_code, 422)

        missing = self.client.get("/api/devices/9999/history")
        self.assertEqual(missing.status_code, 404)

    def test_device_deletion_cascades_status_history(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.53")
        device_repository.record_echo_success(device["id"])
        self.assertGreater(
            device_repository.get_device_status_history(
                device["id"], 50, 0
            )["total"],
            0,
        )

        self.assertTrue(device_repository.delete_device(device["id"]))

        connection = database.get_connection()
        try:
            history_count = connection.execute(
                "SELECT COUNT(*) AS total FROM device_status_history"
            ).fetchone()["total"]
        finally:
            connection.close()
        self.assertEqual(history_count, 0)

    def test_concurrent_echo_success_creates_one_status_transition(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.54")

        with ThreadPoolExecutor(max_workers=8) as executor:
            list(executor.map(
                device_repository.record_echo_success,
                [device["id"]] * 8,
            ))

        history = device_repository.get_device_status_history(
            device["id"], 50, 0
        )
        self.assertEqual(history["total"], 2)
        self.assertEqual(
            [event["new_status"] for event in history["history"]],
            ["online", "unknown"],
        )

    def test_echo_identity_mismatch_counts_as_failure(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.43")

        with patch.object(
            device_client,
            "echo_device",
            return_value={
                "device_id": "different-device",
                "message": "Device is alive",
            }
        ):
            asyncio.run(device_service.monitor_devices_once())

        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["status"], "unknown")
        self.assertEqual(saved["consecutive_failures"], 1)
        self.assertEqual(saved["config_sync_status"], "out_of_sync")

    def test_one_echo_failure_does_not_prevent_other_devices_from_being_checked(self):
        device_repository.delete_device(1)
        first = self.onboard(
            "198.51.100.44",
            self.device_identity("first-device")
        )
        second = self.onboard(
            "198.51.100.45",
            self.device_identity("second-device")
        )
        self.mark_configuration_synced(second)

        def echo(management_ip):
            if management_ip == "198.51.100.44":
                raise FakeRpcError(grpc.StatusCode.UNAVAILABLE)
            self.assertEqual(management_ip, "198.51.100.45")
            return {
                "device_id": "second-device",
                "message": "Device is alive",
            }

        with patch.object(device_client, "echo_device", side_effect=echo):
            asyncio.run(device_service.monitor_devices_once())

        first_saved = device_repository.get_device_by_id(first["id"])
        second_saved = device_repository.get_device_by_id(second["id"])
        self.assertEqual(first_saved["consecutive_failures"], 1)
        self.assertEqual(first_saved["status"], "unknown")
        self.assertEqual(second_saved["status"], "online")
        self.assertEqual(second_saved["consecutive_failures"], 0)

    def test_monitor_lifespan_runs_initial_cycle_and_stops_cleanly(self):
        device_repository.delete_device(1)
        device = self.onboard("198.51.100.46")
        self.mark_configuration_synced(device)
        echo_called = threading.Event()

        def echo(management_ip):
            self.assertEqual(management_ip, "198.51.100.46")
            echo_called.set()
            return {
                "device_id": device["device_id"],
                "message": "Device is alive",
            }

        with patch.object(device_client, "echo_device", side_effect=echo):
            with TestClient(self.app):
                self.assertTrue(echo_called.wait(timeout=2))
                monitor_task = self.app.state.device_monitor_task

        self.assertTrue(monitor_task.done())
        self.assertEqual(
            device_repository.get_device_by_id(device["id"])["status"],
            "online"
        )
        self.assertEqual(device_service.ECHO_INTERVAL_SECONDS, 60)
        self.assertEqual(device_client.RPC_TIMEOUT_SECONDS, 5)

    def test_unconfigured_device_is_monitored_by_discovered_identity(self):
        device_repository.delete_device(1)
        device = self.onboard(
            "198.51.100.49",
            identity={"device_id": "pending-config-device"}
        )

        with patch.object(
            device_client,
            "echo_device",
            return_value={
                "device_id": "pending-config-device",
                "message": "Device is alive",
            }
        ), patch.object(
            device_client,
            "apply_device_configuration",
            return_value={
                "success": True,
                "message": "Configuration applied",
                "applied_version": 0,
            },
        ) as apply_configuration, redirect_stdout(StringIO()):
            asyncio.run(device_service.monitor_devices_once())

        apply_configuration.assert_called_once()
        saved = device_repository.get_device_by_id(device["id"])
        self.assertEqual(saved["status"], "online")
        self.assertEqual(saved["consecutive_failures"], 0)
        self.assertIsNotNone(saved["last_seen"])
        self.assertIsNone(saved["device_name"])
        self.assertIsNone(saved["device_type"])

    def test_monitoring_cycle_prints_consolidated_summary_for_all_devices(self):
        device_repository.delete_device(1)
        offline_device = self.onboard(
            "198.51.100.47",
            self.device_identity("offline-device")
        )
        online_device = self.onboard(
            "198.51.100.48",
            self.device_identity("online-device")
        )
        self.mark_configuration_synced(online_device)
        device_repository.record_echo_failure(offline_device["id"])
        device_repository.record_echo_failure(offline_device["id"])

        def echo(management_ip):
            if management_ip == "198.51.100.47":
                raise FakeRpcError(grpc.StatusCode.UNAVAILABLE)
            self.assertEqual(
                management_ip,
                online_device["management_ip"]
            )
            return {
                "device_id": online_device["device_id"],
                "message": "Device is alive",
            }

        output = StringIO()
        with patch.object(device_client, "echo_device", side_effect=echo):
            with redirect_stdout(output):
                asyncio.run(device_service.monitor_devices_once())

        summary = output.getvalue()
        self.assertIn("DEVICE HEALTH MONITORING SUMMARY", summary)
        self.assertIn("Device ID", summary)
        self.assertIn("Management IP", summary)
        self.assertIn("Status", summary)
        self.assertIn("Consecutive Failures", summary)
        self.assertIn("Last Seen", summary)
        self.assertIn("Echo Result", summary)
        self.assertIn("offline-device", summary)
        self.assertIn("198.51.100.47", summary)
        self.assertIn("online-device", summary)
        self.assertIn("198.51.100.48", summary)
        self.assertIn("OFFLINE", summary)
        self.assertIn("ONLINE", summary)

        offline_row = next(
            line for line in summary.splitlines()
            if "offline-device" in line
        )
        online_row = next(
            line for line in summary.splitlines()
            if "online-device" in line
        )
        self.assertIn("FAILED", offline_row)
        self.assertIn("SUCCESS", online_row)
        self.assertIn("3", offline_row)
        self.assertIn("0", online_row)

    def test_empty_monitoring_cycles_print_a_summary_each_time(self):
        device_repository.delete_device(1)
        output = StringIO()

        with redirect_stdout(output):
            asyncio.run(device_service.monitor_devices_once())
            asyncio.run(device_service.monitor_devices_once())

        summary = output.getvalue()
        self.assertEqual(
            summary.count("DEVICE HEALTH MONITORING SUMMARY"),
            2
        )
        self.assertIn("No registered devices", summary)
        self.assertIn("Echo Result", summary)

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
            mac_address="AA:BB:CC:DD:EE:FF",
            ssid="Staff",
            vlan_id=100,
            location="Office",
            device_type="AP",
            management_ip="192.0.2.201",
        )
        self.assertNotIn("management_ip", update_model.model_dump())


if __name__ == "__main__":
    unittest.main()
