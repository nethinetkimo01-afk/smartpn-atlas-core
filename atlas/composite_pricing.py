"""
K2 · Composite material pricing / LT / Requests (locked product rules).

Cite (do not invent):
  - store docs/smartpn-atlas-composite-pricing-lt-locked-20261215.md
  - spec-book §B 組合物料 · 單價／LT／Requests
  - workability K2

Locked:
  - Finished product = one part number + name + spec
  - Composition = pick raw from Supplier originals + Ratio (handfill)
    + pick processing steps from Supplier originals
  - 計算單價 = sum(物料原單價×Ratio + 各加工原檔單價×Ratio) · NOT editable
  - 實際單價 default = 計算單價 · editable · used externally;
    after manual change, breakdown does NOT recalculate
  - 計算 LT = max(component LTs) · NOT editable
  - 實際 LT default = 計算 LT · editable
  - Requests carry 實際單價 + 實際 LT · NOT editable
  - Processing unit price = processing item's original file price

Page roles (KEEP): Supplier view-secondary / view-pricing / view-requests.
No HTTP endpoint / port / URL invent. No I/O Excel. Install=NO.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Sequence, Tuple


class ComponentKind(str, Enum):
    RAW_MATERIAL = "raw_material"
    PROCESSING = "processing"


@dataclass(frozen=True)
class SupplierOriginalRecord:
    """
    One Supplier-owned original record (原檔) selectable into a composition.

    Narrative stand-in only — not a formal API / schema name.
    """

    record_key: str
    kind: ComponentKind
    name: str
    original_unit_price: float
    lt_days: float
    source_cite: str = "Supplier 原檔選 · pricing-lt-locked / spec-book §B"


@dataclass(frozen=True)
class FinishedProductIdentity:
    """成品＝一料號／料名／規格 (locked)."""

    part_number: str
    name: str
    spec: str


@dataclass(frozen=True)
class BreakdownLine:
    """One 原單價×Ratio (or 加工原檔價×Ratio) row — computed only."""

    record_key: str
    kind: ComponentKind
    name: str
    original_unit_price: float
    ratio: float
    line_amount: float
    lt_days: float
    editable: bool = False


@dataclass
class CompositeMaterial:
    """
    Composite finished product with computed / actual price + LT.

    Role-page cite: Supplier view-secondary (composition) ·
    view-pricing (對外實際單價) · view-requests (帶入實際值).
    """

    identity: FinishedProductIdentity
    ratio: float  # Ratio 手填 — semantics of "永遠寬比?" still 【未鎖】P1
    components: List[SupplierOriginalRecord] = field(default_factory=list)
    # Computed (不可改)
    computed_unit_price: float = 0.0
    computed_lt: float = 0.0
    # Actual (默認＝計算 · 可改 · 對外用)
    actual_unit_price: float = 0.0
    actual_lt: float = 0.0
    actual_unit_price_overridden: bool = False
    actual_lt_overridden: bool = False
    _breakdown: Tuple[BreakdownLine, ...] = field(default_factory=tuple, repr=False)

    # --- editability locks (product rules) ---
    @property
    def computed_unit_price_editable(self) -> bool:
        return False

    @property
    def computed_lt_editable(self) -> bool:
        return False

    @property
    def actual_unit_price_editable(self) -> bool:
        return True

    @property
    def actual_lt_editable(self) -> bool:
        return True

    def set_ratio(self, ratio: float) -> None:
        """Ratio 手填. Does not invent Ratio＝永遠寬比 (P1 still open)."""
        self.ratio = ratio
        self.recalculate()

    def set_components(self, components: Sequence[SupplierOriginalRecord]) -> None:
        """Replace composition picks from Supplier originals."""
        self._validate_components(components)
        self.components = list(components)
        self.recalculate()

    def add_component(self, record: SupplierOriginalRecord) -> None:
        self._validate_components([*self.components, record])
        self.components.append(record)
        self.recalculate()

    @staticmethod
    def _validate_components(components: Sequence[SupplierOriginalRecord]) -> None:
        for c in components:
            if c.kind == ComponentKind.PROCESSING:
                # 加工單價＝加工原檔價 (locked) — must come from original record
                if c.original_unit_price is None:
                    raise ValueError(
                        "processing unit price must be processing original file price"
                    )

    def recalculate(self) -> None:
        """
        Recompute 計算單價 / 計算 LT from composition + Ratio.

        After manual 實際單價／實際 LT change, breakdown is never rewritten
        from the actual values (改後上面列不重算). Composition changes still
        refresh 計算* only; overridden 實際* stay put.
        """
        lines: List[BreakdownLine] = []
        total = 0.0
        lts: List[float] = []
        for c in self.components:
            # 物料原單價×Ratio · 各加工原檔單價×Ratio
            line_amount = c.original_unit_price * self.ratio
            total += line_amount
            lts.append(c.lt_days)
            lines.append(
                BreakdownLine(
                    record_key=c.record_key,
                    kind=c.kind,
                    name=c.name,
                    original_unit_price=c.original_unit_price,
                    ratio=self.ratio,
                    line_amount=line_amount,
                    lt_days=c.lt_days,
                    editable=False,
                )
            )
        self._breakdown = tuple(lines)
        self.computed_unit_price = total
        # 計算 LT＝組合內最長 (max component LTs)
        self.computed_lt = max(lts) if lts else 0.0

        if not self.actual_unit_price_overridden:
            self.actual_unit_price = self.computed_unit_price
        if not self.actual_lt_overridden:
            self.actual_lt = self.computed_lt

    def breakdown(self) -> Tuple[BreakdownLine, ...]:
        """Above-row breakdown · always from originals×Ratio · not editable."""
        return self._breakdown

    def set_actual_unit_price(self, value: float) -> None:
        """實際單價可改；改後上面列不重算；對外用實際單價."""
        self.actual_unit_price = value
        self.actual_unit_price_overridden = True
        # Explicit: do not touch computed / breakdown from this write.

    def set_actual_lt(self, value: float) -> None:
        """實際 LT 可改；計算 LT 不動."""
        self.actual_lt = value
        self.actual_lt_overridden = True

    def try_set_computed_unit_price(self, value: float) -> None:
        raise PermissionError("計算單價不可改 (locked · pricing-lt-locked)")

    def try_set_computed_lt(self, value: float) -> None:
        raise PermissionError("計算 LT 不可改 (locked · pricing-lt-locked)")

    def external_unit_price(self) -> float:
        """對外用實際單價."""
        return self.actual_unit_price

    def external_lt(self) -> float:
        """對外用實際 LT."""
        return self.actual_lt


@dataclass(frozen=True)
class RequestPriceLtCarry:
    """
    Requests 單價／LT＝成品實際值帶入、不可改 (locked).

    Demo labels #36 單價 Price · #37 LT (days) on view-requests — carry only;
    I/O contract still 【規格缺】P3/P4 · no fake fill.
    """

    unit_price: float
    lt_days: float
    source_part_number: str
    editable: bool = False
    cite: str = (
        "Requests＝成品實際帶入不可改 · pricing-lt-locked · "
        "view-requests #36/#37"
    )


def carry_actual_into_requests(product: CompositeMaterial) -> RequestPriceLtCarry:
    """Build Requests carry from finished-product 實際單價／實際 LT."""
    return RequestPriceLtCarry(
        unit_price=product.actual_unit_price,
        lt_days=product.actual_lt,
        source_part_number=product.identity.part_number,
        editable=False,
    )


def build_composite(
    identity: FinishedProductIdentity,
    ratio: float,
    components: Sequence[SupplierOriginalRecord],
) -> CompositeMaterial:
    """Factory: finished identity + Ratio + Supplier originals → computed defaults."""
    product = CompositeMaterial(identity=identity, ratio=ratio)
    product.set_components(components)
    return product
