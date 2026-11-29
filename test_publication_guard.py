import unittest
from datetime import datetime, timezone
from publication_guard import within_window, receipt_already_published

class PublicationGuardTests(unittest.TestCase):
    def test_delayed_taipei_evening_never_publishes_next_morning(self):
        now = datetime(2026, 11, 29, 17, 13, tzinfo=timezone.utc)
        self.assertFalse(within_window("taipei", "2026-11-29", "1630", now))
        self.assertFalse(within_window("taipei", "2026-11-30", "1630", now))
    def test_delayed_melbourne_evening_never_publishes_next_day(self):
        now = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)
        self.assertFalse(within_window("melbourne", "2026-11-29", "1630", now))
    def test_current_city_slots(self):
        now = datetime(2026, 11, 29, 23, 32, tzinfo=timezone.utc)
        for city in ("taipei", "melbourne"):
            self.assertTrue(within_window(city, "2026-11-30", "0700", now))
            self.assertFalse(within_window(city, "2026-11-30", "1630", now))
    def test_late_receipt_still_dedupes(self):
        evidence = dict(status="published", media_id="123", container_id="456",
            run_id="789", date="2026-11-29", slot="1630",
            published_at="2026-11-29T17:11:56Z")
        self.assertTrue(receipt_already_published(evidence, "taipei", "2026-11-29", "1630"))
        self.assertFalse(receipt_already_published(evidence, "taipei", "2026-11-30", "1630"))
        with self.assertRaises(ValueError):
            receipt_already_published(evidence, "taipei", "2026-11-29", "0700")
        with self.assertRaises(ValueError):
            receipt_already_published(dict(evidence, media_id=""), "taipei", "2026-11-29", "1630")
if __name__ == "__main__":
    unittest.main()
