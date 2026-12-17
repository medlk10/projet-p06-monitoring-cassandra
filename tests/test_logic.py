import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.logic import (
    APPLICATIONS,
    daily_statistics,
    detect_alerts,
    generate_metrics,
    summarize,
)


class TestLogic(unittest.TestCase):
    def test_generation(self):
        metrics = generate_metrics(
            total=10000, days=7, end_day=date(2026, 12, 13)
        )
        self.assertEqual(len(metrics), 10000)
        self.assertEqual(
            {item["app_id"] for item in metrics},
            {item["app_id"] for item in APPLICATIONS},
        )
        for app in APPLICATIONS:
            count = sum(
                1 for item in metrics if item["app_id"] == app["app_id"]
            )
            self.assertEqual(count, 2000)

    def test_summary_and_daily_stats(self):
        metrics = generate_metrics(
            total=500, days=7, end_day=date(2026, 12, 13)
        )
        summary = summarize(metrics)
        self.assertEqual(summary["total_requests"], 500)
        self.assertGreater(summary["avg_response_ms"], 0)
        self.assertEqual(
            sum(item["total_requests"] for item in daily_statistics(metrics)),
            500,
        )

    def test_alerts(self):
        metrics = generate_metrics(
            total=10000, days=7, end_day=date(2026, 12, 13)
        )
        self.assertGreater(len(detect_alerts(metrics)), 0)


if __name__ == "__main__":
    unittest.main()
