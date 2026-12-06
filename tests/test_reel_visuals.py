"""افزوده‌های تست برای تصاویر هم‌خوان با متن و اجرای تک‌رندر روزانه."""
import re
import unittest
from datetime import date
from pathlib import Path

from src.automotive_content_engine import generate
from src.automotive_reel import to_renderer_story, visuals_for_item

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "daily-reel-pipeline.yml"


class VisualMatchTests(unittest.TestCase):
    """تصویر هر بیت باید به موضوع همان جمله نزدیک باشد، نه یک فهرست ثابت."""

    def test_battery_beat_gets_a_battery_scene(self):
        item = {
            "title": "باتری در سرما",
            "beats": ["باتری در سرما ضعیف می‌شود.", "الکترولیت و ولتاژ را چک کن."],
        }
        visuals = visuals_for_item(item)
        self.assertEqual(len(visuals), 2)
        for visual in visuals:
            self.assertIn("battery", visual)

    def test_brake_beat_gets_a_brake_scene(self):
        item = {"title": "لنت ترمز", "beats": ["صدای ترمز یعنی لنت فرسوده."]}
        self.assertIn("brake", visuals_for_item(item)[0])

    def test_unknown_beat_falls_back_to_the_topic_scene(self):
        item = {"title": "مکمل روغن، لازم یا تبلیغ", "beats": ["این جمله را زیاد شنیده‌ای."]}
        self.assertIn("additive", visuals_for_item(item)[0])

    def test_every_beat_gets_a_distinct_camera_angle(self):
        item = {"title": "سرویس روغن", "beats": ["یک", "دو", "سه", "چهار", "پنج", "شش"]}
        visuals = visuals_for_item(item)
        angles = {visual.rsplit(",", 1)[-1] for visual in visuals}
        self.assertGreater(len(angles), 3)

    def test_bank_item_visuals_follow_the_topic(self):
        item = generate(day=date(2026, 12, 7), count=1, commit=False)[0]
        story = to_renderer_story(item)
        self.assertEqual(len(story["beats"]), 6)
        self.assertTrue(all("workshop" in beat["visual"] or "service" in beat["visual"] for beat in story["beats"]))


class DailyRenderTests(unittest.TestCase):
    """یک ریلز در روز با یک کلید: زمان‌بندی بعد از بازنشانی سهمیه و رندر یک‌باره."""

    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.crons = re.findall(r'- cron: "([^"]+)"', self.text)

    def test_only_two_runs_and_both_after_the_quota_reset(self):
        self.assertEqual(self.crons, ["30 8 * * *", "30 11 * * *"])
        for cron in self.crons:
            self.assertGreaterEqual(int(cron.split()[1]), 8)

    def test_single_gemini_key(self):
        self.assertIn("GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}", self.text)
        self.assertNotIn("GEMINI_API_KEY_2", self.text)

    def test_verified_reel_is_never_rendered_twice(self):
        self.assertIn('NEEDS_RENDER="no"', self.text)
        self.assertIn("needs_render == 'yes'", self.text)

    def test_stale_media_is_never_sent_as_todays_reel(self):
        self.assertIn('if [ ! -f "media/reels/$DAY.voice" ]', self.text)


if __name__ == "__main__":
    unittest.main()
