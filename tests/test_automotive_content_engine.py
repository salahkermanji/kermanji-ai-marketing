import tempfile, unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from src import automotive_content_engine as e
class EngineTests(unittest.TestCase):
 def test_normalization(self): self.assertEqual(e.fp("روغن‌موتور!"),e.fp("روغن موتور"))
 def test_distribution_starts_with_oil(self): self.assertEqual(e.choose_category([]),"روغن موتور")
 def test_exact_duplicate(self):
  s="متن تست";self.assertTrue(e.duplicate(s,[{"fingerprint":e.fp(s),"text":s}]))
 def test_near_duplicate(self):
  s="روغن موتور مناسب را مطابق دفترچه خودرو انتخاب کن";self.assertTrue(e.duplicate(s,[{"fingerprint":"x","text":s}]))
 def test_archive_invalid_fails_closed(self):
  with patch.object(e,"ARCHIVE",Path("/tmp/nonexistent-kermanji-archive.json")):self.assertEqual(e.archive_load(),{"schema_version":1,"used":[]})
 def test_script_branding(self):
  x=e.make_item({"id":"x","category":"روغن موتور","title":"آزمون","hook":"الف","explain":"ب","symptom":"ج","action":"د","caution":"ه","question":"و"},date(2026,1,1),1)
  self.assertEqual(x["watermark"],"@AutoService_Kermanji")
if __name__=="__main__":unittest.main()
