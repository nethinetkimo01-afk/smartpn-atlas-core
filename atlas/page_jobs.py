"""
KEEP page jobs — 15 pages from system-page-keep-map / keep-page-job-plain-detail.

Page job = what the page must do (content/presentation job). Visual redesign is
out of scope for first knife (§6 / §6.1: intent before visual change).
Internal view-id / team codes appear only as cite anchors, never as reader titles.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Tuple


class Coverage(str, Enum):
    """Handover coverage vs Demo/extract (cite #87). Not acceptance PASS."""

    FULL = "齊"  # present
    PARTIAL = "半齊"  # partial
    ABSENT = "無"  # absent


@dataclass(frozen=True)
class PageJob:
    """One KEEP page job carried into the system shell."""

    key: str
    job_plain: str
    coverage: Coverage
    cite: str
    group: str


# 15 pages: journey 5 + boss 1 + menu shell + 4 groups + 4 surface form-names
KEEP_PAGE_JOBS: Tuple[PageJob, ...] = (
    # 2.1 Journey
    PageJob(
        "journey.register",
        "進場與註冊——組織／供應身分能主張進來；席次計價主張可見；不是老闆結果首屏、不是五步填表 wizard",
        Coverage.PARTIAL,
        "KEEP #83 步1 · extract view-company · Brand page-account=DIRTY",
        "journey",
    ),
    PageJob(
        "journey.create_material_id",
        "建立統一料號——交換前先建站得住的料號；退場不歸還；主鈕＝建立／確認料號；＝供應商面職（view-raw／view-secondary），≠客人／Brand 建碼",
        Coverage.FULL,
        "KEEP #83 步2 · Supplier view-raw／view-secondary · role-page-cite-gate",
        "journey",
    ),
    PageJob(
        "journey.permissions",
        "權限與可見——預設不公開；誰能看／誰能換＝選擇性開放；可撤銷；交換存證＝選配且預設關",
        Coverage.FULL,
        "KEEP #83 步3 · view-permission · PRIVATE／OPT-IN",
        "journey",
    ),
    PageJob(
        "journey.find_same",
        "找同／找相似——物性對齊決策：欄位跟內容都一樣＝找同；部分不同＝找相似；禁 invent 分數／權重",
        Coverage.PARTIAL,
        "KEEP #83 步4 · plain-cut #4 · Brand search/compare=DIRTY",
        "journey",
    ),
    PageJob(
        "journey.exchange_request",
        "提出交換請求——發起交換意圖 · 不是成交／下單；未簽署 mapping 不參與交換；收據＝選配開／拒",
        Coverage.PARTIAL,
        "KEEP #83 步5 · view-requests＋permission＋view-mapping",
        "journey",
    ),
    # 2.2 Boss
    PageJob(
        "boss.result",
        "老闆視角／結果畫面——開場先看結果：產品名 SmartPN Atlas；錢語／決策語；四柱結果可切；數字＝展示用 mock",
        Coverage.PARTIAL,
        "KEEP #83 BOSS · view-bi 殼 · form-label=0",
        "boss",
    ),
    # 2.3 Menu IA
    PageJob(
        "menu.shell",
        "頂層功能表殼——結果面開關＋四組（身分／治理／決策／商業價值）；選單用讀者語；menu ≠ 已過關",
        Coverage.PARTIAL,
        "KEEP #83 §1.3 · Supplier Nav／Brand 十頁=DIRTY 地圖",
        "menu",
    ),
    PageJob(
        "menu.identity",
        "身分組——進場與註冊＋建立統一料號＋料號主張可見",
        Coverage.FULL,
        "KEEP #83 組 A · view-company／view-raw／view-secondary",
        "menu",
    ),
    PageJob(
        "menu.governance",
        "治理組——權限與可見＋選擇性開放＋PRIVATE 預設＋Mapping 驗收／對齊簽核",
        Coverage.FULL,
        "KEEP #83 組 B · view-permission／view-mapping",
        "menu",
    ),
    PageJob(
        "menu.decision",
        "決策組——找同／物性對齊／搜尋＋提出交換請求＋交換存證（選配）",
        Coverage.PARTIAL,
        "KEEP #83 組 C · Brand 找同=DIRTY",
        "menu",
    ),
    PageJob(
        "menu.motivation",
        "商業價值組——商業價值／席次怎麼付／賣點錢語；金額與席次真價仍缺",
        Coverage.PARTIAL,
        "KEEP #83 組 D · view-bi＋view-pricing · seats 真價缺",
        "menu",
    ),
    # 2.4 Four surfaces (form-name KEEP · product rows still empty)
    PageJob(
        "surface.device",
        "設備面——形名＝設備；頁職意圖＝建碼／權限／找同／商業價值一瞥；本階段＝瀏覽器 Demo",
        Coverage.PARTIAL,
        "KEEP #83 設備 · 正式宿主空",
        "surface",
    ),
    PageJob(
        "surface.menu",
        "功能表面——形名＝功能表；頁職＝殼＋四組；Demo Nav ≠ 正式選單矩陣",
        Coverage.PARTIAL,
        "KEEP #83 功能表 · menu ≠ PASS",
        "surface",
    ),
    PageJob(
        "surface.button",
        "按鈕面——形名＝按鈕；讀者可見主鈕文案可抄；不是按鈕產品列已寫測過關",
        Coverage.PARTIAL,
        "KEEP #83 按鈕 · 產品列空",
        "surface",
    ),
    PageJob(
        "surface.review",
        "審核面——形名＝審核；頁職＝事件回顧；Mapping 分批簽署有敘事 · 不是審核寫測 PASS",
        Coverage.PARTIAL,
        "KEEP #83 審核 · 寫測列空",
        "surface",
    ),
)


def page_job_count() -> int:
    return len(KEEP_PAGE_JOBS)


def get_page_job(key: str) -> PageJob:
    for job in KEEP_PAGE_JOBS:
        if job.key == key:
            return job
    raise KeyError(f"unknown KEEP page job key: {key}")


def coverage_counts() -> dict:
    """Return {齊, 半齊, 無} counts — must match keep-detail 4/11/0."""
    out = {Coverage.FULL: 0, Coverage.PARTIAL: 0, Coverage.ABSENT: 0}
    for job in KEEP_PAGE_JOBS:
        out[job.coverage] += 1
    return {
        "齊": out[Coverage.FULL],
        "半齊": out[Coverage.PARTIAL],
        "無": out[Coverage.ABSENT],
    }
