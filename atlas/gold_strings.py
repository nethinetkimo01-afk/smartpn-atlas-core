"""Supplier CLEAN gold cells (Drive #85) for §6.2 string equality.

Cite only — no invented endpoints / formulas / I/O.
Claude dump = raw evidence only · ≠ 規格正本.
"""

from __future__ import annotations

from typing import Dict, Tuple

# Title / Nav (Drive #85 §2)
TITLE = "SmartPN Atlas — Supplier Portal"
NAV: Tuple[str, ...] = (
    "公司建立",
    "原物料",
    "二次加工",
    "權限管理",
    "單價管理",
    "Mapping 驗收",
    "經營儀表板",
    "Requests",
)

# view-company · Drive #85 §2.1 · KEEP #104 步1 進場與註冊（供應商面）
COMPANY: Tuple[str, ...] = (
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
    "移除",
    "新增子公司",
    "儲存",
    "取消",
)

# view-pricing · Drive #85 §2.5 · 單價／報價（供應商面）
PRICING: Tuple[str, ...] = (
    "報價單建立 · 授權帳號查看 · 有效期",
    "Product",
    "Product + Option",
    "Product + Option + 備註",
    "報價材料 (Product)",
    "Option",
    "報價單價 (USD / m)",
    "有效期限",
    "授權帳號（公司 · 單位 · 帳號）",
    "本期範圍：報價記錄交換；最終成交單價暫不記錄。",
    "建立報價單",
)

# view-raw / view-secondary — create-id (already aligned; regression only)
CREATE_RAW: Tuple[str, ...] = (
    "GS1 Code（選填）",
    "SmartPN Code（自動產生）",
    "產品名稱 Name",
    "分類 Category",
    "成分 Composition",
    "版本 Version",
    "重新產生",
    "儲存 — 設定權限",
    "function regenSpn",
    "SPA-MAT-",
    "SPN_CHARS='23456789ABCDFGHJKLMNPQRSTUVWXYZ'",
)
CREATE_SECONDARY: Tuple[str, ...] = (
    "Input 材料（從現有 Product 選）",
    "加工方式 Process",
    "比例 Ratio",
    "Output 材料名稱",
    "新 SmartPN Code（自動）",
    "Lead Time (days)",
    "SPA-COMP-XXXX",
    "二次加工 SmartPN Code 格式",
)

# view-permission · Drive #85 §2.4
PERMISSION: Tuple[str, ...] = (
    "所有新材料預設",
    "PRIVATE",
    "資料夾 → 勾選欄位 → 授權給（公司 · 單位 · 帳號）",
    "授權以「資料夾」為單位，授權對象 = 公司 + 單位 + 個人帳號。",
    "新增欄位資料夾",
    "交換存證（選配）",
    "僅記錄交易事件（誰、何時、哪批授權），",
    "不儲存交換內容",
    "永不進入可搜尋資料庫",
    "啟用交換存證",
    "＋ 授權新帳號",
    "Revoke",
)

# 找同／找相似 · KEEP #104 步4 · plain-cut（≠ Brand DIRTY 算法）
FIND_SAME: Tuple[str, ...] = (
    "找同／找相似",
    "欄位跟內容都一樣＝找同",
    "部分不同＝找相似",
    "禁 invent 分數／權重",
    "identical",
    "similar",
    "unrelated",
    "no_score",
    "產品名稱 Name",
    "分類 Category",
    "成分 Composition",
    "版本 Version",
    "顏色 Color",
    "幅寬 Width",
    "重量 Weight",
)

# view-requests · Drive #85 §2.8 · 交換
EXCHANGE: Tuple[str, ...] = (
    "顏色 Color",
    "幅寬 Width",
    "重量 Weight",
    "單價 Price",
    "LT (days)",
    "Send",
    "Revoke",
    "＋ 授權新帳號",
    "未簽署",
    "不參與任何交換",
)

# view-mapping · Drive #85 §2.6
MAPPING: Tuple[str, ...] = (
    "分批 mapping → 擁有者端測試核對 → 簽署啟用。未簽署批次不參與任何交換。",
    "分批進行（財務 → 關務 → 物性…），一次全量 mapping 錯誤率高。驗收簽署為啟用前強制步驟；簽署後資料正確性責任歸提供方（食品成分表原則）。",
    "Batch 1 · 財務",
    "Batch 2 · 關務",
    "Batch 3 · 物性",
    "未簽署啟用的 mapping 批次",
    "不上線、不參與任何交換",
    "簽署＝資料正確性責任移轉給提供方。",
    "查看簽署",
    "送驗收",
    "編輯 mapping",
)

# view-bi · Drive #85 §2.7 · form-label=0 · labels only（數字＝【mock】）
BOSS: Tuple[str, ...] = (
    "① 總營業額",
    "② 產品銷售佔比",
    "③ 各公司營收佔比",
    "⑤ 現金流明細（含入帳預計日）",
    "⑥ 應收帳款帳齡",
    "⑦ 客戶集中度（前三大）",
    "⑧ 報價成交率",
)

PAGE_GOLD: Dict[str, Tuple[str, ...]] = {
    "company": COMPANY,
    "pricing": PRICING,
    "create_raw": CREATE_RAW,
    "create_secondary": CREATE_SECONDARY,
    "permission": PERMISSION,
    "find_same": FIND_SAME,
    "exchange": EXCHANGE,
    "mapping": MAPPING,
    "boss": BOSS,
}


def all_gold_cells() -> Tuple[str, ...]:
    cells: list[str] = [TITLE, *NAV]
    for group in PAGE_GOLD.values():
        cells.extend(group)
    return tuple(cells)
