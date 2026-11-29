"""
SQLite_1/database.py 的測試。

執行方式：在 SQLite_1/ 資料夾執行
    python -m unittest test_database -v

每個測試都用暫存資料夾裡的新資料庫，不會動到真正的 shop.db。
"""

import os
import tempfile
import unittest

import database as db
# database.py 已經把 reference/ 加進搜尋路徑，所以要先 import 它再 import models
from models import Company, Item, Quote


class DatabaseTestCase(unittest.TestCase):
    def setUp(self):
        # 把 database.py 用的路徑換成暫存檔；get_connection 每次都讀 db.DB_PATH，所以換掉就生效
        self._tmpdir = tempfile.TemporaryDirectory()
        self._real_db_path = db.DB_PATH
        db.DB_PATH = os.path.join(self._tmpdir.name, "test.db")
        db.init_db()

    def tearDown(self):
        db.DB_PATH = self._real_db_path
        self._tmpdir.cleanup()

    # ---------- 小工具 ----------

    def add_sample_company(self, company_id="2-3", name="某某工業社"):
        self.assertEqual(db.add_company(Company(company_id, name, "台北市", "100")), "Success")

    def make_quote(self, company_id="2-3", order_date="2026-11-18"):
        return Quote(company_id, order_date, [
            Item("高速鋼鋸片", 2, 150, 300, outer_diameter=150, thickness=1.2, teeth=40),
            Item("稅金", 1, 15, 15),
        ])


class TestInit(DatabaseTestCase):
    def test_default_catalog_filled_once(self):
        self.assertEqual(sorted(db.get_catalog_items()), sorted(db.DEFAULT_CATALOG_ITEMS))

    def test_init_db_twice_keeps_deleted_catalog_item_deleted(self):
        db.delete_catalog_item("磨利")
        db.init_db()
        self.assertNotIn("磨利", db.get_catalog_items())


class TestCompany(DatabaseTestCase):
    def test_add_and_get(self):
        self.add_sample_company()
        company = db.get_company("2-3")
        self.assertEqual((company.name, company.address, company.zip_code),
                         ("某某工業社", "台北市", "100"))
        self.assertIsNone(db.get_company("9-9"))

    def test_add_duplicate_or_missing_name(self):
        self.add_sample_company()
        self.assertEqual(db.add_company(Company("2-3", "別家", None, None)), "IntegrityError")
        self.assertEqual(db.add_company(Company("2-4", None, None, None)), "IntegrityError")

    def test_get_all_sorted(self):
        self.add_sample_company("2-3")
        self.add_sample_company("10-1", "另一家")
        self.assertEqual([c.company_id for c in db.get_all_companies()], ["10-1", "2-3"])

    def test_update(self):
        self.add_sample_company()
        self.assertEqual(db.update_company(Company("2-3", "新名字", None, "200")), "Success")
        self.assertEqual(db.get_company("2-3").name, "新名字")
        self.assertEqual(db.update_company(Company("9-9", "x", None, None)), "NotFound")
        self.assertEqual(db.update_company(Company("2-3", None, None, None)), "IntegrityError")

    def test_delete(self):
        self.add_sample_company()
        self.assertEqual(db.delete_company("2-3"), "Success")
        self.assertEqual(db.delete_company("2-3"), "NotFound")

    def test_cannot_delete_company_with_quotes(self):
        self.add_sample_company()
        db.add_quote(self.make_quote())
        self.assertEqual(db.delete_company("2-3"), "IntegrityError")
        self.assertIsNotNone(db.get_company("2-3"))

    def test_companies_with_quotes(self):
        self.add_sample_company("2-3")
        self.add_sample_company("2-4", "沒買東西的")
        self.add_sample_company("2-5", "上個月買的")
        db.add_quote(self.make_quote("2-3", "2026-11-18"))
        db.add_quote(self.make_quote("2-5", "2026-10-02"))
        result = db.get_companies_with_quotes("2026-11-01", "2026-11-30")
        self.assertEqual([c.company_id for c in result], ["2-3"])
        self.assertEqual([c.company_id for c in db.get_companies_with_quotes()], ["2-3", "2-5"])


class TestQuote(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.add_sample_company()

    def test_add_fills_ids(self):
        quote = self.make_quote()
        self.assertEqual(db.add_quote(quote), "Success")
        self.assertIsNotNone(quote.order_id)
        self.assertTrue(all(item.item_id is not None for item in quote.items))

    def test_add_with_unknown_company_writes_nothing(self):
        quote = self.make_quote(company_id="9-9")
        self.assertEqual(db.add_quote(quote), "IntegrityError")
        self.assertIsNone(quote.order_id)
        self.assertEqual(db.get_quotes_by_date(), [])

    def test_add_with_bad_item_writes_nothing(self):
        quote = Quote("2-3", "2026-11-18", [Item("丸刀", 1, 10, 10), Item(None, 1, 1, 1)])
        self.assertEqual(db.add_quote(quote), "IntegrityError")
        self.assertEqual(db.get_quotes_by_date(), [])

    def test_get_round_trip(self):
        quote = self.make_quote()
        db.add_quote(quote)
        loaded = db.get_quote(quote.order_id)
        self.assertEqual(loaded.company_id, "2-3")
        self.assertEqual(loaded.company_name, "某某工業社")
        self.assertEqual(loaded.order_date, "2026-11-18")
        first, tax = loaded.items
        self.assertEqual((first.item_name, first.quantity, first.unit_price, first.amount),
                         ("高速鋼鋸片", 2, 150, 300))
        self.assertEqual((first.outer_diameter, first.thickness, first.teeth), (150, 1.2, 40))
        self.assertIsNone(first.angle)
        self.assertEqual(first.note, "")
        self.assertEqual(tax.item_name, "稅金")
        self.assertIsNone(db.get_quote(999))

    def test_update(self):
        quote = self.make_quote()
        db.add_quote(quote)
        quote.order_date = "2026-11-20"
        quote.items = [Item("丸刀", 3, 7, 21, note="急件")]
        self.assertEqual(db.update_quote(quote), "Success")
        loaded = db.get_quote(quote.order_id)
        self.assertEqual(loaded.order_date, "2026-11-20")
        self.assertEqual([(i.item_name, i.amount, i.note) for i in loaded.items],
                         [("丸刀", 21, "急件")])

    def test_update_failure_keeps_old_quote(self):
        quote = self.make_quote()
        db.add_quote(quote)
        quote.company_id = "9-9"
        self.assertEqual(db.update_quote(quote), "IntegrityError")
        loaded = db.get_quote(quote.order_id)
        self.assertEqual(loaded.company_id, "2-3")
        self.assertEqual(len(loaded.items), 2)

    def test_update_not_found(self):
        self.assertEqual(db.update_quote(self.make_quote()), "NotFound")   # order_id 是 None
        quote = self.make_quote()
        quote.order_id = 999
        self.assertEqual(db.update_quote(quote), "NotFound")

    def test_delete(self):
        quote = self.make_quote()
        db.add_quote(quote)
        self.assertEqual(db.delete_quote(quote.order_id), "Success")
        self.assertIsNone(db.get_quote(quote.order_id))
        self.assertEqual(db.delete_quote(quote.order_id), "NotFound")

    def test_query_by_company_and_date(self):
        self.add_sample_company("2-4", "別家")
        for company_id, date in [("2-3", "2026-10-31"), ("2-3", "2026-11-01"),
                                 ("2-3", "2026-11-30"), ("2-4", "2026-11-15")]:
            db.add_quote(self.make_quote(company_id, date))

        november = db.get_quotes_by_company("2-3", "2026-11-01", "2026-11-30")
        self.assertEqual([q.order_date for q in november], ["2026-11-01", "2026-11-30"])

        all_november = db.get_quotes_by_date("2026-11-01", "2026-11-30")
        self.assertEqual([q.order_date for q in all_november],
                         ["2026-11-01", "2026-11-15", "2026-11-30"])
        self.assertEqual(len(db.get_quotes_by_date()), 4)

    def test_query_by_item(self):
        db.add_quote(self.make_quote())
        db.add_quote(Quote("2-3", "2026-11-19", [Item("丸刀", 1, 10, 10)]))
        self.assertEqual(len(db.get_quotes_by_item("鋸片")), 1)
        self.assertEqual(len(db.get_quotes_by_item("刀")), 1)
        self.assertEqual(db.get_quotes_by_item("100%"), [])
        # 回傳的是整張單，稅那列也在
        self.assertEqual(len(db.get_quotes_by_item("鋸片")[0].items), 2)


class TestCatalog(DatabaseTestCase):
    def test_add_and_delete(self):
        self.assertEqual(db.add_catalog_item("墊片"), "Success")
        self.assertEqual(db.add_catalog_item("墊片"), "IntegrityError")
        self.assertIn("墊片", db.get_catalog_items())
        self.assertEqual(db.delete_catalog_item("墊片"), "Success")
        self.assertEqual(db.delete_catalog_item("墊片"), "NotFound")

    def test_deleting_catalog_item_keeps_old_quotes(self):
        self.add_sample_company()
        quote = self.make_quote()
        db.add_quote(quote)
        db.delete_catalog_item("高速鋼鋸片")
        self.assertEqual(db.get_quote(quote.order_id).items[0].item_name, "高速鋼鋸片")


if __name__ == "__main__":
    unittest.main()
