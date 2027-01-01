import unittest

from app import app, collect_metrics


class MonitoringTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_metrics_cover_host_sections(self):
        metrics = collect_metrics()
        for key in ("host", "cpu", "memory", "swap", "disks", "network", "connections", "sensors", "processes"):
            self.assertIn(key, metrics)
        self.assertGreaterEqual(metrics["cpu"]["percent"], 0)
        self.assertGreater(metrics["memory"]["total"], 0)
        self.assertGreaterEqual(len(metrics["cpu"]["per_cpu"]), 1)
        self.assertGreaterEqual(metrics["processes"]["count"], 1)
        self.assertEqual(metrics["source"], "host")

    def test_home(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Cloud Monitoring", response.data)
        self.assertIn(b"machine running this Flask app", response.data)

    def test_api(self):
        response = self.client.get("/api/metrics")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertIn("hostname", payload["host"])
        self.assertIn("disk_io", payload)


if __name__ == "__main__":
    unittest.main()
