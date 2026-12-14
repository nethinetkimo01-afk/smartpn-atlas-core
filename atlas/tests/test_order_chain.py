"""Second-knife: order-chain runner + #102 + find-same wiring."""

import json
import unittest
from pathlib import Path

from atlas.find_match import MatchKind
from atlas.order_chain import (
    CHAIN_STEPS,
    STEP_PAGE_JOB,
    run_anti_exfil,
    run_order_chain,
    build_demo_allowlist,
)
from atlas.page_jobs import page_job_count
from atlas.routes import route_for_page_job
from atlas.shell.build_shell_data import build_payload


class TestOrderChain(unittest.TestCase):
    def test_full_chain_ok(self):
        result = run_order_chain()
        self.assertTrue(result.all_ok, msg=json.dumps(result.to_dict(), ensure_ascii=False))
        self.assertEqual([s.step for s in result.steps], list(CHAIN_STEPS))

    def test_each_step_has_internal_route(self):
        result = run_order_chain()
        for step in result.steps:
            self.assertTrue(step.route_key.startswith("atlas.page."))
            self.assertNotIn("/", step.route_key)
            self.assertNotIn("http", step.route_key.lower())
            self.assertEqual(step.page_job_key, STEP_PAGE_JOB[step.step])
            # route resolves
            route_for_page_job(step.page_job_key)

    def test_register_to_exchange_path(self):
        result = run_order_chain(
            steps=["register", "create_material_id", "permissions", "find_same", "exchange"]
        )
        self.assertTrue(all(s.ok for s in result.steps))
        exchange = result.steps[-1]
        self.assertEqual(exchange.detail["share_verdict"], "PASS")
        self.assertEqual(set(exchange.detail["share_fields"].keys()), {"F1", "F2"})

    def test_find_same_kinds_present(self):
        result = run_order_chain(steps=["find_same"])
        kinds = {m["kind"] for m in result.steps[0].detail["matches"]}
        self.assertIn(MatchKind.IDENTICAL.value, kinds)
        self.assertIn(MatchKind.SIMILAR.value, kinds)
        self.assertIn(MatchKind.UNRELATED.value, kinds)
        self.assertTrue(result.steps[0].detail["no_score"])

    def test_permissions_private_default(self):
        result = run_order_chain(steps=["permissions"])
        self.assertTrue(result.steps[0].detail["private_by_default"])
        self.assertEqual(result.steps[0].detail["Buyer-Z"], [])


class TestAntiExfilOnChain(unittest.TestCase):
    def test_a_b_c_bundle(self):
        ae = run_anti_exfil(build_demo_allowlist())
        self.assertTrue(ae["all_ok"])
        self.assertTrue(ae["scenario_a"]["ok"])
        self.assertTrue(ae["scenario_b"]["ok"])
        self.assertFalse(ae["scenario_b"]["soft_warn"])
        self.assertTrue(ae["scenario_c"]["ok"])


class TestShellPayload(unittest.TestCase):
    def test_payload_covers_15_pages_and_chain(self):
        payload = build_payload()
        self.assertEqual(len(payload["pages"]), page_job_count())
        self.assertEqual(len(payload["chain_steps"]), 6)
        self.assertTrue(payload["chain_run"]["all_ok"])
        self.assertFalse(payload["hard"]["invent_http"])
        self.assertEqual(payload["hard"]["install"], "NO")
        # No invented HTTP paths in route keys
        for r in payload["route_skeleton"]:
            self.assertTrue(r["route_key"].startswith("atlas.page."))
            self.assertNotIn("/", r["route_key"])

    def test_chain_state_json_exists_and_fresh(self):
        path = Path(__file__).resolve().parents[1] / "shell" / "chain_state.json"
        # Ensure file present for the clickable shell (committed after build)
        if not path.exists():
            from atlas.shell.build_shell_data import main as build_main

            build_main()
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(data["pages"]), 15)
        self.assertTrue(data["chain_run"]["all_ok"])
        self.assertEqual(data["hard"]["create_id_role"], "supplier")
        self.assertEqual(data["hard"]["surface"], "Supplier Portal")


class TestSupplierGoldShell(unittest.TestCase):
    """§6.2：建碼頁＝Supplier 金樣字串 · 禁客人旅程亂殼。"""

    @classmethod
    def setUpClass(cls):
        cls.shell = (
            Path(__file__).resolve().parents[1] / "shell" / "index.html"
        ).read_text(encoding="utf-8")

    def test_title_supplier_portal(self):
        self.assertIn("SmartPN Atlas — Supplier Portal", self.shell)

    def test_create_id_views_present(self):
        self.assertIn('id="view-raw"', self.shell)
        self.assertIn('id="view-secondary"', self.shell)

    def test_raw_labels_and_regen(self):
        for needle in (
            "GS1 Code（選填）",
            "SmartPN Code（自動產生）",
            "產品名稱 Name",
            "分類 Category",
            "成分 Composition",
            "版本 Version",
            "重新產生",
            "function regenSpn",
            "SPA-MAT-",
            "SPN_CHARS='23456789ABCDFGHJKLMNPQRSTUVWXYZ'",
        ):
            self.assertIn(needle, self.shell)

    def test_secondary_labels_and_comp_format(self):
        for needle in (
            "Input 材料（從現有 Product 選）",
            "加工方式 Process",
            "比例 Ratio",
            "Output 材料名稱",
            "新 SmartPN Code（自動）",
            "Lead Time (days)",
            "SPA-COMP-XXXX",
            "儲存 — 設定權限",
        ):
            self.assertIn(needle, self.shell)

    def test_no_customer_journey_shell(self):
        self.assertNotIn("客戶旅程", self.shell)
        self.assertNotIn("GROUP_LABEL", self.shell)

    def test_acceptance_panels_present(self):
        self.assertIn('id="view-findsame"', self.shell)
        self.assertIn('id="view-antiexfil"', self.shell)
        self.assertIn("bootAcceptance", self.shell)


class TestSupplierGoldPageAlign(unittest.TestCase):
    """§6.2 加深：公司／單價／權限／找同／交換／Mapping／BOSS 金樣逐格字串相等。"""

    @classmethod
    def setUpClass(cls):
        from atlas.gold_strings import PAGE_GOLD, TITLE, NAV

        cls.shell = (
            Path(__file__).resolve().parents[1] / "shell" / "index.html"
        ).read_text(encoding="utf-8")
        cls.page_gold = PAGE_GOLD
        cls.title = TITLE
        cls.nav = NAV

    def _assert_cells(self, name: str, cells):
        missing = [c for c in cells if c not in self.shell]
        self.assertEqual(
            missing,
            [],
            msg=f"{name} gold cells missing: {missing}",
        )

    def _view_body(self, view_id: str, next_view_id: str) -> str:
        start = self.shell.index(f'id="{view_id}"')
        end = self.shell.index(f'id="{next_view_id}"')
        return self.shell[start:end]

    def test_title_and_nav(self):
        self.assertIn(self.title, self.shell)
        self._assert_cells("nav", self.nav)

    def test_company_gold_cells(self):
        self._assert_cells("company", self.page_gold["company"])
        body = self._view_body("view-company", "view-raw")
        for label in (
            "基本資料",
            "認證",
            "財務資料夾",
            "關務資料夾",
            "子公司",
            "公司名稱 (中)",
            "Company Name (EN)",
            "國家 Country",
            "DUNS",
            "地址 Address",
            "簡介 Description",
            "銀行名稱 Bank Name",
            "銀行帳號 Account No.",
            "Swift Code / BIC",
            "收款幣別 Currency",
            "發票抬頭 Invoice Title",
            "稅號 / VAT No.",
            "主要輸出 HS Code",
            "原產地 Country of Origin",
            "EORI Number",
            "新增認證 + 上傳文件",
            "新增子公司",
        ):
            self.assertIn(label, body, msg=f"view-company missing {label!r}")

    def test_pricing_gold_cells(self):
        self._assert_cells("pricing", self.page_gold["pricing"])
        body = self._view_body("view-pricing", "view-mapping")
        for label in (
            "報價單建立 · 授權帳號查看 · 有效期",
            "Product + Option + 備註",
            "報價材料 (Product)",
            "Option",
            "報價單價 (USD / m)",
            "有效期限",
            "授權帳號（公司 · 單位 · 帳號）",
            "本期範圍：報價記錄交換；最終成交單價暫不記錄。",
            "建立報價單",
        ):
            self.assertIn(label, body, msg=f"view-pricing missing {label!r}")

    def test_permission_gold_cells(self):
        self._assert_cells("permission", self.page_gold["permission"])

    def test_find_same_gold_cells(self):
        self._assert_cells("find_same", self.page_gold["find_same"])

    def test_exchange_gold_cells(self):
        self._assert_cells("exchange", self.page_gold["exchange"])
        # #33–#37 must live in view-requests body (not only optionCard)
        body = self._view_body("view-requests", "view-findsame")
        for label in (
            "顏色 Color",
            "幅寬 Width",
            "重量 Weight",
            "單價 Price",
            "LT (days)",
            "Send",
            "Revoke",
            "＋ 授權新帳號",
        ):
            self.assertIn(label, body, msg=f"view-requests missing {label!r}")

    def test_mapping_gold_cells(self):
        self._assert_cells("mapping", self.page_gold["mapping"])

    def test_boss_gold_cells(self):
        self._assert_cells("boss", self.page_gold["boss"])

    def test_create_id_regression_no_rollback(self):
        self._assert_cells("create_raw", self.page_gold["create_raw"])
        self._assert_cells("create_secondary", self.page_gold["create_secondary"])
        self.assertNotIn("客戶旅程", self.shell)


if __name__ == "__main__":
    unittest.main()
