import json
import tempfile
import unittest
from pathlib import Path

from harvest import config as config_module
from harvest.config import ConfigError
from harvest.extract import extract_items, next_page_url, to_number
from harvest.store import Store

HERE = Path(__file__).parent
FIXTURE = (HERE / "fixtures" / "page1.html").read_text(encoding="utf-8")
CFG = config_module.load(HERE / "fixtures" / "test-config.json")


class ExtractTests(unittest.TestCase):
    def test_rows_extracted(self):
        rows = extract_items(FIXTURE, CFG, "https://example.test/catalogue/page-1.html")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["title"], "A Light in the Attic")

    def test_price_becomes_number(self):
        rows = extract_items(FIXTURE, CFG, "https://example.test/catalogue/page-1.html")
        self.assertEqual(rows[0]["price"], 51.77)

    def test_links_are_absolute(self):
        rows = extract_items(FIXTURE, CFG, "https://example.test/catalogue/page-1.html")
        self.assertTrue(rows[0]["link"].startswith("https://example.test/catalogue/catalogue/"))

    def test_next_page_is_resolved(self):
        nxt = next_page_url(FIXTURE, CFG, "https://example.test/catalogue/page-1.html")
        self.assertEqual(nxt, "https://example.test/catalogue/page-2.html")

    def test_missing_item_selector_gives_no_rows(self):
        self.assertEqual(extract_items("<html><body></body></html>", CFG, "https://x/"), [])

    def test_number_parser_handles_currency_and_commas(self):
        self.assertEqual(to_number("1,250.00 EGP"), 1250)
        self.assertEqual(to_number("£51.77"), 51.77)
        self.assertIsNone(to_number("out of stock"))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "run.db")
        self.rows = extract_items(FIXTURE, CFG, "https://example.test/catalogue/page-1.html")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_duplicates_are_skipped_by_unique_key(self):
        self.assertEqual(self.store.add_items(self.rows, "p1", CFG.unique_by), 3)
        self.assertEqual(self.store.add_items(self.rows, "p1", CFG.unique_by), 0)
        self.assertEqual(self.store.stats()["items_kept"], 3)

    def test_resume_knows_which_pages_are_done(self):
        self.assertFalse(self.store.page_done("p1"))
        self.store.record_page("p1", 200, 3)
        self.assertTrue(self.store.page_done("p1"))

    def test_items_round_trip(self):
        self.store.add_items(self.rows, "p1", CFG.unique_by)
        self.assertEqual(self.store.items()[1]["title"], "Tipping the Velvet")


class ConfigTests(unittest.TestCase):
    def test_missing_fields_rejected(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump({"name": "x", "start_urls": ["https://x/"], "item_selector": "a"}, handle)
            path = handle.name
        with self.assertRaises(ConfigError):
            config_module.load(path)


if __name__ == "__main__":
    unittest.main()
