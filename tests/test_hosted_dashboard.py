import unittest
from unittest.mock import patch
from src.web import app as web

class HostedDashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = web.app.test_client()

    @patch.object(web, "HOSTED", True)
    @patch.object(web.service, "get_metrics", return_value={})
    def test_hosted_metrics_do_not_auto_sync(self, metrics):
        self.assertEqual(self.client.get("/api/metrics").status_code, 200)
        metrics.assert_called_once_with(target_date=None, auto_sync=False)

    @patch.object(web, "HOSTED", True)
    @patch.object(web.service, "search_rag", return_value=[])
    def test_hosted_search_does_not_auto_sync(self, search):
        self.assertEqual(self.client.get("/api/search?q=python").status_code, 200)
        search.assert_called_once_with("python", top_k=6, auto_sync=False)

    @patch.object(web, "HOSTED", True)
    @patch.object(web.service, "get_productivity_plan", return_value={})
    def test_hosted_plan_does_not_auto_sync(self, plan):
        self.assertEqual(self.client.get("/api/plan?goal=study").status_code, 200)
        plan.assert_called_once_with(target_date=None, user_goal="study", auto_sync=False)

    @patch.object(web, "HOSTED", False)
    @patch.object(web.service, "get_metrics", return_value={})
    def test_local_metrics_keep_auto_sync(self, metrics):
        self.assertEqual(self.client.get("/api/metrics").status_code, 200)
        metrics.assert_called_once_with(target_date=None, auto_sync=True)

    @patch.object(web, "HOSTED", True)
    def test_home_exposes_goal_controls_and_demo_label(self):
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("Load Demo Data", page)
        self.assertIn('id="roadmapSection">', page)
        self.assertNotIn("roadmapSection.style.display = 'none'", page)

    def test_health(self):
        self.assertEqual(self.client.get("/healthz").get_json(), {"status": "ok"})

if __name__ == "__main__":
    unittest.main()
