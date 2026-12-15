"""Field folders (欄位資料夾) — REQUIRED permission UX · extend #102 allowlist."""

import unittest

from atlas.share_allowlist import (
    DEMO_FIELD_FOLDERS,
    FieldFolder,
    GrantTarget,
    ShareAllowlist,
    ShareVerdict,
    share_request,
)


class TestFolderUxRequired(unittest.TestCase):
    def test_permission_ux_requires_folder(self):
        al = ShareAllowlist(owner_account="Supplier-A")
        self.assertTrue(al.permission_ux_requires_folder())

    def test_demo_folders_cite_financial_customs(self):
        keys = {f.folder_key: f for f in DEMO_FIELD_FOLDERS}
        self.assertIn("financial", keys)
        self.assertIn("customs", keys)
        self.assertEqual(keys["financial"].label_cite, "財務資料夾 Financial")
        self.assertEqual(keys["customs"].label_cite, "關務資料夾 Customs")
        self.assertEqual(
            keys["financial"].field_keys, frozenset({"#7", "#8", "#9", "#10", "#11"})
        )
        self.assertEqual(
            keys["customs"].field_keys, frozenset({"#12", "#13", "#14", "#15"})
        )


class TestGrantByFolder(unittest.TestCase):
    """授權以資料夾為單位 → 欄位 → 帳號 (cite extract §2.4)."""

    def _al_with_demo_folders(self) -> ShareAllowlist:
        library = {f"#{i}": f"v{i}" for i in range(7, 16)}
        al = ShareAllowlist(
            owner_account="Supplier-A",
            private_library_fields=frozenset(library.keys()),
        )
        for folder in DEMO_FIELD_FOLDERS:
            al.define_folder(folder)
        return al

    def test_grant_folder_expands_fields_to_account(self):
        al = self._al_with_demo_folders()
        target = GrantTarget(company="BuyerCo", unit="Procure", account="Buyer-X")
        al.grant_folder(target, "financial")
        allowed = al.allowed_fields_for("Buyer-X")
        self.assertEqual(allowed, frozenset({"#7", "#8", "#9", "#10", "#11"}))
        self.assertNotIn("#12", allowed)

    def test_share_request_via_folder_grant(self):
        al = self._al_with_demo_folders()
        library = {f"#{i}": f"v{i}" for i in range(7, 16)}
        target = GrantTarget(company="BuyerCo", unit="Procure", account="Buyer-X")
        al.grant_folder(target, "customs")
        result = share_request(
            al,
            "Buyer-X",
            library,
            requested_fields=["#12", "#13", "#7"],
        )
        self.assertEqual(result.verdict, ShareVerdict.PASS)
        self.assertEqual(set(result.fields.keys()), {"#12", "#13"})
        self.assertNotIn("#7", result.fields)

    def test_unknown_folder_raises(self):
        al = ShareAllowlist(owner_account="Supplier-A")
        target = GrantTarget(company="C", unit="U", account="A1")
        with self.assertRaises(KeyError):
            al.grant_folder(target, "no-such-folder")

    def test_revoke_folder(self):
        al = self._al_with_demo_folders()
        target = GrantTarget(company="BuyerCo", unit="Procure", account="Buyer-X")
        al.grant_folder(target, "financial")
        al.grant_folder(target, "customs")
        al.revoke_folder(target, "financial")
        allowed = al.allowed_fields_for("Buyer-X")
        self.assertEqual(allowed, frozenset({"#12", "#13", "#14", "#15"}))

    def test_define_custom_folder_without_api_schema_invent(self):
        # Narrative folder only — no invented formal schema names
        al = ShareAllowlist(
            owner_account="Supplier-A",
            private_library_fields=frozenset({"F1", "F2"}),
        )
        al.define_folder(
            FieldFolder(
                folder_key="physical",
                label_cite="物性（敘事夾 · ≠ formal schema）",
                field_keys=frozenset({"F1", "F2"}),
            )
        )
        target = GrantTarget(company="C", unit="U", account="Buyer-Y")
        al.grant_folder(target, "physical")
        self.assertEqual(al.allowed_fields_for("Buyer-Y"), frozenset({"F1", "F2"}))


if __name__ == "__main__":
    unittest.main()
