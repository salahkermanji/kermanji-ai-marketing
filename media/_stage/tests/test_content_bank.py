import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from src import automotive_content_bank as bank
from src import automotive_content_engine as engine
from src import buffer_schedule
from src.automotive_daily_pack import (
    build_pack,
    gregorian_to_jalali,
    render_markdown,
    render_schedule_csv,
    render_schedule_ics,
    schedule_rows,
)
from src.buffer_schedule import build_posts, due_at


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
        self.assertEqual(len(slots["stories"]), 4)
        self.assertEqual(len(set(slots["stories"])), 4, "هر استوری باید زمان خودش را داشته باشد")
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
        self.assertEqual(pack["schedule"]["stories"], ["12:45", "21:00", "21:45", "22:15"])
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

    def test_every_story_frame_has_its_own_slot(self):
        pack = build_pack(date(2026, 12, 6))
        times = [row["time"] for row in schedule_rows(pack) if row["kind"] == "story"]
        self.assertEqual(len(times), len(pack["stories"]))
        self.assertEqual(len(set(times)), len(times), times)

    def test_schedule_rows_put_one_reel_per_day(self):
        packs = [build_pack(date(2026, 12, 6) + timedelta(days=offset)) for offset in range(3)]
        rows = [row for pack in packs for row in schedule_rows(pack)]
        self.assertEqual(len(rows), 15)  # هر روز یک ریلز و چهار استوری
        reels = [row for row in rows if row["kind"] == "reel"]
        self.assertEqual([row["time"] for row in reels], ["20:30"] * 3)
        stories = [row["time"] for row in rows if row["kind"] == "story"]
        self.assertEqual(set(stories), {"12:45", "21:00", "21:45", "22:15"})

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


class BufferScheduleTests(unittest.TestCase):
    def setUp(self):
        self.pack = build_pack(date(2026, 12, 6))

    def test_one_reel_and_four_stories_per_day(self):
        posts = build_posts([self.pack], media_base="https://cdn.test/kermanji")
        self.assertEqual(len(posts), 5)
        self.assertEqual([p["kind"] for p in posts].count("reel"), 1)
        self.assertEqual([p["kind"] for p in posts].count("story"), 4)

    def test_reel_is_custom_scheduled_at_2030_tehran(self):
        posts = build_posts([self.pack], media_base="https://cdn.test/kermanji")
        reel = next(p for p in posts if p["kind"] == "reel")
        payload = reel["input"]
        self.assertEqual(payload["dueAt"], "2026-12-06T17:00:00.000Z")
        self.assertEqual(payload["mode"], "customScheduled")
        self.assertEqual(payload["schedulingType"], "automatic")
        self.assertEqual(payload["metadata"]["instagram"]["type"], "reel")
        self.assertTrue(payload["metadata"]["instagram"]["shouldShareToFeed"])
        # کامنت اول فقط با --first-comment فرستاده می‌شود (پلن رایگان بافر ردش می‌کند).
        self.assertNotIn("firstComment", payload["metadata"]["instagram"])
        with_comment = next(
            post
            for post in build_posts(
                [self.pack], media_base="https://cdn.test/kermanji", first_comment=True
            )
            if post["kind"] == "reel"
        )
        self.assertEqual(
            with_comment["input"]["metadata"]["instagram"]["firstComment"],
            self.pack["first_comment"],
        )
        self.assertIn("video", payload["assets"][0])
        self.assertTrue(payload["assets"][0]["video"]["url"].endswith("/reels/2026-12-06.mp4"))

    def test_stories_are_story_type_with_image_assets(self):
        posts = build_posts([self.pack], media_base="https://cdn.test/kermanji")
        stories = [p for p in posts if p["kind"] == "story"]
        self.assertEqual(
            [p["input"]["dueAt"] for p in stories],
            [
                "2026-12-06T09:15:00.000Z",  # ۱۲:۴۵ تهران
                "2026-12-06T17:30:00.000Z",  # ۲۱:۰۰ تهران
                "2026-12-06T18:15:00.000Z",  # ۲۱:۴۵ تهران
                "2026-12-06T18:45:00.000Z",  # ۲۲:۱۵ تهران
            ],
        )
        self.assertEqual(
            len({p["input"]["dueAt"] for p in stories}), len(stories),
            "دو استوری نباید در یک دقیقه منتشر شوند",
        )
        for story in stories:
            self.assertEqual(story["input"]["metadata"]["instagram"]["type"], "story")
            self.assertFalse(story["input"]["metadata"]["instagram"]["shouldShareToFeed"])
            self.assertIn("image", story["input"]["assets"][0])
        self.assertTrue(
            stories[0]["input"]["assets"][0]["image"]["url"].endswith(
                "/stories/2026-12-06-1.jpg"
            )
        )

    def test_placeholder_media_is_flagged(self):
        posts = build_posts([self.pack])
        self.assertTrue(all(post["placeholder_media"] for post in posts))
        real = build_posts([self.pack], media_base="https://cdn.test/kermanji")
        self.assertTrue(all(not post["placeholder_media"] for post in real))

    def test_due_at_converts_tehran_to_utc(self):
        self.assertEqual(due_at(date(2026, 12, 6), "20:30"), "2026-12-06T17:00:00.000Z")
        self.assertEqual(due_at(date(2026, 12, 6), "00:15"), "2026-12-05T20:45:00.000Z")

    def test_posts_are_sent_in_chronological_order(self):
        posts = build_posts([self.pack], media_base="https://cdn.test/kermanji")
        ordered, shifted = buffer_schedule.order_posts(
            posts, now=datetime(2026, 12, 6, 6, 0), guard_minutes=15
        )
        self.assertEqual(
            [post["slot"] for post in ordered],
            ["story-1", "reel", "story-2", "story-3", "story-4"],
        )
        self.assertEqual(shifted, [])

    def test_a_late_run_keeps_story_order_instead_of_dropping_story_one(self):
        """باگ ۲۰۲۶-۱۲-۰۸: اجرا دیر شروع شد و استوری ۱۲:۴۵ گذشته بود."""
        posts = build_posts([self.pack], media_base="https://cdn.test/kermanji")
        # ۱۳:۱۹ تهران = ۰۹:۴۹Z؛ استوری اول (۰۹:۱۵Z) رفته است.
        ordered, shifted = buffer_schedule.order_posts(
            posts, now=datetime(2026, 12, 6, 9, 49), guard_minutes=15
        )
        self.assertEqual(ordered[0]["slot"], "story-1")
        self.assertEqual(ordered[0]["input"]["dueAt"], "2026-12-06T10:04:00.000Z")
        self.assertEqual(ordered[0]["shifted_from"], "2026-12-06T09:15:00.000Z")
        self.assertIn(ordered[0], shifted)
        times = [post["input"]["dueAt"] for post in ordered]
        self.assertEqual(times, sorted(times), "ترتیب زمانی باید صعودی بماند")
        self.assertEqual(len(set(times)), len(times), "هیچ دو پستی هم‌زمان نباشد")


class BufferLedgerTests(unittest.TestCase):
    """ضدتکرار: اگر یک استوری شکست بخورد، ریلز دوباره ساخته نمی‌شود."""

    def setUp(self):
        self.pack = build_pack(date(2026, 12, 6))
        self.posts = build_posts(
            [self.pack], media_base="https://cdn.test/kermanji", channel_id="CH"
        )
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)

    def _fake(self, fail_kinds=()):
        calls = []

        def fake(api_key, post, timeout=30):
            calls.append(post["slot"])
            if post["kind"] in fail_kinds:
                return {"ok": False, "message": "boom"}
            return {"ok": True, "id": f"id-{post['slot']}"}

        return fake, calls

    def test_missing_slots_lists_every_post_buffer_never_took(self):
        stories = self.state / "stories"
        stories.mkdir()
        for frame in range(1, 5):
            (stories / f"2026-12-06-{frame}.jpg").write_bytes(b"x")
        self.assertEqual(
            buffer_schedule.missing_slots("2026-12-06", self.state, stories),
            ["reel", "story-1", "story-2", "story-3", "story-4"],
        )
        # همان وضعیت ۲۰۲۶-۱۲-۰۸: ریلز ثبت شد، استوری اول نه.
        ledger = {"2026-12-06:reel": "a"}
        ledger.update({f"2026-12-06:story-{n}": "b" for n in (2, 3, 4)})
        buffer_schedule.save_ledger("2026-12-06", ledger, self.state)
        self.assertEqual(
            buffer_schedule.missing_slots("2026-12-06", self.state, stories), ["story-1"]
        )

    def test_retry_does_not_recreate_the_reel(self):
        fake, calls = self._fake(fail_kinds=("story",))
        with mock.patch("src.buffer_schedule._post_graphql", fake):
            first = buffer_schedule.push("k", self.posts, state_dir=self.state)
        # ارسال به ترتیب زمان است، پس استوری ۱۲:۴۵ پیش از ریلز ۲۰:۳۰ می‌رود.
        self.assertEqual(calls[0], "story-1")
        self.assertIn("reel", calls)
        reel_first = next(result for result in first if result["post"].endswith("reel"))
        self.assertTrue(reel_first["ok"])
        self.assertFalse(
            any(result["ok"] for result in first if result["post"].endswith("story"))
        )

        fake_two, calls_two = self._fake()
        with mock.patch("src.buffer_schedule._post_graphql", fake_two):
            second = buffer_schedule.push("k", self.posts, state_dir=self.state)
        self.assertNotIn("reel", calls_two)
        reel_second = next(result for result in second if result["post"].endswith("reel"))
        self.assertTrue(reel_second["skipped"])
        self.assertEqual(len(calls_two), 4)
        self.assertTrue(all(result["ok"] for result in second))

    def test_partial_failure_keeps_retrying_only_missing_posts(self):
        fake, _ = self._fake(fail_kinds=("story",))
        with mock.patch("src.buffer_schedule._post_graphql", fake):
            buffer_schedule.push("k", self.posts, state_dir=self.state)
        ledger = buffer_schedule.load_ledger("2026-12-06", self.state)
        self.assertEqual(sorted(ledger), ["2026-12-06:reel"])

    def test_day_is_scheduled_reads_the_ledger(self):
        self.assertFalse(buffer_schedule.day_is_scheduled("2026-12-06", self.state))
        fake, _ = self._fake()
        with mock.patch("src.buffer_schedule._post_graphql", fake):
            buffer_schedule.push("k", self.posts, state_dir=self.state)
        self.assertTrue(buffer_schedule.day_is_scheduled("2026-12-06", self.state))

    def test_every_post_gets_a_stable_slot(self):
        slots = [post["slot"] for post in self.posts]
        self.assertEqual(slots, ["reel", "story-1", "story-2", "story-3", "story-4"])


if __name__ == "__main__":
    unittest.main()
