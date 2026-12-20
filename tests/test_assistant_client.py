import json
import unittest

from unittest.mock import patch

from app import assistant


HOST = {
    "hostname": "private-server",
    "ip": "192.0.2.10",
    "status": "online",
    "cpu_percent": 15.8,
    "memory_percent": 35.3,
    "disk_percent": 13.8,
    "uptime_hours": 3.18,
}

CONTAINERS = [
    {
        "name": "private-container",
        "cpu_percent": 2.1,
        "memory_mib": 482.5,
        "last_seen_seconds": 14.2,
    }
]


class TestAssistantClient(unittest.TestCase):

    def test_snapshot_privacy(self):
        snapshot = assistant.build_snapshot(
            HOST, CONTAINERS
        )

        serialized = json.dumps(snapshot)

        self.assertNotIn("private-server", serialized)
        self.assertNotIn("private-container", serialized)
        self.assertNotIn("192.0.2.10", serialized)

        self.assertEqual(
            snapshot["containers"][0]["reference"],
            "container-1",
        )

    def test_invalid_metrics(self):
        for value in (
            None, True, "10", -1,
            float("nan"), float("inf"),
        ):
            self.assertIsNone(
                assistant.safe_number(value)
            )

    def test_valid_metrics(self):
        self.assertEqual(
            assistant.safe_number(12.3456),
            12.35,
        )
        self.assertEqual(
            assistant.safe_number(0),
            0,
        )

    def test_container_limit(self):
        snapshot = assistant.build_snapshot(
            HOST, CONTAINERS * 30
        )

        self.assertEqual(
            snapshot["container_count"], 30
        )
        self.assertEqual(
            len(snapshot["containers"]),
            assistant.MAX_CONTAINERS,
        )

    @patch("app.assistant.http.client.HTTPSConnection")
    def test_success(self, mocked_connection):
        connection = mocked_connection.return_value
        response = connection.getresponse.return_value

        response.status = 200
        response.read.return_value = json.dumps({
            "choices": [
                {
                    "message": {
                        "content": "Servidor operativo."
                    }
                }
            ]
        }).encode()

        result = assistant.diagnose(
            "test-key", HOST, CONTAINERS
        )

        self.assertEqual(
            result, "Servidor operativo."
        )

        mocked_connection.assert_called_once_with(
            assistant.CCAD_HOST,
            timeout=assistant.TIMEOUT,
        )

        args, kwargs = connection.request.call_args

        self.assertEqual(
            args,
            ("POST", "/api/chat/completions"),
        )

        payload = json.loads(kwargs["body"])

        self.assertEqual(
            payload["model"], assistant.CCAD_MODEL
        )
        self.assertFalse(payload["stream"])
        self.assertNotIn("test-key", kwargs["body"])

        connection.close.assert_called_once()

    @patch("app.assistant.http.client.HTTPSConnection")
    def test_provider_unavailable(self, mocked_connection):
        connection = mocked_connection.return_value

        connection.getresponse.return_value.status = 503

        with self.assertRaises(assistant.AssistantError):
            assistant.diagnose(
                "test-key", HOST, CONTAINERS
            )

        connection.close.assert_called_once()

    @patch("app.assistant.http.client.HTTPSConnection")
    def test_timeout(self, mocked_connection):
        connection = mocked_connection.return_value
        connection.request.side_effect = TimeoutError()

        with self.assertRaises(assistant.AssistantError):
            assistant.diagnose(
                "test-key", HOST, CONTAINERS
            )

        connection.close.assert_called_once()

    @patch("app.assistant.http.client.HTTPSConnection")
    def test_invalid_json(self, mocked_connection):
        response = (
            mocked_connection.return_value
            .getresponse.return_value
        )

        response.status = 200
        response.read.return_value = b"invalid-json"

        with self.assertRaises(assistant.AssistantError):
            assistant.diagnose(
                "test-key", HOST, CONTAINERS
            )

    @patch("app.assistant.http.client.HTTPSConnection")
    def test_response_limit(self, mocked_connection):
        response = (
            mocked_connection.return_value
            .getresponse.return_value
        )

        response.status = 200
        response.read.return_value = (
            b"x" * (assistant.MAX_RESPONSE_BYTES + 1)
        )

        with self.assertRaises(assistant.AssistantError):
            assistant.diagnose(
                "test-key", HOST, CONTAINERS
            )

    @patch("app.assistant.http.client.HTTPSConnection")
    def test_missing_credentials(self, mocked_connection):
        with self.assertRaises(assistant.AssistantError):
            assistant.diagnose(
                "", HOST, CONTAINERS
            )

        mocked_connection.assert_not_called()
