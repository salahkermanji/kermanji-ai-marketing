import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from src import mystery_short as m

class AutomotiveShortTests(unittest.TestCase):
    def test_persistent_bank_is_valid(self):
        stories = m.load_bank(strict=True)
        self.assertEqual(len(stories), 14)
        for story in stories:
            words = sum(len(beat["text"].split()) for beat in story["beats"])
            self.assertTrue(50 <= words <= 95, story["id"])

    def test_pick_cycles_without_repeats(self):
        stories = m.load_bank()
        with TemporaryDirectory() as tmp:
            state = Path(tmp) / "published.json"
            state.write_text(json.dumps({"mysteries": []}), encoding="utf-8")
            seen = []
            for _ in range(len(stories)):
                story = m.pick_story(stories, m.load_state(state))
                seen.append(story["id"])
                m.record_story(story["id"], state)
            self.assertEqual(len(set(seen)), len(stories))
            self.assertEqual(m.pick_story(stories, m.load_state(state))["id"], seen[0])

    def test_persian_bank_contains_no_placeholder_content(self):
        stories = m.load_bank(strict=True)
        for story in stories:
            self.assertTrue(all(beat["text"].strip() for beat in story["beats"]))
            self.assertTrue(all(beat["visual"].strip() for beat in story["beats"]))

if __name__ == "__main__":
    unittest.main()
