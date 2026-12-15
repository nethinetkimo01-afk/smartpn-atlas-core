"""Customer-face shell strings (UX wire · journey · exchange/mapping · empty/error).

HARD:
  - Customer face ≠ Supplier gold (view-* not canonical here)
  - Numbers / money language = 【mock】 · no invent formula / endpoint / price / score
  - Install = NO · wire ≠ PASS
  - Empty/error = reader language only · no invent error codes
  - Exchange ≠ transaction · receipt OPT-IN · unsigned mapping = no exchange
Cite: customer-ui-ux-wire · KEEP #104 · exchange-step · mapping-signoff · exchange-receipt-optin · journey-empty-error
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
# First viewport deepen · Motivation stage＋Register path clarity（≠ second headline／≠ wizard）
FACE_STAGE = "賣點 · 為何換 · 【mock】"
CTA_PATH_HINT = "主路徑＝進場與註冊 · 不是五步填表開場"
FACE_PLANE_ALIGN = "plane-align"
FACE_SPEC_GAP_ASSET = "【規格缺】定稿 Brand 視覺資產"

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

# 步 5 · 提出交換請求（cite exchange-step · receipt OPT-IN · KEEP #104）
EXCHANGE_TITLE = "提出交換請求"
EXCHANGE_JOB = "發起交換意圖 · 不是成交／下單；未簽署 mapping 不參與交換；收據＝選配"
EXCHANGE_LEAD = "物性對得上才談換 · 提出請求≠成交 · 收據＝OPT-IN · 私有交易不中樞"
EXCHANGE_CTA = "提出交換請求"
EXCHANGE_NO_TX = "這不是成交／下單。"
EXCHANGE_GATE_UNSIGNED = "未簽署 mapping 不參與交換"
EXCHANGE_RECEIPT_OFF = "交換收據預設關——還沒選配存證。"
EXCHANGE_RECEIPT_OPTIN = "交換存證＝選配且預設關 · 只記事件（誰／何時／哪批授權）· 不存交換內容"
EXCHANGE_SPEC_GAP = "【規格缺】協議／API／握手／收據 schema · 禁 invent endpoint"
EXCHANGE_API_NOTE = "交換架構 API 可行性＝unverified（風險註 only）"

# Mapping 簽署狀態簡殼（cite mapping-signoff D4 · 少鈕 · 讀者語）
MAPPING_TITLE = "Mapping 簽署狀態"
MAPPING_JOB = "Owner 對增量 mapping 簽核 · 非統一價 · 非交易"
MAPPING_LEAD = "簽核＝Owner 對增量對齊負責 · 未簽就不能換"
MAPPING_STATUS_UNSIGNED = "簽署狀態【mock】：尚未簽署"
MAPPING_STATUS_HINT = "未簽署＝不能參與交換"
MAPPING_INCREMENTAL = "Mapping＝增量 · 不假装一次補完原生 schema"
MAPPING_NO_VERIFIED = "禁假 Verified／假整包審核 PASS"
MAPPING_SPEC_GAP = "【規格缺】簽核寫測／誰可按／通過句 · 禁 invent 欄表"
MAPPING_CTA_BACK = "回提出交換請求"

# 空態／錯態（cite journey-empty-error-states · 讀者語 · 禁 invent 錯誤碼）
EMPTY_TITLE = "還沒有搜尋結果"
EMPTY_BODY = "還沒有搜尋結果。沒有可對齊的候選。"
EMPTY_SUPPORT = "空態＝設計示意【mock】· 查詢 I/O／結果列 schema＝【規格缺】"
ERROR_TITLE = "這次開放／分享沒完成"
ERROR_BODY = "這次開放／分享沒完成。"
ERROR_SUPPORT = "錯誤＝讀者語示意【mock】· 錯誤碼／ACL 寫入失敗碼＝【規格缺】· 禁 invent"

# 交換空／錯態（複用 empty／error 模式 · cite empty-error 步 5）
EXCHANGE_EMPTY_TITLE = "還沒有交換請求"
EXCHANGE_EMPTY_BODY = "還沒有交換請求。交換收據預設關——還沒選配存證。"
EXCHANGE_EMPTY_SUPPORT = "空態＝設計示意【mock】· 請求／收據 schema＝【規格缺】"
EXCHANGE_ERROR_TITLE = "這次交換沒完成"
EXCHANGE_ERROR_BODY = "這次交換沒完成。存證沒記下（若已選配）。"
EXCHANGE_ERROR_SUPPORT = "錯誤＝讀者語示意【mock】· 錯誤碼／endpoint＝【規格缺】· 禁 invent"
EXCHANGE_DENIED = "你還沒被授權交換。收據沒開 OPT-IN——不會記事件。這不是成交／下單。"

# Intentional motion layers（客戶面動效 · 禁彈跳／紫 glow · ≠ 供應商金樣）
MOTION_LAYERS_MARK = 'data-motion-layers="enter-fade,cta-touch,screen-in"'
MOTION_ENTER_FADE = "@keyframes enter-fade"
MOTION_SCREEN_IN = "@keyframes screen-in"
MOTION_CTA_TOUCH = "data-motion-layer=\"cta-touch\""
MOTION_REDUCED = "prefers-reduced-motion"
MOTION_IS_ENTERING = "is-entering"
MOTION_CTA_PRESS = "scale(.985)"

MOTION_CELLS: Tuple[str, ...] = (
    MOTION_LAYERS_MARK,
    MOTION_ENTER_FADE,
    MOTION_SCREEN_IN,
    MOTION_CTA_TOUCH,
    MOTION_REDUCED,
    MOTION_IS_ENTERING,
    MOTION_CTA_PRESS,
)

# Forbidden as customer canonical (role-page-cite-gate)
FORBIDDEN_SUPPLIER_CANONICAL: Tuple[str, ...] = (
    'id="view-raw"',
    'id="view-secondary"',
    'id="view-company"',
    'id="view-pricing"',
    'id="view-permission"',
    'id="view-mapping"',
    'id="view-requests"',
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
    FACE_STAGE,
    CTA_PATH_HINT,
    FACE_PLANE_ALIGN,
    FACE_SPEC_GAP_ASSET,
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

EXCHANGE_CELLS: Tuple[str, ...] = (
    EXCHANGE_TITLE,
    EXCHANGE_JOB,
    EXCHANGE_LEAD,
    EXCHANGE_CTA,
    EXCHANGE_NO_TX,
    EXCHANGE_GATE_UNSIGNED,
    EXCHANGE_RECEIPT_OFF,
    EXCHANGE_RECEIPT_OPTIN,
    EXCHANGE_SPEC_GAP,
    EXCHANGE_API_NOTE,
)

MAPPING_CELLS: Tuple[str, ...] = (
    MAPPING_TITLE,
    MAPPING_JOB,
    MAPPING_LEAD,
    MAPPING_STATUS_UNSIGNED,
    MAPPING_STATUS_HINT,
    MAPPING_INCREMENTAL,
    MAPPING_NO_VERIFIED,
    MAPPING_SPEC_GAP,
    MAPPING_CTA_BACK,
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

EXCHANGE_EMPTY_CELLS: Tuple[str, ...] = (
    EXCHANGE_EMPTY_TITLE,
    EXCHANGE_EMPTY_BODY,
    EXCHANGE_EMPTY_SUPPORT,
)

EXCHANGE_ERROR_CELLS: Tuple[str, ...] = (
    EXCHANGE_ERROR_TITLE,
    EXCHANGE_ERROR_BODY,
    EXCHANGE_ERROR_SUPPORT,
    EXCHANGE_DENIED,
)


def all_customer_cells() -> Tuple[str, ...]:
    return (
        *FIRST_VIEWPORT_CELLS,
        *REGISTER_CELLS,
        *BOSS_CELLS,
        *PERMISSIONS_CELLS,
        *FINDSAME_CELLS,
        *EXCHANGE_CELLS,
        *MAPPING_CELLS,
        *EMPTY_CELLS,
        *ERROR_CELLS,
        *EXCHANGE_EMPTY_CELLS,
        *EXCHANGE_ERROR_CELLS,
        *MOTION_CELLS,
    )
