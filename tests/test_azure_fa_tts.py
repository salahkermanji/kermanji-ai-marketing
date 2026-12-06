import unittest
from unittest.mock import patch

from src import azure_fa_tts


class PersianNarratorTests(unittest.TestCase):
    def test_ssml_uses_native_farsi_voice_and_locale(self):
        ssml = azure_fa_tts.make_ssml("روغن موتور")
        self.assertIn('xml:lang="fa-IR"', ssml)
        self.assertIn('name="fa-IR-FaridNeural"', ssml)
        self.assertIn("روغن موتور", ssml)

    def test_voice_rejects_non_persian_voice(self):
        with self.assertRaises(ValueError):
            azure_fa_tts.make_ssml("سلام", voice="en-US-GuyNeural")

    def test_technical_aliases_are_applied(self):
        with patch.object(azure_fa_tts, "_lexicon", return_value={"SAE": "اِس‌ای‌اِی"}):
            self.assertEqual(azure_fa_tts.prepare_text("SAE 5W-30"), "اِس‌ای‌اِی 5W-30")

    def test_missing_credentials_fail_closed(self):
        with patch.dict("os.environ", {"AZURE_SPEECH_KEY": "", "AZURE_SPEECH_REGION": ""}, clear=False):
            self.assertFalse(azure_fa_tts.configured())


if __name__ == "__main__":
    unittest.main()
