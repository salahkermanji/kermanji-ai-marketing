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


class NarrationAndMusicTests(unittest.TestCase):
    """سرعت خوانا، موسیقی هم‌موضوع و دعوت پایانی (کاربر، ۷ دسامبر)."""

    def test_story_ends_with_the_save_and_follow_line(self):
        item = generate(day=date(2026, 12, 7), count=1, commit=False)[0]
        story = to_renderer_story(item)
        self.assertIn("ذخیره کن", story["outro"])
        self.assertIn("فالو کن", story["outro"])

    def test_outro_is_spoken_on_the_last_beat(self):
        from src.automotive_reel import _with_outro

        story = {"outro": "ذخیره کن و فالو کن", "beats": [{"text": "اول"}, {"text": "دوم"}]}
        merged = _with_outro(story)
        self.assertEqual(merged["beats"][0]["text"], "اول")
        self.assertTrue(merged["beats"][-1]["text"].endswith("ذخیره کن و فالو کن"))
        self.assertEqual(story["beats"][-1]["text"], "دوم")  # اصل داستان تغییر نمی‌کند

    def test_speech_is_slower_than_the_gemini_default(self):
        from src.automotive_reel import SPEECH_TEMPO

        self.assertLess(SPEECH_TEMPO, 1.0)
        self.assertGreaterEqual(SPEECH_TEMPO, 0.82)

    def test_slower_delivery_makes_the_line_longer(self):
        import tempfile
        import wave

        import numpy as np

        from src import mystery_short as renderer
        from src.automotive_reel import _stretch

        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "line.wav"
            with wave.open(str(wav), "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(renderer.SR)
                tone = 0.3 * np.sin(2 * np.pi * 200 * np.arange(renderer.SR) / renderer.SR)
                out.writeframes((tone * 32767).astype(np.int16).tobytes())
            _stretch(wav, 0.9)
            with wave.open(str(wav)) as back:
                seconds = back.getnframes() / back.getframerate()
        self.assertGreater(seconds, 1.05)

    def test_music_bed_is_band_limited_to_the_voice_range(self):
        import numpy as np

        from src import mystery_short as renderer
        from src.automotive_reel import _bandpass

        t = np.arange(renderer.SR) / renderer.SR
        keep = float(np.abs(_bandpass(np.sin(2 * np.pi * 1000 * t))).mean())
        cut = float(np.abs(_bandpass(np.sin(2 * np.pi * 12000 * t))).mean())
        self.assertGreater(keep, 0.3)
        self.assertLess(cut, keep * 0.05)

    def test_music_is_ducked_under_the_voice(self):
        import numpy as np

        from src import mystery_short as renderer
        from src.automotive_reel import _duck

        voice = np.zeros(renderer.SR * 2, dtype=np.float32)
        voice[renderer.SR // 4: renderer.SR // 2] = 0.5
        duck = _duck(voice)
        self.assertLess(float(duck[renderer.SR // 3: renderer.SR // 3 + 2000].max()), 0.3)
        self.assertGreater(float(duck[-4000:].min()), 0.9)

    def test_music_gets_a_mood_that_matches_the_topic(self):
        from src.music_mood import automotive_mood

        self.assertEqual(automotive_mood("لنت ترمز و دیسک را چک کن"), "alert")
        self.assertEqual(automotive_mood("سرویس روغن و فیلتر"), "garage")
        self.assertEqual(automotive_mood("مصرف سوخت در سفر جاده‌ای"), "drive")

    def test_reel_uses_an_automotive_music_mood(self):
        item = generate(day=date(2026, 12, 7), count=1, commit=False)[0]
        story = to_renderer_story(item)
        self.assertIn(story["music_mood"], {"garage", "drive", "alert"})

    def test_every_automotive_mood_renders(self):
        import numpy as np
        from src.music_mood import score

        for mood in ("garage", "drive", "alert"):
            out = score(2.0, 7, mood)
            self.assertEqual(out.shape, (2 * 44100, 2), mood)
            self.assertTrue(np.isfinite(out).all(), mood)


class DailyRenderTests(unittest.TestCase):
    """یک ریلز در روز با یک کلید: زمان‌بندی بعد از بازنشانی سهمیه و رندر یک‌باره."""

    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.crons = re.findall(r'- cron: "([^"]+)"', self.text)

    def test_single_daily_run_after_the_quota_reset(self):
        self.assertEqual(self.crons, ["30 8 * * *"])
        self.assertGreaterEqual(int(self.crons[0].split()[1]), 8)

    def test_single_gemini_key(self):
        self.assertIn("GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}", self.text)
        self.assertNotIn("GEMINI_API_KEY_2", self.text)

    def test_verified_reel_is_never_rendered_twice(self):
        self.assertIn('NEEDS_RENDER="no"', self.text)
        self.assertIn("needs_render == 'yes'", self.text)

    def test_stale_media_is_never_sent_as_todays_reel(self):
        self.assertIn('if [ ! -f "media/reels/$DAY.voice" ]', self.text)

    def test_a_day_counts_as_done_only_when_every_post_exists(self):
        """باگ ۲۰۲۶-۱۲-۰۸: ریلز در دفتر بود، استوری اول نبود، و روز «انجام‌شده» شد."""
        self.assertNotIn('grep -q "\\"$DAY:reel\\""', self.text)
        self.assertIn("--check-day >/dev/null 2>&1", self.text)
        self.assertIn(
            'if ! python -m src.buffer_schedule --days 1 --start "$DAY" --check-day; then',
            self.text,
        )


if __name__ == "__main__":
    unittest.main()
