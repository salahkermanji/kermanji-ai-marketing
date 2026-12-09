"""قاعدهٔ تکرار نباید روز جاری را علیه خودش بگرداند (باگ ۲۰۲۶-۱۲-۰۹)."""

import unittest
from datetime import date
from unittest import mock

from src import automotive_content_engine as e


class SameDayArchiveTest(unittest.TestCase):
    day = date(2026, 12, 9)

    def _row(self, item, day_text):
        text = "\n".join(item["beats"]) + "\n" + item["caption"]
        return {
            "id": item["id"],
            "date": day_text,
            "fingerprint": e.fp(text),
            "text": text,
            "source_text": " ".join(item["beats"]),
        }

    def test_a_row_from_the_same_day_does_not_block_today(self):
        first = e.generate(day=self.day, commit=False)[0]
        row = self._row(first, self.day.isoformat())
        with mock.patch.object(e, "archive_load", return_value={"used": [row]}):
            again = e.generate(day=self.day, commit=False)[0]
        self.assertEqual(again["id"], first["id"])

    def test_a_row_from_another_day_still_blocks(self):
        first = e.generate(day=self.day, commit=False)[0]
        row = self._row(first, "2026-12-08")
        with mock.patch.object(e, "archive_load", return_value={"used": [row]}):
            with self.assertRaises(RuntimeError):
                e.generate(day=self.day, commit=False)


if __name__ == "__main__":
    unittest.main()
