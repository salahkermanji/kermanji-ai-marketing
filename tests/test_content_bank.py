import unittest
from datetime import date, timedelta

from src import automotive_content_bank as bank
from src import automotive_content_engine as engine
from src.automotive_daily_pack import (
    build_pack,
    gregorian_to_jalali,
    render_markdown,
    render_schedule_csv,
    render_schedule_ics,
    schedule_rows,
)


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.library = bank.load_library()

    def test_library_has_all_required_atoms(self):
        self.assertGreaterEqual(len(self.library["topics"]), 72)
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

    def test_cycle_is_longer_than_two_years(self):
        self.assertGreater(bank.cycle_days(self.library), bank.HORIZON_DAYS)

    def test_rotation_is_not_blocked_by_category(self):
        first_twelve = [topic["category"] for topic in self.library["rotation"][:12]]
        self.assertEqual(len(set(first_twelve)), len(bank.CATEGORIES))

    def test_publish_slots_use_iran_prime_time(self):
        slots = self.library["publish_slots"]
        self.assertEqual(slots["reel_1"], "20:30")
        self.assertEqual(len(slots["stories"]), 3)
        self.assertEqual(slots["local_time"], "Asia/Tehran")


class HorizonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = bank.horizon()

    def test_horizon_covers_two_full_years(self):
        self.assertEqual(len(self.rows), 730)
        self.assertEqual(len({row["date"] for row in self.rows}), 730)

    def test_bank_passes_validation(self):
        problems = bank.validate(self.rows)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_topic_format_pair_never_repeats_in_horizon(self):
        pairs = [(row["topic_id"], row["format_id"]) for row in self.rows]
        self.assertEqual(len(set(pairs)), len(pairs))

    def test_every_day_has_reel_and_stories(self):
        for row in self.rows:
            for key in ("reel_1", "reel_2"):
                self.assertEqual(len(row[key]["beats"]), 6)
                self.assertEqual(len(row[key]["on_screen"]), 6)
                self.assertGreaterEqual(len(row[key]["hashtags"]), 3)
            self.assertGreaterEqual(len(row["stories"]), 4)
            self.assertTrue(row["first_comment"].strip())

    def test_build_is_deterministic(self):
        again = bank.horizon(days=30)
        self.assertEqual(again[0]["fingerprint"], self.rows[0]["fingerprint"])

    def test_content_never_runs_out(self):
        """سال‌های دور هم محتوای معتبر و متفاوت دارند؛ مفهوم پایان وجود ندارد."""
        far = bank.horizon(start=date(2035, 1, 1), days=30)
        self.assertEqual(len(far), 30)
        self.assertEqual(bank.validate(far, days=30), [])
        cycle = bank.cycle_days(bank.load_library())
        near = bank.horizon(start=date(2035, 1, 1) - timedelta(days=cycle), days=30)
        self.assertNotEqual(far[0]["reel_1"]["beats"], near[0]["reel_1"]["beats"])

    def test_engine_uses_bank_first(self):
        item = engine.generate(date(2026, 6, 6), 1, commit=False)[0]
        self.assertEqual(item["id"], "bank-2026-06-06-1")
        self.assertEqual(len(item["beats"]), 6)
        self.assertEqual(item["watermark"], "@AutoService_Kermanji")
        self.assertEqual(len(item["story_kit"]), 4)

    def test_engine_second_item_uses_quick_variant(self):
        items = engine.generate(date(2026, 6, 6), 2, commit=False)
        self.assertEqual([x["id"] for x in items], ["bank-2026-06-06-1", "bank-2026-06-06-2"])
        self.assertNotEqual(items[0]["beats"], items[1]["beats"])


class DailyPackTests(unittest.TestCase):
    def test_pack_schedules_one_reel_and_related_stories(self):
        pack = build_pack(date(2026, 12, 6))
        self.assertEqual(pack["reel"]["publish_at"], "20:30")
        self.assertEqual(pack["schedule"]["reel"], "20:30")
        self.assertEqual(pack["schedule"]["stories"], ["12:45", "21:00", "21:45"])
        self.assertGreaterEqual(len(pack["stories"]), 4)
        self.assertTrue(pack["spare_reel"]["beats"])
        markdown = render_markdown(pack)
        self.assertIn("بسته محتوای", markdown)
        self.assertIn("ریلز روز", markdown)
        self.assertIn("استوری‌های همان محتوا", markdown)
        self.assertIn("چک‌لیست تولید", markdown)

    def test_story_frames_reference_same_topic(self):
        pack = build_pack(date(2026, 12, 6))
        subject = pack["title"]
        joined = " ".join(frame["text"] for frame in pack["stories"])
        self.assertTrue(
            subject.split("،")[0].split(" ")[0] in joined
            or any(word in joined for word in subject.split() if len(word) > 4),
            "استوری‌ها باید به موضوع همان روز اشاره کنند",
        )

    def test_jalali_conversion(self):
        self.assertEqual(gregorian_to_jalali(date(2026, 3, 21)), (1405, 1, 1))
        self.assertEqual(gregorian_to_jalali(date(2026, 12, 6)), (1405, 9, 15))

    def test_schedule_rows_put_one_reel_per_day(self):
        packs = [build_pack(date(2026, 12, 6) + timedelta(days=offset)) for offset in range(3)]
        rows = [row for pack in packs for row in schedule_rows(pack)]
        self.assertEqual(len(rows), 15)  # هر روز یک ریلز و چهار استوری
        reels = [row for row in rows if row["kind"] == "reel"]
        self.assertEqual([row["time"] for row in reels], ["20:30"] * 3)
        stories = [row["time"] for row in rows if row["kind"] == "story"]
        self.assertEqual(set(stories), {"12:45", "21:00", "21:45"})

    def test_schedule_csv_is_excel_safe(self):
        text = render_schedule_csv([build_pack(date(2026, 12, 6))])
        self.assertTrue(text.startswith("\ufeff"), "CSV باید BOM داشته باشد")
        self.assertEqual(text.count("\r\n"), 6)  # سرستون + یک ریلز + چهار استوری
        self.assertIn("time_tehran", text)

    def test_schedule_ics_uses_tehran_time_in_utc(self):
        ics = render_schedule_ics([build_pack(date(2026, 12, 6))])
        self.assertEqual(ics.count("BEGIN:VEVENT"), 5)
        self.assertIn("DTSTART:20261206T170000Z", ics)  # ۲۰:۳۰ تهران
        self.assertIn("DTSTART:20261206T091500Z", ics)  # ۱۲:۴۵ تهران
        self.assertIn("DTSTART:20261206T181500Z", ics)  # ۲۱:۴۵ تهران
        self.assertIn("BEGIN:VALARM", ics)
        self.assertTrue(ics.rstrip().endswith("END:VCALENDAR"))


if __name__ == "__main__":
    unittest.main()
