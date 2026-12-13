import unittest
from unittest.mock import patch
from src.web import app as web
from src.cloud_sync import validate_snapshot

class HostedDashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = web.app.test_client()
        self.env = patch.dict("os.environ", {"FOCUSCURB_DASHBOARD_PASSWORD": "test-password", "FOCUSCURB_SYNC_TOKEN": "test-token"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.hosted = patch.object(web, "HOSTED", True)
        self.hosted.start()
        self.addCleanup(self.hosted.stop)

    def test_private_routes(self):
        for path in ("/", "/api/metrics", "/api/search?q=python", "/api/plan"):
            self.assertEqual(self.client.get(path).status_code, 401)

    def test_health(self):
        self.assertEqual(self.client.get("/healthz").status_code, 200)

    def test_dashboard_auth(self):
        self.assertEqual(self.client.get("/", auth=("owner", "test-password")).status_code, 200)

    def test_ingest_auth(self):
        self.assertEqual(self.client.post("/api/ingest", json={"records": []}).status_code, 401)

    def test_demo_disabled(self):
        self.assertEqual(self.client.post("/api/sync", auth=("owner", "test-password"), json={}).status_code, 403)

    def test_invalid_record(self):
        with self.assertRaises(ValueError):
            validate_snapshot({"records": [{"url": "https://example.com"}]})

    def test_ingest_valid(self):
        row = {"url": "https://www.youtube.com/watch?v=example", "visited_at": "2026-12-13T03:00:00Z", "title": "Python", "duration_sec": 60}
        with patch.object(web.service, "ingest_records", return_value=1) as ingest:
            response = self.client.post("/api/ingest", json={"records":[row]}, headers={"Authorization":"Bearer test-token"})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(ingest.call_args.kwargs["local_only"])

if __name__ == "__main__":
    unittest.main()
