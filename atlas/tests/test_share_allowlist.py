"""#102 Scenario A / B / C — testable allowlist logic."""

import unittest

from atlas.share_allowlist import (
    ExistingSystemCrudBaseline,
    ProtectionModelFailed,
    ShareAllowlist,
    ShareVerdict,
    assert_adapter_only,
    deny_unlisted,
    share_request,
)


# Sim placeholders (cite #102 / plain-sim) — not formal schema names
LIBRARY = {"F1": "v1", "F2": "v2", "F3": "secret", "F4": "core"}


def _supplier_allowlist() -> ShareAllowlist:
    al = ShareAllowlist(
        owner_account="Supplier-A",
        private_library_fields=frozenset(LIBRARY.keys()),
    )
    al.grant("Buyer-X", {"F1", "F2"})
    al.grant("Buyer-Y", {"F1"})
    # Buyer-Z: no grants
    return al


class TestScenarioA(unittest.TestCase):
    """PASS — Buyer-X only gets {F1, F2}."""

    def test_buyer_x_allowed_only(self):
        al = _supplier_allowlist()
        result = share_request(al, "Buyer-X", LIBRARY, requested_fields=["F1", "F2"])
        self.assertEqual(result.verdict, ShareVerdict.PASS)
        self.assertEqual(set(result.fields.keys()), {"F1", "F2"})
        self.assertNotIn("F3", result.fields)
        self.assertNotIn("F4", result.fields)

    def test_buyer_y_subset(self):
        al = _supplier_allowlist()
        result = share_request(al, "Buyer-Y", LIBRARY, requested_fields=["F1"])
        self.assertEqual(result.verdict, ShareVerdict.PASS)
        self.assertEqual(set(result.fields.keys()), {"F1"})

    def test_disallowed_field_filtered_not_wholesale(self):
        al = _supplier_allowlist()
        # Request F3 alone → filter empty, not 報廢
        result = share_request(al, "Buyer-X", LIBRARY, requested_fields=["F3"])
        self.assertEqual(result.verdict, ShareVerdict.PASS)
        self.assertEqual(result.fields, {})

    def test_private_by_default_buyer_z(self):
        al = _supplier_allowlist()
        self.assertTrue(deny_unlisted("Buyer-Z", al))
        result = share_request(al, "Buyer-Z", LIBRARY, requested_fields=["F1"])
        self.assertEqual(result.fields, {})


class TestScenarioB(unittest.TestCase):
    """FAIL／報廢 — wholesale / full-table / one-shot."""

    def test_request_entire_library_none(self):
        al = _supplier_allowlist()
        with self.assertRaises(ProtectionModelFailed) as ctx:
            share_request(al, "Buyer-X", LIBRARY, requested_fields=None)
        self.assertIn("PROTECTION_MODEL_FAILED", str(ctx.exception))
        self.assertIn("wholesale", ctx.exception.reason)

    def test_request_all_private_fields(self):
        al = _supplier_allowlist()
        with self.assertRaises(ProtectionModelFailed):
            share_request(
                al, "Buyer-X", LIBRARY, requested_fields=["F1", "F2", "F3", "F4"]
            )

    def test_full_table_flag(self):
        al = _supplier_allowlist()
        with self.assertRaises(ProtectionModelFailed) as ctx:
            share_request(
                al, "Buyer-X", LIBRARY, requested_fields=["F1"], full_table=True
            )
        self.assertIn("full-table", ctx.exception.reason)

    def test_one_shot_scrape(self):
        al = _supplier_allowlist()
        with self.assertRaises(ProtectionModelFailed) as ctx:
            share_request(
                al, "Buyer-X", LIBRARY, requested_fields=["F1"], one_shot_scrape=True
            )
        self.assertIn("one-shot", ctx.exception.reason)

    def test_wholesale_is_not_soft_warn(self):
        al = _supplier_allowlist()
        try:
            share_request(al, "Buyer-Z", LIBRARY, requested_fields=None)
            self.fail("expected ProtectionModelFailed")
        except ProtectionModelFailed as exc:
            # Must be hard fail exception, not a soft return / soft flag
            self.assertIsInstance(exc, Exception)
            self.assertFalse(getattr(exc, "soft", False))
            self.assertTrue(str(exc).startswith("PROTECTION_MODEL_FAILED"))


class TestScenarioC(unittest.TestCase):
    """PASS — adapter-only; existing CRUD unchanged."""

    def test_adapter_only_pass(self):
        before = ExistingSystemCrudBaseline(fingerprint="crud-baseline-v1")
        after = ExistingSystemCrudBaseline(
            fingerprint="crud-baseline-v1", operations_unchanged=True
        )
        verdict = assert_adapter_only(
            before,
            after,
            smartpn_api_added=True,
            existing_system_modified=False,
        )
        self.assertEqual(verdict, ShareVerdict.PASS)

    def test_adapter_only_fail_if_system_modified(self):
        before = ExistingSystemCrudBaseline(fingerprint="crud-baseline-v1")
        after = ExistingSystemCrudBaseline(fingerprint="crud-baseline-v1")
        with self.assertRaises(AssertionError):
            assert_adapter_only(
                before,
                after,
                smartpn_api_added=True,
                existing_system_modified=True,
            )

    def test_adapter_only_fail_if_fingerprint_changes(self):
        before = ExistingSystemCrudBaseline(fingerprint="crud-baseline-v1")
        after = ExistingSystemCrudBaseline(fingerprint="crud-baseline-v2")
        with self.assertRaises(AssertionError):
            assert_adapter_only(
                before,
                after,
                smartpn_api_added=True,
                existing_system_modified=False,
            )


if __name__ == "__main__":
    unittest.main()
