import unittest
from datetime import date

from src import automotive_content_bank as bank
from src import automotive_content_engine as engine
from src.automotive_daily_pack import build_pack, gregorian_to_jalali, render_markdown


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.library = bank.load_library()

    def test_library_has_all_required_atoms(self):
        self.assertGreaterEqual(len(self.library["topics"]), 48)
        self.assertGreaterEqual(len(self.library["formats"]), 12)
        self.assertGreaterEqual(len(self.library["hooks"]), 36)
        self.assertGreaterEqual(len(self.library["ctas"]), 8)
        self.assertGreaterEqual(len(self.library["story_formats"]), 12)
        self.assertEqual(len(self.library["monthly_angles"]), 12)

    def test_topics_are_complete_and_unique(self):
        ids = [topic["id"] for topic in self.library["topics"]]
        self.assertEqual(len(ids), len(set(ids)))
        for topic in self.library["topics"]:
            self.assertIn(topic["category"], bank.CATEGORIES)
            for key in ("subject", "why", "symptom", "action", "caution", "question"):
                self.assertTrue(str(topic[key]).strip(), f"{topic['id']} بدون {key}")

    def test_every_category_is_covered(self):
        categories = {topic["category"] for topic in self.library["topics"]}
        self.assertEqual(categories, set(bank.CATEGORIES))


class BankTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = bank.build()
        cls.rows = [row for month in sorted(cls.bank) for row in cls.bank[month]]

    def test_bank_covers_full_leap_year(self):
        self.assertEqual(len(self.rows), 366)
        self.assertEqual(len({row["date_mmdd"] for row in self.rows}), 366)

    def test_bank_passes_validation(self):
        problems = bank.validate(self.bank)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_topic_format_pair_never_repeats(self):
        pairs = [(row["topic_id"], row["format_id"]) for row in self.rows]
        self.assertEqual(len(set(pairs)), len(pairs))

    def test_every_day_has_two_reels_and_stories(self):
        for row in self.rows:
            for key in ("reel_1", "reel_2"):
                self.assertEqual(len(row[key]["beats"]), 6)
                self.assertEqual(len(row[key]["on_screen"]), 6)
                self.assertGreaterEqual(len(row[key]["hashtags"]), 3)
            self.assertGreaterEqual(len(row["stories"]), 4)
            self.assertTrue(row["first_comment"].strip())

    def test_build_is_deterministic(self):
        again = bank.build()
        self.assertEqual(again[3][0]["fingerprint"], self.bank[3][0]["fingerprint"])

    def test_engine_uses_bank_first(self):
        item = engine.generate(date(2026, 6, 6), 1, commit=False)[0]
        self.assertEqual(item["id"], "bank-2026-06-06-1")
        self.assertEqual(len(item["beats"]), 6)
        self.assertEqual(item["watermark"], "@AutoService_Kermanji")
        self.assertEqual(item["handle"], "@AutoService_Kermanji")
        self.assertEqual(len(item["story_kit"]), 4)

    def test_engine_second_item_uses_quick_variant(self):
        items = engine.generate(date(2026, 6, 6), 2, commit=False)
        self.assertEqual([x["id"] for x in items], ["bank-2026-06-06-1", "bank-2026-06-06-2"])
        self.assertNotEqual(items[0]["beats"], items[1]["beats"])


class DailyPackTests(unittest.TestCase):
    def test_pack_has_reels_stories_and_markdown(self):
        pack = build_pack(date(2026, 12, 6))
        self.assertEqual(len(pack["reels"]), 2)
        self.assertGreaterEqual(len(pack["stories"]), 4)
        self.assertEqual(pack["reels"][0]["publish_at"], "08:30")
        self.assertEqual(pack["reels"][1]["publish_at"], "19:30")
        markdown = render_markdown(pack)
        self.assertIn("بسته محتوای", markdown)
        self.assertIn("چک‌لیست تولید", markdown)

    def test_jalali_conversion(self):
        self.assertEqual(gregorian_to_jalali(date(2026, 3, 21)), (1405, 1, 1))
        self.assertEqual(gregorian_to_jalali(date(2026, 12, 6)), (1405, 9, 15))


if __name__ == "__main__":
    unittest.main()
