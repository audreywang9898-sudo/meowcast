"""Offline regression tests for both cities' daily caption contracts."""
import re
import unittest
from datetime import date, timedelta
from unittest.mock import patch, Mock

from caption import (
    DAILY_JOKES, LEGACY_DAILY_JOKES, ENCOURAGEMENT_LINES, ENGAGEMENT_EN, ENGAGEMENT_ZH,
    _daily_joke_lines, make_caption, make_simple_caption,
)
from city_config import load_city_config


def forecast(day="2026-11-30", period="morning", code=1):
    return {"date": day, "period": period, "code": code,
            "high": 27, "low": 19, "temperature": 23, "rain": 40}


class CaptionTests(unittest.TestCase):
    def setUp(self):
        self.taipei = load_city_config("taipei")
        self.melbourne = load_city_config("melbourne")

    def test_monday_encouragement_is_first_not_after_joke(self):
        for period, zh, en in [
            ("morning", "今天不用一口氣解決所有事，先完成眼前的一小步就很棒。",
             "You don't have to solve everything today. One small step counts."),
            ("evening", "今天不管完成多少，都值得好好吃飯、安心休息。",
             "Whatever you finished today, you deserve dinner and rest."),
        ]:
            w = forecast(period=period)
            _, taipei = make_simple_caption(w, city=self.taipei)
            _, melbourne = make_simple_caption(w, city=self.melbourne)
            self.assertTrue(taipei.startswith(zh))
            self.assertTrue(melbourne.startswith(en))
            self.assertTrue(taipei.split("— English pawcast —\n", 1)[1].startswith(en))

    def test_weekday_weather_and_brand_contracts_for_both_cities(self):
        monday = date(2026, 11, 30)
        for city in (self.taipei, self.melbourne):
            for weekday in range(7):
                for period in ("morning", "evening"):
                    for code, expected_theme in ((0, "sunny"), (3, "cloudy"), (61, "rainy")):
                        day = (monday + timedelta(days=weekday)).isoformat()
                        with self.subTest(city=city["id"], day=day, period=period, code=code):
                            w = forecast(day, period, code)
                            theme, cap = make_simple_caption(w, city=city)
                            self.assertEqual(theme, expected_theme)
                            self.assertIn(city["brand"], cap)
                            self.assertIn(day.replace("-", "/"), cap)
                            self.assertIn("40%", cap)
                            self.assertIn("19°C", cap)
                            self.assertIn("27°C" if period == "morning" else "23°C", cap)
                            self.assertIn(ENGAGEMENT_EN, cap)
                            zh, en = ENCOURAGEMENT_LINES[period][weekday]
                            if city["id"] == "taipei":
                                self.assertTrue(cap.startswith(zh))
                                chinese, english = cap.split("— English pawcast —\n", 1)
                                self.assertIn("台北天氣貓", chinese)
                                self.assertIn(ENGAGEMENT_ZH, chinese)
                                self.assertTrue(english.startswith(en))
                                joke_en, joke_zh = _daily_joke_lines(w)
                                self.assertEqual(chinese.count(joke_zh), 1)
                                self.assertEqual(english.count(joke_en), 1)
                                self.assertIn("早班喵報" if period == "morning" else "晚班喵報", chinese)
                            else:
                                self.assertTrue(cap.startswith(en))
                                self.assertIsNone(re.search(r"[\u4e00-\u9fff]", cap))
                                self.assertNotIn("Daily cat joke", cap)
                                self.assertIn("Morning pawcast" if period == "morning" else "Evening pawcast", cap)

    def test_daily_jokes_rotate_and_morning_evening_differ(self):
        # Check the audience's actual sequence: morning AND evening together.
        # Several cycles include year boundaries and the wrap back to item one.
        first = date(2026, 12, 12)
        history = []
        for offset in range(100):
            day = (first + timedelta(days=offset)).isoformat()
            for period in ("morning", "evening"):
                w = forecast(day, period)
                joke = _daily_joke_lines(w)
                self.assertEqual(joke, _daily_joke_lines(w))
                self.assertNotIn(joke, history[-59:])
                history.append(joke)
        self.assertEqual(len(set(history[:60])), 60)

    def test_new_pool_is_bilingual_unique_and_not_recycled(self):
        self.assertGreaterEqual(len(DAILY_JOKES), 60)
        for language in (0, 1):
            texts = [j[language] for j in DAILY_JOKES]
            self.assertTrue(all(t.strip() for t in texts))
            self.assertEqual(len(texts), len(set(texts)))
            self.assertFalse(set(texts) & {j[language] for j in LEGACY_DAILY_JOKES})

    def test_launch_preserves_published_morning_and_starts_fresh_evening(self):
        for day, period in (("2026-12-10", "evening"), ("2026-12-11", "morning")):
            offset = len(LEGACY_DAILY_JOKES) // 2 if period == "evening" else 0
            zh, en = LEGACY_DAILY_JOKES[(date.fromisoformat(day).toordinal() + offset) % len(LEGACY_DAILY_JOKES)]
            self.assertEqual(_daily_joke_lines(forecast(day, period)),
                             (f"🐾 Daily cat joke\n{en}", f"😹 每日笑話\n{zh}"))
        zh, en = DAILY_JOKES[0]
        self.assertEqual(_daily_joke_lines(forecast("2026-12-11", "evening")),
                         (f"🐾 Daily cat joke\n{en}", f"😹 每日笑話\n{zh}"))

    def test_remembrance_days_omit_daily_joke_in_both_editions(self):
        for day in ("2027-02-28", "2027-03-01", "2027-04-05"):
            for period in ("morning", "evening"):
                with self.subTest(day=day, period=period):
                    _, cap = make_simple_caption(forecast(day, period), city=self.taipei)
                    self.assertNotIn("每日笑話", cap)
                    self.assertNotIn("Daily cat joke", cap)
                    self.assertIn("40%", cap)

    def test_typhoon_override_retains_reviewed_safety_copy(self):
        for period in ("morning", "evening"):
            w = forecast("2026-10-22", period, 61)
            with patch("caption.make_ai_caption") as ai:
                _, cap = make_caption(w, city=self.taipei)
                ai.assert_not_called()
            self.assertIn("防颱特別版", cap)
            self.assertIn("非即時颱風定位", cap)
            self.assertNotIn("每日笑話", cap)
            self.assertNotIn("Daily cat joke", cap)

    def test_ai_rewrite_cannot_remove_opening_or_joke(self):
        w = forecast("2026-12-14")
        expected = make_simple_caption(w, city=self.taipei)
        joke_en, joke_zh = _daily_joke_lines(w)
        good = expected[1]
        for rewritten in (good, "Different opening\n" + good, good.replace(joke_en, ""),
                          good.replace(joke_zh, "")):
            with self.subTest(valid=rewritten == good):
                response = Mock()
                response.json.return_value = {"output": [{"content": [
                    {"type": "output_text", "text": rewritten}]}]}
                with patch.dict("os.environ", {"OPENAI_API_KEY": "offline-test"}), \
                     patch("caption.load_config", return_value={"isAI": True}), \
                     patch("caption.requests.post", return_value=response) as post:
                    self.assertEqual(make_caption(w, city=self.taipei), expected)
                    post.assert_called_once()

    def test_ai_failure_falls_back_without_network(self):
        for city in (self.taipei, self.melbourne):
            w = forecast()
            expected = make_simple_caption(w, city=city)
            with patch("caption.load_config", return_value={"isAI": True}), \
                 patch("caption.make_ai_caption", side_effect=RuntimeError("simulated API outage")):
                self.assertEqual(make_caption(w, city=city), expected)


if __name__ == "__main__":
    unittest.main()

