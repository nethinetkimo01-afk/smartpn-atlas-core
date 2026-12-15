"""K2 · Composite pricing / LT / Requests — locked rules (cite pricing-lt-locked)."""

import unittest
from typing import Optional

from atlas.composite_pricing import (
    ComponentKind,
    CompositeMaterial,
    FinishedProductIdentity,
    SupplierOriginalRecord,
    build_composite,
    carry_actual_into_requests,
)


def _raw(price: float, lt: float, key: str = "raw-100mm") -> SupplierOriginalRecord:
    return SupplierOriginalRecord(
        record_key=key,
        kind=ComponentKind.RAW_MATERIAL,
        name="100mm raw",
        original_unit_price=price,
        lt_days=lt,
    )


def _proc(
    name: str, price: float, lt: float, key: Optional[str] = None
) -> SupplierOriginalRecord:
    return SupplierOriginalRecord(
        record_key=key or f"proc-{name}",
        kind=ComponentKind.PROCESSING,
        name=name,
        original_unit_price=price,  # 加工單價＝加工原檔價
        lt_days=lt,
    )


class TestFinishedProductIdentity(unittest.TestCase):
    def test_one_part_name_spec(self):
        ident = FinishedProductIdentity(
            part_number="SPA-COMP-V9K4",
            name="Glued cut sheet",
            spec="100mm→0.1→glue→cut",
        )
        self.assertEqual(ident.part_number, "SPA-COMP-V9K4")
        self.assertTrue(ident.name)
        self.assertTrue(ident.spec)


class TestComputedUnitPrice(unittest.TestCase):
    """計算單價 = sum(物料原單價×Ratio + 各加工原檔單價×Ratio) · 不可改."""

    def test_sum_material_and_processing_times_ratio(self):
        # Example shape: 100mm → Ratio 0.1 → 上膠 → 裁
        product = build_composite(
            FinishedProductIdentity("PN-1", "Out", "spec"),
            ratio=0.1,
            components=[
                _raw(price=100.0, lt=5),
                _proc("上膠", price=20.0, lt=3),
                _proc("裁", price=10.0, lt=7),
            ],
        )
        # 100×0.1 + 20×0.1 + 10×0.1 = 13.0
        self.assertAlmostEqual(product.computed_unit_price, 13.0)
        self.assertFalse(product.computed_unit_price_editable)

    def test_processing_price_is_original_file_price(self):
        proc = _proc("上膠", price=20.0, lt=3)
        self.assertEqual(proc.kind, ComponentKind.PROCESSING)
        self.assertEqual(proc.original_unit_price, 20.0)

    def test_computed_price_not_editable(self):
        product = build_composite(
            FinishedProductIdentity("PN-1", "Out", "spec"),
            ratio=0.1,
            components=[_raw(50.0, 2)],
        )
        with self.assertRaises(PermissionError):
            product.try_set_computed_unit_price(999.0)
        self.assertAlmostEqual(product.computed_unit_price, 5.0)


class TestActualUnitPrice(unittest.TestCase):
    """實際單價 default＝計算 · 可改 · 對外用；改後上面列不重算."""

    def test_default_equals_computed(self):
        product = build_composite(
            FinishedProductIdentity("PN-1", "Out", "spec"),
            ratio=0.1,
            components=[_raw(100.0, 5), _proc("上膠", 20.0, 3)],
        )
        self.assertAlmostEqual(product.actual_unit_price, product.computed_unit_price)
        self.assertTrue(product.actual_unit_price_editable)
        self.assertEqual(product.external_unit_price(), product.actual_unit_price)

    def test_manual_change_does_not_recalc_breakdown(self):
        product = build_composite(
            FinishedProductIdentity("PN-1", "Out", "spec"),
            ratio=0.1,
            components=[_raw(100.0, 5), _proc("上膠", 20.0, 3)],
        )
        before_lines = product.breakdown()
        before_computed = product.computed_unit_price
        product.set_actual_unit_price(99.0)
        self.assertAlmostEqual(product.actual_unit_price, 99.0)
        self.assertAlmostEqual(product.computed_unit_price, before_computed)
        self.assertEqual(product.breakdown(), before_lines)
        for line in product.breakdown():
            self.assertFalse(line.editable)

    def test_composition_change_after_override_keeps_actual(self):
        product = build_composite(
            FinishedProductIdentity("PN-1", "Out", "spec"),
            ratio=0.1,
            components=[_raw(100.0, 5)],
        )
        product.set_actual_unit_price(8.0)
        product.set_ratio(0.2)  # 計算 becomes 20; 實際 stays 8
        self.assertAlmostEqual(product.computed_unit_price, 20.0)
        self.assertAlmostEqual(product.actual_unit_price, 8.0)


class TestLeadTime(unittest.TestCase):
    """計算 LT＝max(component LTs) 不可改；實際 LT default＝計算 可改."""

    def test_computed_lt_is_max(self):
        product = build_composite(
            FinishedProductIdentity("PN-1", "Out", "spec"),
            ratio=0.1,
            components=[
                _raw(100.0, lt=5),
                _proc("上膠", 20.0, lt=3),
                _proc("裁", 10.0, lt=12),
            ],
        )
        self.assertAlmostEqual(product.computed_lt, 12.0)
        self.assertFalse(product.computed_lt_editable)
        self.assertAlmostEqual(product.actual_lt, 12.0)
        self.assertTrue(product.actual_lt_editable)

    def test_computed_lt_not_editable(self):
        product = build_composite(
            FinishedProductIdentity("PN-1", "Out", "spec"),
            ratio=1.0,
            components=[_raw(1.0, 4)],
        )
        with self.assertRaises(PermissionError):
            product.try_set_computed_lt(1.0)

    def test_actual_lt_manual(self):
        product = build_composite(
            FinishedProductIdentity("PN-1", "Out", "spec"),
            ratio=1.0,
            components=[_raw(1.0, 4), _proc("裁", 1.0, 9)],
        )
        product.set_actual_lt(15.0)
        self.assertAlmostEqual(product.actual_lt, 15.0)
        self.assertAlmostEqual(product.computed_lt, 9.0)
        self.assertEqual(product.external_lt(), 15.0)


class TestRequestsCarry(unittest.TestCase):
    """Requests 單價／LT＝成品實際帶入、不可改."""

    def test_carry_actual_not_computed_when_overridden(self):
        product = build_composite(
            FinishedProductIdentity("PN-9", "Out", "spec"),
            ratio=0.1,
            components=[_raw(100.0, 5), _proc("裁", 10.0, 8)],
        )
        product.set_actual_unit_price(50.0)
        product.set_actual_lt(20.0)
        carry = carry_actual_into_requests(product)
        self.assertAlmostEqual(carry.unit_price, 50.0)
        self.assertAlmostEqual(carry.lt_days, 20.0)
        self.assertFalse(carry.editable)
        self.assertEqual(carry.source_part_number, "PN-9")

    def test_carry_defaults_when_not_overridden(self):
        product = build_composite(
            FinishedProductIdentity("PN-2", "Out", "spec"),
            ratio=0.1,
            components=[_raw(100.0, 5), _proc("裁", 10.0, 8)],
        )
        carry = carry_actual_into_requests(product)
        self.assertAlmostEqual(carry.unit_price, product.computed_unit_price)
        self.assertAlmostEqual(carry.lt_days, product.computed_lt)
        self.assertFalse(carry.editable)


class TestSupplierOriginalPick(unittest.TestCase):
    def test_components_from_supplier_originals_only(self):
        raw = _raw(100.0, 5)
        glue = _proc("上膠", 20.0, 3)
        self.assertIn("Supplier 原檔", raw.source_cite)
        product = CompositeMaterial(
            identity=FinishedProductIdentity("PN-1", "Out", "spec"),
            ratio=0.1,
        )
        product.set_components([raw, glue])
        self.assertEqual(len(product.components), 2)
        self.assertEqual(product.components[0].kind, ComponentKind.RAW_MATERIAL)
        self.assertEqual(product.components[1].kind, ComponentKind.PROCESSING)


if __name__ == "__main__":
    unittest.main()
