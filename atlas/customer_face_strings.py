"""Customer-face shell strings (UX wire · journey next · empty/error).

HARD:
  - Customer face ≠ Supplier gold (view-* not canonical here)
  - Numbers / money language = 【mock】 · no invent formula / endpoint / price / score
  - Install = NO · wire ≠ PASS
  - Empty/error = reader language only · no invent error codes
Cite: customer-ui-ux-wire · KEEP #104 · journey-empty-error-states
"""

from __future__ import annotations

from typing import Tuple

# Entry / surface separation from Supplier Portal
TITLE = "SmartPN Atlas — 客戶面"
SURFACE = "Customer Face"
ENTRY_FILE = "customer/index.html"
SUPPLIER_TITLE = "SmartPN Atlas — Supplier Portal"  # must NOT be customer title

# First viewport · five-piece budget (cite first-viewport wire)
BRAND = "SmartPN Atlas"
HEADLINE = "少摩擦交換，身分對得上，規則說得清"
SUPPORTING = "本屏＝賣點情境 mock · SaaS 形已鎖 · 可跑實例尚未建"
CTA_PRIMARY = "註冊／進場"
CTA_SECONDARY = "看老闆結果"
VISUAL_PLANE_MARK = "dominant-visual-plane"
MOCK_BANNER = "UI＝【mock】· SaaS＝none yet · Install=NO · ≠正式實例"

# Register mock（步 1 · 短進場殼 · 一步一職）
REGISTER_TITLE = "進場與註冊"
REGISTER_JOB = "組織／供應身分能主張進來；席次計價主張可見"
REGISTER_SPEC_GAP = "【規格缺】auth／email／法律／開戶 API · 禁 invent"
REGISTER_SEATS_NOTE = "席次計價主張可見 · 真價＝【規格缺】"

# BOSS 錢語／結果面（結果先開 · 四柱可切 · 金額【mock】）
BOSS_TITLE = "老闆結果"
BOSS_OPENING = "結果先開"
PILLARS: Tuple[str, ...] = (
    "為何換（Motivation）",
    "身分對齊（Identity）",
    "規則清楚（Governance）",
    "怎麼決定（Decision）",
)
MONEY_BLOCKS: Tuple[str, ...] = (
    "交換摩擦成本【mock】",
    "對齊後可決策額【mock】",
    "規則說清節省【mock】",
)
MONEY_VALUES: Tuple[str, ...] = (
    "【mock】$128k",
    "【mock】$420k",
    "【mock】$36k",
)

# 步 3 · 權限／選擇性開放（買家視角 · cite KEEP #104 · permissions wire）
PERMISSIONS_TITLE = "權限與可見"
PERMISSIONS_JOB = "預設不公開；誰能看／誰能換＝選擇性開放；可撤銷"
PERMISSIONS_BUYER_LEAD = "買家視角：你只看被選擇性開放的範圍——其餘預設關閉"
PERMISSIONS_PRIVATE = "預設關閉（PRIVATE）——還沒授權，不能看、也不能換。"
PERMISSIONS_CTA_OPEN = "選擇性開放"
PERMISSIONS_CTA_REVOKE = "撤銷開放"
PERMISSIONS_SPEC_GAP = "【規格缺】完整權限矩陣／角色表 · 禁 invent · 禁假 schema PASS"
PERMISSIONS_RECEIPT = "交換存證＝選配且預設關"

# 步 4 · 找同／找相似（錢／決策語 · 禁 invent 分數）
FINDSAME_TITLE = "找同／找相似"
FINDSAME_JOB = "欄位跟內容都一樣＝找同；部分不同＝找相似"
FINDSAME_MONEY_LEAD = "結果用語偏錢／決策：對得上才能往下談，對不上就先別估成"
FINDSAME_IDENTICAL = "找同＝欄位跟內容都一樣"
FINDSAME_SIMILAR = "找相似＝部分不同 · 仍可決策對齊"
FINDSAME_NO_SCORE = "禁 invent 分數／權重／查詢 API"
FINDSAME_CTA = "找同／物性對齊"
FINDSAME_SPEC_GAP = "【規格缺】Find-Same 產品正名／算法／查詢 API"
FINDSAME_MOCK_DECISION = "對齊後可談額【mock】"
FINDSAME_MOCK_VALUE = "【mock】$210k"

# 空態／錯態（cite journey-empty-error-states · 讀者語 · 禁 invent 錯誤碼）
EMPTY_TITLE = "還沒有搜尋結果"
EMPTY_BODY = "還沒有搜尋結果。沒有可對齊的候選。"
EMPTY_SUPPORT = "空態＝設計示意【mock】· 查詢 I/O／結果列 schema＝【規格缺】"
ERROR_TITLE = "這次開放／分享沒完成"
ERROR_BODY = "這次開放／分享沒完成。"
ERROR_SUPPORT = "錯誤＝讀者語示意【mock】· 錯誤碼／ACL 寫入失敗碼＝【規格缺】· 禁 invent"

# Forbidden as customer canonical (role-page-cite-gate)
FORBIDDEN_SUPPLIER_CANONICAL: Tuple[str, ...] = (
    'id="view-raw"',
    'id="view-secondary"',
    'id="view-company"',
    'id="view-pricing"',
    'id="view-permission"',
    "SPA-MAT-",
    "SPA-COMP-XXXX",
    "function regenSpn",
)

FIRST_VIEWPORT_CELLS: Tuple[str, ...] = (
    TITLE,
    BRAND,
    HEADLINE,
    SUPPORTING,
    CTA_PRIMARY,
    CTA_SECONDARY,
    VISUAL_PLANE_MARK,
    MOCK_BANNER,
)

BOSS_CELLS: Tuple[str, ...] = (
    BOSS_TITLE,
    BOSS_OPENING,
    *PILLARS,
    *MONEY_BLOCKS,
    *MONEY_VALUES,
)

REGISTER_CELLS: Tuple[str, ...] = (
    REGISTER_TITLE,
    REGISTER_JOB,
    REGISTER_SPEC_GAP,
    REGISTER_SEATS_NOTE,
)

PERMISSIONS_CELLS: Tuple[str, ...] = (
    PERMISSIONS_TITLE,
    PERMISSIONS_JOB,
    PERMISSIONS_BUYER_LEAD,
    PERMISSIONS_PRIVATE,
    PERMISSIONS_CTA_OPEN,
    PERMISSIONS_CTA_REVOKE,
    PERMISSIONS_SPEC_GAP,
    PERMISSIONS_RECEIPT,
)

FINDSAME_CELLS: Tuple[str, ...] = (
    FINDSAME_TITLE,
    FINDSAME_JOB,
    FINDSAME_MONEY_LEAD,
    FINDSAME_IDENTICAL,
    FINDSAME_SIMILAR,
    FINDSAME_NO_SCORE,
    FINDSAME_CTA,
    FINDSAME_SPEC_GAP,
    FINDSAME_MOCK_DECISION,
    FINDSAME_MOCK_VALUE,
)

EMPTY_CELLS: Tuple[str, ...] = (
    EMPTY_TITLE,
    EMPTY_BODY,
    EMPTY_SUPPORT,
)

ERROR_CELLS: Tuple[str, ...] = (
    ERROR_TITLE,
    ERROR_BODY,
    ERROR_SUPPORT,
)


def all_customer_cells() -> Tuple[str, ...]:
    return (
        *FIRST_VIEWPORT_CELLS,
        *REGISTER_CELLS,
        *BOSS_CELLS,
        *PERMISSIONS_CELLS,
        *FINDSAME_CELLS,
        *EMPTY_CELLS,
        *ERROR_CELLS,
    )
