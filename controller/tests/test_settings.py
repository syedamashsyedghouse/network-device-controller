import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.grpc_client import device_client, device_pb2, device_pb2_grpc
from app.settings import load_settings


class ControllerSettingsTests(unittest.TestCase):
    def test_defaults_and_environment_values(self):
        defaults = load_settings({})
        self.assertEqual(defaults.device_grpc_port, 8080)
        self.assertEqual(defaults.echo_timeout_seconds, 5)
        self.assertEqual(defaults.monitor_interval_seconds, 60)

        configured = load_settings({
            "CONTROLLER_DEVICE_GRPC_PORT": "9443",
            "CONTROLLER_ECHO_TIMEOUT_SECONDS": "1.25",
            "CONTROLLER_MONITOR_INTERVAL_SECONDS": "12.5",
        })
        self.assertEqual(configured.device_grpc_port, 9443)
        self.assertEqual(configured.echo_timeout_seconds, 1.25)
        self.assertEqual(configured.monitor_interval_seconds, 12.5)

    def test_invalid_ports_and_non_positive_timeouts_fail_clearly(self):
        invalid_values = (
            ("CONTROLLER_DEVICE_GRPC_PORT", "0"),
            ("CONTROLLER_DEVICE_GRPC_PORT", "65536"),
            ("CONTROLLER_DEVICE_GRPC_PORT", "not-a-port"),
            ("CONTROLLER_ECHO_TIMEOUT_SECONDS", "0"),
            ("CONTROLLER_ECHO_TIMEOUT_SECONDS", "nan"),
            ("CONTROLLER_MONITOR_INTERVAL_SECONDS", "-1"),
        )
        for name, value in invalid_values:
            with self.subTest(name=name, value=value):
                with self.assertRaisesRegex(ValueError, name):
                    load_settings({name: value})

    def test_target_port_supports_ipv4_and_ipv6_and_echo_uses_configured_timeout(self):
        configured = SimpleNamespace(
            device_grpc_port=9443,
            echo_timeout_seconds=1.25,
        )
        with patch.object(device_client, "settings", configured):
            with patch.object(device_client.grpc, "insecure_channel") as channel_factory:
                device_client._create_channel("192.0.2.41")
                channel_factory.assert_called_once_with("192.0.2.41:9443")

            channel = Mock()
            stub = Mock()
            stub.Echo.return_value = SimpleNamespace(
                device_id="device-1",
                message="alive",
            )
            with patch.object(
                device_client.grpc,
                "insecure_channel",
                return_value=channel,
            ) as channel_factory, patch.object(
                device_pb2_grpc,
                "DeviceServiceStub",
                return_value=stub,
            ):
                result = device_client.echo_device("2001:db8::1")

        channel_factory.assert_called_once_with("[2001:db8::1]:9443")
        self.assertEqual(result["device_id"], "device-1")
        stub.Echo.assert_called_once_with(
            device_pb2.EchoRequest(message="Controller health check"),
            timeout=1.25,
        )
        channel.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
