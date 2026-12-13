import os
import unittest
from unittest.mock import patch

os.environ["FDB_WEB_USER"] = "test-admin"
os.environ["FDB_WEB_PASSWORD"] = "test-password-long-enough-for-ci"
os.environ["FDB_HOME"] = "/tmp/privacy-desk-test-state"

from fastapi.testclient import TestClient
from webui.app import app

client = TestClient(app)
AUTH = ("test-admin", "test-password-long-enough-for-ci")


class WebApiTests(unittest.TestCase):
    def test_authentication_is_required(self):
        response = client.get("/api/tools")
        self.assertEqual(response.status_code, 401)

    def test_security_headers_are_set(self):
        response = client.get("/api/health", auth=AUTH)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["x-frame-options"], "DENY")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("default-src 'self'", response.headers["content-security-policy"])

    def test_tools_expose_jurisdiction_choices(self):
        response = client.get("/api/tools", auth=AUTH)
        self.assertEqual(response.status_code, 200)
        setup = next(tool for tool in response.json() if tool["name"] == "fdb_setup")
        self.assertIn("eu", [item["value"] for item in setup["choices"]["place"]])

    @patch("fuck_data_brokers.storage.load", return_value={"requests": {}, "brokers": {}, "skip": []})
    def test_request_history_endpoint(self, load_state):
        response = client.get("/api/requests?page=1", auth=AUTH)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["rows"], [])
        self.assertEqual(response.json()["pages"], 1)

    def test_outbox_rejects_unknown_page_names(self):
        response = client.get("/outbox/../../etc/passwd", auth=AUTH)
        self.assertIn(response.status_code, (404, 422))

    def test_required_fields_are_validated(self):
        response = client.post("/api/tools/fdb_setup", auth=AUTH, json={"arguments": {}})
        self.assertEqual(response.status_code, 422)

    def test_unknown_fields_are_rejected(self):
        response = client.post("/api/tools/fdb_status", auth=AUTH, json={"arguments": {"unexpected": "x"}})
        self.assertEqual(response.status_code, 422)

    def test_invalid_limit_is_rejected(self):
        response = client.post("/api/tools/fdb_write_letters", auth=AUTH,
                               json={"arguments": {"limit": "9999"}})
        self.assertEqual(response.status_code, 422)

    def test_invalid_jurisdiction_is_rejected(self):
        response = client.post("/api/tools/fdb_setup", auth=AUTH,
                               json={"arguments": {"name": "Test Person", "email": "test@example.com", "place": "made_up"}})
        self.assertEqual(response.status_code, 422)

    def test_send_requires_explicit_confirmation(self):
        response = client.post("/api/tools/fdb_send", auth=AUTH, json={"arguments": {}})
        self.assertEqual(response.status_code, 400)

    @patch("fuck_data_brokers.storage.load", return_value={"profile": {"email": "privacy@example.com"}})
    def test_mail_secret_is_saved_but_never_returned(self, load_state):
        payload = {"provider": "gmail", "address": "privacy@example.com", "smtp_user": "privacy@example.com",
                   "app_password": "fake-app-password-1234", "smtp_host": "smtp.gmail.com",
                   "smtp_port": 587, "imap_host": "imap.gmail.com"}
        saved = client.post("/api/mail", auth=AUTH, json=payload)
        self.assertEqual(saved.status_code, 200)
        visible = client.get("/api/mail", auth=AUTH)
        self.assertEqual(visible.status_code, 200)
        self.assertTrue(visible.json()["configured"])
        self.assertTrue(visible.json()["sender_matches"])
        self.assertNotIn("app_password", visible.json())
        self.assertNotIn("fake-app-password-1234", visible.text)

    @patch("fuck_data_brokers.storage.load", return_value={"profile": {"email": "different@example.org"}})
    def test_mail_sender_must_match_profile(self, load_state):
        payload = {"provider": "gmail", "address": "privacy@example.com", "smtp_user": "privacy@example.com",
                   "app_password": "fake-app-password-1234", "smtp_host": "smtp.gmail.com",
                   "smtp_port": 587, "imap_host": "imap.gmail.com"}
        response = client.post("/api/mail", auth=AUTH, json=payload)
        self.assertEqual(response.status_code, 409)

    def test_weekly_automation_rejects_invalid_schedule(self):
        response = client.put("/api/automation", auth=AUTH,
                              json={"enabled": True, "weekday": 8, "time": "25:61",
                                    "timezone": "Europe/Berlin", "limit": 20, "read_inbox": True})
        self.assertEqual(response.status_code, 422)

    def test_weekly_automation_never_enables_sending(self):
        response = client.put("/api/automation", auth=AUTH,
                              json={"enabled": True, "weekday": 0, "time": "08:00",
                                    "timezone": "Europe/Berlin", "limit": 20, "read_inbox": True})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["send_automatically"])

    @patch("webui.app.mcp_server.call_tool", return_value={"brokers": 12})
    def test_valid_action_reaches_original_tool(self, call_tool):
        response = client.post("/api/tools/fdb_find_brokers", auth=AUTH,
                                json={"arguments": {"text": "example"}})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        call_tool.assert_called_once_with("fdb_find_brokers", {"text": "example"})


if __name__ == "__main__":
    unittest.main()
