import json
import unittest
from pathlib import Path
from src import mystery_short

ROOT = Path(__file__).resolve().parents[1]

class AutomotiveBankTests(unittest.TestCase):
    def test_bank_has_only_automotive_topics_and_valid_structure(self):
        rows = mystery_short.load_bank(strict=True)
        self.assertGreaterEqual(len(rows), 14)
        ids = [row["id"] for row in rows]
        self.assertEqual(len(ids), len(set(ids)))
        for row in rows:
            self.assertEqual(len(row["beats"]), 6)
            words = sum(len(beat["text"].split()) for beat in row["beats"])
            self.assertGreaterEqual(words, 50)
            self.assertLessEqual(words, 95)
            self.assertTrue(all(beat.get("visual") for beat in row["beats"]))
        self.assertTrue(all(any(k in row["title"] for k in ("روغن","فیلتر","موتور","سرویس","رانندگی","گیج","چراغ")) for row in rows))

    def test_bank_is_persisted_in_repository(self):
        path = ROOT / "content" / "mysteries.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["topic"], "تعویض روغن و نگهداری خودرو")
        self.assertEqual(len(data["stories"]), 14)

if __name__ == "__main__":
    unittest.main()
