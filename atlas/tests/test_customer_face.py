"""Customer-face shell · journey · exchange/mapping · empty/error · ≠ Supplier gold."""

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


class TestCustomerFaceJourneyNext(unittest.TestCase):
    """旅程下一屏：權限／選擇性開放＋找同／找相似 · 買家視角 · 禁 invent 分數。"""

    @classmethod
    def setUpClass(cls):
        cls.html = CUSTOMER_SHELL.read_text(encoding="utf-8")

    def test_permissions_cells(self):
        missing = [c for c in cfs.PERMISSIONS_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"permissions missing: {missing}")

    def test_findsame_cells(self):
        missing = [c for c in cfs.FINDSAME_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"findsame missing: {missing}")

    def test_no_invented_match_score(self):
        findsame_start = self.html.index('id="screen-findsame"')
        findsame_end = self.html.index('id="screen-exchange"')
        block = self.html[findsame_start:findsame_end]
        for banned in ("score", "Score", "權重%", "match%", "相似度分"):
            self.assertNotIn(banned, block)
        self.assertIn(cfs.FINDSAME_NO_SCORE, block)

    def test_journey_hash_routes(self):
        self.assertIn("customer.permissions", self.html)
        self.assertIn("customer.findsame", self.html)
        self.assertIn('data-go="permissions"', self.html)
        self.assertIn('data-go="findsame"', self.html)
        self.assertIn('data-role="customer-permissions"', self.html)
        self.assertIn('data-role="customer-findsame"', self.html)
        self.assertIn('data-go="exchange"', self.html)


class TestCustomerFaceExchangeMapping(unittest.TestCase):
    """步 5 交換請求＋Mapping 簽署狀態 · OPT-IN · 未簽不交換 · ≠成交。"""

    @classmethod
    def setUpClass(cls):
        cls.html = CUSTOMER_SHELL.read_text(encoding="utf-8")

    def test_exchange_cells(self):
        missing = [c for c in cfs.EXCHANGE_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"exchange missing: {missing}")

    def test_mapping_cells(self):
        missing = [c for c in cfs.MAPPING_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"mapping missing: {missing}")

    def test_exchange_optin_and_unsigned_gate(self):
        start = self.html.index('id="screen-exchange"')
        end = self.html.index('id="screen-mapping"')
        block = self.html[start:end]
        self.assertIn(cfs.EXCHANGE_RECEIPT_OFF, block)
        self.assertIn(cfs.EXCHANGE_GATE_UNSIGNED, block)
        self.assertIn(cfs.EXCHANGE_NO_TX, block)
        self.assertNotIn("成交完成", block)
        self.assertNotIn("下單成功", block)

    def test_mapping_unsigned_blocks_exchange(self):
        start = self.html.index('id="screen-mapping"')
        end = self.html.index('id="screen-xempty"')
        block = self.html[start:end]
        self.assertIn(cfs.MAPPING_STATUS_UNSIGNED, block)
        self.assertIn(cfs.MAPPING_STATUS_HINT, block)
        self.assertIn(cfs.MAPPING_NO_VERIFIED, block)
        self.assertNotIn("Verified badge", block)

    def test_exchange_mapping_hash_routes(self):
        self.assertIn("customer.exchange", self.html)
        self.assertIn("customer.mapping", self.html)
        self.assertIn('data-go="exchange"', self.html)
        self.assertIn('data-go="mapping"', self.html)
        self.assertIn('data-role="customer-exchange"', self.html)
        self.assertIn('data-role="customer-mapping"', self.html)

    def test_no_invented_exchange_endpoint(self):
        start = self.html.index('id="screen-exchange"')
        end = self.html.index('id="screen-mapping"')
        block = self.html[start:end]
        for banned in ("https://api.", "/v1/exchange", "POST /exchange", "endpoint="):
            self.assertNotIn(banned, block)
        self.assertIn(cfs.EXCHANGE_SPEC_GAP, block)


class TestCustomerFaceEmptyError(unittest.TestCase):
    """空態／錯態讀者語 · cite empty-error wire · 禁 invent 錯誤碼。"""

    @classmethod
    def setUpClass(cls):
        cls.html = CUSTOMER_SHELL.read_text(encoding="utf-8")

    def test_empty_cells(self):
        missing = [c for c in cfs.EMPTY_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"empty missing: {missing}")

    def test_error_cells(self):
        missing = [c for c in cfs.ERROR_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"error missing: {missing}")

    def test_exchange_empty_error_cells(self):
        missing_e = [c for c in cfs.EXCHANGE_EMPTY_CELLS if c not in self.html]
        missing_x = [c for c in cfs.EXCHANGE_ERROR_CELLS if c not in self.html]
        self.assertEqual(missing_e, [], msg=f"exchange-empty missing: {missing_e}")
        self.assertEqual(missing_x, [], msg=f"exchange-error missing: {missing_x}")

    def test_no_invented_error_codes(self):
        for banned in ("ERR_", "HTTP 4", "HTTP 5", "status_code", "error_code="):
            self.assertNotIn(banned, self.html)
        self.assertIn("禁 invent", self.html)

    def test_empty_error_hash_routes(self):
        self.assertIn("customer.empty", self.html)
        self.assertIn("customer.error", self.html)
        self.assertIn("customer.xempty", self.html)
        self.assertIn("customer.xerror", self.html)
        self.assertIn('data-go="empty"', self.html)
        self.assertIn('data-go="error"', self.html)
        self.assertIn('data-go="xempty"', self.html)
        self.assertIn('data-go="xerror"', self.html)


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
        self.assertIn('data-role="customer-first-viewport"', self.html)

    def test_all_customer_cells_present(self):
        missing = [c for c in cfs.all_customer_cells() if c not in self.html]
        self.assertEqual(missing, [], msg=f"all-cells missing: {missing}")


class TestCustomerFaceMotionLayers(unittest.TestCase):
    """客戶面 2–3 層 intentional motion · 禁彈跳／紫 glow · ≠ 供應商金樣。"""

    @classmethod
    def setUpClass(cls):
        cls.html = CUSTOMER_SHELL.read_text(encoding="utf-8")

    def test_motion_cells(self):
        missing = [c for c in cfs.MOTION_CELLS if c not in self.html]
        self.assertEqual(missing, [], msg=f"motion missing: {missing}")

    def test_three_layers_declared(self):
        self.assertIn("enter-fade", self.html)
        self.assertIn("cta-touch", self.html)
        self.assertIn("screen-in", self.html)
        self.assertIn(cfs.MOTION_LAYERS_MARK, self.html)

    def test_no_bounce_or_purple_glow_noise(self):
        # 禁炫技：彈跳／紫 glow 當客戶正本
        lower = self.html.lower()
        for banned in (
            "bounce",
            "cubic-bezier(.68,-0.55",
            "#7c3aed",
            "#8b5cf6",
            "purple",
            "indigo",
        ):
            self.assertNotIn(banned, lower)

    def test_screen_switch_replays_entering(self):
        self.assertIn("is-entering", self.html)
        self.assertIn("offsetWidth", self.html)
        self.assertIn("screen-in", self.html)

    def test_supplier_shell_has_no_customer_motion_layers(self):
        supplier = SUPPLIER_SHELL.read_text(encoding="utf-8")
        self.assertNotIn(cfs.MOTION_LAYERS_MARK, supplier)
        self.assertNotIn("@keyframes enter-fade", supplier)


if __name__ == "__main__":
    unittest.main()
