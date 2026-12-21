import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.grpc_server import server as grpc_server
from app.settings import load_settings


class DeviceSettingsTests(unittest.TestCase):
    def test_grpc_port_defaults_and_environment_override(self):
        self.assertEqual(load_settings({}).grpc_port, 8080)
        self.assertEqual(
            load_settings({"DEVICE_GRPC_PORT": "9443"}).grpc_port,
            9443,
        )

    def test_invalid_grpc_ports_fail_clearly(self):
        for value in ("0", "65536", "not-a-port"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "DEVICE_GRPC_PORT"):
                    load_settings({"DEVICE_GRPC_PORT": value})

    def test_server_listens_on_configured_grpc_port(self):
        fake_server = Mock()
        with patch.object(
            grpc_server,
            "settings",
            SimpleNamespace(grpc_port=9443),
        ), patch.object(
            grpc_server.grpc,
            "server",
            return_value=fake_server,
        ):
            grpc_server.serve()

        fake_server.add_insecure_port.assert_called_once_with("[::]:9443")
        fake_server.start.assert_called_once()
        fake_server.wait_for_termination.assert_called_once()


if __name__ == "__main__":
    unittest.main()
