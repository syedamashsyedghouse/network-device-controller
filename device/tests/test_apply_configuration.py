import os
import tempfile
import unittest
from unittest.mock import patch

import grpc

from app.database import database
from app.database.device_repository import initialize_device
from app.database.init_db import initialize_database
from app.grpc_server import device_pb2
from app.grpc_server.device_service import DeviceService


class RpcAbort(Exception):
    def __init__(self, code, details):
        self.code = code
        self.details = details


class FakeContext:
    def abort(self, code, details):
        raise RpcAbort(code, details)


class ApplyConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path_patch = patch.object(
            database,
            "DATABASE_PATH",
            os.path.join(self.temporary_directory.name, "device.db")
        )
        self.database_path_patch.start()
        self.device_id_patch = patch.dict(os.environ, {"DEVICE_ID": "device-1"})
        self.device_id_patch.start()

        initialize_database()
        initialize_device("device-1")
        self.service = DeviceService()
        self.context = FakeContext()

    def tearDown(self):
        self.device_id_patch.stop()
        self.database_path_patch.stop()
        self.temporary_directory.cleanup()

    def config(self, version=1, **overrides):
        values = {
            "device_name": "Office Router",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "ssid": "Office",
            "vlan_id": 100,
            "location": "Chennai",
            "device_type": "Router",
            "config_version": version,
        }
        values.update(overrides)
        return device_pb2.DeviceConfiguration(**values)

    def apply(self, config):
        return self.service.ApplyConfiguration(
            device_pb2.ApplyConfigurationRequest(config=config),
            self.context
        )

    def read_device(self):
        connection = database.get_connection()
        try:
            row = connection.execute(
                "SELECT * FROM device_info WHERE device_id = ?",
                ("device-1",)
            ).fetchone()
            return dict(row)
        finally:
            connection.close()

    def seed_applied_config(self, version):
        config = self.config(version)
        connection = database.get_connection()
        try:
            connection.execute(
                """
                UPDATE device_info
                SET
                    device_name = ?,
                    mac_address = ?,
                    ssid = ?,
                    vlan_id = ?,
                    location = ?,
                    device_type = ?,
                    config_version = ?
                WHERE device_id = ?
                """,
                (
                    config.device_name,
                    config.mac_address,
                    config.ssid,
                    config.vlan_id,
                    config.location,
                    config.device_type,
                    version,
                    "device-1",
                )
            )
            connection.commit()
        finally:
            connection.close()

    def test_newer_configuration_is_persisted_with_exact_acknowledgment(self):
        response = self.apply(self.config(version=4))

        saved = self.read_device()
        self.assertTrue(response.success)
        self.assertEqual(response.applied_version, 4)
        self.assertEqual(saved["device_name"], "Office Router")
        self.assertEqual(saved["mac_address"], "AA:BB:CC:DD:EE:FF")
        self.assertEqual(saved["ssid"], "Office")
        self.assertEqual(saved["vlan_id"], 100)
        self.assertEqual(saved["location"], "Chennai")
        self.assertEqual(saved["device_type"], "Router")
        self.assertEqual(saved["config_version"], 4)
        self.assertIsNotNone(saved["last_config_update"])

    def test_older_version_is_rejected_without_changing_database(self):
        self.seed_applied_config(4)
        before = self.read_device()

        with self.assertRaises(RpcAbort) as error:
            self.apply(self.config(version=3, ssid="Stale"))

        self.assertEqual(error.exception.code, grpc.StatusCode.FAILED_PRECONDITION)
        self.assertEqual(self.read_device(), before)

    def test_identical_version_and_payload_is_idempotently_accepted(self):
        self.seed_applied_config(4)
        before = self.read_device()

        response = self.apply(self.config(version=4))

        self.assertTrue(response.success)
        self.assertEqual(response.applied_version, 4)
        self.assertEqual(response.message, "Configuration already applied")
        self.assertEqual(self.read_device(), before)

    def test_identical_version_with_different_payload_is_rejected(self):
        self.seed_applied_config(4)
        before = self.read_device()

        with self.assertRaises(RpcAbort) as error:
            self.apply(self.config(version=4, ssid="Different"))

        self.assertEqual(error.exception.code, grpc.StatusCode.FAILED_PRECONDITION)
        self.assertEqual(self.read_device(), before)

    def test_invalid_configuration_is_rejected_without_database_changes(self):
        before = self.read_device()
        invalid_configs = (
            self.config(version=-1),
            self.config(version=1, device_name=""),
            self.config(version=1, vlan_id=4095),
            self.config(version=1, mac_address="not-a-mac"),
        )

        for config in invalid_configs:
            with self.subTest(config=config):
                with self.assertRaises(RpcAbort) as error:
                    self.apply(config)
                self.assertEqual(
                    error.exception.code,
                    grpc.StatusCode.INVALID_ARGUMENT
                )
                self.assertEqual(self.read_device(), before)

    def test_missing_configuration_is_rejected(self):
        request = device_pb2.ApplyConfigurationRequest()

        with self.assertRaises(RpcAbort) as error:
            self.service.ApplyConfiguration(request, self.context)

        self.assertEqual(error.exception.code, grpc.StatusCode.INVALID_ARGUMENT)
        self.assertEqual(self.read_device()["config_version"], 0)

    def test_get_configuration_returns_latest_database_state_without_mutating_it(self):
        applied = self.apply(self.config(version=2))
        before = self.read_device()

        response = self.service.GetConfiguration(
            device_pb2.GetConfigurationRequest(),
            self.context
        )
        after = self.read_device()

        self.assertTrue(applied.success)
        self.assertEqual(response.config.device_name, "Office Router")
        self.assertEqual(response.config.mac_address, "AA:BB:CC:DD:EE:FF")
        self.assertEqual(response.config.ssid, "Office")
        self.assertEqual(response.config.vlan_id, 100)
        self.assertEqual(response.config.location, "Chennai")
        self.assertEqual(response.config.device_type, "Router")
        self.assertEqual(response.config.config_version, 2)
        self.assertEqual(after, before)

    def test_echo_returns_device_identity_without_mutating_database(self):
        before = self.read_device()

        response = self.service.Echo(
            device_pb2.EchoRequest(message="Controller health check"),
            self.context
        )

        self.assertEqual(response.device_id, "device-1")
        self.assertEqual(response.message, "Device is alive")
        self.assertEqual(self.read_device(), before)

    def test_get_device_info_returns_identity_before_configuration(self):
        response = self.service.GetDeviceInfo(
            device_pb2.DeviceInfoRequest(requested_by="Controller"),
            self.context
        )

        self.assertEqual(response.device_id, "device-1")
        self.assertEqual(response.device_name, "")
        self.assertEqual(response.mac_address, "")
        self.assertIsNone(self.read_device()["device_name"])


if __name__ == "__main__":
    unittest.main()
