"""Customer-face shell · separate entry · string cells · ≠ Supplier gold."""

from __future__ import annotations

import unittest
from pathlib import Path

from atlas import customer_face_strings as cfs


SHELL_ROOT = Path(__file__).resolve().parents[1] / "shell"
CUSTOMER_SHELL = SHELL_ROOT / "customer" / "index.html"
SUPPLIER_SHELL = SHELL_ROOT / "index.html"


class TestCustomerFaceEntrySeparation(unittest.TestCase):
    """客戶面與供應商 portal 殼分離路由／入口。"""

    def test_customer_shell_file_exists(self):
        self.assertTrue(CUSTOMER_SHELL.is_file(), msg=str(CUSTOMER_SHELL))

    def test_entry_path_is_customer_subdir(self):
        rel = CUSTOMER_SHELL.relative_to(SHELL_ROOT).as_posix()
        self.assertEqual(rel, cfs.ENTRY_FILE)
        self.assertIn("customer", CUSTOMER_SHELL.parts)
        self.assertNotEqual(CUSTOMER_SHELL.resolve(), SUPPLIER_SHELL.resolve())

    def test_titles_differ(self):
        customer = CUSTOMER_SHELL.read_text(encoding="utf-8")
        supplier = SUPPLIER_SHELL.read_text(encoding="utf-8")
        self.assertIn(cfs.TITLE, customer)
        self.assertIn(cfs.SUPPLIER_TITLE, supplier)
        self.assertNotIn(cfs.SUPPLIER_TITLE, customer)
        self.assertNotIn(cfs.TITLE, supplier)

    def test_supplier_shell_untouched_by_customer_journey_label(self):
        supplier = SUPPLIER_SHELL.read_text(encoding="utf-8")
        self.assertNotIn("客戶旅程", supplier)
        self.assertIn("Supplier Portal", supplier)


class TestCustomerFaceFirstViewport(unittest.TestCase):
    """首屏五件套 · 對 UX wire／first-viewport。"""

    @classmethod
    def setUpClass(cls):
        cls.html = CUSTOMER_SHELL.read_text(encoding="utf-8")

    def test_first_viewport_cells(self):
        missing = [c for c in cfs.FIRST_VIEWPORT_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"first-viewport missing: {missing}")

    def test_brand_before_headline_in_face(self):
        brand_i = self.html.index(cfs.BRAND)
        headline_i = self.html.index(cfs.HEADLINE)
        self.assertLess(brand_i, headline_i)

    def test_cta_group_present(self):
        self.assertIn(cfs.CTA_PRIMARY, self.html)
        self.assertIn(cfs.CTA_SECONDARY, self.html)
        self.assertIn('data-go="register"', self.html)
        self.assertIn('data-go="boss"', self.html)

    def test_no_stats_strip_in_first_viewport(self):
        face_start = self.html.index('id="screen-face"')
        face_end = self.html.index('id="screen-register"')
        face = self.html[face_start:face_end]
        self.assertNotIn("stats", face.lower())
        self.assertNotIn("KPI", face)


class TestCustomerFaceBossAndRegister(unittest.TestCase):
    """結果／BOSS 錢語殼＋短進場 · mock 標【mock】。"""

    @classmethod
    def setUpClass(cls):
        cls.html = CUSTOMER_SHELL.read_text(encoding="utf-8")

    def test_register_cells(self):
        missing = [c for c in cfs.REGISTER_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"register missing: {missing}")

    def test_boss_money_cells(self):
        missing = [c for c in cfs.BOSS_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"boss missing: {missing}")

    def test_mock_numbers_marked(self):
        for val in cfs.MONEY_VALUES:
            self.assertIn("【mock】", val)
            self.assertIn(val, self.html)

    def test_hash_routes_customer_prefixed(self):
        # script builds #customer.<name> · ≠ Supplier hash atlas.page.*
        self.assertIn("#customer.", self.html)
        self.assertIn('"customer."', self.html)
        self.assertIn("customer.register", self.html)
        self.assertIn("customer.boss", self.html)


class TestCustomerFaceNotSupplierCanonical(unittest.TestCase):
    """禁把 Supplier view-* 當客戶面正本。"""

    @classmethod
    def setUpClass(cls):
        cls.html = CUSTOMER_SHELL.read_text(encoding="utf-8")

    def test_no_supplier_view_ids_as_canonical(self):
        for needle in cfs.FORBIDDEN_SUPPLIER_CANONICAL:
            self.assertNotIn(
                needle,
                self.html,
                msg=f"customer shell must not canonicalize supplier gold: {needle!r}",
            )

    def test_surface_marker(self):
        self.assertIn("客戶面", self.html)
        self.assertIn("data-role=\"customer-first-viewport\"", self.html)


if __name__ == "__main__":
    unittest.main()
