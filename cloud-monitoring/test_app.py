import unittest

from app import app, collect_metrics


class MonitoringTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_metrics_shape(self):
        metrics = collect_metrics()
        for key in ("cpu_percent", "memory_percent", "disk_percent"):
            self.assertIn(key, metrics)
            self.assertGreaterEqual(metrics[key], 0)

    def test_home(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Cloud Monitoring", response.data)

    def test_api(self):
        response = self.client.get("/api/metrics")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertIn("memory_used_gb", payload)


if __name__ == "__main__":
    unittest.main()
