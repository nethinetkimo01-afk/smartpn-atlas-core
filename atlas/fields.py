"""
37 Demo UI form-labels — L3 cite from Supplier Demo (fileId 1Q_PXU…).

Demo UI labels ≠ native schema. No invented 38th field. No I/O formulas.
Source: SmartPN Atlas spec-book §B · hub-owned CLEAN(L3 from Demo).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class FormLabel:
    """One Demo form-label with source cite only (not a formal schema field)."""

    index: int
    label: str
    view_id: str
    section: str
    source_file_id: str = "1Q_PXUOl1ElvPF7cx11QSnqH7VT8s9VpS"


# Corrections locked in spec-book §B:
#   #12 = Customs (≠ Financial)
#   #33–37 = view-requests; body has no section name
DEMO_FORM_LABELS: Tuple[FormLabel, ...] = (
    FormLabel(1, "公司名稱 (中)", "view-company", "基本資料 Basic Information"),
    FormLabel(2, "Company Name (EN)", "view-company", "基本資料 Basic Information"),
    FormLabel(3, "國家 Country", "view-company", "基本資料 Basic Information"),
    FormLabel(4, "DUNS", "view-company", "基本資料 Basic Information"),
    FormLabel(5, "地址 Address", "view-company", "基本資料 Basic Information"),
    FormLabel(6, "簡介 Description", "view-company", "基本資料 Basic Information"),
    FormLabel(7, "銀行名稱 Bank Name", "view-company", "財務資料夾 Financial"),
    FormLabel(8, "銀行帳號 Account No.", "view-company", "財務資料夾 Financial"),
    FormLabel(9, "Swift Code / BIC", "view-company", "財務資料夾 Financial"),
    FormLabel(10, "收款幣別 Currency", "view-company", "財務資料夾 Financial"),
    FormLabel(11, "發票抬頭 Invoice Title", "view-company", "財務資料夾 Financial"),
    FormLabel(12, "稅號 / VAT No.", "view-company", "關務資料夾 Customs"),
    FormLabel(13, "主要輸出 HS Code", "view-company", "關務資料夾 Customs"),
    FormLabel(14, "原產地 Country of Origin", "view-company", "關務資料夾 Customs"),
    FormLabel(15, "EORI Number", "view-company", "關務資料夾 Customs"),
    FormLabel(16, "GS1 Code（選填）", "view-raw", "料號 Part Numbers"),
    FormLabel(17, "SmartPN Code（自動產生）", "view-raw", "料號 Part Numbers"),
    FormLabel(18, "產品名稱 Name", "view-raw", "產品主體"),
    FormLabel(19, "分類 Category", "view-raw", "產品主體"),
    FormLabel(20, "成分 Composition", "view-raw", "產品主體"),
    FormLabel(21, "版本 Version", "view-raw", "產品主體"),
    FormLabel(22, "Input 材料（從現有 Product 選）", "view-secondary", "加工設定"),
    FormLabel(23, "加工方式 Process", "view-secondary", "加工設定"),
    FormLabel(24, "比例 Ratio", "view-secondary", "加工設定"),
    FormLabel(25, "Output 材料名稱", "view-secondary", "加工設定"),
    FormLabel(26, "新 SmartPN Code（自動）", "view-secondary", "加工設定"),
    FormLabel(27, "Lead Time (days)", "view-secondary", "加工設定"),
    FormLabel(28, "報價材料 (Product)", "view-pricing", "新增報價單"),
    FormLabel(29, "Option", "view-pricing", "新增報價單"),
    FormLabel(30, "報價單價 (USD / m)", "view-pricing", "新增報價單"),
    FormLabel(31, "有效期限", "view-pricing", "新增報價單"),
    FormLabel(32, "授權帳號（公司 · 單位 · 帳號）", "view-pricing", "新增報價單"),
    FormLabel(33, "顏色 Color", "view-requests", "（本體無區塊名）"),
    FormLabel(34, "幅寬 Width", "view-requests", "（本體無區塊名）"),
    FormLabel(35, "重量 Weight", "view-requests", "（本體無區塊名）"),
    FormLabel(36, "單價 Price", "view-requests", "（本體無區塊名）"),
    FormLabel(37, "LT (days)", "view-requests", "（本體無區塊名）"),
)


def field_count() -> int:
    return len(DEMO_FORM_LABELS)


def labels_by_view(view_id: str) -> Tuple[FormLabel, ...]:
    return tuple(f for f in DEMO_FORM_LABELS if f.view_id == view_id)


def label_at(index: int) -> FormLabel:
    if index < 1 or index > len(DEMO_FORM_LABELS):
        raise IndexError(f"form-label index out of range: {index}")
    return DEMO_FORM_LABELS[index - 1]
