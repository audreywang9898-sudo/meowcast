import unittest
from datetime import datetime, timezone
import os
from unittest.mock import patch
from zoneinfo import ZoneInfo
from publication_guard import within_window, receipt_already_published, main

class PublicationGuardTests(unittest.TestCase):
    def test_manual_taipei_evening_opens_at_1600_only(self):
        for hour, minute, allowed in ((15,59,False), (16,0,True), (16,4,True), (16,19,True)):
            now = datetime(2026,12,9,hour,minute,tzinfo=ZoneInfo("Asia/Taipei"))
            with self.subTest(hour=hour, minute=minute):
                self.assertEqual(within_window("taipei", "2026-12-09", "1630", now, manual=True), allowed)
                self.assertFalse(within_window("taipei", "2026-12-09", "1630", now))
        now = datetime(2026,12,9,16,20,tzinfo=ZoneInfo("Asia/Taipei"))
        self.assertTrue(within_window("taipei", "2026-12-09", "1630", now))

    def test_manual_mode_keeps_date_morning_and_melbourne_guards(self):
        now = datetime(2026,12,9,16,4,tzinfo=ZoneInfo("Asia/Taipei"))
        for day in ("2026-12-08", "2026-12-10"):
            self.assertFalse(within_window("taipei", day, "1630", now, manual=True))
        for hour, minute in ((6,44), (16,20)):
            early = now.replace(hour=hour, minute=minute)
            self.assertFalse(within_window("taipei", "2026-12-09", "0700", early, manual=True))
        melbourne = datetime(2026,12,9,16,4,tzinfo=ZoneInfo("Australia/Melbourne"))
        self.assertFalse(within_window("melbourne", "2026-12-09", "1630", melbourne, manual=True))

    def test_final_window_check_accepts_manual_but_rejects_cron_at_1604(self):
        now = datetime(2026,12,9,8,4,tzinfo=timezone.utc)
        class FrozenDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return now.astimezone(tz) if tz else now.replace(tzinfo=None)
        env = dict(CITY="taipei", PUBLISH_DATE="2026-12-09", SLOT="1630")
        with patch("publication_guard.datetime", FrozenDateTime), patch("sys.argv", ["publication_guard.py", "window"]):
            for event in ("workflow_dispatch", "push", "schedule"):
                with self.subTest(event=event), patch.dict(os.environ, dict(env, GITHUB_EVENT_NAME=event), clear=True):
                    if event == "schedule":
                        with self.assertRaises(SystemExit):
                            main()
                    else:
                        main()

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

