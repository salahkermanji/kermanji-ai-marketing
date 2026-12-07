"""سهمیهٔ روزانهٔ Gemini TTS: دفتر مصرف هر کلید و توقف پیش از رسیدن به ۴۲۹."""
import tempfile
import unittest
from pathlib import Path


class QuotaBudgetTests(unittest.TestCase):
    def setUp(self):
        from src import gemini_tts as gemini

        self.gemini = gemini
        self.tmp = tempfile.TemporaryDirectory()
        self._old = (gemini.CACHE, gemini.BUDGET, gemini.DAILY_CAP, gemini.KEYS)
        gemini.CACHE = Path(self.tmp.name)
        gemini.BUDGET = gemini.CACHE / ".budget.json"
        gemini.DAILY_CAP = 2
        gemini.KEYS = ["k1", "k2"]

    def tearDown(self):
        gemini = self.gemini
        gemini.CACHE, gemini.BUDGET, gemini.DAILY_CAP, gemini.KEYS = self._old
        self.tmp.cleanup()

    def test_budget_is_counted_per_key(self):
        gemini = self.gemini
        self.assertEqual(gemini.remaining_for(0), 2)
        gemini._spend(0)
        gemini._spend(0)
        self.assertEqual(gemini.remaining_for(0), 0)
        self.assertEqual(gemini.remaining_for(1), 2)
        self.assertEqual(gemini.remaining_today(), 2)

    def test_budget_refills_on_a_new_pacific_day(self):
        gemini = self.gemini
        gemini._spend(0, 2)
        self.assertEqual(gemini.remaining_for(0), 0)
        # دفتر دیروز در روز جدید نادیده گرفته می‌شود.
        gemini.BUDGET.write_text('{"day": "2000-01-01", "spent": {"1": 99}}', encoding="utf-8")
        self.assertEqual(gemini.remaining_for(0), 2)

    def test_no_network_call_once_the_daily_budget_is_gone(self):
        gemini = self.gemini
        gemini._spend(0, 2)
        gemini._spend(1, 2)
        calls = []
        old_urlopen = gemini.urllib.request.urlopen
        gemini.urllib.request.urlopen = lambda *a, **k: calls.append(a)
        try:
            with self.assertRaises(RuntimeError):
                gemini.request("سلام")
        finally:
            gemini.urllib.request.urlopen = old_urlopen
        self.assertEqual(calls, [])

    def test_cached_line_never_spends_budget(self):
        gemini = self.gemini
        ckey = gemini._cache_key("سلام", gemini.STYLE, gemini.VOICE, gemini.MODEL)
        gemini.CACHE.mkdir(parents=True, exist_ok=True)
        (gemini.CACHE / f"{ckey}.bin").write_bytes(b"x" * 2000)
        (gemini.CACHE / f"{ckey}.mime").write_text("audio/wav", encoding="utf-8")
        audio, mime = gemini.request("سلام")
        self.assertEqual(len(audio), 2000)
        self.assertEqual(gemini.remaining_for(0), 2)


class PipelineQuotaTests(unittest.TestCase):
    def test_reel_turns_pronunciation_retries_off(self):
        import re
        from pathlib import Path

        text = (Path(__file__).resolve().parents[1] / ".github/workflows/daily-reel-pipeline.yml").read_text(
            encoding="utf-8"
        )
        # هر تلاش اصلاح تلفظ یک درخواست TTS کامل می‌سوزاند؛ ریلز فارسی آن را خاموش می‌کند.
        self.assertRegex(text, re.compile(r'NABZ_VOICE_CHECK_TRIES:\s*"0"'))
        self.assertRegex(text, re.compile(r'NABZ_GEMINI_DAILY_CAP:\s*"9"'))


if __name__ == "__main__":
    unittest.main()
