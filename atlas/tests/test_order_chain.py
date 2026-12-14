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


if __name__ == "__main__":
    unittest.main()
