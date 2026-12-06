import unittest
from datetime import date
from src.automotive_reel import to_renderer_story
from src.automotive_content_engine import make_item


class AutomotiveReelAdapterTests(unittest.TestCase):
    def test_engine_item_maps_to_renderer_schema(self):
        topic = {
            "id": "test_oil",
            "category": "روغن موتور",
            "title": "استاندارد روغن موتور را چطور بخوانیم؟",
            "hook": "روی ظرف روغن چند کد مهم نوشته شده است.",
            "explain": "گرانروی و رده عملکرد دو مشخصه متفاوت هستند.",
            "symptom": "انتخاب اشتباه ممکن است با نیاز موتور سازگار نباشد.",
            "action": "دفترچه سازنده و تأییدیه رسمی را بررسی کن.",
            "caution": "بدون مدل و کد موتور نسخه واحدی وجود ندارد.",
            "question": "تو کدام کد را بررسی می‌کنی؟",
        }
        item = make_item(topic, date(2026, 12, 6), 1)
        story = to_renderer_story(item)
        self.assertEqual(len(story["beats"]), 6)
        self.assertTrue(all(x["text"] and x["visual"] for x in story["beats"]))
        self.assertEqual(story["handle"], "@AutoService_Kermanji")
        self.assertIn("#روغن_موتور", story["tags"])

    def test_rejects_incomplete_script(self):
        with self.assertRaises(ValueError):
            to_renderer_story({"id": "bad", "title": "bad", "beats": ["one"]})


if __name__ == "__main__":
    unittest.main()
