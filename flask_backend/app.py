from flask import Flask, request, jsonify, send_from_directory, session, redirect
from flask_cors import CORS
import database as db
import release_gate
import db_identity as _dbid
import os
import sqlite3
import tempfile
import threading
import json as _json
import subprocess
import sys

try:
    from analyze_ds04 import analyze as _ds04_analyze
    HAS_DS04 = True
except ImportError:
    HAS_DS04 = False

try:
    from analyze_ds05 import analyze as _ds05_analyze
    HAS_DS05 = True
except ImportError:
    HAS_DS05 = False

try:
    from analyze_gongcai import analyze as _gongcai_analyze
    HAS_GONGCAI = True
except ImportError:
    HAS_GONGCAI = False

try:
    import openpyxl
    HAS_XLSX = True
except ImportError:
    HAS_XLSX = False

# ── Excel column maps ────────────────────────────────────────────────────────

DS02_COL_MAP = {
    'article #':'art','article#':'art','article no':'art','article number':'art',
    'art':'art','art #':'art',
    'model #':'model_no','model#':'model_no','model no':'model_no','model name':'model_name',
    'silhouette number':'silhouette_no','silhouette no':'silhouette_no','sil. no':'silhouette_no',
    'factory':'factory','season':'season','category':'category',
    'lc total':'lc_total','lc_total':'lc_total',
    'lc ctb':'lc_ctb','lc_ctb':'lc_ctb','ctb':'lc_ctb',
    'cutting':'lc_cutting','lc cutting':'lc_cutting','lc_cutting':'lc_cutting',
    'stitching':'lc_stitching','lc stitching':'lc_stitching','lc_stitching':'lc_stitching',
    'stockfitting':'lc_stockfitting','lc stockfitting':'lc_stockfitting',
    'stock fitting':'lc_stockfitting','lc_stockfitting':'lc_stockfitting',
    'assembly':'lc_assembly','lc assembly':'lc_assembly','lc_assembly':'lc_assembly',
    'stage':'stage','valid from':'valid_from','valid_from':'valid_from',
}

DS01_COL_MAP = {
    'article id':'article_id','article #':'article_id','article no':'article_id',
    'article number':'article_id','article':'article_id','art':'article_id','art #':'article_id',
    'product type desc':'product_type_desc','product type description':'product_type_desc',
    'product type':'product_type_desc','type desc':'product_type_desc',
    'calendar month':'calendar_month','month':'calendar_month','cal. month':'calendar_month',
    'total':'quantity','quantity':'quantity','qty':'quantity','total qty':'quantity',
}


def _parse_excel(path, col_map, pk_field):
    if not HAS_XLSX:
        return None, 'openpyxl not installed — run: pip install openpyxl'
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb.active
    header_row_idx, headers = None, []
    for i, row in enumerate(ws.iter_rows(max_row=20, values_only=True)):
        cells = [str(c or '').strip().lower() for c in row]
        if sum(1 for c in cells if c in col_map) >= 2:
            header_row_idx = i + 1
            headers = [str(c or '').strip() for c in row]
            break
    if header_row_idx is None:
        return None, 'Cannot find header row (need ≥2 recognised column names)'
    col_to_field = {}
    unmapped = []
    for idx, h in enumerate(headers):
        key = h.lower().strip()
        if key in col_map:
            col_to_field[idx] = col_map[key]
        elif key:
            unmapped.append(h)
    if pk_field not in col_to_field.values():
        return None, f'Primary key column not found. Headers: {headers[:20]}'
    records = []
    for row in ws.iter_rows(min_row=header_row_idx + 1, values_only=True):
        if not any(c is not None and str(c).strip() for c in row):
            continue
        rec, raw = {}, {}
        for idx, val in enumerate(row):
            hdr = headers[idx] if idx < len(headers) else f'col_{idx}'
            raw[hdr] = val
            if idx in col_to_field:
                rec[col_to_field[idx]] = val
        if not str(rec.get(pk_field, '') or '').strip():
            continue
        rec['raw_data'] = _json.dumps(raw, default=str)
        records.append(rec)
    return records, {'total': len(records), 'unmapped_cols': unmapped[:10]}

app = Flask(__name__, static_folder='..', static_url_path='')
def _load_secret_key():
    """★帳號管理條 13:不得有後門。原本這裡寫死一把公開在程式碼裡的金鑰,任何人拿到程式碼就能自己簽一張
    「我是 admin」的登入憑證,不用密碼就進來。改成:環境變數 ATLAS_SECRET 優先;沒有就用這台機器自己產生、
    存在 data 資料夾(不進 git、也不能被網頁下載)的隨機金鑰。"""
    k = os.environ.get('ATLAS_SECRET')
    if k:
        return k
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, '.secret_key')
    try:
        with open(p, 'r', encoding='ascii') as f:
            k = f.read().strip()
        if len(k) >= 32:
            return k
    except OSError:
        pass
    k = os.urandom(32).hex()
    with open(p, 'w', encoding='ascii') as f:
        f.write(k)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    return k


app.secret_key = _load_secret_key()
CORS(app, supports_credentials=True)

# ── Startup: print 00_MUST_READ_FIRST so every Code session sees the rules ──
_must_read = os.path.join(os.path.dirname(__file__), '..', '00_HANDOFF', '00_MUST_READ_FIRST.md')
try:
    with open(_must_read, encoding='utf-8') as _f:
        print('\n' + '='*60)
        print(_f.read())
        print('='*60 + '\n')
except Exception:
    pass

# ── 勾選分配的使用者身分 ────────────────────────────────────────────────────────
# ★規格書修正單_20261007_帳號管理 條 7a、13:原本這裡有一張「ALLOC_USERS」(jim 與三個單位),
#   登入只要【輸入帳號名、不用密碼】就成立(「demo identity switch」),已整套移除。
#   現在勾選分配的身分只從【真正用密碼登入的帳號】導出:admin → 管理身分;其他角色沒有分配身分。
#   (單位帳號 tongcai / dianno / dacu 已刪;日後要開放另立規格,走一般帳號規則。)
def _current_user():
    """Allocation identity from tip sys login (`_auth_user`).

    tip live uses ie5／manager via `/api/login` (user_id). admin／manager →
    alloc admin (預填＋代勞勾選／跨單位). Does not revive ALLOC_USERS.
    """
    u = _auth_user()
    if u and u.get('role') in ('admin', 'manager'):
        return {
            'username': u['username'],
            'role': 'admin',
            'unit': None,
            'name': u.get('display_name') or u['username'],
        }
    return None

# ── sys_users session auth helper ────────────────────────────────────────────

def _auth_user():
    """Return current sys_users record from session, or None."""
    uid = session.get('user_id')
    if not uid:
        return None
    return db.get_user_by_id(uid)

# ── C-972 / 10_SPEC 43-6 + 43-6-a：【被擋的那幾頁】不得把 API 回的 JSON 原文印在畫面上 ──
#   Jim 裁定逐字：「改成一句話『你沒有權限』」；理由逐字：「畫面上不得出現不是給使用者看的字」。
#   ★那一句逐字就是「你沒有權限」——不得另外編一句更好聽的，也不得放進 <title>（放了命中會變 2）。
#   ★這一支只給【頁】用。API 端點仍回 jsonify 403：15-6a 那一族判準靠的就是那個行為，
#     兩個口徑分開，不互相頂替（母體與灰區逐支列在 10_SPEC 43-6-a）。
#   ★整份 HTML 不得出現 {" / error / traceback ——含 CSS、註解、class 名。
_DENY_PAGE_HTML = (
    '<!doctype html>\n'
    '<html lang=zh-Hant>\n'
    '<meta charset=utf-8>\n'
    '<title>403</title>\n'
    '<style>\n'
    'body{font-family:system-ui,sans-serif;margin:0;height:100vh;display:flex;\n'
    '     align-items:center;justify-content:center;background:#f6f7f9}\n'
    'p{font-size:20px;color:#333}\n'
    '</style>\n'
    '<p>你沒有權限</p>\n'
    '</html>\n'
)


def _deny_page():
    """C-972：頁被擋時回這一句話（HTTP 仍是 403——這一刀只換畫面上印什麼，不是把頁開放）。"""
    return _DENY_PAGE_HTML, 403, {'Content-Type': 'text/html; charset=utf-8'}


def _require_admin():
    u = _auth_user()
    if not u or u['role'] != 'admin':
        return jsonify({'ok': False, 'error': '需要管理員權限'}), 403
    return None

def _require_manager():
    """Allow admin or manager roles."""
    u = _auth_user()
    if not u or u['role'] not in ('admin', 'manager'):
        return jsonify({'ok': False, 'error': '需要管理員或主管權限'}), 403
    return None

def _closed_endpoint():
    """★2026-10-14 中樞裁示(規格缺 6 支):上線期間封閉——無條文授權任何角色,五個角色一律 403。
    解封需 Jim 指名哪個角色可用(解封時把各端點開頭的這一行換成指名的角色閘)。"""
    return jsonify({'ok': False, 'error': '上線期間封閉:此功能未授權任何角色,需 Jim 指名後才解封'}), 403

def _require_manager_only():
    """★D-5(2026-10-14 中樞裁,權限總表第 6 列 Jim 2026-10-07「admin 看全部資料,但不能改」):
    建/改/刪 Model、移轉、指派、檔案匯入 = 只有 manager;admin 一律 403。"""
    u = _auth_user()
    if not u or u['role'] != 'manager':
        return jsonify({'ok': False, 'error': '只有主管(manager)可以做這件事'}), 403
    return None

def _require_art_adder():
    """★D-5/D-6:掛 ART = manager 或 editor(F-028 逐字「編輯者可以新增 ART」);admin 不可;viewer/agent 不可。"""
    u = _auth_user()
    if not u or u['role'] not in ('manager', 'data_entry'):
        return jsonify({'ok': False, 'error': '只有主管或編輯者可以新增 ART'}), 403
    return None

def _require_review_reader():
    """★★C-1031(規格 10_SPEC 8-4-13):【審核記錄】= **資料**那一面。

    ★Jim 2026-09-11 逐字:「除了 viewer,所有角色都可以看到審核記錄,就是包含何時換版本,
      審核駁回資料等」⇒ admin / manager / data_entry 都回 200;read_only(viewer)⇒ **403**。
    ★★`_require_manager()` 那一支★一個字都不動 —— 它管的是【能做】那一面
      (待審佇列 / 通過 / 駁回 / 反審核);★動它會把另外那一整批端點一起改掉
      (★理由與 43-6-a【三】① 同型)。
    """
    # ★★C-1233(規格 10_SPEC 8-4-25):★上面那一段 C-1031 的說明★一個字都不刪 ——
    #   ★它記的是【當時的口徑】(Jim 2026-09-11)。★而 Jim 2026-09-28 裁【A】逐字:
    #     「四個角色都能看審核記錄。它是追責用的,越多人看得到越透明。」
    #   ★★兩份都是 Jim 逐字 ⇒ ★依位階【往下長,不得往上頂】⇒ ★以 09-28 為準。
    #   ★★舊那兩行★原字面留著:
    #       if not u or u['role'] not in ('admin', 'manager', 'data_entry'):
    #           return jsonify({'ok': False, 'error': '需要編輯員、主管或管理員權限（審核記錄）'}), 403
    #   ★★改的★只有 read_only 那一格(403 ⇒ 200);★★【沒登入】那一格★仍然 403 ——
    #   ★8-4-25 驗收 ⑥ 逐字:未登入打這一支★不得是 404(★404 不算擋)。
    #   ★★`_require_auditor()` / `_require_manager()` / `_require_locker()` ★三支
    #   ★一個字都不動 —— ★它們管的是【能做】那一面(待審佇列 / 通過 / 駁回 / 反審核 / 鎖定)。
    u = _auth_user()
    if not u or u['role'] not in ('admin', 'manager', 'data_entry', 'read_only', 'agent'):
        return jsonify({'ok': False, 'error': '請先登入（審核記錄）'}), 403
    return None

def _require_auditor():
    """★★C-1032(規格 10_SPEC 8-4-14):【審核】那一族 = **能做**那一面,★★只有 manager。

    ★Jim 2026-09-11 逐字:「除了 manager 有審核功能,其它沒有」;★該則驗收逐字:
      「manager:審核鈕在;editor / admin / viewer:審核鈕入口節點數 = 0,★直打 API 403」
      ⇒ ★★admin 也 403(★8-4-12【二】那張表 admin 那一列逐字【審核…不可】)。
    ★★`_require_manager()` 那一支★一個字都不動 —— ★它掛在另外那一整批端點上
      (匯出 / 基礎資料 / 帳號 / MP 覆寫 …),★動它會把它們一起改掉(理由與 43-6-a【三】① 同型)。
    ★★`_require_review_reader()`(C-1031)★也不動 —— ★它是【資料】那一面(審核記錄)。
    ★★【鎖定 / 解鎖】那一半★本刀★不碰(★8-4-14【五】①:另一刀)。
    """
    u = _auth_user()
    if not u or u['role'] != 'manager':
        return jsonify({'ok': False, 'error': '需要主管權限（審核）'}), 403
    return None

def _require_locker():
    """★★C-1033(規格 10_SPEC 8-4-15):【鎖定 / 解鎖】那一族 = **能做**那一面,★★只有 manager。

    ★依據:8-4-12【二】那張表逐字【admin | 審核 / 駁回 / 通過 / **鎖定** / 反審核 | ★不可】
      (Jim 2026-09-11 逐字);★8-4-15【一】已判:8-4-10【條文】③ 後半與 8-4-11④
      那兩句(admin 可鎖定)★已被本節取代 —— ★原文不刪,★逐處在規格原處都標了。
    ★★`_require_manager()` 那一支★一個字都不動 —— ★它掛在另外那一整批端點上
      (匯出 / 基礎資料 / 帳號 / MP 覆寫 / 結構 …),★動它會把它們一起改掉。
    ★★刻意**不**共用 `_require_auditor()`(C-1032)—— ★【審核】與【鎖定】是兩件事,
      角色集現在剛好相同;★用一支兼差兩件事,哪天其中一邊動了,另一邊會安靜地跟著錯
      (★這條紀律 ie_model_edit.html 的 CAN_LOCK 那一行自己逐字寫過)。
    ★★`GET /api/model/<id>/lock`(問狀態)★不走這道閘 —— ★它是【看】,8-4-15【三】。
    """
    u = _auth_user()
    if not u or u['role'] != 'manager':
        return jsonify({'ok': False, 'error': '需要主管權限（鎖定／解鎖）'}), 403
    return None

def _require_editor():
    """送審/取消審核：編輯員(data_entry)或管理員(admin)。manager 不送審(只審核)。"""
    u = _auth_user()
    if not u or u['role'] not in ('admin', 'data_entry'):
        return jsonify({'ok': False, 'error': '需要編輯員或管理員權限（送審）'}), 403
    return None

def _require_submitter():
    """★★C-1034(規格 10_SPEC 8-4-16):【存檔 / 另存 / 送審】那一欄 = **能做**那一面,★★只有 editor。

    ★依據:8-4-12【二】那張表逐字【admin | **存檔 / 另存 / 送審** | ★不可】(Jim 2026-09-11 逐字);
      ★同一張表 manager 這一欄也逐字【不可】⇒ ★角色集 = {data_entry} 一個。
    ★★上面 `_require_editor()` 那一支★一個字都沒動(★原文不刪)—— ★而它的呼叫點★歸零:
      ★留著才看得出這一刀換掉的是什麼;★下一棒★不得拿【它還在】讀成【admin 還送得動】。
    ★★刻意**不**共用 `_require_ie_editor()`(角色集現在剛好也是 {data_entry})——
      【編輯 IE 工序數字】與【送審 / 撤回】是**兩件事**:前者還要過 `_require_model_assigned()`,
      後者的錯誤訊息要說【送審】。★用一支兼差兩件事,哪天其中一邊動了,另一邊會安靜地跟著錯
      —— ★這條紀律 `_require_ie_editor()` 自己的 docstring 逐字寫過(「訊息說謊比沒訊息更糟」)。
    ★★`_require_manager()` 那一支★一個字都不動 —— 它身上有 86 處呼叫點(匯出 / 基礎資料 /
      帳號 / MP 覆寫 / 結構 / ★刪版 …),★動它會把它們一起改掉。
    ★★【刪版】`POST /api/ie/stages/<h>/<s>/delete` ★不走這道閘 —— ★它仍是 `_require_manager()`,
      ★admin 現在仍 200 ⇒ **G-204**,只記不修(8-4-16【一】㈢ / 【五】①)。
    ★★`GET /api/model/<id>/review`(問狀態)★不走這道閘 —— ★它是【看】(8-4-16【二】)。
    """
    u = _auth_user()
    if not u or u['role'] != 'data_entry':
        return jsonify({'ok': False, 'error': '需要編輯員權限（送審／撤回）'}), 403
    return None

def _require_stage_deleter():
    """★★C-1035(規格 10_SPEC 8-4-17):【刪版】那一格 = **能做**那一面,★★只有 editor。

    ★依據(★★五處互相同向,★不是中樞挑一邊 —— ★8-4-17【依據】):
      ① 8-4-12【二】那張表逐字:admin 與 manager 兩列的【存檔 / 另存 / 送審】欄★都是【不可】,
         ★而 editor 那一列是【可】(Jim 2026-09-11 逐字);
      ② 8-4-16【一】㈢ 逐字:【刪版】屬【存檔 / 另存 / 送審】那一欄;
      ③ 15-3【流程端點】逐字:`刪版本 … POST ★草稿 editor 可刪;通過版要先解鎖`;
      ④ 第 31-3 部【功能 29】驗收 ①(★以 editor 為主詞);⑤ 14_TEST_SCENARIO 9-9。
    ★★動手之前的實得(_c1035_probe.py 現打,★假 id):★★三個角色★全部相反 ——
      editor **403**(★而規格說可)· manager **200**(★而規格說不可)· admin **200**(★G-204)。
      ★∴ 這一刀★不只是【收掉 admin】—— ★★editor **根本刪不了版**,★而那是他的本職功能。
      ★44-2 第 2 條逐字記過一次:【Jim 用 editor 登入只看到儲存】—— ★到本刀才查出根因。
    ★★`_require_manager()` 那一支★一個字都不動 —— ★它身上還有 **83** 處呼叫點
      (匯出 / 基礎資料 / 帳號 / MP 覆寫 / 結構 …),★動它會把它們一起改掉
      (★理由與 43-6-a【三】① · 8-4-13【二】① · 8-4-14【三】① · 8-4-15【四】① 同型)。
      ★★而 8-4-16 寫的【那 86 處】★是 grep -c 整行命中數的口徑;★本圈 tokenize 現撈
        (★遮 COMMENT/STRING 的**字元**,★不遮整行)實得 **84** ⇒ ★兩個口徑不同,★不得照抄。
    ★★刻意**不**共用 `_require_submitter()`(C-1034;★角色集現在剛好也是 {data_entry})——
      ★【送審 / 撤回】與【刪版】是**兩件事**:★後者★還要過**業務規則**那一層
      (★通過過的版本 ⇒ **409**,★不是 403),★而錯誤訊息要說【刪版】。
      ★用一支兼差兩件事,哪天其中一邊動了,另一邊會安靜地跟著錯
      —— ★這條紀律 `_require_ie_editor()` 自己的 docstring 逐字寫過。
    ★★`can_delete` / `model_stage_ever_approved()` ★★0 位元 —— ★它們是【業務規則】那一層,
      ★與這道【角色閘】是**兩層**;★【功能 29】驗收 ② 逐字:【409 不是 403,兩者不可互換】。
    """
    u = _auth_user()
    if not u or u['role'] != 'data_entry':
        return jsonify({'ok': False, 'error': '需要編輯員權限（刪版）'}), 403
    return None

def _require_editplus():
    """編輯類寫入：data_entry / manager / admin（擋 read_only）。GATE-1 CAT2。"""
    u = _auth_user()
    if not u or u['role'] not in ('admin', 'manager', 'data_entry'):
        return jsonify({'ok': False, 'error': '需要編輯以上權限'}), 403
    return None

def _require_ie_editor():
    """**IE 工序數字**的寫入權：`admin` / `data_entry`。**manager 一律擋**。

    ★Jim 2026-08-12 裁定（J-11）：「**manager 不能改 IE 工序數字**」——
      裁的是**那件事**，不是「不能走某一條路徑」。
    ★病（J-11 實得，非紙上）：同一件事有**兩條寫入路徑**，先前只有一條擋得住 ——
      - 路徑①：`/ie/<id>/detail` → `/api/ie/cell/*`、`/api/ie/stages/<id>` POST
        → `_can_edit_ie()` L241-242 → manager **403**
      - 路徑②：`/ie-edit` → `/api/model/<id>/ie_row` PUT／`ie_rows` POST／`ie_row` DELETE
        → 原掛 `_require_editplus()`，而它的白名單**含 manager** → **manager 寫得進去**。
      ∴ 「manager 不能改」在 API 層根本不成立，只是剛好沒人走那條路。
    ★錯誤訊息**與 `_can_edit_ie()` 用同一句**（`manager 無法編輯 IE 工序資料`）——
      兩條路徑對使用者必須是同一個說法，不然同一個人在兩頁會看到兩種理由（D-42）。
    ★**只管角色，不管分派**：分派仍由 `_require_model_assigned()` 負責，維持家族
      「角色閘 + 分派閘」兩段式寫法，不把兩件事併成一個函式。
    ★為什麼不直接用 `_require_editor()`：那支的角色集雖然剛好也是 {admin, data_entry}，
      但它的語意與訊息是**送審**（「需要編輯員或管理員權限（送審）」）。
      拿送審的閘去守編輯，會讓使用者按儲存卻收到送審的錯誤 —— 訊息說謊比沒訊息更糟。
    """
    u = _auth_user()
    if not u:
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    if u['role'] == 'manager':
        return jsonify({'ok': False, 'error': 'manager 無法編輯 IE 工序資料'}), 403
    # ★★C-983(規格 `10_SPEC` 8-4-11):角色集**拿掉 `admin`** ── 依 Jim 2026-09-06 20:05
    #   【第 12 項】逐字「每個『不該看到』驗三層:入口節點數 0 / **直呼 API 403-405-409** /
    #   回頭查 DB 沒改」。病(C-981 實得):`/ie-edit` 上 admin 的編輯入口已經看不到了(8-4-10),
    #   而**後端這一道仍放行** → admin 直呼 `PUT /api/model/5/ie_row` 回 **200**
    #   ⇒ 「畫面說改不了、後端讓你改」,和 F-032 那次同一個形狀的病。
    #   ★改**這一行**而不是逐支去掛:那 14 支的角色閘只有這一處(D-42,單一權威表述)。
    #   ★`data_entry` 不受影響;分派仍由 `_require_model_assigned()` 負責。
    #   ★admin 要編時**用 editor 帳號登入**（8-4-6 Jim 逐字），不在同一個身分上混。
    if u['role'] not in ('data_entry',):
        return jsonify({'ok': False, 'error': '需要編輯以上權限'}), 403
    return None

def _require_model_assigned(model_id, what='編輯'):
    """★F-032 後端閘：編輯者**只能編輯派給自己的** Model。

    **病（本輪實測，非紙上）**：`_require_editplus()` 只看角色、不看分派 →
    `data_entry` 拿到的是「對**全系統每一個** Model 的寫入權」。
    實得：ed1 對一個**沒有分派給任何人**的 Model `PUT /api/model/<id>/ie_row`
    → **HTTP 200，資料真的寫進 DB**（`('探針', 120.0)`）。
    而列表頁前端早就把它標成 `data-mine=0`／唯讀（C-007c E-3b 綠）——
    ∴ **畫面說改不了、後端讓你改**：只要繞過畫面（或畫面哪天渲染錯）就寫得進去，
    F-032「Jim 已驗過 OK」的那條保證在 API 層根本不成立。

    ★只擋 `data_entry`：manager／admin 本來就管全部（F-032 的分派者是 manager）。
    ★fail-closed：`user_is_assigned_model()` 查不到一律當沒權限（見該函式）。
    ★回 403 並**指名原因**，不是靜默忽略——靜默失敗會讓員工以為存好了。
    """
    u = _auth_user()
    if not u:
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    if u['role'] != 'data_entry':
        return None
    if db.user_is_assigned_model(model_id, u['id']):
        return None
    return jsonify({'ok': False,
                    'error': '這個型體沒有分派給你，不能%s（請主管先分派）' % what}), 403

def _require_header_assigned(header_id, what='送審'):
    """★A-1(中樞 2026-10-13 10:15):header 路的【已指派】閘(與 `_require_model_assigned` 同一個判準、header 為鍵)。
    只擋 data_entry;fail-closed:查不到就當沒指派。"""
    u = _auth_user()
    if not u:
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    if u['role'] != 'data_entry':
        return None
    try:
        hid = int(header_id)
    except (TypeError, ValueError):
        hid = None
    if hid is not None and hid in (db.get_assigned_header_ids(u['id']) or []):
        return None
    return jsonify({'ok': False, 'error': '這個型體沒有分派給你，不能%s（請主管先分派）' % what}), 403


# GATE-1：統一輸入/存在性校驗小工具（缺參數→400、查無→404、絕不 500）
def _bad(msg='參數錯誤'):
    return jsonify({'ok': False, 'error': msg}), 400
import re as _re
def _valid_month(m):
    """GATE-1 補丁：合法 month 格式 = YYYY-MM（月 01-12）。非法→給呼叫端回 400。
    空字串/None/9999-99/注入 皆屬非法；2026-06 合法（即使該月無資料也 200 空集）。"""
    return bool(m) and bool(_re.match(r'^\d{4}-(0[1-9]|1[0-2])$', str(m)))
def _nf(msg='資源不存在'):
    return jsonify({'ok': False, 'error': msg}), 404
def _need(d, *keys):
    """回傳缺少的第一個必填鍵名（None=齊全）。空字串/None 視為缺。"""
    for k in keys:
        v = d.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            return k
    return None
def _header_exists(hid):
    try:
        c = db.get_conn()
        r = c.execute('SELECT 1 FROM ob_header WHERE id=?', (hid,)).fetchone()
        c.close()
        return r is not None
    except Exception:
        return True   # 查不動時放行，交由既有邏輯（不因檢查本身而擋）
def _user_exists(uid):
    try:
        c = db.get_conn()
        r = c.execute('SELECT 1 FROM sys_users WHERE id=?', (uid,)).fetchone()
        c.close()
        return r is not None
    except Exception:
        return True

def _ie_locked_only():
    """唯讀帳號(role=read_only)進 IE：只能看鎖定版。admin/manager/data_entry 看所有版本。"""
    u = _auth_user()
    return bool(u and u.get('role') in ('read_only', 'agent'))      # agent 權限等同 viewer

def _can_edit_ie(header_id):
    """Returns (can_edit: bool, err_tuple_or_None).
    admin / manager: no (唯讀). data_entry: only assigned. others: no."""
    u = _auth_user()
    if not u:
        return False, (jsonify({'ok': False, 'error': '請先登入'}), 401)
    # ★2026-10-14 中樞裁示(權限總表第 20 列「編輯 IE:admin 不可」+ 第 6 列「admin 看全部資料但不能改」):
    #   admin 一律不得過編輯閘(原「admin: always yes」與 `_require_ie_editor`(C-983 已拿掉 admin)是同一類洞)。
    if u['role'] == 'admin':
        return False, (jsonify({'ok': False, 'error': 'admin 只能看,不能編輯 IE 工序資料'}), 403)
    if u['role'] == 'manager':
        return False, (jsonify({'ok': False, 'error': 'manager 無法編輯 IE 工序資料'}), 403)
    if u['role'] == 'data_entry':
        assigned = db.get_assigned_header_ids(u['id'])
        if header_id in (assigned or []):
            return True, None
        return False, (jsonify({'ok': False, 'error': '此鞋型未指派給你，無法編輯'}), 403)
    return False, (jsonify({'ok': False, 'error': '您沒有編輯權限'}), 403)

# ── Task T：功能權限矩陣 enforcement（雙層 403 防線） ─────────────────────────
# 設計原則＝零迴歸：
#  - admin 永遠通過。
#  - 舊帳號（permissions=NULL）→ 沿用既有角色檢查（existing_ok），行為位元級不變。
#  - 明確設定矩陣的帳號 → 矩陣為權威（未含該單元＝403），可低於角色（如 read_only+只勾撥人）。
def _unit_allowed(unit, existing_ok):
    """有角色閘門的端點用：既有角色通過 OR 矩陣授權 → 允許。回傳 bool。"""
    u = _auth_user()
    if not u:
        return False
    if u.get('role') == 'admin':
        return True
    if u.get('role') == 'agent':
        # ★規格書修正單_20261006_agent角色 條 3「不得為 agent 開任何寫入接口」:agent 的矩陣只能收緊、不能放寬。
        #   (B 線第一批實得:admin 替 agent 勾「基礎資料」→ agent 新增設備類型 200、真的寫進庫;勾「匯入」→ IE 匯入那一道也放行)
        return bool(existing_ok) and (u.get('permissions') is None or unit in db.get_user_units(u))
    if u.get('permissions') is not None:          # 明確矩陣 → 權威（可放行也可收緊）
        return unit in db.get_user_units(u)
    return existing_ok                            # 舊帳號 → 既有行為不變

def _unit_allowed_edit(unit, existing_ok):
    """★2026-10-14 中樞裁示:【編輯 IE / 匯入 IE】兩個單元,admin 不得靠 `_unit_allowed` 的「admin 一律 True」過閘
    (權限總表第 20 列 admin 不可、第 6 列 admin 不能改)。admin 只看 `_can_edit_ie` 的結果(= 403);
    其餘角色維持 `_unit_allowed` 原行為。"""
    u = _auth_user()
    if u and u.get('role') == 'admin':
        return bool(existing_ok)
    return _unit_allowed(unit, existing_ok)

def _unit_403(unit):
    return jsonify({'ok': False, 'error': f'無「{db.UNIT_LABELS.get(unit, unit)}」功能權限'}), 403

def _matrix_block(unit):
    """無角色閘門的開放端點用（如 allocation）：只擋「有明確矩陣但未含該單元」的帳號，
    舊帳號一律放行（fall-through）→ 零迴歸。回傳 err-tuple 或 None。"""
    u = _auth_user()
    if not u or u.get('role') == 'admin':
        return None
    if u.get('permissions') is None:              # 舊帳號 → 不干預
        return None
    if unit in db.get_user_units(u):
        return None
    return _unit_403(unit)

# GATE-1 CAT6：全域 /api 例外安全網——任何未處理例外在 /api 一律轉 4xx JSON（絕不 500）。
# 刻意回傳的 HTTPException（403/404/400…）保留原碼；其餘未捕捉例外 → 400 並記 traceback。
from werkzeug.exceptions import HTTPException as _HTTPExc

@app.errorhandler(Exception)
def _api_safety_net(e):
    is_api = request.path.startswith('/api/')
    if isinstance(e, _HTTPExc):
        if is_api:
            return jsonify({'ok': False, 'error': e.description, 'code': e.code}), (e.code or 400)
        return e
    import traceback
    tb = traceback.format_exc()
    traceback.print_exc()
    # ★規格 `錯誤處理.md` 條 4:畫面一句白話 + 一組錯誤編號;堆疊等細節只寫進 error_log,用編號查
    _u = None
    try:
        _u = _auth_user()
    except Exception:
        pass
    code = db.new_error_code(request.method, request.path, (_u or {}).get('username', ''), tb)
    msg = '發生錯誤,請稍後再試。(錯誤編號 %s)' % code
    if is_api:
        return jsonify({'ok': False, 'error': msg, 'error_code': code}), 500
    return ('<!doctype html><meta charset=utf-8><title>錯誤</title>'
            '<p style="font:20px system-ui,sans-serif;padding:40px">%s</p>' % msg), 500, {'Content-Type': 'text/html; charset=utf-8'}

# ── 日誌(規格 `日誌.md`)· 依「路徑 + 方法」對照成白話動作,成功/失敗看回應碼 ─────────────
import re as _re_act
_ACT_RULES = [
    ('POST', r'^/api/model/(\d+)/review/submit$',        'review',  '送審',       'model'),
    ('POST', r'^/api/model/(\d+)/review/withdraw$',      'review',  '撤回送審',   'model'),
    ('POST', r'^/api/ie/review/submit$',                  'review',  '送審',       ''),
    ('POST', r'^/api/ie/review/withdraw$',                'review',  '撤回送審',   ''),
    ('POST', r'^/api/ie/review/(\d+)/approve$',          'review',  '核准',       'review'),
    ('POST', r'^/api/ie/review/(\d+)/reject$',           'review',  '駁回',       'review'),
    ('POST', r'^/api/ie/review/(\d+)/unapprove$',        'review',  '反審核',     'review'),
    ('POST', r'^/api/update/apply$',                      'update',  '更新鍵:開始更新', ''),
    ('GET',  r'^/api/update/source$',                     'update',  '更新鍵:讀取包來源', ''),
    ('POST', r'^/api/update/source$',                    'update',  '更新鍵:設定包來源', ''),
    ('GET',  r'^/api/summary/import/template$',           'import',  '總結欄位導入表:下載空白範本', ''),
    ('POST', r'^/api/summary/import/preview$',            'import',  '總結欄位導入表:上傳預覽', ''),
    ('POST', r'^/api/summary/import/commit$',             'import',  '總結欄位導入表:確認匯入', ''),
    ('GET',  r'^/api/lc/import/template$',                'import',  'LC 成本表:下載空白範本', ''),
    ('POST', r'^/api/lc/import/preview$',                 'import',  'LC 成本表:上傳預覽', ''),
    ('POST', r'^/api/lc/import/commit$',                  'import',  'LC 成本表:確認匯入', ''),
    ('POST', r'^/api/backup/restore$',                    'backup',  '還原備份',   ''),
    ('POST', r'^/api/machine_types$',                     'machine', '機器名稱:新增', ''),
    ('PUT',  r'^/api/machine_types/(\d+)$',              'machine', '機器名稱:修改(改名/停用/啟用/排序)', 'machine'),
    ('DELETE', r'^/api/machine_types/(\d+)$',            'machine', '機器名稱:刪除', 'machine'),
    ('GET',  r'^/api/ie/export/(capacity|standard|\d+)$', 'export',  '匯出 Excel', ''),
    ('GET',  r'^/api/bianche/export$',                    'export',  '匯出 Excel(編制表)', ''),
    ('GET',  r'^/api/ds04/export$',                       'export',  '匯出 Excel(進度表)', ''),
    ('GET',  r'^/api/allocation/export(_ref)?$',          'export',  '匯出 Excel(勾選)', ''),
]
_ACT_COMPILED = [(m, _re_act.compile(p), c, a, t) for (m, p, c, a, t) in _ACT_RULES]


@app.after_request
def _activity_after(resp):
    try:
        if request.method == 'OPTIONS':
            return resp
        for m, rx, cat, act, tgt in _ACT_COMPILED:
            if m != request.method:
                continue
            mt = rx.match(request.path)
            if not mt:
                continue
            u = _auth_user()
            who = u['username'] if u else '(未登入)'
            role = u['role'] if u else ''
            target = request.path
            if tgt == 'model' and mt.groups():
                target = db.model_key_of(int(mt.group(1))) or ('Model #' + mt.group(1))
            elif tgt == 'review' and mt.groups():
                target = '審核 #' + mt.group(1)
            elif tgt == 'machine' and mt.groups():
                target = '機器 #' + mt.group(1)
            elif cat == 'export':
                target = request.path
            ok = resp.status_code < 400
            why = '' if ok else ('HTTP %d' % resp.status_code)
            if ok and resp.is_json:                     # HTTP 200 但內容寫 ok:false(例如「已是最新」)也算失敗
                try:
                    j = resp.get_json(silent=True)
                    if isinstance(j, dict) and j.get('ok') is False:
                        ok, why = False, str(j.get('error') or '')[:120]
                except Exception:
                    pass
            db.log_activity(cat, who, role, act, target, ok, why)
            break
    except Exception:
        pass
    return resp


@app.route('/api/activity_log', methods=['GET'])
def api_activity_log():
    err = _require_manager()
    if err: return err
    me = _auth_user()
    return jsonify({'ok': True, 'log': db.activity_log_list(me['role'], me['username'])})


@app.route('/activity-log')
def activity_log_page():
    err = _require_manager()
    if err: return _deny_page()
    return send_from_directory('..', 'activity_log.html')


# ── Global login guard ───────────────────────────────────────────────────────

# /api/health 對外免登入（中樞裁示 2026-07-16 核可）：更新安全鏈重啟後要對它打真 HTTP
# 健康探針，外部監控也一樣。限制：回應只允許 {ok, version, release_version, approved_branch,
# env} 五鍵、零業務資料（見 health()）。release_version/approved_branch 為 2026-07-21
# （車 1d 橫幅）；env 為裁1（2026-07-21，版本橫幅條件化）新增。
# /version_banner.js：先前經 static_folder 供應時，本就因 request.endpoint == 'static'
# 跳過登入檢查（任何人皆可取得）；裁1 把它改成顯式路由（見下方 version_banner_js()）以便
# server 端依環境條件化內容，為保持同等可見度（不因這次重構意外把它變成需登入）故列入白名單。
# 這兩個是本次唯一異動的免登入項；其餘受保護端點未登入仍 401（見 test_health_open.py 斷言）。
_OPEN_PATHS = {'/login', '/api/login', '/api/health',
               # 更新通知(倒數/更新中)與畫面用的 JS:免登入,不含任何資料(只有「幾分鐘後更新」)
               '/api/update/notice', '/atlas_upd.js',
               '/version_banner.js',
               # ★`/atlas_dialog.js`（中樞 2026-08-05）：純 UI 元件，**不含任何資料**。
               #   列入白名單的理由與 version_banner.js 同 —— 它是顯式路由（endpoint 不是
               #   'static'），不列白名單就會被登入守門轉址到 /login，
               #   結果是「拿到一頁 HTML 當 JS 執行」→ 元件靜默不存在 → 按鈕又變死鈕。
               #   ★而且登入頁本身日後也要用它顯示錯誤，先開著才不會再繞一次。
               '/atlas_dialog.js',
               # ★`/atlas_i18n.js`（I-B1，2026-08-06）：三語**字串表**，理由與上面逐字相同 ——
               #   它同樣是顯式路由、同樣**不含任何資料**（只有 UI 字面與分區名枚舉）。
               #   不列白名單的後果一樣是「拿到一頁 HTML 當 JS 執行」→ `AtlasI18n` 不存在
               #   → 整頁文字變成 `⟪key⟫`（本元件刻意的 fail-loud），使用者只會看到一頁亂碼。
               '/atlas_i18n.js'}

_STATIC_EXT_OK = {'.js', '.css', '.png', '.jpg', '.jpeg', '.svg', '.ico', '.gif', '.woff', '.woff2', '.html'}
_STATIC_PUBLIC = {'login.html'}


def _static_gate():
    """★帳號管理條 13:靜態檔原本把整個專案資料夾(含程式原始碼、flask_backend\\data 底下的資料庫與金鑰)都當網頁檔案送人,
    而且不用登入。改成白名單:只送【最上層】的 html / js / css / 圖檔;其餘一律 404。html 頁面要登入才給(login.html 例外)。"""
    name = request.path.lstrip('/')
    if not name or '/' in name or '\\' in name or name.startswith('.'):
        return ('Not Found', 404)
    ext = os.path.splitext(name)[1].lower()
    if ext not in _STATIC_EXT_OK:
        return ('Not Found', 404)
    # ★免登入白名單是【明確清單】(`_OPEN_PATHS` + `_STATIC_PUBLIC`,見 DC\5_產出\免登入白名單_20261009.md):
    #   不在清單的靜態檔(含最上層 .js/.css/圖檔)一律要登入;不再「副檔名不是 .html 就免登入」。
    #   (夜間工單 4b:實測發現最上層的測試腳本 fresh_click_test.js / real_click_test.js / spec_gate_bfs.js 未登入也拿得到。)
    if name not in _STATIC_PUBLIC and not session.get('user_id'):
        return redirect('/login')
    return None


@app.before_request
def _require_login():
    if request.endpoint == 'static':
        return _static_gate()
    if request.path in _OPEN_PATHS:
        return
    uid = session.get('user_id')
    alloc = None
    if uid and not db.get_user_by_id(uid):
        # ★帳號管理條 8:帳號被停用 ⇒ 他手上已登入的連線也立刻失效(不能等他自己登出)
        session.clear()
        uid = None
        alloc = None
        if request.path.startswith('/api/'):
            return jsonify({'ok': False, 'error': '請先登入'}), 401
        return redirect('/login')
    if uid:
        # ★帳號管理條 9:首次登入(或被重設密碼後)必須先改密碼——改完前,除了改密碼那一頁/那支 API、登出、/api/me,什麼都不能用
        if uid and session.get('must_change') and request.path not in _CHANGE_PW_OK:
            if request.path.startswith('/api/'):
                return jsonify({'ok': False, 'error': '請先修改密碼', 'must_change_password': True}), 403
            return redirect('/change-password')
        return
    if request.path.startswith('/api/'):
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    return redirect('/login')

_CHANGE_PW_OK = {'/change-password', '/api/me/password', '/api/logout', '/api/me', '/atlas_dialog.js', '/atlas_i18n.js'}

# 裁1（2026-07-21）：版本橫幅伺服器端條件化——環境判定信號。
# 中樞裁定：**正式(production)設定下絕不可顯示橫幅**，否則 release 推上 129 後，正式機
# 會被橫幅標成「測試環境」，比沒橫幅更嚴重。判定依據優先序：
#   1) db_identity 對目前 DB（db.DB_PATH）烙印的 kind（production/sample/baseline/test）
#   2) 讀不到（未烙印／DB 不存在／例外）→ 退回 ATLAS_DB_KIND 環境變數
#   3) 皆讀不到 → 預設 'production'
# ★fail-safe 方向刻意保守：任何不確定一律當 production（＝不顯示橫幅）。「正式機被誤判成
# sandbox 而顯示橫幅」正是中樞要擋的後果，遠比「sandbox 被誤判成正式機而少顯示一個橫幅」嚴重。
def _env_kind():
    try:
        k = _dbid.current_kind(db.DB_PATH)
        if k:
            return k
    except Exception:
        pass
    return os.environ.get('ATLAS_DB_KIND', 'production')

# 裁1（2026-07-21）：/version_banner.js 改顯式路由（原本是靠 static_folder='..' 被動供應）。
# production → 回 no-op（正式機根本拿不到會渲染的 JS，保證不顯示，門在 server 端，不靠前端
# 自己判斷）；其餘（sandbox：test/sample/baseline）→ 回 repo 根 version_banner.js 的真實內容。
# 顯式路由天生優先於 static_url_path='' 的萬用靜態規則（exact rule 優先於
# <path:filename> 規則），故不會被同名靜態檔攔截、也不需要另外調整 static 設定。
# no-cache header 統一在本路由設定（取代原掛在 after_request 的 _no_cache_static_js 特判，
# 避免同一件事兩處各管一次、日後改一處漏一處）；讀檔失敗一律 fail-safe 回退成安全的空白 JS。
@app.route('/version_banner.js')
def version_banner_js():
    if _env_kind() == 'production':
        body = '/* production: version banner disabled */'
    else:
        try:
            with open(os.path.join(_repo_root(), 'version_banner.js'), 'r', encoding='utf-8') as f:
                body = f.read()
        except Exception:
            body = '/* version banner unavailable */'
    resp = app.response_class(body, mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


# ★中樞 2026-08-05：全站共用的【頁面內】對話框元件（21 處 window.prompt 全換）。
#   走法與 /version_banner.js 完全相同（顯式路由 ＋ no-cache ＋ 讀檔失敗 fail-safe），
#   **不另造第二套靜態供應機制**（D-42：同一件事只留一份做法）。
#   ★與 version_banner 的差別：本檔**不分環境**——正式機同樣需要它，
#     它是使用者輸入路徑本身，不是除錯用的橫幅。
@app.route('/atlas_dialog.js')
def atlas_dialog_js():
    try:
        with open(os.path.join(_repo_root(), 'atlas_dialog.js'), 'r', encoding='utf-8') as f:
            body = f.read()
    except Exception:
        # fail-safe：讀不到就給一個**會明講自己壞了**的殼，而不是靜默回空白。
        # 靜默回空白 ＝ 按鈕又變成死鈕，正是本元件要治的病。
        body = ('window.AtlasDialog={_broken:true,'
                'prompt:function(){alert("對話框元件載入失敗，請通知管理者");'
                'return Promise.resolve(null);},'
                'confirm:function(){alert("對話框元件載入失敗，請通知管理者");'
                'return Promise.resolve(false);},'
                'alert:function(){return Promise.resolve();},'
                'isOpen:function(){return false;}};')
    resp = app.response_class(body, mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


# ★表格對齊基準（規格書修正單_20261009_表格對齊基準 條 10）：全系統表格的對齊只在這一支定義，
#   靠 class（.a-t／.a-n／.a-c）套用。供應法與 `/atlas_dialog.js` 相同（顯式路由＋no-cache）；
#   純 UI、不含資料，所以與 atlas_roleui.js 一樣要登入才拿得到。
@app.route('/atlas_table.js')
def atlas_table_js():
    try:
        with open(os.path.join(_repo_root(), 'atlas_table.js'), 'r', encoding='utf-8') as f:
            body = f.read()
    except Exception:
        # 讀不到就明講：console 報錯、頁面頂端不另加字（對齊壞了不影響資料）。
        body = 'window.AtlasTable={_broken:true};console.error("atlas_table.js 載入失敗：表格對齊未套用，請通知管理者");'
    resp = app.response_class(body, mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


# ★I-B1 三語層（IE_UI_SPEC §六）：走法與 `/atlas_dialog.js` **逐字相同**
#   （顯式路由 ＋ no-cache ＋ 讀檔失敗 fail-safe），**不另造第二套靜態供應機制**（D-42）。
@app.route('/atlas_i18n.js')
def atlas_i18n_js():
    try:
        with open(os.path.join(_repo_root(), 'atlas_i18n.js'), 'r', encoding='utf-8') as f:
            body = f.read()
    except Exception:
        # fail-safe：讀不到就給一個**會明講自己壞了**的殼。
        # ★這裡刻意**不回退成中文字串表** —— 回退成中文，畫面看起來完全正常，
        #   越南籍員工卻永遠切不到越文而且沒有任何訊息（靜默失效，正是本層要治的病）。
        #   回 `⟪key⟫` 讓它在第一秒就被看見。
        body = ('window.AtlasI18n={_broken:true,LANGS:["zh","en","vi"],persisted:false,'
                'lang:function(){return "zh"},setLang:function(){return "zh"},'
                't:function(k){return "\\u27ea"+k+"\\u27eb"},'
                'dyn:function(m){return {text:(m&&m.zh)||"",fb:false}},'
                'dynText:function(m){return (m&&m.zh)||""},'
                'dynHtml:function(m){return (m&&m.zh)||""},'
                'zone:function(z){return {text:z||"",fb:false}},'
                'zoneText:function(z){return z||""},'
                'zoneHtml:function(z){return z||""},'
                'onChange:function(){},switcherHtml:function(){return ""},'
                'syncSwitcher:function(){},_keys:function(){return []},'
                '_zones:function(){return []}};')
    resp = app.response_class(body, mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


# ── Frontend ─────────────────────────────────────────────────────────────────

# ★C-903 / G-106:畫面層的角色渲染(`10_SPEC` 15-6a-2-a)。
#   走法**逐字照** `/atlas_dialog.js` 與 `/atlas_i18n.js`（顯式路由 ＋ no-cache ＋
#   讀檔失敗 fail-safe），**不另造第二套靜態供應機制**（D-42）。
#   ★而 fail-safe 的方向與那兩支**相反**：讀不到檔就回一個 **fail-closed** 的殼——
#     `canManage()`/`canEdit()` 一律 false ⇒ 寫入鈕對**每一個人**都不見（連 manager 也是）。
#     ★理由：這一層擋的是「viewer 看得到他按不動的鈕」；回退成「大家都看得到」＝
#     安靜地把入口放回去，正是本層要治的病。壞要壞得看得見。
@app.route('/atlas_roleui.js')
def atlas_roleui_js():
    try:
        with open(os.path.join(_repo_root(), 'atlas_roleui.js'), 'r', encoding='utf-8') as f:
            body = f.read()
    except Exception:
        body = ('window.AtlasRoleUI={_broken:true,'
                'role:function(){return "read_only"},'
                'canManage:function(){return false},canEdit:function(){return false},'
                'setMe:function(){return null},'
                'load:function(){return Promise.resolve(null)},'
                'drop:function(s){var n=0;(s||[]).forEach(function(q){'
                'document.querySelectorAll(q).forEach(function(e){e.remove();n++})});return n},'
                'freeze:function(s){var n=0;(s||[]).forEach(function(q){'
                'document.querySelectorAll(q).forEach(function(e){'
                'if(e.tagName==="SELECT"||e.type==="checkbox"||e.type==="radio"||'
                'e.tagName==="BUTTON"){e.disabled=true}else{e.readOnly=true}n++})});return n},'
                'apply:function(sp){var A=window.AtlasRoleUI;sp=sp||{};'
                'if(sp.manage){A.drop(sp.manage.drop);A.freeze(sp.manage.freeze)}'
                'if(sp.edit){A.drop(sp.edit.drop);A.freeze(sp.edit.freeze)}'
                'return Promise.resolve(-1)}};')
    resp = app.response_class(body, mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp

@app.route('/')
def index():
    """★C-007c 修：根路徑原本**直接送 DS-03 且無登入守門**——

    後果（Jim 2026-08-03 實得）：打開 127.0.0.1:<port> 看到的是
    「DS-03 · IE/LC Operation Breakdown (OB) v1.4」，**而且沒登入就看得到內容**，
    既不是 A 包的入口，也違反 F-015②「功能入口綁帳號權限」。

    改為：未登入 → `/login`；已登入 → `/app#ie`（IE表頁簽 = A 包入口）。
    ★DS-03 本身零觸碰，只是不再佔用根路徑——改由 `/ds03` 進入（見下），
      舊功能一個都沒少（R2 只加不改）。
    """
    if not session.get('user_id'):
        return redirect('/login')
    return redirect('/app#ie')


@app.route('/ds03')
def ds03_page():
    """DS-03 OB 表（原本掛在根路徑上的那一頁，功能零觸碰，只是換了門牌）。

    ★同樣補上登入守門：F-015② 唯讀/未登入不得看到可改入口。
    """
    if not session.get('user_id'):
        return redirect('/login')
    return send_from_directory('..', 'ds03_ob_interface.html')


@app.route('/app')
def app_shell():
    # Task S：最外層主頁簽（IE表 / 編制表）統一外框，各載一頁 iframe（零迴歸）。
    # 預設進 IE表；#ie / #bianche 可分辨、F5 停留在當前頁簽。
    # ★C-007c 補守門：原本未登入也進得來（外框空殼 + iframe 內各自 401），
    #   使用者看到的是一個「破掉的畫面」而不是登入頁。
    if not session.get('user_id'):
        return redirect('/login')
    return send_from_directory('..', 'app_shell.html')

@app.route('/ie')
def ie_interface():
    return send_from_directory('..', 'ie_interface.html')

@app.route('/ie/<int:header_id>')
def ie_detail(header_id):
    return send_from_directory('..', 'ie_detail.html')

@app.route('/ie/<int:header_id>/detail')
def ie_cell_detail(header_id):
    return send_from_directory('..', 'ie_cell_detail.html')

@app.route('/ie/reviews')
def ie_reviews_page():
    # 送審審核 workflow：經理待審佇列 + 審核歷史
    return send_from_directory('..', 'review_queue.html')

@app.route('/ie/matrix')
def ie_matrix_page():
    return send_from_directory('..', 'ie_matrix.html')

@app.route('/ie/cutting')
def ie_cutting_page():
    return send_from_directory('..', 'ie_cutting.html')

@app.route('/allocation')
def allocation_page():
    return send_from_directory('..', 'allocation.html')

# ── IE Interface API ─────────────────────────────────────────────────────────

@app.route('/api/ie/list', methods=['GET'])
def ie_list():
    u = _auth_user()
    result = db.list_ie_records()
    if result.get('ok') and u and u['role'] == 'data_entry':
        assigned = set(db.get_assigned_header_ids(u['id']))
        for rec in result.get('records', []):
            rec['my_assigned'] = rec['id'] in assigned
    return jsonify(result)

@app.route('/api/ie/list_all', methods=['GET'])
def ie_list_all():
    # Admin/manager: returns ALL records regardless of assignment
    err = _require_manager()
    if err: return err
    return jsonify(db.list_ie_records())

@app.route('/api/ie/assignments_by_user', methods=['GET'])
def ie_assignments_by_user():
    """誰被分派了哪些型體。

    ★F-031（Jim 2026-08-01 直接定義）：編輯者打開列表頁，**最重點要看到的是
      「manager 分派了哪些型體給我維護」**——那是他自己的待維護工作清單。
      原本整支掛 `_require_manager()` → **編輯者查自己的分派也 403**，
      F-031 在 API 層就不可能達成（C-007c 動線實測 E-2b 實得 HTTP 403）。
    ★放寬的**只有「查自己」**：`user_id` ≠ 自己時仍要 manager。
      分派的**寫入**端點（assign／unassign）一律不動，仍是 manager only——
      F-032 已定分派功能是 Jim 驗過的既有成果，**只接線、不重造、不放寬寫入**。
    """
    u = _auth_user()
    if not u:
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({'ok': False, 'error': 'user_id required'}), 400
    if int(user_id) != int(u['id']):
        err = _require_manager()
        if err: return err
    ids = db.get_assigned_header_ids(int(user_id))
    return jsonify({'ok': True, 'header_ids': ids})

@app.route('/api/ie/detail/<int:header_id>')
def ie_detail_api(header_id):
    if not _header_exists(header_id): return _nf('鞋型不存在')
    return jsonify(db.get_ie_model_detail(header_id))

@app.route('/api/ie/<int:header_id>/sheets', methods=['GET'])
def ie_sheet_names(header_id):
    if not _header_exists(header_id): return _nf('鞋型不存在')
    return jsonify(db.get_ie_sheet_names(header_id))

@app.route('/api/ie/<int:header_id>/sheet', methods=['GET'])
def ie_sheet_grid(header_id):
    sheet_name = request.args.get('name', '')
    if not sheet_name:
        return jsonify({'ok': False, 'error': 'name param required'}), 400
    return jsonify(db.get_ie_sheet_grid(header_id, sheet_name))

@app.route('/api/ie/remove_art', methods=['POST'])
def ie_remove_art():
    err = _require_manager_only()
    if err: return err
    data = request.get_json(force=True)
    art = data.get('art', '').strip()
    header_id = data.get('header_id')
    if not art or not header_id:
        return jsonify({'ok': False, 'error': 'art and header_id required'}), 400
    # confirm_delete：移除最後一個 ART 會連同該鞋型 IE 資料一起刪 → 需 manager 二次確認才放行。
    # 本路由上面已 _require_manager()，能帶 confirm 進來的必為 manager/admin。
    return _assign_json(db.remove_art_from_header(
        art, int(header_id), confirm_delete=bool(data.get('confirm_delete'))))


@app.route('/api/ie/<int:header_id>/delete', methods=['POST'])
def ie_delete_header(header_id):
    err = _require_manager_only()
    if err: return err
    return jsonify(db.delete_ie_header(header_id))

@app.route('/api/ie/create_record', methods=['POST'])
def ie_create_record():
    err = _require_manager_only()
    if err: return err
    data = request.get_json(force=True)
    art = (data.get('art') or '').strip()
    model_name = (data.get('model_name') or '').strip()
    eolr = data.get('eolr', 120)
    if not art or not model_name:
        return jsonify({'ok': False, 'error': 'art and model_name required'}), 400
    if int(eolr) not in (60, 120):
        return jsonify({'ok': False, 'error': 'eolr must be 60 or 120'}), 400
    return jsonify(db.create_ie_record(art, model_name, int(eolr)))

@app.route('/api/ie/export/<int:header_id>')
def ie_export(header_id):
    # ★補閘（2026-08-12）：本端點原**零角色判斷** → 任何已登入帳號（含 read_only／viewer）
    #   都能把整份 IE 表匯出成 xlsx 帶走。
    #   ★違反 B-2 格 27「Excel 匯出 viewer ❌」（Jim 2026-08-10 裁定，理由逐字：
    #     「viewer 只能在畫面上看，**帶不走**」）。
    #   ★對照組（判定依據，不是感覺）：`/api/ie/export/capacity`（下方 L722）一直有
    #     manager 級的閘 —— 同樣是「把資料匯出成檔案」，不該兩條路兩種答案。
    #   ★用 `_require_manager()` 而非 capacity 那支的 `_unit_allowed('export', …)` 雙層式：
    #     本輪指示明確要 `_require_manager`。兩者對 read_only（permissions=NULL 的舊帳號）
    #     結果相同（皆 403）；差別只在「有明確權限矩陣的帳號」是否可被單獨授權導出。
    #     → 若日後要讓矩陣帳號可導出，改掛 capacity 那一式即可，**列為待裁，不自行決定**。
    # ★2026-10-07(Jim 裁,`權限總表.md` 35):viewer 可匯出 Excel,但匯出一律留記錄(`_activity_after`);
    #   上面那一段「viewer ❌」是【當時的口徑】,已被取代,原文不刪。四個角色(含 agent)都可匯。
    if not _auth_user():
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    if not _unit_allowed('export', True):
        return _unit_403('export')
    if not HAS_XLSX:
        return jsonify({'ok': False, 'error': 'openpyxl not installed'}), 500
    result = db.get_ie_model_detail(header_id)
    if not result['ok']:
        return jsonify(result), 404
    import io
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from flask import send_file

    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # remove default sheet

    hdr_font  = Font(bold=True, color='FFFFFF')
    hdr_fill  = PatternFill('solid', fgColor='1A2744')
    hdr_align = Alignment(horizontal='center', vertical='center')
    thin      = Side(style='thin', color='C0C8D8')
    hdr_bord  = Border(left=thin, right=thin, bottom=thin)

    # ★D-1(2026-10-14 中樞裁):db.get_ie_model_detail 回的是單一 {'header': {...}},
    #   舊碼讀 result['model_name'] / result['headers'] → 五個角色全 KeyError 500。改吃真形狀。
    hd = result['header']
    model_name = hd.get('model_name') or 'model'
    for sheet_name in (hd.get('sheets') or []):
        ws = wb.create_sheet(str(sheet_name)[:31] or 'sheet')
        g = db.get_ie_sheet_grid(header_id, sheet_name).get('grid', {})
        for rk in sorted(g):
            for ck in sorted(g[rk]):
                ws.cell(row=int(rk), column=int(ck), value=g[rk][ck].get('v'))
    if not wb.sheetnames:
        ws = wb.create_sheet('IE')
        ws.cell(row=1, column=1, value='（尚無明細數據）')

    # Summary sheet
    ws_sum = wb.create_sheet('MP 彙總')
    sum_headers = ['EOLR', 'ART 列表', '裁斷MP', '針車MP', '成型MP', '庫存MP', '來源']
    for ci, ch in enumerate(sum_headers, 1):
        cell = ws_sum.cell(row=1, column=ci, value=ch)
        cell.font = hdr_font; cell.fill = hdr_fill; cell.alignment = hdr_align; cell.border = hdr_bord
    ep = hd.get('epph') or {}
    ws_sum.cell(row=2, column=1, value=hd.get('eolr'))
    ws_sum.cell(row=2, column=2, value=', '.join(hd.get('arts', [])))
    ws_sum.cell(row=2, column=3, value=ep.get('cutting') or None)
    ws_sum.cell(row=2, column=4, value=ep.get('stitching') or None)
    ws_sum.cell(row=2, column=5, value=ep.get('assembly') or None)
    ws_sum.cell(row=2, column=6, value=ep.get('stock') or None)
    ws_sum.cell(row=2, column=7, value=ep.get('source', ''))
    for ci, w in enumerate([8, 30, 10, 10, 10, 10, 16], 1):
        ws_sum.column_dimensions[ws_sum.cell(1,ci).column_letter].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    safe_name = model_name[:30].replace('/', '-').replace('\\', '-')
    filename = f'IE_{safe_name}.xlsx'
    return send_file(buf, as_attachment=True, download_name=filename,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/api/ie/export/standard', methods=['GET'])
def ie_export_standard():
    """IE 標準輸出（唯一鍵 Model+ART+EOLR）· per-version 2026-12-12
    規格：ie-export-button-spec-v2 · print/pdf=excel-gold · per-version-ruling
    format=xlsx|pdf|print（三通道同金樣殼）；編輯員+；草稿可輸出；可選 stage_id。
    不冒充舊 /api/ie/export/<header_id>；產能導出仍走 /capacity。
    """
    err = _require_editplus()
    if err:
        return err
    if not _unit_allowed('export', True):
        return _unit_403('export')
    from flask import send_file, Response
    try:
        import ie_standard_export as iex
    except ImportError:
        return jsonify({'ok': False, 'error': 'ie_standard_export module missing'}), 500

    header_id = request.args.get('header_id', type=int)
    art = (request.args.get('art') or '').strip()
    eolr = request.args.get('eolr', type=int)
    stage_id = request.args.get('stage_id', type=int)
    fmt = (request.args.get('format') or 'xlsx').strip().lower()
    if not header_id or not art:
        return _bad('header_id and art required')
    if fmt not in ('xlsx', 'pdf', 'print'):
        return _bad('format must be xlsx|pdf|print')

    payload = iex.build_export_payload(header_id, art, eolr, stage_id=stage_id)
    if not payload.get('ok'):
        return jsonify(payload), 404
    stem = payload['meta']['filename_stem']

    if fmt == 'print':
        html = iex.build_print_html(payload)
        return Response(html, mimetype='text/html; charset=utf-8')

    if fmt == 'xlsx':
        if not HAS_XLSX:
            return jsonify({'ok': False, 'error': 'openpyxl not installed'}), 500
        data = iex.build_xlsx_bytes(payload)
        bio = __import__('io').BytesIO(data)
        resp = send_file(
            bio,
            as_attachment=True,
            download_name=f'{stem}.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        # #16 檔名含中文「審核｜未審核」：補 RFC5987，避免部分瀏覽器亂碼／下載失敗
        from urllib.parse import quote
        resp.headers['Content-Disposition'] = (
            f"attachment; filename=\"export.xlsx\"; filename*=UTF-8''{quote(stem + '.xlsx')}"
        )
        return resp

    try:
        data = iex.build_pdf_bytes(payload)
    except RuntimeError as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    except Exception as e:
        return jsonify({'ok': False, 'error': f'pdf build failed: {e}'}), 500
    bio = __import__('io').BytesIO(data)
    resp = send_file(bio, as_attachment=True, download_name=f'{stem}.pdf', mimetype='application/pdf')
    from urllib.parse import quote
    resp.headers['Content-Disposition'] = (
        f"attachment; filename=\"export.pdf\"; filename*=UTF-8''{quote(stem + '.pdf')}"
    )
    return resp


@app.route('/api/ie/export/capacity', methods=['GET'])
def ie_export_capacity():
    """Task E/G: IE 產能彙總表導出（36 欄，欄名回源自 數據源-IE标准）。
    Task G 定案：36 全欄；取值來源=IE 鎖定版+offline 撥人；缺真實資料時產能/人數欄留空(BLOCKED)。
    admin/manager 限定（前端按鈕亦限定，此處後端強制擋）。"""
    # ★2026-10-07(Jim 裁,`權限總表.md` 35):四個角色(含 viewer、agent)都可匯出 IE Excel,但匯出一律留記錄(見 _activity_after)。
    #   原本 manager 以上才行(B-2 格 27「viewer ❌」)—— 已被這一裁取代,原文留在 10_SPEC 15-6a-1。
    if not _auth_user():
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    if not _unit_allowed('export', True):   # Task T：導出 單元雙層防線(只擋「明確設了矩陣」的帳號)
        return _unit_403('export')
    if not HAS_XLSX:
        return jsonify({'ok': False, 'error': 'openpyxl not installed'}), 500
    import io, openpyxl
    from openpyxl.styles import Font, PatternFill
    from flask import send_file
    data = db.export_ie_capacity()
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'IE產能彙總'
    ws.append(data['columns'])
    for c in ws[1]:
        c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1E3A5F')
    from openpyxl.comments import Comment
    for r in data['rows']:
        ws.append([r.get(col, '') for col in data['columns']])
        # ★1045 條 1:部分未填實際人數的欄,在該儲存格寫註解『有 N 列未填實際人數』(不新增欄、36 欄不動;完全沒填的欄留空,不是 0)
        for col, n in (r.get('_missing') or {}).items():
            ci = data['columns'].index(col) + 1
            ws.cell(row=ws.max_row, column=ci).comment = Comment(
                ('有 %d 段完全沒填實際人數,CSA 只加了有填的段' % n) if col == 'CSA标准人数' else ('有 %d 列未填實際人數(未填的列不計入、不用理論人數頂替)' % n), 'IE系統')
    bio = io.BytesIO(); wb.save(bio); bio.seek(0)
    return send_file(bio, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                     as_attachment=True, download_name='IE_capacity_summary.xlsx')

@app.route('/api/ie/cutting', methods=['GET'])
def ie_cutting_api():
    art  = request.args.get('art', '').strip() or None
    flag = request.args.get('flag', '').strip() or None
    return jsonify(db.get_ie_cutting_process(art=art, flag=flag))

@app.route('/api/ie/cutting/arts', methods=['GET'])
def ie_cutting_arts_api():
    return jsonify(db.get_ie_cutting_arts())

@app.route('/api/ie/<int:header_id>/process', methods=['GET'])
def ie_process_by_header(header_id):
    if not _header_exists(header_id): return _nf('鞋型不存在')
    segment = request.args.get('segment', 'cutting')
    return jsonify(db.get_ie_process_by_header(header_id, segment))

@app.route('/api/ie/cell/<int:header_id>', methods=['GET'])
def ie_cell_data(header_id):
    if not _header_exists(header_id): return _nf('鞋型不存在')
    segment = request.args.get('segment', 'cutting')
    eolr    = request.args.get('eolr', 120)
    stage_id = request.args.get('stage_id', type=int)  # 版本控制: 指定版本，省略=有效版本
    return jsonify(db.get_ie_cell_data(header_id, segment, eolr, stage_id,
                                       locked_only=_ie_locked_only()))

@app.route('/api/ie/<int:header_id>/can_edit', methods=['GET'])
def ie_can_edit(header_id):
    ok, _ = _can_edit_ie(header_id)
    return jsonify({'can_edit': ok})

@app.route('/api/bianzhi/can_edit', methods=['GET'])
def bianzhi_can_edit():
    u = _auth_user()
    can = bool(u and u['role'] in ('admin', 'manager'))
    return jsonify({'can_edit': can})

@app.route('/api/ie/stages/<int:header_id>', methods=['GET', 'POST'])
def ie_stages(header_id):
    if request.method == 'POST':
        ok, err = _can_edit_ie(header_id)
        if not ok: return err
        d = request.get_json(force=True)
        return jsonify(db.create_ie_stage(
            header_id, d.get('stage_name', '新版本'), d.get('source_stage_id')))
    return jsonify(db.get_ie_stages(header_id, locked_only=_ie_locked_only()))

@app.route('/api/ie/cell/save', methods=['POST'])
def ie_cell_save():
    d = request.get_json(silent=True) or {}
    try:
        cell_id = int(d.get('cell_id'))
    except (TypeError, ValueError):
        return _bad('cell_id 需為有效整數')
    d['cell_id'] = cell_id
    # ★★U23 修（中樞 2026-08-12 裁定）：**權限檢查一律排在存在性檢查之前**。
    #   病（UAT U23 實得）：原順序是「先查 `get_header_id_by_process` → 查無回 **404**」，
    #   權限檢查排在它後面 → `read_only` 打**不存在**的 id 得 404、打**存在**的 id 得 403。
    #   **這個 404/403 的差異本身就是一支存在性探測器**：無權限的帳號可以逐一試 id，
    #   用回應碼把「哪些工序格存在」掃出來（資訊洩漏）。
    #   ★角色閘用 `_require_ie_editor()`（admin/data_entry，manager 403）—— 它**不需要 hid**，
    #     所以擺得到存在性檢查前面。分派範圍仍由下方 `_can_edit_ie(hid)` 負責（要 hid，只能在後面）。
    #   ∴ 兩段式：先「你這個角色根本不能改」→ 403；再「這一格存不存在」→ 404；
    #     最後「這一格有沒有派給你」→ 403。
    err = _require_ie_editor()
    if err: return err
    hid = db.get_header_id_by_process(cell_id)
    if hid is None:
        return _nf('工序格不存在')
    ok, err = _can_edit_ie(hid)
    if not _unit_allowed_edit('ie_edit', ok):        # Task T：IE編輯 單元雙層防線
        return err if err else _unit_403('ie_edit')
    return jsonify(db.save_ie_edit(
        d.get('cell_id'), d.get('stage_id'),
        d.get('field'), d.get('value'), d.get('user', 'anonymous')
    ))

@app.route('/api/ie/cell/approve', methods=['POST'])
def ie_cell_approve():
    err = _require_manager_only()          # GATE-1：審核類 → manager+
    if err: return err
    d = request.get_json(silent=True) or {}
    if d.get('log_id') is None:
        return _bad('log_id required')
    return jsonify(db.approve_ie_edit(d.get('log_id'), d.get('approver', 'system')))

@app.route('/api/ie/cell/add_row', methods=['POST'])
def ie_cell_add_row():
    d = request.get_json(silent=True) or {}
    if d.get('header_id') is None:
        return _bad('header_id required')
    if not _header_exists(d.get('header_id')):
        return _nf('鞋型不存在')
    ok, err = _can_edit_ie(d.get('header_id'))
    if not ok: return err
    return jsonify(db.add_ie_process_row(
        d.get('header_id'), d.get('segment'), d.get('zone'),
        d.get('process_name', '新工序'), d.get('standard_time'),
        d.get('stage_id'), d.get('user', 'demo'),
        d.get('part_name'), d.get('tct'),
        mat_cat=d.get('mat_cat'),
        process_name_zh=d.get('process_name_zh'),
        cut_per_hour=d.get('cut_per_hour'),
        qty_per_pair=d.get('qty_per_pair'),
        layers_per_cut=d.get('layers_per_cut'),
        actual_operators=d.get('actual_operators'),
        normal_time=d.get('normal_time'),
        allowance_pct=d.get('allowance_pct'),
        interlock_cut=d.get('interlock_cut'),
    ))

@app.route('/api/ie/cell/delete_row', methods=['POST'])
def ie_cell_delete_row():
    d = request.get_json(force=True)
    hid = db.get_header_id_by_process(d.get('process_id'))
    ok, err = _can_edit_ie(hid)
    if not ok: return err
    return jsonify(db.delete_ie_process_row(
        d.get('process_id'), d.get('stage_id'), d.get('user', 'demo')
    ))

@app.route('/api/ie/cell/insert_row', methods=['POST'])
def ie_cell_insert_row():
    d = request.get_json(force=True)
    hid = db.get_header_id_by_process(d.get('after_process_id'))
    ok, err = _can_edit_ie(hid)
    if not ok: return err
    return jsonify(db.insert_ie_process_row_after(
        d.get('after_process_id'),
        d.get('process_name', '新工序'),
        d.get('stage_id'), d.get('user', 'demo'),
        part_name=d.get('part_name'), tct=d.get('tct'),
        mat_cat=d.get('mat_cat'),
        process_name_zh=d.get('process_name_zh'),
        cut_per_hour=d.get('cut_per_hour'),
        qty_per_pair=d.get('qty_per_pair'),
        layers_per_cut=d.get('layers_per_cut'),
        actual_operators=d.get('actual_operators'),
        normal_time=d.get('normal_time'),
        allowance_pct=d.get('allowance_pct'),
        standard_time=d.get('standard_time'),
    ))

@app.route('/api/ie/cell/save_group', methods=['POST'])
def ie_cell_save_group():
    d = request.get_json(force=True)
    ok, err = _can_edit_ie(d.get('header_id'))
    if not ok: return err
    return jsonify(db.save_ie_process_group(
        d.get('header_id'), d.get('segment'), d.get('zone'),
        d.get('stage_id'), d.get('process_ids', []),
        d.get('headcount'), d.get('note', '')
    ))

@app.route('/api/ie/cell/update_group', methods=['POST'])
def ie_cell_update_group():
    d = request.get_json(force=True)
    hid = db.get_header_id_by_group(d.get('group_id'))
    ok, err = _can_edit_ie(hid)
    if not ok: return err
    return jsonify(db.update_ie_process_group(d.get('group_id'), d.get('headcount')))

@app.route('/api/ie/cell/delete_group', methods=['POST'])
def ie_cell_delete_group():
    d = request.get_json(force=True)
    hid = db.get_header_id_by_group(d.get('group_id'))
    ok, err = _can_edit_ie(hid)
    if not ok: return err
    return jsonify(db.delete_ie_process_group(d.get('group_id')))

@app.route('/api/ie/<int:header_id>/groups', methods=['GET'])
def ie_get_groups(header_id):
    if not _header_exists(header_id): return _nf('鞋型不存在')
    segment = request.args.get('segment', 'cutting')
    return jsonify(db.get_ie_process_groups(header_id, segment))

@app.route('/api/equipment_types', methods=['GET'])
def equipment_types_api():
    # 設備種類「可管理選項清單」：回 active 選項（依 sort_order）。下拉來源，任何登入者可讀。
    return jsonify(db.list_equipment_types())

@app.route('/api/machine_types', methods=['GET'])
def machine_types_api():
    # 機種二階字典（M020，源頭參考表）：回全部 63 列(segment/seq/name_zh/name_vi)。
    # ★★C-500（Jim 2026-08-18《所用工具》原檔到齊）：★接受 `?ie_segment=`。
    #   ★★兩層下拉的【第一層】= segment,★由【後端】決定 —— ★不在版面硬編。
    #     Stitching 20 / Assembly 29 / Stockfitting 14 ★合計 63(★與 Jim 的檔逐列相同)。
    #   ★★為什麼一定要有這個參數(★這就是本輪要修的缺陷之一):
    #     ★前端原本抓【全部 63 列】做成★**一張 `mtlist`**,★三段共用
    #     ⇒ ★★成型的格子裡選得到針車的機器(高单机…),★而畫面上看不出哪些不該出現。
    #     ★本檔原註解自己寫著「前端依 segment 分組並依該列製程段自動過濾第一階」——
    #     ★★而前端★從來沒有做那件事。★註解描述的是【意圖】,不是【實得】。
    #   ★不帶參數 → 維持原行為(回全部 63 列),★舊呼叫端一個位元不用改。
    if request.args.get('grouped'):
        # ★2026-10-07 兩個下拉:第一層可切段 ⇒ 三段一次給齊
        return jsonify(db.machine_types_grouped())
    seg = (request.args.get('ie_segment') or '').strip()
    if seg:
        return jsonify(db.machine_types_for_ie_segment(seg))
    return jsonify(db.list_machine_types())

# ── 2026-10-07 機器名稱維護(管 machine_type 表;規格書修正單_20261007_機器名稱 第二、三節)────────
#   權限照既有「設備種類」頁:manager / admin 可進可改;editor / viewer 進得去、只能看(沒有新增/儲存鈕)。
@app.route('/admin/machine-types')
def machine_types_page():
    if not _auth_user():
        return redirect('/login')
    return send_from_directory('..', 'machine_types_admin.html')


@app.route('/api/machine_types/admin', methods=['GET'])
def machine_types_admin_list_api():
    u = _auth_user()
    if not u:
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    r = db.machine_types_admin_list()
    r['can_edit'] = u['role'] in ('admin', 'manager')
    return jsonify(r)


@app.route('/api/machine_types', methods=['POST'])
def machine_types_add_api():
    if not _unit_allowed('base_data', _require_manager() is None):
        return _unit_403('base_data')
    err = _require_manager()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    r = db.add_machine_type(d.get('segment'), d.get('seq'), d.get('name_zh'), d.get('name_vi'), u.get('username', ''))
    return jsonify(r), (200 if r.get('ok') else 400)


@app.route('/api/machine_types/<int:mid>', methods=['PUT'])
def machine_types_update_api(mid):
    err = _require_manager()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    r = db.update_machine_type(mid, u.get('username', ''), segment=d.get('segment'), seq=d.get('seq'),
                               name_zh=d.get('name_zh'), name_vi=d.get('name_vi'), active=d.get('active'))
    return jsonify(r), (200 if r.get('ok') else (409 if r.get('referenced') else 400))


@app.route('/api/machine_types/<int:mid>', methods=['DELETE'])
def machine_types_delete_api(mid):
    err = _require_manager()
    if err: return err
    u = _auth_user() or {}
    r = db.delete_machine_type(mid, u.get('username', ''))
    return jsonify(r), (200 if r.get('ok') else (409 if r.get('referenced') else 400))


@app.route('/api/machine_types/log', methods=['GET'])
def machine_types_log_api():
    err = _require_manager()
    if err: return err
    return jsonify(db.machine_type_log_list())


# ── Task K：設備種類管理（manager/admin 限定；editor/read_only → 403） ─────────
@app.route('/admin/equipment-types')
def equipment_types_page():
    err = _require_manager()
    if err: return _deny_page()   # C-972 / 43-6
    return send_from_directory('..', 'equipment_types_admin.html')

@app.route('/api/equipment_types/admin', methods=['GET'])
def equipment_types_admin_list():
    err = _require_manager()
    if err: return err
    return jsonify(db.list_equipment_types_admin())

@app.route('/api/equipment_types', methods=['POST'])
def equipment_types_add():
    if not _unit_allowed('base_data', _require_manager() is None):   # Task T：基礎資料 單元雙層防線
        return _unit_403('base_data')
    d = request.get_json(force=True)
    return jsonify(db.add_equipment_type(d.get('name'), d.get('sort_order', 0)))

@app.route('/api/equipment_types/<int:tid>', methods=['PUT'])
def equipment_types_update(tid):
    err = _require_manager()
    if err: return err
    d = request.get_json(force=True)
    r = db.update_equipment_type(tid, d.get('name'), d.get('sort_order'), d.get('active'))
    if not r.get('ok') and r.get('referenced'):
        return jsonify(r), 409
    return jsonify(r)

@app.route('/api/equipment_types/<int:tid>', methods=['DELETE'])
def equipment_types_delete(tid):
    err = _require_manager()
    if err: return err
    r = db.delete_equipment_type(tid)
    if not r.get('ok') and r.get('referenced'):
        return jsonify(r), 409
    return jsonify(r)

# ── Task N：裁斷重算管理頁（admin 限定；預覽→執行→還原，取代 cmd 腳本派發） ───────
@app.route('/admin/recalc-cutting')
def recalc_cutting_page():
    err = _require_admin()
    if err: return _deny_page()   # C-972 / 43-6
    return send_from_directory('..', 'recalc_cutting_admin.html')

@app.route('/api/recalc/cutting/preview', methods=['GET'])
def recalc_cutting_preview_api():
    err = _require_admin()
    if err: return err
    return jsonify(db.recalc_cutting_preview())

@app.route('/api/recalc/cutting/apply', methods=['POST'])
def recalc_cutting_apply_api():
    return _closed_endpoint()   # 上線期間封閉(規格缺 6 支,見權限總表「上線期間封閉」列);原本的角色判斷在下面,留作解封時參考
    err = _require_admin()
    if err: return err
    r = db.recalc_cutting_apply(user=(_auth_user() or {}).get('username', 'admin'))
    if not r.get('ok') and r.get('busy'):
        return jsonify(r), 409
    return jsonify(r)

@app.route('/api/recalc/cutting/backups', methods=['GET'])
def recalc_cutting_backups_api():
    err = _require_admin()
    if err: return err
    return jsonify(db.recalc_cutting_backups())

@app.route('/api/recalc/cutting/rollback', methods=['POST'])
def recalc_cutting_rollback_api():
    return _closed_endpoint()   # 上線期間封閉(規格缺 6 支,見權限總表「上線期間封閉」列);原本的角色判斷在下面,留作解封時參考
    err = _require_admin()
    if err: return err
    d = request.get_json(force=True)
    r = db.recalc_cutting_rollback(d.get('backup_file'), user=(_auth_user() or {}).get('username', 'admin'))
    if not r.get('ok') and r.get('busy'):
        return jsonify(r), 409
    return jsonify(r)

@app.route('/api/ie/<int:header_id>/sum', methods=['GET'])
def ie_sum_api(header_id):
    if not _header_exists(header_id): return _nf('鞋型不存在')
    eolr = request.args.get('eolr', 120)
    return jsonify(db.get_ie_sum(header_id, eolr))

@app.route('/ie/<int:header_id>/sum')
def ie_sum_page(header_id):
    return send_from_directory('..', 'ie_sum.html')

@app.route('/api/ie/matrix', methods=['GET'])
def ie_matrix_api():
    return jsonify(db.get_ie_matrix())

# ── IE Zone Import ────────────────────────────────────────────────────────────

@app.route('/api/ie/import/search', methods=['GET'])
def ie_import_search():
    q = (request.args.get('q') or '').strip()
    if not q:
        return jsonify({'ok': True, 'results': []})
    exclude = request.args.get('exclude')
    exclude_id = int(exclude) if exclude and exclude.isdigit() else None
    results = db.search_ie_headers(q, exclude_id)
    return jsonify({'ok': True, 'results': results})

@app.route('/api/ie/import/zones', methods=['GET'])
def ie_import_zones():
    src = request.args.get('source_header_id')
    seg = request.args.get('segment', 'cutting')
    if not src or not src.isdigit():
        return jsonify({'ok': False, 'error': 'source_header_id required'}), 400
    zones = db.get_ie_import_zones(int(src), seg)
    return jsonify({'ok': True, 'zones': zones})

@app.route('/api/ie/import/apply', methods=['POST'])
def ie_import_apply():
    d = request.get_json(force=True)
    target_hid  = d.get('target_header_id')
    source_hid  = d.get('source_header_id')
    segment     = d.get('segment')
    zone        = d.get('zone')
    overwrite   = bool(d.get('overwrite', False))
    if not all([target_hid, source_hid, segment, zone]):
        return jsonify({'ok': False, 'error': '缺少必要參數'}), 400
    target_hid = int(target_hid)
    source_hid = int(source_hid)
    ok, err = _can_edit_ie(target_hid)
    if not _unit_allowed_edit('import', ok):         # Task T：匯入 單元雙層防線
        return err if err else _unit_403('import')
    if source_hid == target_hid:
        return jsonify({'ok': False, 'error': '來源與目標為同一鞋型'}), 400
    result = db.import_ie_zone(target_hid, source_hid, segment, zone, overwrite)
    return jsonify(result)

@app.route('/api/ie/update_mp', methods=['POST'])
def ie_update_mp():
    err = _require_manager_only()          # GATE-1：MP 覆寫 → manager+
    if err: return err
    data = request.get_json(silent=True) or {}
    header_id = data.get('header_id')
    if not header_id:
        return jsonify({'ok': False, 'error': 'header_id required'}), 400
    return jsonify(db.update_ie_mp(
        int(header_id),
        data.get('cutting'), data.get('stitching'),
        data.get('assembly'), data.get('stock')
    ))

# ── 勾選分配系統 (Allocation Phase 1) ───────────────────────────────────────────

# ★「輸入帳號名即登入」的 /api/allocation/login 與 /api/allocation/logout 已整個移除(帳號管理條 7a、13)。

@app.route('/api/allocation/me', methods=['GET'])
def alloc_me():
    u = _current_user()
    return jsonify({'ok': True, 'user': u})

@app.route('/api/allocation/units', methods=['GET'])
def alloc_units():
    return jsonify({'ok': True, 'units': db.ALLOCATION_UNITS})

@app.route('/api/allocation/leans', methods=['GET'])
def alloc_leans():
    return jsonify(db.get_allocation_leans(request.args.get('month')))

@app.route('/api/allocation/prefill', methods=['POST'])
def alloc_prefill():
    u = _current_user()
    if not u or u['role'] != 'admin':
        return jsonify({'ok': False, 'error': 'admin only'}), 403
    d = request.get_json(force=True) or {}
    hid = d.get('header_id')
    return jsonify(db.prefill_allocation(int(hid) if hid else None, d.get('month')))

@app.route('/api/allocation/items', methods=['GET'])
def alloc_items():
    u = _current_user()
    unit = request.args.get('unit') or None
    # unit_user is scoped to its own unit regardless of requested unit
    if u and u['role'] == 'unit_user':
        unit = u['unit']
    return jsonify(db.get_allocation_items(
        month=request.args.get('month'), unit=unit,
        lean=request.args.get('lean') or None,
        art=request.args.get('art') or None,
        header_id=request.args.get('header_id') or None))

@app.route('/api/allocation/check', methods=['POST'])
def alloc_check():
    mb = _matrix_block('select_parts')          # Task T：勾選部件 單元雙層防線（僅擋明確矩陣帳號）
    if mb: return mb
    u = _current_user()
    if not u:
        return jsonify({'ok': False, 'error': 'not logged in'}), 401
    d = request.get_json(force=True)
    item_id = d.get('id')
    item = db.get_allocation_item(item_id)
    if not item:
        return jsonify({'ok': False, 'error': 'item not found'}), 404
    # Backend-enforced unit permission (not just front-end hiding)
    if u['role'] != 'admin' and item.get('target_unit') != u['unit']:
        return jsonify({'ok': False,
                        'error': f"forbidden: {u['unit']} cannot edit {item.get('target_unit')}"}), 403
    return jsonify(db.set_allocation_check(item_id, d.get('is_checked'), u['username']))

@app.route('/api/allocation/csa_mp', methods=['GET'])
def alloc_csa_mp():
    return jsonify(db.get_csa_mp(
        lean=request.args.get('lean') or None,
        art=request.args.get('art') or None,
        eolr=request.args.get('eolr', 120),
        month=request.args.get('month')))

@app.route('/api/allocation/parts', methods=['GET'])
def alloc_parts():
    mb = _matrix_block('allocate')              # Task T：撥人 單元雙層防線（僅擋明確矩陣帳號）
    if mb: return mb
    u = _current_user()
    unit = request.args.get('unit') or None
    if u and u['role'] == 'unit_user':
        unit = u['unit']
    return jsonify(db.get_allocation_parts(
        month=request.args.get('month'),
        unit=unit,
        lean=request.args.get('lean') or None
    ))


@app.route('/api/allocation/export_ref', methods=['GET'])
def alloc_export_ref():
    """Download reference xlsx — format differs per unit type."""
    err = _require_manager()          # GATE-C902：匯出端點一律 manager+（10_SPEC 15-6a-1）
    if err: return err
    if not HAS_XLSX:
        return jsonify({'ok': False, 'error': 'openpyxl not installed'}), 500
    from flask import send_file
    import io, openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    unit = request.args.get('unit', '')
    month = request.args.get('month')
    data = db.get_allocation_parts(month=month, unit=unit or None)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = (unit[:28] if unit else '參考表')

    hdr_font = Font(bold=True, color='FFFFFF')
    hdr_fill = PatternFill('solid', fgColor='1A2744')
    lean_fill = PatternFill('solid', fgColor='0F1E38')
    thin = Side(style='thin', color='C0C8D8')
    bord = Border(left=thin, right=thin, bottom=thin, top=thin)
    ctr = Alignment(horizontal='center')

    # Unit-specific column definitions
    is_tongcai = unit == '同材共裁自動化' or not unit
    is_dianno  = unit == '電腦針車折邊'
    is_dacu    = unit == '打粗水洗照射'

    if is_dacu:
        headers = ['LEAN', '鞋型', 'ART', '訂單', '流程', 'TCT(秒/雙)', '需求人力', '勾選']
        col_widths = [8, 22, 10, 8, 22, 11, 11, 8]
    elif is_dianno:
        headers = ['LEAN', '鞋型', 'ART', '訂單', '配件', 'CT標準時間', 'Output', '理論人數', '勾選']
        col_widths = [8, 22, 10, 8, 22, 12, 9, 10, 8]
    else:  # 同材共裁 or all
        headers = ['LEAN', '鞋型', 'ART', '訂單', '部件名稱', 'Zone',
                   '刀數/H', '層數', '片數/雙', '總片數', 'CT秒/雙', 'Output', '理論人數', '勾選']
        col_widths = [8, 22, 10, 8, 22, 9, 9, 7, 9, 9, 9, 9, 9, 8]

    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=ci, value=h)
        c.font = hdr_font; c.fill = hdr_fill; c.border = bord; c.alignment = ctr

    ri = 2
    for lg in data.get('leans', []):
        lean_label = lg.get('lean') or '—'
        for mg in lg.get('models', []):
            order_qty = mg.get('order_qty') or 0
            for it in mg.get('items', []):
                ct = it.get('ct_sec')
                chk = '外移' if it.get('is_checked') else ('留CSA(主裁斷)' if it.get('is_csa_locked') else '留CSA')
                if is_dacu:
                    demand = round(order_qty * (ct or 0) / 3600 / 222, 2) if ct and order_qty else None
                    vals = [lean_label, mg.get('model_name', ''), mg.get('art', ''), order_qty,
                            it.get('part_name', ''), ct, demand, chk]
                elif is_dianno:
                    vals = [lean_label, mg.get('model_name', ''), mg.get('art', ''), order_qty,
                            it.get('part_name', ''), ct, it.get('output'), it.get('theory_mp'), chk]
                else:
                    vals = [lean_label, mg.get('model_name', ''), mg.get('art', ''), order_qty,
                            it.get('part_name', ''), it.get('zone', ''),
                            it.get('cut_per_hour'), it.get('layers'), it.get('qty_per_pair'),
                            it.get('total_pieces'), ct, it.get('output'), it.get('theory_mp'), chk]
                for ci, v in enumerate(vals, 1):
                    ws.cell(row=ri, column=ci, value=v).border = bord
                ri += 1
            # model subtotal
            n_cols = len(headers)
            sub_c = ws.cell(row=ri, column=n_cols - 1, value=mg.get('ie_mp'))
            sub_c.font = Font(bold=True)
            ws.cell(row=ri, column=n_cols, value='小計').font = Font(bold=True)
            ri += 1
        # LEAN footer
        c = ws.cell(row=ri, column=1, value=f'LEAN {lean_label} 合計')
        c.font = Font(bold=True, color='FFFFFF'); c.fill = lean_fill
        ws.merge_cells(start_row=ri, start_column=1, end_row=ri, end_column=3)
        ws.cell(row=ri, column=4,
                value=f'外移MP: {lg.get("allocated_mp")}  留CSA: {lg.get("csa_mp")}')
        ri += 1

    if ri == 2:
        ws.cell(row=2, column=1, value='（尚無資料 — 請先預填）')

    for ci, w in enumerate(col_widths, 1):
        ws.column_dimensions[ws.cell(1, ci).column_letter].width = w

    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    safe_unit = unit.replace('/', '_') if unit else 'all'
    return send_file(buf, as_attachment=True,
                     download_name=f'ref_{safe_unit}_{month or "all"}.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/api/allocation/export', methods=['GET'])
def alloc_export():
    err = _require_manager()          # GATE-C902：匯出端點一律 manager+（10_SPEC 15-6a-1）
    if err: return err
    if not HAS_XLSX:
        return jsonify({'ok': False, 'error': 'openpyxl not installed'}), 500
    unit = request.args.get('unit', '')
    if unit not in db.ALLOCATION_UNITS:
        return jsonify({'ok': False, 'error': 'unknown unit'}), 400
    month = request.args.get('month')
    data = db.get_allocation_export_rows(unit, month)
    import io, openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from flask import send_file
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = unit[:28]
    hdr_font = Font(bold=True, color='FFFFFF')
    hdr_fill = PatternFill('solid', fgColor='1A2744')
    thin = Side(style='thin', color='C0C8D8'); bord = Border(left=thin, right=thin, bottom=thin, top=thin)
    if unit == '打粗水洗照射':
        headers = ['LEAN', 'ART', '工序', 'TCT', '需求人力(=訂單÷(3600÷TCT)÷222)']
        keys = lambda r: [r.get('lean') or '', r.get('art') or '', r.get('process') or '',
                          r.get('tct'), r.get('headcount')]
    else:
        headers = ['LEAN', 'ART', '部件', '工序', 'TCT', '理論MP']
        keys = lambda r: [r.get('lean') or '', r.get('art') or '', r.get('part_name') or '',
                          r.get('process') or '', r.get('tct'), r.get('theory_mp')]
    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=ci, value=h)
        c.font = hdr_font; c.fill = hdr_fill; c.border = bord
        c.alignment = Alignment(horizontal='center', vertical='center')
    for ri, r in enumerate(data.get('rows', []), 2):
        for ci, v in enumerate(keys(r), 1):
            ws.cell(row=ri, column=ci, value=v)
    if not data.get('rows'):
        ws.cell(row=2, column=1, value='（尚無已勾選外移工序 — 先在 /allocation 勾選並由 admin 預填）')
    for ci in range(1, len(headers) + 1):
        ws.column_dimensions[ws.cell(1, ci).column_letter].width = 22 if ci == len(headers) else 14
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    fname = {'同材共裁自動化': 'unit_同材共裁.xlsx', '電腦針車折邊': 'unit_電腦針車.xlsx',
             '打粗水洗照射': 'unit_打粗水洗.xlsx'}[unit]
    return send_file(buf, as_attachment=True, download_name=fname,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

# ── DS-03 OB ─────────────────────────────────────────────────────────────────

@app.route('/api/ds03/save', methods=['POST'])
def save_ob():
    err = _require_ie_editor()
    if err: return err
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _bad('請提供 JSON 物件')
    return jsonify(db.save_ob_record(data))

@app.route('/api/ds03/load', methods=['GET'])
def load_ob():
    art  = request.args.get('art', '')
    eolr = request.args.get('eolr', 60)
    run  = request.args.get('run', 1)
    if not art:
        return jsonify({'ok': False, 'error': 'art is required'}), 400
    return jsonify(db.load_ob_record(art, eolr, run))

@app.route('/api/ds03/list', methods=['GET'])
def list_ob():
    return jsonify(db.list_ob_records())

@app.route('/api/ds03/delete', methods=['DELETE'])
def delete_ob():
    err = _require_ie_editor()
    if err: return err
    art  = request.args.get('art', '')
    if not art:
        return _bad('art is required')
    eolr = request.args.get('eolr', 60)
    run  = request.args.get('run', 1)
    return jsonify(db.delete_ob_record(art, eolr, run))

@app.route('/api/ds03/add_art', methods=['POST'])
def add_art():
    err = _require_art_adder()
    if err: return err
    data = request.get_json(silent=True) or {}
    art = str(data.get('art', '')).strip()
    header_id = data.get('header_id')
    if not art or not header_id:
        return jsonify({'ok': False, 'error': 'art and header_id required'}), 400
    # IE-O04：ART 已在別 Model → 409（與 /api/model/<id>/add_art 同 `_dup_json`）
    return _dup_json(db.add_art_to_header(art, int(header_id)))

# ── Lookup ────────────────────────────────────────────────────────────────────

@app.route('/api/lookup/all', methods=['GET'])
def get_lookup():
    return jsonify(db.get_all_lookup())

@app.route('/api/lookup/add', methods=['POST'])
def add_lookup():
    err = _require_art_adder()
    if err: return err
    data = request.get_json(silent=True) or {}
    miss = _need(data, 'viet', 'zh')
    if miss: return _bad(f'缺少必填欄位：{miss}')
    return jsonify(db.add_lookup_entry(data.get('viet',''), data.get('zh','')))

# ── DS-02 cross-table helper ─────────────────────────────────────────────────

@app.route('/api/ds02/epph', methods=['GET'])
def get_epph():
    art = request.args.get('art', '')
    if not art:
        return jsonify({'ok': False, 'error': 'art is required'}), 400
    return jsonify(db.get_epph_by_art(art))

# ── Import Admin ──────────────────────────────────────────────────────────────

# ── 資料匯入後台（manager/admin 限定；editor/read_only → 403） ────────────────
#   ★補閘（2026-08-12，中樞指示收回後重排）：本頁原是 `/admin*` 家族裡**唯一沒有頁面級閘**
#     的一頁（`/admin/users`、`/admin/equipment-types` 皆 `_require_manager`，
#     `/admin/recalc-cutting` 是 `_require_admin`）。
#   ★取 `_require_manager` 而非 `_require_admin` 的理由：本頁自己的寫入端點
#     `import_corrections` 已是 `_require_manager`，同頁兩種級別會讓「進得去卻按不動」，
#     不是更嚴而是更亂。
@app.route('/admin')
def admin_page():
    err = _require_manager()
    if err: return _deny_page()   # C-972 / 43-6
    return send_from_directory('..', 'import_admin.html')

@app.route('/api/stats', methods=['GET'])
def get_stats():
    return jsonify(db.get_db_stats())

@app.route('/api/ds02/upload', methods=['POST'])
def upload_ds02():
    # ★補閘（2026-08-12，中樞指示收回後重排）：本端點原**無任何 `_require_*`**，
    #   只有全域 `before_request(_require_login)` 擋未登入 → **任何已登入帳號（含 read_only）
    #   都能覆寫 ds02_fob 主檔**（`db.import_ds02_records` 對既有 art 是 UPDATE，不是 append）。
    #   ★對照組（判定依據，不是感覺）：同性質的 Excel 匯入 `/api/ds04/import` 一直是
    #     `_require_manager`。同一件事（上傳 xlsx 覆寫主檔）不該兩條路兩種答案。
    err = _require_manager_only()
    if err: return err
    if 'file' not in request.files:
        return jsonify({'ok': False, 'error': 'No file uploaded'}), 400
    f = request.files['file']
    if not f.filename:
        return jsonify({'ok': False, 'error': 'Empty filename'}), 400
    suffix = '.xlsx' if f.filename.lower().endswith('.xlsx') else '.xls'
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    tmp_path = tmp.name
    tmp.close()
    try:
        f.save(tmp_path)
        records, info = _parse_excel(tmp_path, DS02_COL_MAP, 'art')
        if records is None:
            return jsonify({'ok': False, 'error': info})
        result = db.import_ds02_records(records)
        result['file_info'] = info
        return jsonify(result)
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)})
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)

@app.route('/api/ds01/upload', methods=['POST'])
def upload_ds01():
    # ★補閘（2026-08-12，中樞指示收回後重排）：理由與 `upload_ds02` 逐字相同
    #   —— 原無任何 `_require_*`，read_only 可覆寫主檔。
    err = _require_manager_only()
    if err: return err
    if 'file' not in request.files:
        return jsonify({'ok': False, 'error': 'No file uploaded'}), 400
    f = request.files['file']
    if not f.filename:
        return jsonify({'ok': False, 'error': 'Empty filename'}), 400
    suffix = '.xlsx' if f.filename.lower().endswith('.xlsx') else '.xls'
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    tmp_path = tmp.name
    tmp.close()
    try:
        f.save(tmp_path)
        records, info = _parse_excel(tmp_path, DS01_COL_MAP, 'article_id')
        if records is None:
            return jsonify({'ok': False, 'error': info})
        result = db.import_ds01_records(records)
        result['file_info'] = info
        return jsonify(result)
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)})
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)

@app.route('/api/ds02/list', methods=['GET'])
def list_ds02():
    limit  = int(request.args.get('limit', 200))
    offset = int(request.args.get('offset', 0))
    return jsonify(db.list_ds02_records(limit, offset))

@app.route('/api/ds01/list', methods=['GET'])
def list_ds01():
    limit  = int(request.args.get('limit', 200))
    offset = int(request.args.get('offset', 0))
    return jsonify(db.list_ds01_records(limit, offset))

# ── DS-04 Schedule Analyzer ───────────────────────────────────────────────────

@app.route('/api/ds04/analyze', methods=['GET'])
def ds04_analyze():
    if not HAS_DS04:
        return jsonify({'ok': False, 'error': 'analyze_ds04 module not available'}), 500
    file_path = request.args.get('file', '').strip()
    dept      = request.args.get('dept', '').strip()
    group     = request.args.get('group', '').strip()
    try:
        eolr = int(request.args.get('eolr', 120))
    except ValueError:
        eolr = 120
    if not file_path:
        return jsonify({'ok': False, 'error': 'file parameter required'}), 400
    result = _ds04_analyze(file_path, dept, group, eolr)
    return jsonify(result)

# ── DS-05 大底課進度表 Analyzer ───────────────────────────────────────────────

@app.route('/api/ds05/analyze', methods=['GET'])
def ds05_analyze():
    if not HAS_DS05:
        return jsonify({'ok': False, 'error': 'analyze_ds05 module not available'}), 500
    file_path    = request.args.get('file', '').strip()
    group_filter = request.args.get('group', '').strip()
    if not file_path:
        return jsonify({'ok': False, 'error': 'file parameter required'}), 400
    result = _ds05_analyze(file_path, group_filter)
    return jsonify(result)

# ── 同材共裁 Analyzer ─────────────────────────────────────────────────────────

@app.route('/api/gongcai/analyze', methods=['GET'])
def gongcai_analyze():
    if not HAS_GONGCAI:
        return jsonify({'ok': False, 'error': 'analyze_gongcai module not available'}), 500
    file_path  = request.args.get('file', '').strip()
    group      = request.args.get('group', '').strip()
    ie_folder  = request.args.get('ie_folder', '').strip() or None
    try:
        eolr = int(request.args.get('eolr', 120))
    except ValueError:
        eolr = 120
    if not file_path:
        return jsonify({'ok': False, 'error': 'file parameter required'}), 400
    if not group:
        return jsonify({'ok': False, 'error': 'group parameter required'}), 400
    result = _gongcai_analyze(file_path, group, eolr, ie_folder)
    return jsonify(result)

# ── Result correction import ─────────────────────────────────────────────────

@app.route('/api/result/import_corrections', methods=['POST'])
def import_corrections():
    """
    Accept a corrected comparison_table.xlsx and write Jim's manual MP values
    to ob_epph (source='manual_correction').

    Expects multipart/form-data with file='comparison_table.xlsx'.
    Reads rows where 狀態 == 'MISMATCH' or 'MISSING_IE' and 結果表Cut/Stitch/Asm
    columns have values — those are Jim's corrected values.
    """
    err = _require_manager_only()          # GATE-1：回寫 ob_epph 更正 → manager+
    if err: return err
    if not HAS_XLSX:
        return jsonify({'ok': False, 'error': 'openpyxl not available'}), 500

    if 'file' not in request.files:
        return jsonify({'ok': False, 'error': 'file field required'}), 400

    f = request.files['file']
    with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
        f.save(tmp.name)
        tmp_path = tmp.name

    try:
        wb = openpyxl.load_workbook(tmp_path, data_only=True)
        ws = wb.active
        headers = [str(c.value or '').strip() for c in next(ws.iter_rows(max_row=1))]

        # Column indices (0-based after converting to list)
        def col(name):
            try: return headers.index(name)
            except ValueError: return None

        c_art    = col('ART')
        c_lean   = col('LEAN')
        c_qty    = col('訂單')
        c_status = col('狀態')
        c_rc     = col('結果表Cut')
        c_rs     = col('結果表Stitch')
        c_ra     = col('結果表Asm')

        if c_art is None:
            return jsonify({'ok': False, 'error': 'ART column not found'}), 400

        updated = []
        skipped = []

        conn = db.get_conn()
        ts = db.now_iso()

        for row in ws.iter_rows(min_row=2, values_only=True):
            art    = str(row[c_art] or '').strip() if c_art is not None else ''
            status = str(row[c_status] or '').strip() if c_status is not None else ''
            if not art or status == 'OK':
                continue

            def _fv(idx):
                if idx is None: return None
                v = row[idx]
                if v is None or str(v).strip() in ('', '-', 'None'): return None
                try: return float(v)
                except: return None

            ref_cut = _fv(c_rc)
            ref_s   = _fv(c_rs)
            ref_asm = _fv(c_ra)

            if ref_cut is None and ref_s is None and ref_asm is None:
                skipped.append(art)
                continue

            # Find or create ob_header for this ART via ob_articles (EOLR=120 default)
            h_row = conn.execute(
                '''SELECT a.header_id AS id FROM ob_articles a
                   WHERE a.art=? ORDER BY a.id DESC LIMIT 1''', (art,)
            ).fetchone()

            if h_row:
                header_id = h_row[0]
                e_row = conn.execute(
                    'SELECT id FROM ob_epph WHERE header_id=?', (header_id,)
                ).fetchone()
                if e_row:
                    fields = []
                    vals = []
                    if ref_cut is not None: fields.append('cutting=?');   vals.append(ref_cut)
                    if ref_s   is not None: fields.append('stitching=?'); vals.append(ref_s)
                    if ref_asm is not None: fields.append('assembly=?');  vals.append(ref_asm)
                    fields.append("source='manual_correction'")
                    conn.execute(
                        f'UPDATE ob_epph SET {",".join(fields)} WHERE header_id=?',
                        vals + [header_id]
                    )
                else:
                    conn.execute(
                        '''INSERT INTO ob_epph (header_id, cutting, stitching, assembly, stock, source)
                           VALUES (?,?,?,?,0,'manual_correction')''',
                        (header_id, ref_cut or 0, ref_s or 0, ref_asm or 0)
                    )
            else:
                cur = conn.execute(
                    '''INSERT INTO ob_header (model_name, season, material, category, eolr, run, created_at, updated_at)
                       VALUES ('', '', '', '', 120, 1, ?, ?)''', (ts, ts)
                )
                header_id = cur.lastrowid
                conn.execute(
                    'INSERT INTO ob_articles (header_id, art) VALUES (?,?)', (header_id, art)
                )
                conn.execute(
                    '''INSERT INTO ob_epph (header_id, cutting, stitching, assembly, stock, source)
                       VALUES (?,?,?,?,0,'manual_correction')''',
                    (header_id, ref_cut or 0, ref_s or 0, ref_asm or 0)
                )

            updated.append({'art': art, 'cut': ref_cut, 'stitch': ref_s, 'asm': ref_asm})

        conn.commit()
        conn.close()

        return jsonify({
            'ok': True,
            'updated': len(updated),
            'skipped': len(skipped),
            'rows': updated[:20],
        })

    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    finally:
        try: os.unlink(tmp_path)
        except: pass


@app.route('/ds04')
def ds04_page():
    return send_from_directory('..', 'ds04.html')

@app.route('/eolr-settings')
def eolr_settings_page():
    # ★編制表第三批第 12 條(M2 v3 e1 條 5「不維護組別(LEAN)↔EOLR 的對應關係」、驗收 8):
    #   線別×月份的 EOLR 維護介面移除 —— 不再送出 eolr_settings.html(檔案原地保留不刪),改顯示一頁說明。
    #   EOLR 改在編制表明細每一列的「IE EOLR」欄切換。
    html = ('<!DOCTYPE html><html lang="zh-TW"><head><meta charset="UTF-8"><title>EOLR 設定(已移除)</title></head>'
            '<body style="font-family:sans-serif;padding:24px"><h1>EOLR 設定已移除</h1>'
            '<p id="eolr-removed">線別 × 月份的 EOLR 不再維護(Jim 2026-10-15 定案:EOLR 是每一列的屬性,不是線的屬性)。</p>'
            '<p>要切換取哪一版 IE MP,請到 <a href="/bianche">廠務編制表</a> 明細每一列最前面的「IE EOLR」欄。</p></body></html>')
    return app.response_class(html, mimetype='text/html')

# ── 備份 / 還原 / 監控（Task FOUNDATION 1b·1e·1f·1g）──────────────────────────
# 全程畫面操作，不碰命令列。所有端點限 admin。
import db_backup as _bk


@app.route('/backup-admin')
def backup_admin_page():
    return send_from_directory('..', 'backup_admin.html')


@app.route('/api/backup/status', methods=['GET'])
def backup_status_api():
    err = _require_manager()
    if err:
        return err
    return jsonify({'ok': True, 'status': _bk.status()})


@app.route('/api/backup/settings', methods=['GET'])
def backup_settings_get_api():
    err = _require_manager()
    if err:
        return err
    return jsonify({'ok': True, 'settings': _bk.settings()})


@app.route('/api/backup/settings', methods=['POST'])
def backup_settings_post_api():
    err = _require_manager()
    if err:
        return err
    d = request.get_json(silent=True) or {}
    user = (_auth_user() or {}).get('username', '')
    off = (d.get('offsite_dir') or '').strip()
    if off:
        # 路徑當場驗證：存不到的路徑寧可現在擋，也不要等到災難當天才發現備份一直失敗。
        try:
            os.makedirs(off, exist_ok=True)
            probe = os.path.join(off, '.atlas_write_test')
            with open(probe, 'w') as f:
                f.write('ok')
            os.remove(probe)
        except OSError as e:
            return jsonify({'ok': False, 'error': f'異地資料夾無法寫入：{e}'}), 400
    freq = d.get('frequency', 'daily')
    if freq not in _bk.FREQ_HOURS:
        return jsonify({'ok': False, 'error': '頻率只能是 daily 或 every12h'}), 400
    try:
        keep = int(d.get('keep_days', 30))
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': '保留天數必須是數字'}), 400
    if not 1 <= keep <= 3650:
        return jsonify({'ok': False, 'error': '保留天數需在 1~3650 之間'}), 400
    db.set_setting(_bk.K_OFFSITE, off, user)
    db.set_setting(_bk.K_FREQ, freq, user)
    db.set_setting(_bk.K_KEEP, keep, user)
    return jsonify({'ok': True, 'settings': _bk.settings()})


@app.route('/api/backup/list', methods=['GET'])
def backup_list_api():
    err = _require_manager()
    if err:
        return err
    return jsonify({'ok': True, 'backups': _bk.list_backups()})


@app.route('/api/backup/run', methods=['POST'])
def backup_run_api():
    err = _require_manager()
    if err:
        return err
    try:
        return jsonify({'ok': True, 'result': _bk.backup()})
    except (OSError, RuntimeError, sqlite3.Error) as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@app.route('/api/backup/restore', methods=['POST'])
def backup_restore_api():
    err = _require_admin()
    if err:
        return err
    d = request.get_json(silent=True) or {}
    if not d.get('confirm'):
        return jsonify({'ok': False, 'error': '需二次確認（confirm=true）'}), 400
    name = d.get('name') or ''
    # 只接受清單內的檔名 → 擋路徑穿越（../../ 拿別的檔覆蓋正式庫）。
    allowed = {b['name']: b['path'] for b in _bk.list_backups()}
    if name not in allowed:
        return jsonify({'ok': False, 'error': '找不到這份備份（只能還原清單內的備份）'}), 400
    try:
        return jsonify({'ok': True, 'result': _bk.restore(allowed[name])})
    except (OSError, RuntimeError, sqlite3.Error) as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@app.route('/api/backup/peek', methods=['GET'])
def backup_peek_api():
    """1g 唯讀檢視：用 read-only 連線看最新資料，防誤改。"""
    err = _require_manager()
    if err:
        return err
    try:
        conn = db.get_ro_conn()
    except sqlite3.Error as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    try:
        tables = ['ie_process', 'ob_header', 'ie_sheet_data', 'allocation_item', 'ds04_orders']
        have = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        counts = {t: conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                  for t in tables if t in have}
        actual_headers = conn.execute(
            'SELECT COUNT(DISTINCT header_id) FROM ie_process '
            'WHERE actual_operators IS NOT NULL AND actual_operators <> 0').fetchone()[0] \
            if 'ie_process' in have else None
        return jsonify({'ok': True, 'readonly': True, 'db': db.DB_PATH,
                        'counts': counts, 'actual_headers': actual_headers})
    finally:
        conn.close()

@app.route('/bianche')
def bianche_page():
    return send_from_directory('..', 'bianche.html')

# ── 廠務組織編制表 (bianzhi) ──────────────────────────────────────────────────

@app.route('/api/bianzhi/flow_state', methods=['GET'])
def bianzhi_flow_state():
    # Task Y：編制表五步流程狀態（任何已登入者可讀）
    return jsonify(db.get_bianzhi_flow_state(request.args.get('month', '2026-06')))

@app.route('/api/bianzhi/summary', methods=['GET'])
def bianzhi_summary():
    month = request.args.get('month', '2026-06')
    return jsonify(db.get_bianzhi_summary(month))

@app.route('/api/bianzhi/detail', methods=['GET'])
def bianzhi_detail():
    month = request.args.get('month', '2026-06')
    return jsonify(db.get_bianzhi_detail(month))

@app.route('/api/bianzhi/lean_bianzhi', methods=['POST'])
def bianzhi_lean_bianzhi():
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True)
    return jsonify(db.set_bianche_model_manual(
        d.get('lean'), d.get('model_name'), d.get('month'),
        headcount=d.get('bianzhi')))

@app.route('/api/bianzhi/unit_manual', methods=['POST'])
def bianzhi_unit_manual():
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    miss = _need(d, 'month', 'unit', 'field')
    if miss: return _bad(f'缺少必填欄位：{miss}')
    return jsonify(db.set_bianzhi_unit_manual(d.get('month'), d.get('unit'), d.get('field'), d.get('value')))

@app.route('/api/bianzhi/monthly_manual', methods=['POST'])
def bianzhi_monthly_manual_post():
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True)
    return jsonify(db.set_bianzhi_monthly_manual(d.get('month'), d.get('key'), d.get('value')))

# ── DS-04 API ─────────────────────────────────────────────────────────────────

def _ds04_order_exists(order_id):
    try:
        c = db.get_conn(); r = c.execute('SELECT 1 FROM ds04_orders WHERE id=?', (order_id,)).fetchone(); c.close()
        return r is not None
    except Exception:
        return True

# ── Task IMP-FIX：DS-04 匯入間歇性失敗修復 ──────────────────────────────────
# 根因：①暫存檔用固定檔名 → 並發/重試/手快點兩次同時寫同一檔，openpyxl 讀到半寫檔
#      ②finally 無條件刪該固定檔 → 與另一個進行中的請求互相干擾
#      ③表頭中文寫死精確比對 → 有空白/全形/別名就對不上
_ds04_import_lock = threading.Lock()

def _norm_hdr(v):
    """表頭正規化：全形→半形、去空白、小寫。"""
    s = str(v or '')
    out = []
    for ch in s:
        o = ord(ch)
        if 0xFF01 <= o <= 0xFF5E: out.append(chr(o - 0xFEE0))    # 全形英數字/符號
        elif o == 0x3000: out.append(' ')                        # 全形空格
        else: out.append(ch)
    return ''.join(out).strip().lower().replace(' ', '').replace('　', '')

# 別名表（正規化後比對）：中文/簡體/英文/常見縮寫都對得上
_DS04_ALIASES = {
    '部門':     ['部門', '部别', '部別', 'dept', 'department'],
    'LEAN':     ['lean', '線別', '线别', '線别', 'leanline', 'line'],
    '鞋型名稱': ['鞋型名稱', '鞋型名称', '鞋型', 'model', 'modelname', 'style'],
    'ART':      ['art', '型體', '型体', 'artno', 'art#', 'artno.'],
    '訂單號':   ['訂單號', '订单号', '訂單', '订单', 'order', 'orderno', 'orderno.', 'po', 'pono'],
    '數量':     ['數量', '数量', 'qty', 'quantity', 'pcs', 'pairs'],
    '交期':     ['交期', 'delivery', 'deliverydate', 'due', 'duedate'],
    '外包鞋面': ['外包鞋面', '外包', 'outsource', 'outsourceupper'],
    '小時排量': ['小時排量', '小时排量', 'perhouroutput', 'per_hour_output', 'php', 'eolr', '小時產出'],
}

def _ds04_map_header(header):
    """回傳 {正規欄名: 欄索引}；容錯空白/全形/大小寫/別名。"""
    norm = [_norm_hdr(h) for h in header]
    idx = {}
    for canon, aliases in _DS04_ALIASES.items():
        want = [_norm_hdr(a) for a in aliases]
        for i, h in enumerate(norm):
            if h and h in want:
                idx[canon] = i
                break
    return idx

@app.route('/api/ds04/import', methods=['POST'])
def ds04_import_file():
    # Task BZ 流程①：DS-04 選檔上傳 → 覆蓋 + 變更記錄（決策①，database.ds04_import）
    err = _require_manager_only()
    if err: return err
    if not HAS_XLSX:
        return jsonify({'ok': False, 'error': 'openpyxl 未安裝'}), 400
    if 'file' not in request.files:
        return _bad('缺少上傳檔案（form field: file）')
    f = request.files['file']
    if not f or not f.filename:
        return _bad('未選擇檔案')

    # 併發保護：ds04_import 是整表覆蓋（DELETE+INSERT）→ 同時跑兩個會互相蓋。
    # 第二個請求明確排隊回覆，而不是撞檔失敗。
    if not _ds04_import_lock.acquire(blocking=False):
        return jsonify({'ok': False, 'error': '匯入進行中，請稍候再試'}), 409

    import openpyxl, tempfile, os as _os
    tmp = None
    wb = None
    try:
        # 每次上傳一個獨立暫存檔（含 pid + 隨機字串）→ 杜絕並發/重試撞檔讀到半寫檔
        fd, tmp = tempfile.mkstemp(suffix='.xlsx', prefix='ds04_%d_' % _os.getpid())
        _os.close(fd)
        f.save(tmp)                      # save() 會關檔 → 落磁碟完整
        if _os.path.getsize(tmp) == 0:
            return _bad('上傳檔為空檔（0 bytes）')

        try:
            wb = openpyxl.load_workbook(tmp, data_only=True, read_only=True)   # read_only：大檔快、不鎖
        except Exception as e:
            return _bad(f'DS-04 檔案無法解析（可能非 xlsx 或檔案毀損）：{type(e).__name__}: {e}')
        ws = wb.active
        rows = ws.iter_rows(values_only=True)
        try:
            header = list(next(rows))
        except StopIteration:
            return _bad('檔案無任何列（連表頭都沒有）')
        header = [('' if c is None else c) for c in header]

        idx = _ds04_map_header(header)
        need = ['LEAN', 'ART', '訂單號', '數量']
        missing = [k for k in need if k not in idx]
        if missing:
            return _bad(f'表頭需含 {need}；缺={missing}；實際={[str(h) for h in header[:10]]}')

        # 原子：全部解析+驗證通過才寫 DB；任一列有問題 → 明確錯誤含行號，DB 一列都不動
        records = []
        for ri, row in enumerate(rows, start=2):
            if not any(c is not None and str(c).strip() for c in row): continue
            g = lambda k: (row[idx[k]] if k in idx and idx[k] < len(row) else '')
            qty_raw = g('數量')
            try:
                qty = int(float(str(qty_raw).strip() or 0))
            except Exception:
                return _bad(f'第 {ri} 列「數量」不是數字：{qty_raw!r}')
            # tip-3／L-A：扁平 UI 允許空 LEAN（對齊路徑 A）；寫入 lean=''
            lean_val = str(g('LEAN') or '').strip()
            php_raw = g('小時排量') if '小時排量' in idx else ''
            records.append({'部門': g('部門') or '', 'LEAN': lean_val, '鞋型名稱': g('鞋型名稱') or '',
                            'ART': g('ART') or '', '訂單號': g('訂單號') or '', '數量': qty,
                            '交期': g('交期') or '', '外包鞋面': g('外包鞋面') or '',
                            '小時排量': php_raw})
        if not records:
            return _bad('檔案無資料列')
        # ★版本制（中樞裁定 2026-07-24#4）：**匯入寫名稱＝建立一個版本**，不再整表覆蓋。
        #   名稱從表單欄位 `version_name` 取（前端匯入時要求填）。沒填 → database 端明講擋下。
        return jsonify(db.ds04_import(records,
                                      user=(_auth_user() or {}).get('username', ''),
                                      version_name=(request.form.get('version_name') or '').strip()))
    except Exception as e:
        return _bad(f'DS-04 解析失敗：{type(e).__name__}: {e}')
    finally:
        try:
            if wb is not None: wb.close()          # read_only 模式須關檔才放得掉
        except Exception: pass
        if tmp:
            try: _os.remove(tmp)                   # 只刪自己那個檔，不碰別人的
            except Exception: pass
        _ds04_import_lock.release()

@app.route('/api/ds04/order', methods=['POST'])
def ds04_add_order():
    err = _require_manager_only()          # GATE-1：排程訂單寫入 → manager+
    if err: return err
    data = request.get_json(silent=True) or {}
    miss = _need(data, 'lean', 'model_name', 'art')
    if miss: return _bad(f'缺少必填欄位：{miss}')
    return jsonify(db.ds04_add_order(data))

@app.route('/api/ds04/order/<int:order_id>', methods=['PUT'])
def ds04_update_order(order_id):
    err = _require_manager_only()
    if err: return err
    if not _ds04_order_exists(order_id):
        return _nf('訂單不存在')
    data = request.get_json(silent=True) or {}
    return jsonify(db.ds04_update_order(order_id, data))

@app.route('/api/ds04/order/<int:order_id>', methods=['DELETE'])
def ds04_delete_order(order_id):
    err = _require_manager_only()
    if err: return err
    if not _ds04_order_exists(order_id):
        return _nf('訂單不存在')
    month = request.args.get('month', '')
    return jsonify(db.ds04_delete_order(order_id, month))

@app.route('/api/ds04/lock', methods=['GET'])
def get_ds04_lock():
    month = request.args.get('month', '2026-06')
    return jsonify(db.ds04_get_lock_status(month))

@app.route('/api/ds04/lock', methods=['POST'])
def lock_ds04():
    err = _require_manager_only()          # 鎖定/解鎖月份＝凍結生產資料 → manager+（與 eolr-settings 同級）
    if err: return err
    data = request.get_json(silent=True) or {}
    action = data.get('action', 'lock')
    month  = data.get('month', '2026-06')
    if action == 'unlock':
        return jsonify(db.ds04_unlock_month(month))
    # locked_by 一律取登入身分，不採客戶端送的值（否則可冒名鎖定）
    who = (_auth_user() or {}).get('username', '')
    return jsonify(db.ds04_lock_month(month, who))

@app.route('/api/eolr-settings', methods=['GET'])
def get_eolr_settings():
    month = request.args.get('month', '2026-06')
    return jsonify(db.get_eolr_settings(month))

@app.route('/api/eolr-settings', methods=['POST'])
def set_eolr_setting():
    err = _require_manager_only()          # GATE-1：基礎資料 → manager+
    if err: return err
    # ★編制表第三批第 12 條:線別×月份 EOLR 不再維護 → 一律回失敗、不寫庫(角色閘留在前面,政策表不變)
    return jsonify({'ok': False, 'error': '線別 × 月份的 EOLR 已不再維護(M2 v3 e1 條 5);請在編制表明細每一列切換 IE EOLR'}), 410
    data = request.get_json(silent=True) or {}
    miss = _need(data, 'lean')
    if miss: return _bad(f'缺少必填欄位：{miss}')
    return jsonify(db.set_eolr_setting(
        data.get('lean'), data.get('month', '2026-06'),
        data.get('eolr', 120), data.get('updated_by', '')
    ))

@app.route('/api/bianche', methods=['GET'])
def get_bianche():
    month = request.args.get('month', '2026-06')
    if not _valid_month(month):        # GATE-1 補丁：非法格式→400；合法(含空月)→200
        return _bad(f'month 格式非法（需 YYYY-MM）：{month!r}')
    return jsonify(db.get_bianche_data(month))

@app.route('/api/bianche/manual', methods=['POST'])
def set_bianche_manual():
    err = _require_manager_only()          # GATE-1：編制表寫入 → manager+
    if err: return err
    data = request.get_json(silent=True) or {}
    return jsonify(db.set_bianche_manual(
        data.get('lean'), data.get('month', '2026-06'),
        data.get('manager_mp', 0), data.get('headcount', 0),
        data.get('updated_by', '')
    ))

@app.route('/api/ds04/orders', methods=['GET'])
def ds04_orders():
    dept     = request.args.get('dept', '')
    lean     = request.args.get('lean', '')
    outsource = request.args.get('outsource', '')
    return jsonify(db.ds04_get_orders(
        dept=dept or None,
        lean=lean or None,
        outsource=outsource or None
    ))

@app.route('/api/ds04/filters', methods=['GET'])
def ds04_filters():
    return jsonify(db.ds04_get_filters())

@app.route('/api/ds04/export', methods=['GET'])
def ds04_export():
    # ★補閘（2026-08-12）：理由與 `/api/ie/export/<id>` 逐字相同 —— 原零角色判斷，
    #   read_only／viewer 可把整份排程訂單匯出帶走，違反 B-2 格 27。
    err = _require_manager()
    if err: return err
    if not HAS_XLSX:
        return jsonify({'ok': False, 'error': 'openpyxl not installed'}), 500
    dept     = request.args.get('dept', '')
    lean     = request.args.get('lean', '')
    outsource = request.args.get('outsource', '')
    result = db.ds04_get_orders(
        dept=dept or None, lean=lean or None, outsource=outsource or None
    )
    if not result['ok']:
        return jsonify(result), 500
    import io as _io
    from openpyxl.styles import Font, PatternFill
    wb2 = openpyxl.Workbook()
    ws2 = wb2.active
    ws2.title = 'DS04進度表'
    headers = ['部門', 'LEAN', '鞋型名稱', 'ART', '訂單號', '數量', '交期', '外包鞋面']
    ws2.append(headers)
    for cell in ws2[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill('solid', fgColor='DDEEFF')
    for r in result['rows']:
        ws2.append([
            r['dept'], r['lean'], r['model_name'], r['art'],
            r['order_no'], r['qty'], r['delivery_date'],
            'Y' if r['is_outsource_upper'] else ''
        ])
    buf = _io.BytesIO()
    wb2.save(buf)
    buf.seek(0)
    from flask import send_file
    return send_file(buf, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                     as_attachment=True, download_name='ds04_進度表.xlsx')

# ── User management (/admin/users) ───────────────────────────────────────────

@app.route('/admin/users')
def admin_users_page():
    err = _require_manager()
    if err: return _deny_page()   # C-972 / 43-6
    return send_from_directory('..', 'admin_users.html')

@app.route('/api/users', methods=['GET'])
def api_users_list():
    err = _require_manager()
    if err: return err
    me = _auth_user()
    return jsonify({'ok': True, 'users': db.list_users_for(me['role']), 'me': {'role': me['role'], 'username': me['username'],
                    'can_create': list(db.ACCOUNT_MANAGES.get(me['role'], ()))}})

def _acct_resp(r):
    if r.get('ok'):
        return jsonify({'ok': True})
    return jsonify({'ok': False, 'error': r.get('error')}), r.get('code', 400)

@app.route('/api/users', methods=['POST'])
def api_users_create():
    """帳號管理條 1~5:admin 只建 manager / agent;manager 只建 editor / viewer;不得同級或更高。"""
    err = _require_manager()
    if err: return err
    me = _auth_user()
    d = request.get_json(silent=True) or {}
    return _acct_resp(db.account_create(me['id'], d.get('username'), d.get('display_name'), d.get('role'), d.get('password')))

@app.route('/api/users/<int:uid>', methods=['PUT'])
def api_users_update(uid):
    """只能改:顯示名稱、停用/啟用。角色不能改;密碼走 /reset_password(上層只能重設,看不到)。"""
    err = _require_manager()
    if err: return err
    me = _auth_user()
    d = request.get_json(silent=True) or {}
    if not _user_exists(uid):
        return _nf('帳號不存在')
    if d.get('role') is not None or d.get('password'):
        return jsonify({'ok': False, 'error': '角色不能改;密碼請用「重設密碼」'}), 400
    if d.get('active') is not None:
        r = db.account_set_active(me['id'], uid, int(d.get('active')))
        if not r.get('ok'):
            return _acct_resp(r)
    if d.get('display_name') is not None:
        r = db.account_rename(me['id'], uid, d.get('display_name'))
        if not r.get('ok'):
            return _acct_resp(r)
    return jsonify({'ok': True})

@app.route('/api/users/<int:uid>/reset_password', methods=['POST'])
def api_users_reset_password(uid):
    err = _require_manager()
    if err: return err
    me = _auth_user()
    if not _user_exists(uid):
        return _nf('帳號不存在')
    d = request.get_json(silent=True) or {}
    return _acct_resp(db.account_reset_password(me['id'], uid, d.get('new_password')))

@app.route('/api/account_log', methods=['GET'])
def api_account_log():
    err = _require_manager()
    if err: return err
    me = _auth_user()
    return jsonify({'ok': True, 'log': db.account_log_list(me['role'])})

@app.route('/api/agent/query', methods=['POST'])
def api_agent_query():
    """agent 查詢功能(雛形,本階段不接 API):只有 admin 用得了;其他角色(含 manager)一律 403。"""
    err = _require_admin()
    if err: return err
    me = _auth_user()
    d = request.get_json(silent=True) or {}
    qn = (d.get('question') or d.get('q') or '').strip()
    if not qn:
        return jsonify({'ok': False, 'error': '請輸入問題'}), 400
    r = db.agent_answer(qn)                   # 只讀、本機現算;不接 API、不產生任何外部呼叫、不寫回任何原始資料
    db.agent_query_log_add(me['username'], qn, r['data_read'], r['text'])
    return jsonify({'ok': True, 'style': r['style'], 'answer': r['text'], 'data_read': r['data_read'],
                    'note': '雛形:只做固定的本機查詢,不接 API'})

@app.route('/api/agent/query_log', methods=['GET'])
def api_agent_query_log():
    err = _require_manager()
    if err: return err
    return jsonify({'ok': True, 'log': db.agent_query_log_list()})

@app.route('/agent-log')
def agent_log_page():
    err = _require_manager()
    if err: return _deny_page()
    return send_from_directory('..', 'agent_log.html')


# ── WD-IE-AI-01 / CHG-20261118-16：AI 整理資料本機試跑（乾淨輸入；不寫回；不接正式 API）──
def _wd_ie_ai_organize_mod():
    """Load verification/wd_ie_ai_01/organize.py without polluting package imports."""
    import importlib.util
    path = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'verification', 'wd_ie_ai_01', 'organize.py'))
    spec = importlib.util.spec_from_file_location('wd_ie_ai_01_organize', path)
    if spec is None or spec.loader is None:
        raise RuntimeError('organize.py missing')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@app.route('/ie/ai-organize')
def page_ie_ai_organize():
    """IE 畫面入口雛形：本機／mock 整理頁（需登入；不假接正式 AI）。"""
    if not session.get('user_id'):
        return redirect('/login')
    return send_from_directory('..', 'ie_ai_organize.html')


@app.route('/api/ie/ai/organize', methods=['POST'])
def api_ie_ai_organize():
    """需求句＋乾淨樣例／呼叫端 rows → 文字整理結果。

    - 不讀正式 IE 表當權威輸入（與 /api/agent/query 分開）
    - 不寫回任何 Model／IE／審核表
    - 不呼叫外部 AI API
    """
    if not session.get('user_id'):
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    d = request.get_json(silent=True) or {}
    demand = (d.get('demand') or d.get('question') or d.get('q') or '').strip()
    if not demand:
        return jsonify({'ok': False, 'error': '請輸入需求句'}), 400
    try:
        org = _wd_ie_ai_organize_mod()
        rows = d.get('rows')
        if rows is not None:
            if not isinstance(rows, list) or not rows:
                return jsonify({'ok': False, 'error': 'rows 必須為非空陣列'}), 400
            result = org.organize(demand, rows, source_label='caller-supplied rows (caller must be clean)')
        else:
            # 預設／明確要求：只吃乾淨 fixture
            result = org.organize_from_fixture(demand)
        # 明確拒絕寫回旗標被竄改
        result['write_back'] = False
        result['live_api'] = False
        result['mock'] = True
        return jsonify(result)
    except ValueError as e:
        return jsonify({'ok': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'ok': False, 'error': '整理失敗: ' + str(e)}), 500


def _agent_matrix_refusal(target):
    """agent 不設功能矩陣(規格書修正單_20261006_agent角色 條 1、3:權限等同 viewer,不得開任何寫入接口)。"""
    if target.get('role') == 'agent':
        return jsonify({'ok': False, 'error': 'agent 權限固定等同唯讀,不設功能矩陣'}), 400
    return None

@app.route('/api/users/<int:uid>/permissions', methods=['PUT'])
def api_users_permissions(uid):
    # Task T：設定帳號功能權限矩陣（只有「權責範圍內」的上層能動；admin 目標不可設）
    err = _require_manager()
    if err: return err
    me = _auth_user()
    target = db.get_user_by_id(uid)
    if not target:
        return jsonify({'ok': False, 'error': '帳號不存在'}), 404
    if target.get('role') == 'admin':
        return jsonify({'ok': False, 'error': 'admin 帳號不受矩陣限制（永遠全部）'}), 400
    refusal = _agent_matrix_refusal(target)
    if refusal: return refusal
    if not db.can_manage_role(me['role'], target.get('role')):
        return jsonify({'ok': False, 'error': '你沒有權限管理這個帳號'}), 403
    d = request.get_json(force=True) or {}
    units = d.get('units', [])
    if not isinstance(units, list):
        return jsonify({'ok': False, 'error': 'units 需為陣列'}), 400
    return jsonify(db.set_user_permissions(uid, units))

@app.route('/api/me/units', methods=['GET'])
def api_me_units():
    # Task T：目前帳號的有效功能單元（前端據此隱藏入口）
    u = _auth_user()
    if not u:
        return jsonify({'ok': False, 'units': [], 'all_units': db.UNITS, 'labels': db.UNIT_LABELS}), 401
    return jsonify({'ok': True, 'role': u.get('role'),
                    'units': sorted(db.get_user_units(u)),
                    'all_units': db.UNITS, 'labels': db.UNIT_LABELS})

@app.route('/api/users/<int:uid>', methods=['DELETE'])
def api_users_delete(uid):
    """帳號管理條 8:帳號不得刪除,只能停用(他過去的送審/核准/編輯記錄照原樣保留)。"""
    err = _require_manager()
    if err: return err
    return jsonify({'ok': False, 'error': '帳號不得刪除,只能停用'}), 403

# ── Test-output file downloads ───────────────────────────────────────────────

@app.route('/download/<path:filename>')
def download_test_output(filename):
    err = _require_manager()          # GATE-C902：下載端點一律 manager+（10_SPEC 15-6a-1）
    if err: return _deny_page()   # C-972 / 43-6
    from flask import send_from_directory
    safe = os.path.basename(filename)
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), 'test_output'),
        safe, as_attachment=True
    )

# ── Bianche CSA (model-level) + OCS/RB/QC + Alloc lock ──────────────────────

@app.route('/api/bianche/csa', methods=['GET'])
def bianche_csa():
    return jsonify(db.get_bianche_csa_data(request.args.get('month', '2026-06')))

@app.route('/api/bianche/model_manual', methods=['POST'])
def bianche_model_manual():
    err = _require_manager_only()          # GATE-1：編制表寫入 → manager+
    if err: return err
    d = request.get_json(silent=True) or {}
    return jsonify(db.set_bianche_model_manual(
        d.get('lean'), d.get('model_name'), d.get('month', '2026-06'),
        d.get('manager_mp'), d.get('headcount'), d.get('updated_by', '')
    ))

# ── 月度參數（單一設定處；中樞紅字令 2026-07-24：與版本制脫鉤，立刻出貨）───────────
@app.route('/api/month_params', methods=['GET'])
def month_params_get():
    """當月工作天／日工時 + 缺項清單（fail-loud 來源）。登入由全域守門。"""
    return jsonify(db.get_month_params(request.args.get('month')))

@app.route('/api/month_params', methods=['POST'])
def month_params_set():
    """寫工作天／日工時（源頭欄，手填色底）。0／負／非數字拒收。"""
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    return jsonify(db.set_month_params(d.get('month'), d.get('working_days'), d.get('daily_hours'),
                                       updated_by=u.get('username', '')))

@app.route('/api/allocation/demand', methods=['GET'])
def allocation_demand():
    """勾選表需求人數／移出人數（月度參數缺 → fail-loud 指名）。"""
    return jsonify(db.get_allocation_demand(request.args.get('month')))

# ── DS-04 版本制（M021 接線；中樞裁定 2026-07-24#4）──────────────────────────
@app.route('/api/ds04/versions', methods=['GET'])
def ds04_versions():
    """版本清單（供版本選單）。登入由全域 before_request 守門。"""
    return jsonify(db.list_ds04_versions())

@app.route('/api/ds04/version/current', methods=['GET'])
def ds04_version_current():
    """現用版 + **月度參數缺項清單**（fail-loud 的資料來源：缺什麼要指名）。"""
    return jsonify(db.get_current_version_info())

@app.route('/api/ds04/version/create', methods=['POST'])
def ds04_version_create():
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    return jsonify(db.create_ds04_version(d.get('name', ''), user=u.get('username', ''),
                                          make_current=bool(d.get('make_current', True))))

@app.route('/api/ds04/version/set_current', methods=['POST'])
def ds04_version_set_current():
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    return jsonify(db.set_current_ds04_version(d.get('version_id'), user=u.get('username', '')))

@app.route('/api/ds04/version/params', methods=['POST'])
def ds04_version_params():
    """月度參數**隨版本存**（工作天／每日工時；源頭欄，手填色底）。"""
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    return jsonify(db.set_ds04_version_params(d.get('version_id'),
                                              d.get('working_days'), d.get('daily_hours'),
                                              user=u.get('username', '')))

@app.route('/api/ds04/version/status', methods=['POST'])
def ds04_version_status():
    """編制表第二批第 9 條:版本狀態三態(未確認 / 已確認 / 已鎖定;M2 v3 b §⑮ C167)。只存狀態,不改月份鎖定行為。"""
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    return jsonify(db.set_ds04_version_status(d.get('version_id'), d.get('status'), user=u.get('username', '')))

@app.route('/api/ds04/version/rename', methods=['POST'])
def ds04_version_rename():
    """改版本名（manager+；名稱唯一；留痕）。"""
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    return jsonify(db.rename_ds04_version(d.get('version_id'), d.get('name', ''),
                                          user=u.get('username', '')))

@app.route('/api/ds04/version/delete', methods=['POST'])
def ds04_version_delete():
    """刪版本（manager+；★現用版／唯一版／非空版皆不得刪；留痕）。"""
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    return jsonify(db.delete_ds04_version(d.get('version_id'), user=u.get('username', '')))

@app.route('/api/bianzhi/group_manual', methods=['POST'])
def bianzhi_group_manual():
    """編製表手填值（協理給／編制）——**以合併群鍵為鍵**（M023；取數鍵＝Model 的配套）。

    ★舊端點 `/api/bianche/model_manual`（以鞋型名為鍵）保留不動：舊資料還要對帳。
      但前端自此改打本端點——鞋型名已不是鍵，繼續用它存會讓同名多列互相覆蓋。
    """
    err = _require_manager_only()          # GATE-1：編制表寫入 → manager+
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    _blank = lambda k: k in d and (d[k] is None or (isinstance(d[k], str) and not d[k].strip()))
    return jsonify(db.set_bianzhi_group_manual(
        d.get('lean'), d.get('group_key', ''), d.get('month', '2026-06'),
        None if _blank('manager_mp') else d.get('manager_mp'), None if _blank('headcount') else d.get('headcount'),
        d.get('updated_by') or u.get('username', ''),
        clear_manager_mp=_blank('manager_mp'), clear_headcount=_blank('headcount'),   # 第二批第 0 條:送空白 = 清成未填
        last_actual=None if _blank('last_actual') else d.get('last_actual'),          # 第三批第 11 條:上月實際(手填)
        clear_last_actual=_blank('last_actual')
    ))

@app.route('/api/bianzhi/row_eolr', methods=['POST'])
def bianzhi_row_eolr():
    """編制表第三批第 11 條(M2 v3 e1 條 4):手動切換某一列的 IE EOLR(60 / 120;送空 = 回到預設)。只有 manager。"""
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    return jsonify(db.set_bianzhi_row_eolr(d.get('month'), d.get('lean'), d.get('group_key'), d.get('eolr'),
                                           user=u.get('username', '')))

@app.route('/api/bianche/dept/<dept>', methods=['GET'])
def bianche_dept(dept):
    return jsonify(db.get_bianche_dept(dept, request.args.get('month', '2026-06')))

@app.route('/api/bianche/dept_hc', methods=['POST'])
def bianche_dept_hc():
    err = _require_manager_only()          # GATE-1：編制表寫入 → manager+
    if err: return err
    d = request.get_json(silent=True) or {}
    return jsonify(db.set_bianche_dept_hc(
        d.get('dept'), d.get('group'), d.get('month', '2026-06'),
        d.get('headcount'), d.get('shoe_detail', ''), d.get('updated_by', ''),
        section=d.get('section')          # 編制表第一批第 1 條:同名組要帶單位才分得開
    ))

@app.route('/api/bianche/lean_hc', methods=['GET'])
def bianche_lean_hc_get():
    return jsonify(db.get_bianche_lean_hcs(request.args.get('month', '2026-06')))

@app.route('/api/bianche/lean_hc', methods=['POST'])
def bianche_lean_hc_post():
    err = _require_manager_only()          # GATE-1：編制表寫入 → manager+
    if err: return err
    d = request.get_json(silent=True) or {}
    return jsonify(db.set_bianche_lean_hc(
        d.get('lean'), d.get('month', '2026-06'), d.get('headcount')
    ))

@app.route('/api/bianche/export', methods=['GET'])
def bianche_export_xlsx():
    # ★補閘（中樞 2026-08-12 裁：與 `/api/ie/export/<id>`、`/api/ds04/export` 同一類）：
    #   原**零角色判斷** → 任何已登入帳號（含 read_only／viewer）可把整份編制表匯出帶走，
    #   違反 B-2 格 27「Excel 匯出 viewer ❌」。
    err = _require_manager()
    if err: return err
    if not HAS_XLSX:
        return jsonify({'ok': False, 'error': 'openpyxl not installed'}), 500
    month = request.args.get('month', '2026-06')
    data = db.get_bianche_export_data(month)
    import io, openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, Protection
    from flask import send_file

    wb = openpyxl.Workbook()
    wb.security  # make sure security works
    thin = Side(style='thin', color='C5D0E0')
    bord = Border(left=thin, right=thin, bottom=thin, top=thin)
    hdr_font = Font(bold=True, color='FFFFFF')
    hdr_fill = PatternFill('solid', fgColor='1E3A5F')
    grey_fill = PatternFill('solid', fgColor='E8EEF8')
    ctr = Alignment(horizontal='center', vertical='center')
    lock_prot = Protection(locked=True)
    edit_prot = Protection(locked=False)

    def _hdr(ws, row, cols):
        for ci, h in enumerate(cols, 1):
            c = ws.cell(row=row, column=ci, value=h)
            c.font = hdr_font; c.fill = hdr_fill; c.border = bord; c.alignment = ctr; c.protection = lock_prot

    def _val(ws, row, col, v, editable=False, fmt=None):
        c = ws.cell(row=row, column=col, value=v)
        c.border = bord; c.protection = edit_prot if editable else lock_prot
        if editable: c.fill = PatternFill('solid', fgColor='FFFDE7')
        if fmt: c.number_format = fmt

    # === CSA Sheet ===
    LEAN_ORDER_LIST = [
        '1A','1B','1C','2A','2B','2C','3A','3B','3C','4A','4B','4C',
        '5A','5B','5C','6A','6B','6C','7A','7B','7C','8A','8B','8C',
        '9A','9B','9C','10A','10B','10C','11A1','11A2','11B1','11B2','11C'
    ]
    def _lean_key(l): i = LEAN_ORDER_LIST.index(l) if l in LEAN_ORDER_LIST else 999; return i

    ws = wb.active; ws.title = 'CSA'
    _hdr(ws, 1, ['LEAN','鞋型名稱','ART','訂單','裁斷MP','針車MP','成型MP','協理給','LEAN編制'])
    ri = 2
    csa_data = data.get('csa', {})
    rows = csa_data.get('rows', [])
    lean_hc = csa_data.get('lean_hc', {})
    by_lean = {}
    for r in rows:
        by_lean.setdefault(r['lean'], []).append(r)
    for lean in sorted(by_lean.keys(), key=_lean_key):
        lrows = by_lean[lean]
        lean_headcount = lean_hc.get(lean, 0)
        for i, r in enumerate(lrows):
            s = lambda v: round(float(v), 4) if v is not None else None
            hc_val = lean_headcount if i == 0 else None
            hc_ed  = i == 0
            for ci, (v, ed) in enumerate([
                (r['lean'], False), (r['model_name'], False), (r['arts'], False), (r['qty'], False),
                (s(r['cutting_mp']), False), (s(r['stitching_mp']), False), (s(r['assembly_mp']), False),
                (r['manager_mp'] or 0, True), (hc_val, hc_ed)
            ], 1):
                _val(ws, ri, ci, v, ed)
            ri += 1
    ws.protection.sheet = True; ws.protection.password = 'atlas2026'

    # === OCS / RB / QC sheets ===
    for dept_key, dept_data in [('OCS', data.get('ocs',{})), ('RB', data.get('rb',{})), ('QC', data.get('qc',{}))]:
        ws2 = wb.create_sheet(dept_key)
        _hdr(ws2, 1, ['部門','組別','鞋型明細','上月編制','本月編制'])
        ri = 2
        for sec in dept_data.get('sections', []):
            for g in sec.get('groups', []):
                _val(ws2, ri, 1, dept_key, False)
                _val(ws2, ri, 2, g.get('key', g['group']), False)   # 儲存鍵(同名組為「單位／組名」),匯入照鍵寫回
                _val(ws2, ri, 3, g.get('shoe_detail',''), True)
                _val(ws2, ri, 4, g.get('last_month_hc'), False)
                _val(ws2, ri, 5, g.get('this_month_hc', 0), True)
                ri += 1
        ws2.protection.sheet = True; ws2.protection.password = 'atlas2026'

    for ws_s in wb.worksheets:
        ws_s.column_dimensions['A'].width = 14
        ws_s.column_dimensions['B'].width = 22
        ws_s.column_dimensions['C'].width = 16

    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=f'廠務編制表_{month}.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/api/bianche/import_manual', methods=['POST'])
def bianche_import_manual():
    """Import xlsx: only read 協理給/編制/本月編制 columns."""
    # ★補閘（2026-08-12）：本端點原**零角色判斷**，只有全域 before_request(_require_login)
    #   擋未登入 → 任何已登入帳號（含 read_only，含 ALLOC_USERS 那組分派帳號）都能
    #   覆寫任意月份的編制表人力數字。
    #   判定依據是**對照組**，不是感覺：寫同一批資料的三支手填端點全部是 _require_manager
    #     - /api/bianche/model_manual (POST)  → set_bianche_model_manual
    #     - /api/bianche/lean_hc      (POST)  → set_bianche_lean_hc
    #     - /api/bianche/dept_hc      (POST)  → set_bianche_dept_hc
    #   而本端點下面正好就呼叫這同三支（見 CSA/OCS/RB/QC 迴圈）→ xlsx 這條路把 manager
    #   閘整個繞過去了。★不需繞過畫面：bianche.html 的匯入 <input type=file> 無條件渲染、
    #   不受該頁 _CAN_EDIT 管，唯讀帳號用滑鼠就做得到。
    err = _require_manager_only()
    if err: return err
    if not HAS_XLSX:
        return jsonify({'ok': False, 'error': 'openpyxl not installed'}), 500
    if 'file' not in request.files:
        return jsonify({'ok': False, 'error': 'file required'}), 400
    month = request.form.get('month', '2026-06')
    f = request.files['file']
    import io, openpyxl, tempfile, os as _os
    tmp = tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False)
    f.save(tmp.name); tmp.close()
    updated_csa = updated_dept = 0
    try:
        wb = openpyxl.load_workbook(tmp.name, data_only=True)
        # CSA sheet: cols A=LEAN B=model C=ART D=qty E=裁斷 F=針 G=成型 H=協理給 I=LEAN編制
        if 'CSA' in wb.sheetnames:
            ws = wb['CSA']
            seen_lean_hc = set()
            for row in ws.iter_rows(min_row=2, values_only=True):
                lean = str(row[0] or '').strip()
                model = str(row[1] or '').strip()
                if not lean or not model:
                    continue
                mgr = row[7]
                lean_hc_val = row[8]
                if mgr is not None:
                    db.set_bianche_model_manual(lean, model, month, mgr, None, 'import')
                    updated_csa += 1
                if lean_hc_val is not None and lean not in seen_lean_hc:
                    db.set_bianche_lean_hc(lean, month, lean_hc_val)
                    seen_lean_hc.add(lean)
        # OCS/RB/QC: cols A=dept B=group C=shoe_detail D=last_hc E=this_hc
        for dept_key in ['OCS','RB','QC']:
            if dept_key in wb.sheetnames:
                ws = wb[dept_key]
                for row in ws.iter_rows(min_row=2, values_only=True):
                    dept = str(row[0] or '').strip()
                    grp  = str(row[1] or '').strip()
                    shoe = str(row[2] or '').strip()
                    hc   = row[4]
                    if dept and grp and hc is not None:
                        db.set_bianche_dept_hc(dept, grp, month, hc, shoe, 'import')
                        updated_dept += 1
        return jsonify({'ok': True, 'updated_csa': updated_csa, 'updated_dept': updated_dept})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    finally:
        try: _os.unlink(tmp.name)
        except: pass

@app.route('/api/allocation/lock', methods=['GET'])
def alloc_lock_get():
    return jsonify(db.alloc_get_lock(request.args.get('month', '2026-06')))

@app.route('/api/allocation/lock', methods=['POST'])
def alloc_lock_post():
    return _closed_endpoint()   # 上線期間封閉(規格缺 6 支,見權限總表「上線期間封閉」列);原本的角色判斷在下面,留作解封時參考
    u = _current_user()
    if not u or u['role'] != 'admin':
        return jsonify({'ok': False, 'error': 'admin only'}), 403
    d = request.get_json(force=True) or {}
    month = d.get('month', '2026-06')
    if d.get('action') == 'unlock':
        return jsonify(db.alloc_unlock_month(month))
    return jsonify(db.alloc_lock_month(month, u.get('username', '')))


@app.route('/api/allocation/fix_defaults', methods=['POST'])
def alloc_fix_defaults():
    """Admin: set all non-裁斷機 items to is_checked=1 for a month."""
    return _closed_endpoint()   # 上線期間封閉(規格缺 6 支,見權限總表「上線期間封閉」列);原本的角色判斷在下面,留作解封時參考
    u = _current_user()
    if not u or u['role'] != 'admin':
        return jsonify({'ok': False, 'error': 'admin only'}), 403
    d = request.get_json(force=True) or {}
    month = d.get('month', '2026-06')
    return jsonify(db.alloc_fix_default_checked(month))

# ── Login / Logout / Me ──────────────────────────────────────────────────────

@app.route('/login')
def login_page():
    return send_from_directory('..', 'login.html')

@app.route('/api/login', methods=['POST'])
def api_login():
    d = request.get_json(force=True) or {}
    username = (d.get('username') or '').strip().lower()
    password = d.get('password') or ''
    user = db.verify_login(username, password)
    if not user:
        db.log_activity('login', '(未登入)', '', '登入失敗', username or '(空)', False, '帳號或密碼錯誤')
        return jsonify({'ok': False, 'error': '帳號或密碼錯誤'}), 401
    db.log_activity('login', user['username'], user['role'], '登入', user['username'], True)
    session['user_id'] = user['id']
    session['must_change'] = bool(user.get('must_change_password'))
    return jsonify({'ok': True, 'user': {
        'id': user['id'], 'username': user['username'],
        'display_name': user['display_name'], 'role': user['role']
    }, 'must_change_password': bool(user.get('must_change_password'))})

@app.route('/change-password')
def change_password_page():
    if not session.get('user_id'):
        return redirect('/login')
    return send_from_directory('..', 'change_password.html')

@app.route('/api/me/password', methods=['POST'])
def api_change_own_password():
    uid = session.get('user_id')
    if not uid:
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    d = request.get_json(silent=True) or {}
    r = db.change_own_password(uid, d.get('old_password'), d.get('new_password'))
    if r.get('ok'):
        session['must_change'] = False
        return jsonify({'ok': True})
    return jsonify({'ok': False, 'error': r.get('error')}), r.get('code', 400)

@app.route('/api/logout', methods=['POST'])
def api_logout():
    _u = _auth_user()
    if _u:
        db.log_activity('login', _u['username'], _u['role'], '登出', _u['username'], True)
    session.clear()
    return jsonify({'ok': True})

@app.route('/api/me', methods=['GET'])
def api_me():
    u = _auth_user()
    if not u:
        return jsonify({'ok': False, 'user': None})
    return jsonify({'ok': True, 'user': u})

# ── IE header EOLR / season update ──────────────────────────────────────────

@app.route('/api/ie/<int:header_id>/update_eolr', methods=['POST'])
def ie_update_eolr(header_id):
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    return _dup_json(db.update_ie_header_eolr(header_id, d.get('eolr', 120)))

@app.route('/api/ie/<int:header_id>/update_season', methods=['POST'])
def ie_update_season(header_id):
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    return jsonify(db.update_ie_header_season(header_id, d.get('season', '')))

@app.route('/api/ie/<int:header_id>/update_meta', methods=['POST'])
def ie_update_meta(header_id):
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    return jsonify(db.update_ie_header_meta(
        header_id,
        season=d.get('season'),
        material=d.get('material'),
    ))

@app.route('/api/ie/add_art', methods=['POST'])
def ie_add_art():
    # ★F-028（Jim 2026-08-01 更正 F-027）：**新增 ART 是編輯者做得到的事**。
    #   manager only 的是「建鞋型／刪鞋型／Model 管理／鎖定解鎖／審核」——新增 ART 不在其中。
    #   原本掛 _require_manager() → 編輯者 403（C-007c 動線實測 E-10 實得）。
    # ★IE-O04／備查 WD-IE-01：已掛別 Model 的 ART 再掛 → 409 + 指名現掛 Model（`_dup_json`）。
    err = _require_art_adder()
    if err: return err
    d = request.get_json(force=True) or {}
    return _dup_json(db.add_art_to_header(d.get('art', ''), d.get('header_id')))

# ── Model 車 v2（M022）：Model 唯一鍵層 + ART 移轉（只動歸屬指標，ie_process 零觸碰）──
@app.route('/api/models', methods=['GET'])
def api_models_list():
    return jsonify(db.list_models())  # 登入由全域 before_request(_require_login) 守門

@app.route('/api/arts', methods=['GET'])
def api_arts_list():
    """所有 ART（供三層 CRUD UI 掛 ART 選單）。?unassigned=1 只回未掛 Model 的。"""
    return jsonify(db.list_all_arts(unassigned_only=(request.args.get('unassigned') == '1')))

@app.route('/models')
def models_page():
    """三層 CRUD（鞋名/Model/ART）維護畫面（SPEC_bianche_IE §1.4；中樞 2026-07-29 第一交付點）。"""
    return send_from_directory('..', 'models.html')

def _assign_json(r):
    """指派前置條件不成立(Model 或 ART 為空)→ 422,不得回 200(⑨系統基本功能 第 5 條;指派前置條件修正單 條 2)。"""
    if isinstance(r, dict) and not r.get('ok') and r.get('code') in ('ASSIGN_PRECONDITION', 'ASSIGNED_ART_REMOVE'):
        return jsonify(r), 422      # 'ASSIGNED_ART_REMOVE' = 已指派的 header 被移走 ART/Model(Jim 2026-10-13),同為 422
    return jsonify(r)


def _dup_json(r):
    """唯一值重複(Model+ART+EOLR / model_key / ART 已在別的 Model)→ 409,不得回 200(⑨系統基本功能 第 5 條;唯一值重複修正單 v2 條 6)。"""
    if isinstance(r, dict) and not r.get('ok') and r.get('code') in db.UNIQUE_DUP_CODES:
        return jsonify(r), 409
    return jsonify(r)


@app.route('/api/model/create', methods=['POST'])
def api_model_create():
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    # MP 掛在 Model（SPEC_bianche_IE §1）：建 Model 時可帶**四段** MP（源頭欄，未帶＝None 未填）
    return _dup_json(db.create_model(d.get('model_key', ''), d.get('display_name', ''), u.get('username', ''),
                                     cutting_mp=d.get('cutting_mp'), stitching_mp=d.get('stitching_mp'),
                                     assembly_mp=d.get('assembly_mp'), stock_mp=d.get('stock_mp')))

@app.route('/api/model/<int:model_id>/add_art', methods=['POST'])
def api_model_add_art(model_id):
    """★c-2c 修復（129 上線直接阻斷）：把 ART 掛到 **Model** 底下，鍵是 model_id。

    原本畫面走 `/api/ie/add_art`（鍵＝header_id），而**新建的 Model 底下沒有 ob_header**
    → 前端傳 `hids[0]` ＝ undefined → header_id 送成 null → NOT NULL 拒收。
    129 現場 `model=0`，每個 Model 都是 manager 從零建的 → 第一個 ART 永遠掛不上。
    本端點沒有 ob_header 就當場建一顆，並依 F-064 把**第一個** ART 的內容導入成
    Model 的 IE 表本體（第二個以後只掛歸屬指標，內容不導入）。
    ★權限與 `/api/ie/add_art` 一致 ＝ `_require_editplus`（F-028：新增 ART 是編輯者做得到的事）。
    """
    err = _require_art_adder()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    # ★eolr 不再硬編 60：畫面沒傳就交給 database 依該 ART 自己那份 IE 的 eolr 推導
    #   （D-129-05：硬編 60 會讓 eolr=120 的既有 ART 依 F-059 搬不過來，導入 0 道）。
    return _dup_json(db.add_art_to_model(model_id, d.get('art', ''),
                                         eolr=d.get('eolr'),
                                         user=u.get('username', '')))


@app.route('/api/model/<int:model_id>/assign', methods=['POST'])
def api_model_assign(model_id):
    """把 **Model** 分派給編輯者（F-031／F-032；分派本體仍是既有的 header 層功能）。

    原本畫面走 `/api/ie/<hid>/assign` 而 hid 取自 `hids[0]`——新 Model 沒有 header →
    URL 變 `/api/ie/NaN/assign` → **405 The method is not allowed**（實測畫面訊息）。
    """
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return _assign_json(db.assign_model_to_user(model_id, d.get('user_id'),
                                                user=u.get('username', '')))


@app.route('/api/model/<int:model_id>/review/submit', methods=['POST'])
def api_model_review_submit(model_id):
    """把 **Model** 送審（F-029）。同上：原本綁 hids[0]，新 Model 一律送不出去。"""
    # err = _require_editor()
    # ★★C-1036（規格 8-4-18【三】①）:★上面那一行由【活碼】改成【註解】—— ★原文一個字都不刪。
    #   ★依據 8-4-16【四】M9 逐字【呼叫點 = 0】＋C-1032 / C-1033 紀律【舊那一行不得留成活碼】。
    #   ★★四個角色一格都沒變（★admin 動手之前本來就 403）⇒ ★★這不是改功能（G-207）。
    # ★★C-1034(規格 8-4-16【一】㈠①【三】①):★上面那一行【err = _require_editor()】
    #   ★已被 8-4-16 取代 · Jim · 2026-09-11 —— ★原文不刪。★★admin 一律 403。
    err = _require_submitter()
    if err: return err
    err = _require_model_assigned(model_id, '送審')      # A-1:沒被指派的 editor 不得送審(API 層)
    if err: return err
    u = _auth_user() or {}
    # ★★C-643(裁定 1 後半):★`stage_id` ＝【畫面上那一版】—— ★不帶就沿用舊行為(有效版本)。
    #   ★實得(C-642):不帶的時候 editor 停在初版送審,而記錄記到的是最新那一版。
    d = request.get_json(force=True, silent=True) or {}
    # ★7-2：必填未填會回 `incomplete` ＋ `missing`（指名到格）→ `_ie_write_result` 轉 400
    return _ie_write_result(db.submit_model_review(model_id, u.get('username', ''),
                                                   stage_id=_stage_arg(d),
                                                   eolr=d.get('eolr')))


@app.route('/api/model/<int:model_id>/review/withdraw', methods=['POST'])
def api_model_review_withdraw(model_id):
    """把 **Model** 的送審整批撤回（05 部二節 #7：待審 → 草稿）。

    ★權限與送審**同一道閘** `_require_editor`（04 部閘 3：admin ✅／manager ❌／
      data_entry ✅／read_only ❌）—— 送得出去卻撤不回來，等於把人鎖在待審狀態裡。
    ★為什麼不讓畫面逐 header 打 `/api/ie/review/withdraw`：送審是整個 Model 一起送的，
      逐 header 撤回會出現「一半撤回、一半還在待審」，而畫面判 pending 只要有一個就算
      —— 顯示還在待審、佇列裡卻少了幾筆，兩邊都對不起來。
    """
    # err = _require_editor()
    # ★★C-1036（規格 8-4-18【三】①）:★上面那一行由【活碼】改成【註解】—— ★原文一個字都不刪。
    #   ★依據 8-4-16【四】M9 逐字【呼叫點 = 0】＋C-1032 / C-1033 紀律【舊那一行不得留成活碼】。
    #   ★★四個角色一格都沒變（★admin 動手之前本來就 403）⇒ ★★這不是改功能（G-207）。
    # ★★C-1034(規格 8-4-16【一】㈠②【三】①):★上面那一行【err = _require_editor()】
    #   ★已被 8-4-16 取代 · Jim · 2026-09-11 —— ★原文不刪。
    #   ★撤回與送審★仍然同一道閘:送得出去卻撤不回來,等於把人鎖在待審狀態裡。
    err = _require_submitter()
    if err: return err
    err = _require_model_assigned(model_id, '撤回送審')   # A-1:撤回也要是被指派的人(與送審對稱)
    if err: return err
    u = _auth_user() or {}
    return jsonify(db.withdraw_model_review(model_id, u.get('username', '')))


@app.route('/api/model/<int:model_id>/review', methods=['GET'])
def api_model_review_state(model_id):
    """這個 Model 現在是**草稿／待審／已駁回／已通過**（05 部一節的狀態機）。

    ★誰都讀得到（只要登入）：待審版四角色皆不可改，∴ **四個角色都要看得出來
      現在為什麼改不了**。把狀態藏起來只會讓人以為系統壞了（F-026-4 同型）。
    """
    if not session.get('user_id'):
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    return jsonify(dict(db.model_review_state(model_id), ok=True))


@app.route('/api/model/<int:model_id>/lock', methods=['GET', 'POST', 'DELETE'])
def api_model_lock(model_id):
    """Model 的**鎖定版**開關（R11 動線的「鎖定／解鎖」那兩步）。

    GET    誰都可以問「這張是不是鎖定版」（畫面要據此變唯讀並說得出為什麼）。
    POST   鎖定 —— **manager 專屬**。
    DELETE 解鎖 —— **manager 專屬**。

    ★不重造：底下走既有的 `set_stage_approved()`／`unlock_stage()`，
      連 `lock_history` 留痕都是既有那一份。系統裡只有一種「鎖定」。
    ★鎖定的效力在**後端**（`upsert_model_ie_row`／`delete_model_ie_row` 各有一道閘）——
      前端灰底只是提示，繞過前端照樣得被擋（R11 修復前實得：繞得過去）。
    """
    if request.method == 'GET':
        _sid = request.args.get('stage_id', type=int)
        if _sid:
            # ★修正單 ⑥:鎖定看【這一版】—— 同 Model 的草稿版不算鎖定
            return jsonify(dict(db.stage_lock_state(model_id, _sid, eolr=request.args.get('eolr', type=int)), ok=True))
        return jsonify(dict(db.model_lock_state(model_id), ok=True))
    # ★往來 038 第二項(規格 2-03 條 1「不再有獨立的『設為鎖定版 / 解鎖』鈕」;Jim 2026-10-24「哪來的鎖定功能?我只有審核功能」):
    #   POST / DELETE 停用,回 410。畫面入口早已拿掉(C-1293),這兩個 method 沒有合法呼叫者,留著就是一條繞過審核改鎖定狀態的路。
    #   ★`lock_model()` 函式不動 —— 審核核准(approve_review)那條路呼叫它,那是 2-03 條 1 認可的唯一產生方式。
    #   ★下面原本的鎖定 / 解鎖程式碼一行不刪(原文不刪),只是走不到。
    return jsonify({'ok': False, 'code': 'GONE',
                    'error': '這個功能已停用:鎖定版只透過審核核准產生,沒有獨立的設為鎖定版 / 解鎖(規格 2-03 條 1)'}), 410
    err = _require_manager()
    # ★★C-1033(規格 8-4-15【三】①②【四】①):★上面那一行【err = _require_manager()】
    #   ★已被 8-4-15 取代 · Jim · 2026-09-11 —— ★原文不刪。
    #   ★POST = 鎖定 / DELETE = 解鎖 ⇒ ★★admin 一律 403;★GET 在上面就 return 了,★不受影響。
    err = _require_locker()
    if err: return err
    u = _auth_user() or {}
    d = request.get_json(silent=True) or {}
    if request.method == 'POST':
        # ★★C-513(S6-3):★通過版是【每個 EOLR 各一個】⇒ 鎖定要說出是哪一版的哪一個 EOLR。
        return jsonify(db.lock_model(model_id, user=u.get('username', ''),
                                     note=d.get('note', ''),
                                     eolr=d.get('eolr'), stage_id=d.get('stage_id')))
    return jsonify(db.unlock_model(model_id, user=u.get('username', ''),
                                   eolr=d.get('eolr')))


@app.route('/api/model/<int:model_id>/mp', methods=['PUT'])
def api_model_set_mp(model_id):
    """設 Model 的**四段** MP：裁斷／針車／成型／貼底（源頭欄，manager 人填；M026＋M027）。
    只更新有傳進來的段；負數/非數字 fail-loud 拒收。
    ★這是 IE 一覽「每個 Model 就地填 MP」的寫入端——寫的是該 **Model** 的欄，
      同鞋名的其他 Model **一格都不會被動到**（三個 Model 各填各的）。"""
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return jsonify(db.set_model_mp(model_id, cutting_mp=d.get('cutting_mp'),
                                   stitching_mp=d.get('stitching_mp'),
                                   assembly_mp=d.get('assembly_mp'),
                                   stock_mp=d.get('stock_mp'), user=u.get('username', '')))

@app.route('/api/model/<int:model_id>/mp_eolr', methods=['GET', 'PUT'])
def api_model_mp_eolr(model_id):
    """★MP 的**唯一寫入口**：鍵 ＝ (model_id, EOLR)（Jim 手繪母本定案 2026-07-31）。

    每個 Model 各一組，且每組再分 EOLR 60/120。
    ★**鞋名層與 ART 層沒有對應端點**——MP 只能從 Model 進來（母本硬規則），
      不是靠前端把按鈕藏起來，是後端根本沒有那條路。
    PUT body: {eolr: 60, cutting_mp: ..., stitching_mp: ..., assembly_mp: ..., stock_mp: ...}
    """
    if request.method == 'GET':
        return jsonify(db.list_model_mp(model_id))   # 登入由全域守門
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return jsonify(db.set_model_mp_eolr(
        model_id, d.get('eolr'),
        cutting_mp=d.get('cutting_mp'), stitching_mp=d.get('stitching_mp'),
        assembly_mp=d.get('assembly_mp'), stock_mp=d.get('stock_mp'),
        user=u.get('username', '')))


def _ie_write_result(res):
    """把 db 層的寫入結果轉成 `(json, HTTP status)`。

    ★**劇本幕五 5-5 逐字要求**：繞過前端直打 API 改鎖定版
      「**必須被擋（HTTP 4xx），不得 200**」。
      修正前實得：擋是擋住了（`ok:false`、逐格 bit 不漂），但**回的是 HTTP 200**
      —— 對只看 HTTP 狀態碼的呼叫端（監控、重試器、其他服務）而言，
      這是一次「成功的寫入」。∴ 狀態碼要說實話。

    ★★C-056②（2026-08-15，G-35）：**判準反過來了 —— `ok:false` 一律不得回 200。**

      修正前這裡是**白名單**：「只把三種明確的擋下轉成 4xx/5xx，**其餘一律維持 200**」。
      那句話讀起來像謹慎，實際上是把「沒有被列舉到的失敗」全部標成成功 ——
      而最常見的失敗（輸入驗證：負數／文字／全形／超長）**正好不在那三種裡**。

      2026-08-14 七幕 7-3 實得，逐字：
        `PUT ie_row {normal_time:-5}` → **HTTP 200**，
        body `{'error':'正常時間 不可為負（實得 -5.0）','ok':False}`；
        ★回頭查 DB：全庫 `normal_time<0` ＝ **0 列**。
      ⇒ 資料是安全的，**回應碼在說謊**。任何照 HTTP 狀態判斷的呼叫端
        （監控／重試器／其他服務／未來的整合）都會認定這次寫入成功了。

      ★這是 05_HUB_RULES 十一節「三種假活著」的第一種：**上游做了但下游沒動**，
        而判準（狀態碼）看起來完全正常。
      ★修法從**列舉**改成**不變式**（8-6：同一種病第二次 → 改不變式）：
        不再問「哪些失敗要轉 4xx」，改成「**成功才給 2xx**」。
        新增一種失敗時，它預設就是誠實的 —— 不必有人記得回來加一行。

    ★狀態碼分派（`ok:false` 時）：
        `locked`／`conflict`／`pending`  → **409**（狀態擋下：鎖定版／併發／待審）
        `rolled_back`                   → **500**（整批中途失敗已回滾，7-5）
        ★其餘一律                        → **400**（用戶端送來的東西不合法）
    ★前端 `api()` 的判準是 `if(!r.ok||j.ok===false) throw new Error(j.error||…)`
      —— 兩個條件本來就是 `or`，∴ body 一字未改、畫面文字不變、行為不變。
    """
    if isinstance(res, dict) and res.get('ok') is False:
        # ★`pending`（待審版凍結，05 部 #13）與 `locked` 同樣是**狀態擋下**，同樣 409：
        #   只看狀態碼的呼叫端（監控／重試器）必須也看得出這次寫入沒有發生。
        if res.get('locked') or res.get('conflict') or res.get('pending'):
            return jsonify(res), 409
        if res.get('rolled_back'):
            return jsonify(res), 500
        # ★C-1390(中樞 20261010_1620 條 9):寫入不存在的 post 組 → 422(語意上合法但無法處理),body 指名缺哪一組
        if res.get('missing_post_group'):
            return jsonify(res), 422
        # ★★兜底 400 —— 含 `incomplete`（7-2 必填未填）與所有輸入驗證錯誤。
        #   ★**不要**改成「未知失敗回 500」：500 的語意是「伺服器壞了」，
        #     而這些是「你送來的東西不合法」。標成 500 會讓重試器一直重試同一份壞資料。
        return jsonify(res), 400
    return jsonify(res)


def _stage_arg(src=None):
    """取 `stage_id`（G2-4 版本切換）：query string 或 body 都收，回 int 或 None。

    ★**空字串／`0`／亂碼一律當作「沒帶」**，不是當作 stage 0：
      前端下拉在還沒載入版本清單時送出的就是空字串，
      把它當成一個不存在的版本 → 整張表回空白，而員工只會看到「資料不見了」。
    """
    v = (src or {}).get('stage_id') if src is not None else request.args.get('stage_id')
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


# ══════════════════════════════════════════════════════════════════════════════
# ★★C-640(S14 角色 viewer,Jim 2026-08-18 逐字:「viewer 登入 → ★只能看,★不得帶出資料;
#   ★★只看得到鎖定版」)
#   ★實得(C-639,真畫面):viewer 開 /ie-edit 看到的是 ['唯讀甲','唯讀乙','唯讀丙','★草稿丁']
#     —— ★那是【最新那一版(草稿)】,★而鎖定版只有前三道 ⇒ ★他看到了不該看到的版本。
#   ★★header 路早就是這樣做的(`get_ie_stages(header_id, locked_only=_ie_locked_only())`)——
#     ★這裡是把【同一條規則】補到 model 路,★不是新規則(D-42 單一表述:一條規則一份實作)。
#   ★★後端擋,★不是前端藏:★直打 `/api/model/<id>/ie?stage_id=<草稿>` 一樣要被擋(D2 ②)。
# ══════════════════════════════════════════════════════════════════════════════
def _ie_submitted_only():
    """★★C-644(裁定 1,Jim 2026-08-18 逐字):「manager ★只看到 editor 送審的那一版,
    ★版本下拉不出現在 manager 畫面」——★前半 C-627 已做(畫面),★這一支管【後半】。

    ★★口徑與 `_ie_locked_only()` 是【同一個形狀】(角色 → 只看得到某一版),★不是新機制。
    ★為什麼只認 manager:★admin 是全權(既有 `_require_*` 一路都這樣分);
      ★data_entry 要看得到自己的草稿(★他就是在改的人);★read_only 走鎖定版那一條。
    """
    u = _auth_user()
    return bool(u and u.get('role') == 'manager')


def _model_submitted_stage(model_id):
    """★manager 在這個 Model 上【看得到的那一版】= 送審的那一版;★沒有回 None。"""
    try:
        return db.model_submitted_stage_id(model_id)
    except Exception:
        return None


def _model_locked_stage(model_id, eolr):
    """★唯讀帳號在這個 Model／這個 EOLR 上【看得到的那一版】= 通過(鎖定)版;沒有回 None。"""
    sid = None
    try:
        if eolr is not None:
            sid = db.model_stage_approved_id(model_id, eolr)
    except Exception:
        sid = None
    if sid is None:
        # ★沒有指定 EOLR(或那個 EOLR 沒有通過版)→ 退回這個 Model 的通過版(任一版)
        try:
            for st in db.get_model_ie_stages(model_id):
                if st.get('is_approved'):
                    sid = st['id']
                    break
        except Exception:
            sid = None
    return sid


@app.route('/api/model/<int:model_id>/ie_stages', methods=['GET', 'POST'])
def api_model_ie_stages(model_id):
    """★G2-4：Model 路的**版本清單／另存新檔**（對應 header 路的 `/api/ie/<id>/stages`）。

    · `GET`  → `{ok, stages:[{id, stage_name, is_approved, approved_at, …}], active_stage_id}`
      下拉要標的三態（工單 G2-4）就是這三個欄位算出來的：
        `is_approved=1` → **✅ ＋ 通過日期**；
        `is_approved=0` 但有 `approved_at` → **曾通過 ＋ 日期**（解鎖過的版本）；
        兩者皆無 → **草稿**。
      ★三態在**後端算好一起回去**（`badge`／`badge_date`），不是讓每個畫面各判一次 ——
        判斷散在前端的話，列表頁與編輯頁遲早會對同一版顯示不同的狀態。
    · `POST {stage_name, source_stage_id?}` → 另存新檔（`create_model_ie_stage`，複製整組）

    ★權限：**看＝誰都能看**（唯讀帳號要看得到有哪些版本才知道自己在看哪一版）；
      **另存＝`_require_ie_editor` ＋ 分派閘**，與其他寫入口一字相同 ——
      新開一條寫入口卻放寬權限，等於把前面兩道閘白做了（J-11 那次三支一起改的理由）。
    ★另存**不受鎖定阻擋**（H8-2：鎖定後按另存要能成功，新版是草稿）——
      鎖定擋的是「改鎖定版」，不是「以它為底另開一版」。這正是鎖定版的用途。
    """
    if request.method == 'GET':
        stages = db.get_model_ie_stages(model_id)
        # ★★C-513(S6-3):★這個 EOLR 的通過版 —— ★下拉框的綠色字體讀它。
        _e = request.args.get('eolr')
        # ★★C-984(G-83 · 規格 `10_SPEC` 8-2-b):★綠字與徽章★同一次查詢、同一份帳。
        #   ★`model_stage_approved_id()` 只回 stage_id,★而條 1 還要那一列的
        #   `approved_at` 當 `badge_date` ⇒ ★改叫 `_row()` 一次拿回來。
        _arow = db.model_stage_approved_row(model_id, _e) if _e else None
        _appr = _arow['stage_id'] if _arow else None
        for s in stages:
            s['approved_eolr'] = bool(_appr and int(s['id']) == int(_appr))
            # ★★C-984(G-83 · 規格 8-2-b-1):★三態讀【通過帳】,
            #   ★★不再讀 `model_ie_stage.is_approved` / `approved_at` 那兩欄 ——
            #   ★C-984 段 A 基線機械實得:`UPDATE model_ie_stage SET` 產品碼 **0** 句、
            #   ★兩句 INSERT 都把 `is_approved` 寫死 **0**、`approved_at` 寫入點 **0** 處
            #   ⇒ ★★那兩欄恆為 0/NULL ⇒ 徽章★恆為 `draft`(★而綠字那一路是對的)。
            #   ★★不選【補寫那兩欄】的理由逐字在 8-2-b:那等於立第三份通過帳(D-42),
            #   ★而反審核那條路還得再記得清一次 —— ★正是 D-42 在防的形狀。
            #   ★那兩欄★本刀一個字不改(條 5),★留著它們是現況的證據。
            if s['approved_eolr']:
                s['badge'], s['badge_date'] = 'approved', (_arow or {}).get('approved_at')
            else:
                # ★條 `1-a`:沒帶 `eolr` 時【這個 EOLR】不成立 ⇒ 改問【任何一個 EOLR】。
                _any = (None if _e else
                        db.model_stage_approved_any_at(model_id, s['id']))
                if _any is not None:
                    s['badge'], s['badge_date'] = 'approved', _any
                else:
                    # ★條 2:曾通過(通過後又反審核)—— 口徑沿用 `model_stage_ever_approved()`。
                    _was = db.model_stage_ever_approved_at(model_id, s['id'])
                    if _was is not None:
                        s['badge'], s['badge_date'] = 'was_approved', _was
                    else:
                        s['badge'], s['badge_date'] = 'draft', None
            # ★★C-653(S14 K8 E-15 / 裁定 5):★這一版刪不刪得掉,★後端算好一起回去。
            #   ★與 `badge` 同一條紀律:判斷散在前端的話,列表頁與編輯頁遲早會對
            #   ★同一版給出不同答案(D-42);★而且【看得到刪鈕】必須與【刪得掉】同一個口徑,
            #   ★否則畫面畫得出入口、後端回 409 —— 那正是 F-013②「❌ = 看不到」在擋的形狀。
            s['can_delete'] = not db.model_stage_ever_approved(model_id, s['id'])
        # ★★規格書修正單 20261007 第 1 條(Jim:「最新的草稿」):編輯頁預設開【最新的草稿版】——
        #   最新的、而且不是這個 EOLR 的通過版;全是通過版時才退回最新一版。
        #   (總表仍只認通過版,第 2 條;兩邊定義不同是對的。)
        act = None
        _drafts = [s for s in stages if not s.get('approved_eolr')]
        if _drafts:
            act = max(s['id'] for s in _drafts)
        elif stages:
            act = max(s['id'] for s in stages)
        # ★★C-640:★唯讀帳號【只看得到鎖定版】—— ★連「有哪些版本」都只給他那一版。
        #   ★本函式原本的註解寫「看＝誰都能看(唯讀帳號要看得到有哪些版本才知道自己在看哪一版)」;
        #   ★★Jim 2026-08-18 逐字把它推翻了:「viewer ★只看得到鎖定版」⇒ ★以工單為準。
        #   ★而且這一條 header 路早就這樣做(`get_ie_stages(..., locked_only=)`)——
        #   ★兩條路做法不一樣本身就是缺陷。
        if _ie_locked_only():
            _lk = _model_locked_stage(model_id, _e)
            stages = [s for s in stages if _lk and int(s['id']) == int(_lk)]
            act = _lk
        return jsonify({'ok': True, 'stages': stages, 'active_stage_id': act,
                        'approved_stage_id': _appr,
                        'approved_by_eolr': db.model_stage_approved_all(model_id)})
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    res = db.create_model_ie_stage(model_id, d.get('stage_name'),
                                   source_stage_id=_stage_arg(d),
                                   user=u.get('username', ''))
    return jsonify(res), (200 if res.get('ok') else 400)


@app.route('/api/model/<int:model_id>/ie_stages/<int:stage_id>', methods=['PUT'])
def api_model_ie_stage_rename(model_id, stage_id):
    # 鎖定版上用工具產生的【暫存版】→ 另存新版時改名成正式草稿(權限同另存:editor + 已分派)
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True, silent=True) or {}
    u = _auth_user() or {}
    res = db.rename_model_ie_stage(model_id, stage_id, d.get('stage_name'), user=u.get('username', ''))
    return jsonify(res), (200 if res.get('ok') else 400)


@app.route('/api/model/<int:model_id>/ie_stages/<int:stage_id>', methods=['DELETE'])
def api_model_ie_stage_delete(model_id, stage_id):
    """★★C-653(S14 K8 E-15):★刪掉一個【沒通過過】的版本。

    ★裁定 5(Jim 2026-08-18)逐字:「★未審核通過的可刪;★已通過的、以及通過後又反審核的,
      ★都不能刪」—— ★三種版本的判準在 `db.delete_model_ie_stage()` 一支裡,
      ★路由不自己再判一次(★兩份判準必然分岔,D-42)。
    ★權限:★與【另存新檔】(同一條路的 POST)★一字相同 —— `_require_ie_editor()`
      ＋ `_require_model_assigned()`。★新開一條寫入口卻放寬權限,
      ★等於把前面兩道閘白做(★J-11 那次三支一起改的理由)。
      ⇒ ★manager 直打這一支 = 403(★他連工序數字都不能改,更不會刪整版)。
    ★狀態碼:★被裁定 5 擋下來 = ★**409**(「這一版的狀態不允許」),★不是 400 ——
      400 的意思是「你送來的東西有問題」,★而使用者送來的東西沒有問題,是版本的狀態不允許。
    """
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    u = _auth_user() or {}
    res = db.delete_model_ie_stage(model_id, stage_id, user=u.get('username', ''))
    return jsonify(res), (200 if res.get('ok') else int(res.get('code', 400)))


@app.route('/api/model/<int:model_id>/ie', methods=['GET'])
def api_model_ie_sheet(model_id):
    """畫面 B 的一個段頁籤：分區 → 道，每道帶 IE 秒與**算出來的** MP。

    ★`?stage_id=`（G2-3/G2-4）：要看哪一版。不帶 ＝ 有效版本（鎖定版優先，否則最新）。
      回應**一定帶 `stage_id`**，前端才能斷言「我看到的就是我要的那一版」（C-016）。
    """
    eolr = request.args.get('eolr', 60)
    seg = request.args.get('segment', 'cutting')
    _sid = _stage_arg()
    # ★★C-640:★唯讀帳號只看得到鎖定版 —— ★①【指名要別版】直接擋(403,不是安靜地換一版:
    #   ★安靜地換會讓「我看到的就是我要的那一版」這句話不成立);★② 沒指名 → 釘在鎖定版。
    if _ie_locked_only():
        _lk = _model_locked_stage(model_id, eolr)
        if _lk is None:
            return jsonify({'ok': False,
                            'error': '這個型體還沒有鎖定版；唯讀帳號只看得到鎖定版'}), 403
        if _sid and int(_sid) != int(_lk):
            return jsonify({'ok': False,
                            'error': '唯讀帳號只看得到鎖定版'}), 403
        _sid = _lk
    # ★★C-644(裁定 1 後半):★manager 看到的是【editor 送審的那一版】——
    #   ★形狀與上面那一段【完全一樣】(①指名別版 → 403,不安靜換版;② 沒指名 → 釘住)。
    #   ★★實得(C-639/C-640/C-641 三輪都量到):manager 打開編輯頁看到的是【最新那一版】
    #     ⇒ ★他通過的不是送審那一版,★而畫面上看不出來。
    #   ★★沒有送審記錄時★不擋(回 None ⇒ 這一段整個跳過):★那時候要看哪一版工單沒寫,
    #     ★沿用既有行為(有效版本)——★不加工單沒寫的規則。
    # ★D-3(2026-10-14 中樞裁):原 C-644「manager 只看送審那一版」是 2026-08-18 第 1 條,
    #   已被 8-4-12【一】取代(manager 版本「所有版本」);此處不再擋、不再釘版。
    out = db.get_model_ie_sheet(model_id, eolr, seg, stage_id=_sid)
    # ★★C-057（2026-08-15，G-27）：回應帶 `can_edit` —— **後端說了算，版面不自己判**。
    #
    #   2026-08-14 七幕 1-7 實得：editor 打開一個**沒有分派給自己**的 Model 的編輯頁，
    #     · 可改節點 **55 個**、存檔鈕 `True`、右鍵仍出 `ctx-addart`／`ctx-review`
    #     · 直打 `PUT ie_row` → **403**、DB 闖入列 **0**
    #   ⇒ 資料是安全的，但**畫面在說謊**：員工填完一整頁按存檔才被拒。
    #   違反 F-013②「❌ ＝ **畫面上看不到**，不是點了被擋」。
    #
    #   ★判準與 `_require_model_assigned()` **同一支** `user_is_assigned_model()`
    #     —— 前端自己判就是兩套判準，而「哪一邊比較鬆」是安靜的（D-42）。
    #   ★列表頁早就標對了（`data-mine=0`）；缺的是**編輯頁沒有拿到這個事實**。
    u = _auth_user() or {}
    out['can_edit'] = bool(
        u.get('role') == 'data_entry'      # 2026-10-14:admin 不可編輯(權限總表第 20 列)
        and db.user_is_assigned_model(model_id, u.get('id')))
    out['assigned_to_me'] = bool(
        u.get('role') != 'data_entry' or db.user_is_assigned_model(model_id, u.get('id')))
    return jsonify(out)


@app.route('/api/model/<int:model_id>/ie_row', methods=['PUT'])
def api_model_ie_row(model_id):
    """設某一道的 **IE 秒**（源頭欄）。

    ★**沒有寫 MP 的路**：MP 是 `Σ(IE秒)÷(3600÷EOLR)` 算出來的衍生值。
      body 就算夾帶 `mp`／`theory_operators` 也**一律忽略**（不是靜默接受，是根本不讀）。

    ★權限＝`_require_ie_editor`（data_entry/admin；**manager 擋**，擋 read_only）。
      **這一條就是 A 包本身**：F-006「全系統只有兩處可人工輸入：①各製程明細表 ②部件勾選表」，
      本端點正是①的寫入口；F-028「編輯者可以編輯製程明細表（含新增/刪除道）」。
      原本掛 `_require_manager()` → **編輯者按儲存一律 403**，
      A 包定義「員工能正確輸入一份完整 IE 表」結構上不成立
      （C-007c 動線實測 E-8 實得：「沒有存進去：需要管理員或主管權限」）。
    ★**J-11（Jim 2026-08-12 裁定）**：原為 `_require_editplus`，其白名單**含 manager**
      → 「manager 不能改 IE 工序數字」在這條路徑上不成立（路徑①早已擋，路徑②沒擋）。
      改掛 `_require_ie_editor`。**editor 不受影響**（仍 data_entry ✅ ＋ 分派閘照舊）。
    """
    err = _require_ie_editor()
    if err: return err
    # ★F-032：角色對了還不夠，還要**這個 Model 有派給你**（見 `_require_model_assigned`）。
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return _ie_write_result(db.upsert_model_ie_row(
        model_id, d.get('eolr'), d.get('segment'), d.get('zone'), d.get('seq', 1),
        part_name=d.get('part_name'), mat_cat=d.get('mat_cat'),
        standard_time=d.get('standard_time'),
        # 源頭欄（人填）：正常時間／寬放率／**實際人數（人工判斷）**
        normal_time=d.get('normal_time'), allowance_pct=d.get('allowance_pct'),
        actual_operators=d.get('actual_operators'),
        # ★C-007b：其餘源頭欄整包丟給白名單處理；衍生欄（post_*_ops…）不在白名單，寫不進去
        extra=d,
        user=u.get('username', ''),
        # ★7-4 併發：前端讀到這一道時的 `row_version`（取數 API 一起帶出來的內容版本戳）。
        #   **不帶＝沿用舊行為**（後到者覆蓋），既有呼叫端零影響。
        base_row_version=d.get('base_row_version'),
        # ★G2-3：寫進哪一版。畫面帶著它讀、就要帶著它寫 ——
        #   讀的時候看 v2、寫的時候沒帶（落到有效版本 v1），是這支功能最貴的失敗形狀。
        stage_id=_stage_arg(d)))


@app.route('/api/model/<int:model_id>/ie_rows', methods=['POST'])
def api_model_ie_rows_batch(model_id):
    """★**整批存檔（一個交易，全部成功才落庫）** —— 劇本幕七 7-5。

    body: `{rows: [ {eolr,segment,zone,seq, …源頭欄…, base_updated_at?}, … ]}`

    ★為什麼要有這條：畫面原本是一道打一次 `PUT ie_row`＝**一道一個交易**，
      存到一半斷線 → 庫裡一半新一半舊，而員工只看到一句「沒有存進去」。
    ★權限與單筆完全相同（`_require_ie_editor` ＋ `_require_model_assigned`）——
      新開一條寫入口卻放寬權限，等於把前面兩道閘白做了。
    ★**J-11（Jim 2026-08-12 裁定）**：原為 `_require_editplus`（含 manager）→ 改
      `_require_ie_editor`。**三支必須同時改**：只改單筆的話，manager 走整批存檔
      照樣寫得進去（而畫面上按的就是同一顆「儲存」）。
    """
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    # ★`fault_at` 只在測試模式下認（`ATLAS_ALLOW_FAULT_INJECT=1`）——
    #   正式環境把它當不存在，免得有人從外面打進來讓存檔故意失敗。
    fault_at = d.get('fault_at') if os.environ.get('ATLAS_ALLOW_FAULT_INJECT') == '1' else None
    return _ie_write_result(db.save_model_ie_rows(
        model_id, d.get('eolr'), d.get('segment'), d.get('rows'),
        user=u.get('username', ''), fault_at=fault_at, stage_id=_stage_arg(d)))


@app.route('/api/model/<int:model_id>/ie_row', methods=['POST'])
def api_model_ie_row_insert(model_id):
    """在某一道的**下方**插入一道空白道（03 部 A4：「插」在下方插入、序號重排）。

    body: `{eolr, segment, zone, after_seq}`；`after_seq=0` ＝ 插在第 1 道之前。

    ★**為什麼要新開這一條、而不是讓畫面自己改號後整批存回去**：
      `PUT ie_row`／`POST ie_rows` 一次只寫**一個 EOLR**，而序號位移必須
      兩版一起（F-059）—— 前端自己搬號，60 搬了、120 沒搬，兩版當場分岔，
      而那要切一次 EOLR 才看得出來（安靜的分岔）。位移必須是後端的一個交易。
    ★權限與 PUT／DELETE **完全相同**（`_require_ie_editor` ＋ `_require_model_assigned`）——
      新開一條寫入口卻放寬權限，等於把前面兩道閘白做了（J-11 那次三支一起改的理由）。
    """
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return _ie_write_result(db.insert_model_ie_row_after(
        model_id, d.get('eolr'), d.get('segment'), d.get('zone'),
        d.get('after_seq', 0), user=u.get('username', ''), stage_id=_stage_arg(d)))


@app.route('/api/model/<int:model_id>/ie_rows/reorder', methods=['POST'])
def api_model_ie_rows_reorder(model_id):
    """★排序道:把一個分區的道換成畫面上拖出來的新順序。

    body `{eolr, segment, zone, order:[舊序號…]}`
    ★權限與其他寫入口★一字相同(`_require_ie_editor` ＋ 分派閘)——
      新開一條寫入口卻放寬權限,等於把前面兩道閘白做了。
    """
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    r = db.reorder_model_ie_rows(model_id, d.get('eolr'), d.get('segment'),
                                 d.get('zone'), d.get('order'),
                                 user=u.get('username', ''), stage_id=_stage_arg(d))
    return jsonify(r), (200 if r.get('ok') else 400)


@app.route('/api/model/<int:model_id>/ie_row', methods=['DELETE'])
def api_model_ie_row_delete(model_id):
    """刪掉某一道（F-028：編輯者可編輯製程明細表，**含新增/刪除道**）。

    ★權限與 PUT 同為 `_require_ie_editor`——刪道是編輯者做得到的事，
      不是 manager only（F-028 已更正 F-027）。
    ★C-007c Q5 補：原本 Model 層沒有刪道的路，D-57 的 CRUD 六件缺兩腿。
    ★**J-11（Jim 2026-08-12 裁定）**：原為 `_require_editplus`（含 manager）→ 改
      `_require_ie_editor`。刪道也是「改 IE 工序數字」——把一道刪掉，該段 MP 就變了。
    """
    err = _require_ie_editor()
    if err: return err
    # ★F-032：刪道比改格更嚴重，同樣要驗分派（見 `_require_model_assigned`）。
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return _ie_write_result(db.delete_model_ie_row(
        model_id, d.get('eolr'), d.get('segment'), d.get('zone'), d.get('seq'),
        user=u.get('username', ''), stage_id=_stage_arg(d)))


@app.route('/api/model/<int:model_id>/ie_import_sources', methods=['GET'])
def api_model_ie_import_sources(model_id):
    """★匯入來源清單(S8-2:★鞋名 / ART / Model ★三種找法都吃同一個 `q`)。

    query: `q`(必填)、`segment`、`zone`(給了才回該分區的筆數 `n_rows`)

    ★★為什麼三種找法共用一個輸入框而不是三個:Jim 逐字是
      「★用★鞋名 或 art 或 model 去找」—— ★他要的是【找得到】,
      ★不是先選一種分類再打字。回傳的 `match` 欄說得出這一筆是被哪一種命中的。
    ★權限與其他 IE 寫入口同一組閘的【讀那一半】:`_require_ie_editor`——
      ★這支會列出【別的 Model 的鞋名/ART】,★不是給唯讀帳號逛的。
    """
    err = _require_ie_editor()
    if err: return err
    return jsonify({'ok': True, 'rows': db.search_ie_model_sources(
        request.args.get('q', ''), request.args.get('segment'),
        request.args.get('zone'), exclude_model_id=model_id)})


@app.route('/api/model/<int:model_id>/ie_import_zone', methods=['POST'])
def api_model_ie_import_zone(model_id):
    """★分區匯入(S8):★把來源 Model【同一個分區】那幾筆★接在現有那幾筆的後面。

    body: `{eolr, segment, zone, source_model_id}`

    ★權限與 `ie_row` 的 PUT/POST/DELETE ★一字相同
      (`_require_ie_editor` ＋ `_require_model_assigned`)——
      ★匯入是【新增一批道】,★等同於連按幾次「插入」再逐格填,
      ★新開一條寫入口卻放寬權限,等於把前面兩道閘白做了(J-11 三支一起改的理由)。
    ★狀態碼走 `_ie_write_result`:★鎖定/待審 → **409**(S8-5 的第二層)。
    """
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return _ie_write_result(db.import_model_ie_zone(
        model_id, d.get('eolr'), d.get('segment'), d.get('zone'),
        d.get('source_model_id'), user=u.get('username', ''),
        stage_id=_stage_arg(d)))


# ── Model 路 · 實際人數合併三支端點（C-103；規格 15-2，C-063 已擬定契約）──────
#
#   ★閘與 `ie_row` **完全相同**：`_require_ie_editor` ＋ `_require_model_assigned`。
#     15-1 逐字「manager 不改 IE 工序數字，★兩條寫入路徑都要擋」——
#     合併改的是**實際人數**，同屬「IE 工序數字」，∴ 同一組閘。
#   ★★15-5 兩則歷史錯誤的形狀是「用管理動作的閘去擋編輯者的日常動作」
#     （`_require_manager` 掛上去 → editor 一律 403）。合併是 editor 的日常動作,
#     ∴ 這裡**不得**掛 `_require_manager`。

@app.route('/api/model/<int:model_id>/ie_group', methods=['POST'])
def api_model_ie_group_create(model_id):
    """建合併群 ＋ 寫該 EOLR 的合計人數（★同一個交易，規格 14-3）。

    body: `eolr｜segment｜zone｜seqs[]｜headcount｜note｜stage_id`
    ★`seqs` 是**道的序號**不是 row id：同一道在 60/120 兩版是兩列不同的 id，
      而 seq 兩版相同 —— 群組跨兩版共用（M039 desc）。
    """
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return _ie_write_result(db.model_save_ie_group(
        model_id, d.get('eolr'), d.get('segment'), d.get('zone'),
        d.get('seqs') or d.get('process_ids') or [],
        d.get('headcount'), note=d.get('note', ''),
        stage_id=_stage_arg(d), user=u.get('username', '')))


@app.route('/api/model/<int:model_id>/ie_group/<int:group_id>', methods=['PATCH'])
def api_model_ie_group_update(model_id, group_id):
    """改某一版的合計人數。★群內各道的 `actual_operators` 一字不動（規格 8-5）。"""
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return _ie_write_result(db.model_update_ie_group(
        model_id, group_id, d.get('eolr'), d.get('headcount'),
        user=u.get('username', '')))


@app.route('/api/model/<int:model_id>/ie_group/<int:group_id>', methods=['DELETE'])
def api_model_ie_group_delete(model_id, group_id):
    """解除合併。★兩張表都刪；★各道原 `actual_operators` 一字不動（規格 8-9）。"""
    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    u = _auth_user() or {}
    return _ie_write_result(db.model_delete_ie_group(
        model_id, group_id, user=u.get('username', '')))


@app.route('/api/model/<int:model_id>/post_ops', methods=['GET', 'POST', 'DELETE'])
def api_model_post_ops(model_id):
    """★★C-052（2026-08-15，G-29）：post 工序組的 **HTTP 入口**。

    GET    `?segment=cutting&zone=裁斷機`  → 該分區現有的 post 組清單
    POST   body `{segment, zone, name_zh, name_vi?}` → 新增一組（第 7、第 8…）
    DELETE body `{post_op_id}`                       → 停用一組（active=0，不實刪）

    ★**為什麼要新開這一條**：D-4 第 3 題裁定早就寫著「manager 想加第 7、第 8 組，
      只是多一列 `model_post_op`，不動 schema、不改任何常數」，而資料層
      （`model_post_ops()`／M035 的 INSERT／`get_model_ie_sheet()` 的取數端）
      **全部都在**。缺的只有這一段 —— `model_post_op` 在本檔先前是 **0 命中**，
      ∴ 那條裁定從頭到尾**沒有任何路徑走得到**，畫面永遠只有六組。
      2026-08-14 七幕實得：裁斷段少一組（標時 20 ／ 理論 0.667），
      而且組別也對不上（真檔有「强式片皮」「擦膠」，畫面沒有）。

    ★★權限與 `ie_row` 三支**完全相同**（`_require_ie_editor` ＋ `_require_model_assigned`）。
      新開一條寫入口卻放寬權限，等於把前面兩道閘白做了（J-11 那次三支一起改的理由）。
      ★GET 也要驗身分（`_require_ie_editor` 之外的角色讀清單沒有意義，
        而且會變成一條不經意的資料外洩路徑）—— 但 **GET 不驗分派**：
        看得到自己沒被分派的 Model 的欄位結構不構成風險，改才構成。
    """
    if request.method == 'GET':
        err = _require_ie_editor()
        if err: return err
        seg = (request.args.get('segment') or '').strip()
        z = (request.args.get('zone') or '').strip()
        if not seg or not z:
            return jsonify({'ok': False,
                            'error': '缺 segment 或 zone（實得 %r／%r）' % (seg, z)}), 400
        return jsonify({'ok': True, 'ops': db.model_post_ops(model_id, seg, z)})

    err = _require_ie_editor()
    if err: return err
    err = _require_model_assigned(model_id)
    if err: return err
    d = request.get_json(force=True) or {}
    if request.method == 'POST':
        r = db.add_model_post_op(model_id, d.get('segment'), d.get('zone'),
                                 d.get('name_zh'), d.get('name_vi'))
    else:
        # ★★C-451(Q2):★預設六組在長表裡沒有列 ⇒ 沒有 `post_op_id`。
        #   ⇒ ★前端改送 `legacy_key`+段+分區,★資料層先種再依 key 找出那一列。
        r = db.delete_model_post_op(model_id, d.get('post_op_id'),
                                    segment=d.get('segment'), zone=d.get('zone'),
                                    legacy_key=d.get('legacy_key'))
    # ★★C-056 的同一條紀律：`ok:False` **不得回 200**（回應碼不說謊）。
    return jsonify(r), (200 if r.get('ok') else 400)


@app.route('/api/model/<int:model_id>/mp_derived', methods=['GET'])
def api_model_mp_derived(model_id):
    """該 Model 該 EOLR 的四段 MP（**衍生**，唯讀；沒有對應的 PUT）。

    ★`?stage_id=`（G2-3）：不帶 ＝ 有效版本。這是加總，不限版就是直接翻倍。
    """
    return jsonify(db.get_model_mp_derived(model_id, request.args.get('eolr', 60),
                                           stage_id=_stage_arg()) or {})


@app.route('/ie-list')
def page_ie_list():
    """畫面 A：IE 鞋型列表（查詢頁）。"""
    if not session.get('user_id'):
        return redirect('/login')
    return send_from_directory('..', 'ie_list.html')


@app.route('/ie-edit')
def page_ie_edit():
    """畫面 B：IE 表編輯（只能從列表雙擊某個 Model 進來）。"""
    if not session.get('user_id'):
        return redirect('/login')
    return send_from_directory('..', 'ie_model_edit.html')


@app.route('/api/ie_model_list', methods=['GET'])
def api_ie_model_list():
    """畫面 A 的資料：一個 Model 一塊，每個 EOLR 一列，MP 全部算出來的。"""
    return jsonify(db.list_ie_models())


# ══ 2026-10-08 規格書修正單_20261008_總表頁簽與總結欄位 ═══════════════════════════════════
@app.route('/api/ie_summary', methods=['GET'])
def api_ie_summary():
    """IE 總表的頁簽資料(人數 / PPH / 標時 / 效率對比 / 鞋型資訊):一列 = Model + ART + EOLR;
    只認已核准鎖定版,沒有鎖定版的列全部回 null(畫面顯示「—」)。四個角色都看得到。
    Jim 2026-12-12：鞋型資訊四欄（颜色／楦号手填；底模＝LC tooling；IE編號＝公式）不跟鎖定閘。"""
    return jsonify(db.ie_summary())


@app.route('/api/ie/model_art_handfill', methods=['POST'])
def api_model_art_handfill():
    """鞋型資訊手填：颜色／楦号（Jim 2026-12-12）。編輯員+。Install=NO tip-only。"""
    err = _require_editplus()
    if err:
        return err
    d = request.get_json(silent=True) or {}
    me = _auth_user() or {}
    # 允許明確傳 color／last_no（含空字串清值）；未帶鍵＝不改
    kw = {}
    if 'color' in d:
        kw['color'] = d.get('color')
    if 'last_no' in d:
        kw['last_no'] = d.get('last_no')
    r = db.save_model_art_handfill(
        me.get('username', ''), d.get('model_id'), d.get('art'), **kw)
    return jsonify(r), (200 if r.get('ok') else r.get('code', 400))


_IMPORT_MAX_BYTES = 5 * 1024 * 1024


@app.route('/api/summary/import/template', methods=['GET'])
def api_summary_import_template():
    """導入表:下載空白範本(只有第一列欄名,欄名與規格一致;規格 6-18)。manager / admin 才行(與匯入同一道閘)。"""
    err = _require_manager()
    if err: return err
    import io as _io
    from flask import send_file
    return send_file(_io.BytesIO(db.summary_import_template_bytes()), as_attachment=True, download_name='導入表_空白範本.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/api/summary/import/preview', methods=['POST'])
def api_summary_import_preview():
    """導入表:上傳 .xlsx → 只回預覽,不寫任何資料(規格 6-11)。manager / admin 才行(6-15)。"""
    err = _require_manager()
    if err: return err
    f = request.files.get('file')
    if not f or not (f.filename or '').lower().endswith('.xlsx'):
        return jsonify({'ok': False, 'error': '請選一個 Excel 檔(.xlsx)', 'error_key': 'imp.err.notxlsx'}), 400
    data = f.read(_IMPORT_MAX_BYTES + 1)
    if len(data) > _IMPORT_MAX_BYTES:
        return jsonify({'ok': False, 'error': '檔案太大(上限 5 MB)', 'error_key': 'imp.err.toobig'}), 400
    me = _auth_user() or {}
    r = db.summary_import_preview(me.get('username', ''), os.path.basename(f.filename), data)
    return jsonify(r), (200 if r.get('ok') else r.get('code', 400))


@app.route('/api/summary/import/commit', methods=['POST'])
def api_summary_import_commit():
    """導入表:manager / admin 看過預覽、選「整批覆蓋 / 整批跳過」之後才真的寫入(6-11、6-13、6-17)。"""
    err = _require_manager()
    if err: return err
    d = request.get_json(silent=True) or {}
    me = _auth_user() or {}
    r = db.summary_import_commit(me.get('username', ''), me.get('role', ''), d.get('token'), d.get('mode'))
    return jsonify(r), (200 if r.get('ok') else r.get('code', 400))


@app.route('/api/summary/import/log', methods=['GET'])
def api_summary_import_log():
    """匯入記錄:誰、何時、檔名、對上幾列、改了哪幾格(舊值 → 新值)。admin、manager 看得到(6-14)。"""
    err = _require_manager()
    if err: return err
    return jsonify(db.summary_import_log_list())


# ══ LC 成本表(往來 008 / 009 / 010;2-10 條 7 改版、12-LC、13-LC)═════════════════════════════════
#   看查詢表:五個角色都可(比照權限總表第 39 列);匯入 / 範本 / 記錄:manager、admin(條 15、權限總表第 38 列,與導入表同一道閘)。
@app.route('/lc')
def lc_page():
    return send_from_directory('..', 'lc_query.html')


@app.route('/api/lc', methods=['GET'])
def api_lc_query():
    """查詢表資料:?model=&art=&desc=,各自包含比對、不分大小寫,三者交集(009 第二節)。"""
    a = request.args
    return jsonify(db.lc_query(a.get('model', ''), a.get('art', ''), a.get('desc', '')))


@app.route('/api/lc/import/template', methods=['GET'])
def api_lc_import_template():
    """LC 表空白範本(條 18):一列欄名 = 原檔 A~L 第 2 列逐字。"""
    err = _require_manager()
    if err: return err
    import io as _io
    from flask import send_file
    return send_file(_io.BytesIO(db.lc_template_bytes()), as_attachment=True, download_name='LC成本表_空白範本.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/api/lc/import/preview', methods=['POST'])
def api_lc_import_preview():
    """LC 表:上傳 .xlsx → 只回預覽(新增 / 更新 / 無變動 / 本次未提供),不寫 LC 表。上傳檔讀進記憶體,不落地(010 第四節)。"""
    err = _require_manager()
    if err: return err
    f = request.files.get('file')
    if not f or not (f.filename or '').lower().endswith('.xlsx'):
        return jsonify({'ok': False, 'error': '請選一個 Excel 檔(.xlsx)', 'error_key': 'imp.err.notxlsx'}), 400
    data = f.read(_IMPORT_MAX_BYTES + 1)
    if len(data) > _IMPORT_MAX_BYTES:
        return jsonify({'ok': False, 'error': '檔案太大(上限 5 MB)', 'error_key': 'imp.err.toobig'}), 400
    me = _auth_user() or {}
    r = db.lc_import_preview(me.get('username', ''), os.path.basename(f.filename), data)
    return jsonify(r), (200 if r.get('ok') else r.get('code', 400))


@app.route('/api/lc/import/commit', methods=['POST'])
def api_lc_import_commit():
    """LC 表:manager / admin 看過預覽後才寫(條 11、13、17;12-LC 不刪)。"""
    err = _require_manager()
    if err: return err
    d = request.get_json(silent=True) or {}
    me = _auth_user() or {}
    r = db.lc_import_commit(me.get('username', ''), me.get('role', ''), d.get('token'), d.get('mode'))
    return jsonify(r), (200 if r.get('ok') else r.get('code', 400))


@app.route('/api/lc/import/log', methods=['GET'])
def api_lc_import_log():
    """LC 表匯入記錄(條 14 + 010 第四節:含 sha256、新增 / 更新 / 本次未提供列數)。manager、admin。"""
    err = _require_manager()
    if err: return err
    return jsonify(db.lc_import_log_list())


# ══════════════════════════════════════════════════════════════════════════
# ★★C-835（10_SPEC 第二十一部 21-3 **R-6**「只准一個口徑」）：
#   `GET /api/ie_zones` ★**收掉了**，★這裡留碑不留碼 —— ★不要再加回來。
#
#   ★為什麼收：★同一個問題有兩個答案 ——
#     · 這一條回的是 ③ **舊表 `ie_process` 的 `DISTINCT zone`**（`db.ie_zones_for()`）
#     · `/api/model/<id>/ie` 回的是 ① **那一份 Excel**（`EXCEL_ZONE_ORDER`）
#   ★C-835 實得（同一顆庫、同一支碼、真的打 HTTP，六段逐段）：
#     · `cutting`／`stitching`／`stf`／`assembly` 四段★清單逐格相同，
#       ★★而那是**這一顆庫的資料剛好對得上**，★不是同一個來源 ——
#       ★往 `ie_process` 塞一列假分區，★這一條就多一個、★另一條不動（C-835 錨②）。
#     · ★★`stockfit`／不存在的段：★這一條回 **200 `ok:true` `zones:[]`**
#       （＝【這個段是有的，只是沒有分區】），★而 `/api/model/<id>/ie` 回
#       **`ok:false`「段別不合法」** ⇒ ★★**兩個答案**，★而且這一條是 fail-quiet
#       的那一邊（D-1：缺口看起來像已存在，比缺口本身更危險）。
#
#   ★為什麼是收這一條、不是收另一條：★實查 **92** 個 `html`/`js`
#     ★★**0** 處在打這條 route（C-828 量過一次、★C-835 重量仍是 0）；
#     ★而 `/api/model/<id>/ie` 是 `/ie-edit` 那一頁的正門。
# ══════════════════════════════════════════════════════════════════════════


@app.route('/api/model/split_legacy_mp', methods=['POST'])
def api_split_legacy_mp():
    """把舊層「鞋名+EOLR」的 MP 依 Model 拆開搬進 model_mp。
    ★拆不開的（一組底下 ≥2 個 Model）**列出來，不硬分不硬猜**。
    預設 dry_run（只報告不寫）；要真的寫要明確傳 dry_run=false。"""
    err = _require_manager_only()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user() or {}
    return jsonify(db.split_legacy_mp_to_models(
        dry_run=bool(d.get('dry_run', True)), user='ui:%s' % u.get('username', '')))


@app.route('/api/shoe_names', methods=['GET'])
def api_shoe_names():
    return jsonify(db.list_shoe_names())  # 登入由全域守門

@app.route('/api/shoe_name/rename', methods=['POST'])
def api_shoe_name_rename():
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return jsonify(db.rename_shoe_name(d.get('old_name', ''), d.get('new_name', ''), user=u.get('username', '')))

@app.route('/api/shoe_name', methods=['DELETE'])
def api_shoe_name_delete():
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return jsonify(db.delete_shoe_name(d.get('name', ''), user=u.get('username', '')))

@app.route('/api/model/<int:model_id>/arts', methods=['GET'])
def api_model_arts(model_id):
    return jsonify(db.get_model_arts(model_id))  # 登入由全域 before_request 守門

@app.route('/api/model/derive_from_fob', methods=['POST'])
def api_model_derive_from_fob():
    """從 DS-02 報價表挖 Model↔ART 對照並落格（D-54③「先挖原始檔，缺才問 Jim」）。

    ★manager 守門 + 留痕（model_transfer_log），且**不覆蓋任何已被人指派過的歸屬**——
      自動流程覆蓋人的決定，會讓「Jim 搬過的」和「程式猜的」長得一模一樣（D-25 要防的形狀）。
    ★`dry_run=true` 只算不寫，供先看影響面再決定。
    """
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return jsonify(db.derive_models_from_fob(user=u.get('username', '') or 'manager',
                                             dry_run=bool(d.get('dry_run'))))

@app.route('/api/ie/transfer_art', methods=['POST'])
def api_transfer_art():
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    items = d.get('items') or []
    # 單筆相容：{art, header_id} 直接當一筆
    if not items and d.get('art'):
        items = [{'art': d.get('art'), 'header_id': d.get('header_id')}]
    r = db.transfer_arts(items, to_model_id=d.get('to_model_id'),
                         new_model=d.get('new_model'), user=u.get('username', ''))
    if isinstance(r, dict) and r.get('code') == 'ASSIGNED_ART_REMOVE':
        return _assign_json(r)          # 已指派的 header 不得被抽離 Model → 422
    return _dup_json(r)

@app.route('/api/model/<int:model_id>', methods=['PUT'])
def api_model_update(model_id):
    """Model CRUD 的 Edit 腿：改名（model_key/display_name）。manager 守門＋留痕。"""
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    u = _auth_user() or {}
    return _dup_json(db.update_model(model_id, model_key=d.get('model_key'),
                                     display_name=d.get('display_name'), user=u.get('username', '')))

@app.route('/api/model/<int:model_id>', methods=['DELETE'])
def api_model_delete(model_id):
    """Model CRUD 的 Delete 腿：僅刪空 Model（有 ART 歸屬先擋）。manager 守門＋留痕。"""
    err = _require_manager_only()
    if err: return err
    u = _auth_user() or {}
    r = db.delete_model(model_id, user=u.get('username', ''))
    if isinstance(r, dict) and not r.get('ok'):
        # ★D-2(2026-10-14 中樞裁,⑨ 第 5 條):失敗不得回 200。有 ART 歸屬 = 409;不存在 = 404;其餘 400。
        code = 409 if r.get('art_count') else (404 if '不存在' in str(r.get('error')) else 400)
        return jsonify(r), code
    return jsonify(r)

# ── IE Assignments ────────────────────────────────────────────────────────────

@app.route('/api/ie/<int:header_id>/assignments', methods=['GET'])
def ie_get_assignments(header_id):
    return jsonify({'ok': True, 'assignments': db.get_ie_assignments(header_id=header_id)})

@app.route('/api/ie/<int:header_id>/assign', methods=['POST'])
def ie_assign(header_id):
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    return _assign_json(db.set_ie_assignment(header_id, d.get('user_id')))

@app.route('/api/ie/<int:header_id>/assign_check', methods=['GET'])
def ie_assign_check(header_id):
    """畫面指派視窗用:這個 header 能不能指派;不能就回缺 Model 還是缺 ART 與原因(與指派 API 同一個判準)。"""
    err = _require_manager_only()
    if err: return err
    return jsonify(db.assign_check_header(header_id))

@app.route('/api/ie/<int:header_id>/unassign', methods=['POST'])
def ie_unassign(header_id):
    err = _require_manager_only()
    if err: return err
    d = request.get_json(force=True) or {}
    return jsonify(db.remove_ie_assignment(header_id, d.get('user_id')))

# ── IE Review Workflow ────────────────────────────────────────────────────────

@app.route('/api/ie/review/submit', methods=['POST'])
def ie_review_submit():
    # 送審：編輯員(data_entry)或 admin；manager 不送審
    # ★★C-1034(規格 8-4-16【一】㈠③):★上面那一句【或 admin】★已被 8-4-16 取代 ·
    #   Jim · 2026-09-11 —— ★原文不刪。★改成【★只有編輯員(data_entry)】。
    # err = _require_editor()
    # ★★C-1036（規格 8-4-18【三】①）:★上面那一行由【活碼】改成【註解】—— ★原文一個字都不刪。
    #   ★依據 8-4-16【四】M9 逐字【呼叫點 = 0】＋C-1032 / C-1033 紀律【舊那一行不得留成活碼】。
    #   ★★四個角色一格都沒變（★admin 動手之前本來就 403）⇒ ★★這不是改功能（G-207）。
    err = _require_submitter()
    if err: return err
    err = _require_header_assigned((request.get_json(force=True, silent=True) or {}).get('header_id'), '送審')       # A-1(header 路)
    if err: return err
    u = _auth_user()
    d = request.get_json(force=True) or {}
    return jsonify(db.submit_ie_review(
        d.get('header_id'), d.get('stage_id'), u['username']
    ))

@app.route('/api/ie/review/withdraw', methods=['POST'])
def ie_review_withdraw():
    # 取消審核(撤回)：編輯員或 admin
    # ★★C-1034(規格 8-4-16【一】㈠④):★上面那一句【或 admin】★已被 8-4-16 取代 ·
    #   Jim · 2026-09-11 —— ★原文不刪。★改成【★只有編輯員(data_entry)】。
    # err = _require_editor()
    # ★★C-1036（規格 8-4-18【三】①）:★上面那一行由【活碼】改成【註解】—— ★原文一個字都不刪。
    #   ★依據 8-4-16【四】M9 逐字【呼叫點 = 0】＋C-1032 / C-1033 紀律【舊那一行不得留成活碼】。
    #   ★★四個角色一格都沒變（★admin 動手之前本來就 403）⇒ ★★這不是改功能（G-207）。
    err = _require_submitter()
    if err: return err
    err = _require_header_assigned((request.get_json(force=True, silent=True) or {}).get('header_id'), '撤回送審')    # A-1(header 路)
    if err: return err
    u = _auth_user()
    d = request.get_json(force=True) or {}
    return jsonify(db.withdraw_ie_review(d.get('header_id'), u['username']))

@app.route('/api/ie/review/list', methods=['GET'])
def ie_review_list():
    # 編輯員讀「自己這張鞋型」的送審狀態（需帶 header_id）；
    # 不帶 header_id 的全域查詢屬待審佇列/歷史，需 manager（改用 /queue、/history）
    u = _auth_user()
    if not u:
        return jsonify({'ok': False, 'error': '請先登入'}), 401
    status = request.args.get('status')
    header_id = request.args.get('header_id')
    if not header_id:
        err = _require_manager()
        if err: return err
    reviews = db.get_reviews(
        header_id=int(header_id) if header_id else None,
        status=status or None
    )
    return jsonify({'ok': True, 'reviews': reviews})

@app.route('/api/ie/review/queue', methods=['GET'])
def ie_review_queue():
    # 待審佇列：只列 pending，manager/admin
    # ★★C-1032(規格 10_SPEC 8-4-14【一】那張表 + 【三】①):★上面那一句【manager/admin】
    #   ★已被 8-4-14 取代 · Jim · 2026-09-11 —— ★★原文不刪。★改成【★只有 manager】。
    # ★★為什麼要多這一道、而不是只換下面那一行的 _require_manager():
    #   `_unit_allowed()` 逐字 `if u.get('role') == 'admin': return True`
    #   ⇒ ★★單換角色閘★擋不住 admin(★庫裡記過:安全閂防的是【它被寫下來時的世界】)
    #   ⇒ ★★這一道要★排在它★前面。★`_unit_allowed()` 那一支★一個字都沒動。
    # ★★CHG-09：pending 亦按 Model+ART+EOLR 收斂（同鍵多筆 pending 只留現行一列）。
    err = _require_auditor()
    if err: return err
    if not _unit_allowed('audit', _require_manager() is None):    # Task T：審核 單元雙層防線
        return _unit_403('audit')
    return jsonify({'ok': True, 'reviews': db.collapse_reviews_to_current(
        db.get_reviews(status='pending'))})

@app.route('/api/ie/review/history', methods=['GET'])
def ie_review_history():
    # 審核歷史：全部記錄（不只 pending），manager/admin
    # ★★C-1031(規格 10_SPEC 8-4-13 + 15-3 那一行的取代標):★上面那一句與下面這一行
    #   【err = _require_manager()】★已被 8-4-13 取代 · Jim · 2026-09-11 —— ★原文不刪:
    #       err = _require_manager()
    #   ★改成 _require_review_reader():admin / manager / data_entry ⇒ 200;read_only ⇒ 403。
    #   ★★同一支檔裡【佇列 / 通過 / 駁回 / 反審核】那幾支★一個字都沒動(★一次一刀)。
    # ★★CHG-09／R-LOCK（WD-IE-REVIEW-01／CHG-20261118-14）:
    #   reviews＝現行唯一值 Model+ART+EOLR 一列（collapse）；history＝未收斂全量（drill-down）。
    #   禁鞋型／ART 堆歷史並排當現行。舊客戶端只讀 reviews 即可。
    err = _require_review_reader()
    if err: return err
    all_rows = db.get_reviews(status=None)
    current = db.collapse_reviews_to_current(all_rows)
    return jsonify({'ok': True, 'reviews': current, 'history': all_rows})

@app.route('/api/ie/review/<int:review_id>/approve', methods=['POST'])
def ie_review_approve(review_id):
    err = _require_manager()
    # ★★C-1032(規格 8-4-14【一】):★上面那一行【err = _require_manager()】已被 8-4-14 取代
    #   · Jim · 2026-09-11 —— ★原文不刪;★下面這兩行是現行那一道(★admin ⇒ 403)。
    err = _require_auditor()
    if err: return err
    u = _auth_user()
    # ★★C-1298(規格 **51-3**):★【是】那一趟帶 `{"confirm": true}` 進來。
    #   ★`silent=True`:★現行呼叫端(第一趟)★不帶 body —— ★`force=True` 會當場 400,
    #     ★而那一趟正是要拿 `need_lock_confirm` 的那一趟。
    _d = request.get_json(silent=True) or {}
    return jsonify(db.approve_review(review_id, u['username'],
                                     confirm=_d.get('confirm'),
                                     confirm_other=_d.get('confirm_other')))

@app.route('/api/ie/review/<int:review_id>/unapprove', methods=['POST'])
def ie_review_unapprove(review_id):
    """★反審核（S12：manager 從【已審核的明細】找出來按反審核）。**manager 專屬**（F-016）。

    ★與通過／駁回同一道閘 `_require_manager()` —— 收回通過的職權不比通過小。
    """
    err = _require_manager()
    # ★★C-1032(規格 8-4-14【一】):★上面那一行【err = _require_manager()】已被 8-4-14 取代
    #   · Jim · 2026-09-11 —— ★原文不刪(★docstring 那一句也不刪:★它記的是【當時的口徑】)。
    err = _require_auditor()
    if err: return err
    u = _auth_user()
    return _ie_write_result(db.unapprove_review(review_id, (u or {}).get('username', '')))

@app.route('/api/ie/review/<int:review_id>/reject', methods=['POST'])
def ie_review_reject(review_id):
    err = _require_manager()
    # ★★C-1032(規格 8-4-14【一】):★上面那一行【err = _require_manager()】已被 8-4-14 取代
    #   · Jim · 2026-09-11 —— ★原文不刪。
    err = _require_auditor()
    if err: return err
    u = _auth_user()
    d = request.get_json(force=True) or {}
    # ★★C-681:★改走 `_ie_write_result` —— ★`jsonify()` 會把 `ok:False` 一起回 **200**,
    #   ★而「駁回原因必填」擋下來的那一次★正好是 `ok:False`(C-056② 同型:回應碼在說謊)。
    return _ie_write_result(db.reject_review(review_id, u['username'], d.get('reason', '')))

# ── IE Stage Approval ─────────────────────────────────────────────────────────

@app.route('/api/ie/stages/<int:header_id>/<int:stage_id>/approve', methods=['POST'])
def ie_stage_approve(header_id, stage_id):
    err = _require_manager()
    # ★★C-1033(規格 8-4-15【三】③):★上面那一行已被 8-4-15 取代 · Jim · 2026-09-11 —— 原文不刪。
    err = _require_locker()
    if err: return err
    d = request.get_json(silent=True) or {}
    u = _auth_user()
    set_by = (u.get('username') if u else '') or ''
    return jsonify(db.set_stage_approved(stage_id, header_id, set_by, d.get('note', '')))

@app.route('/api/ie/stages/<int:header_id>/unlock', methods=['POST'])
def ie_stage_unlock(header_id):
    err = _require_manager()
    # ★★C-1033(規格 8-4-15【三】④):★上面那一行已被 8-4-15 取代 · Jim · 2026-09-11 —— 原文不刪。
    err = _require_locker()
    if err: return err
    u = _auth_user()
    return jsonify(db.unlock_stage(header_id, u.get('username') if u else ''))

@app.route('/api/ie/stages/<int:header_id>/lock_history', methods=['GET'])
def ie_stage_lock_history(header_id):
    err = _require_manager()
    if err: return err
    return jsonify(db.get_lock_history(header_id))

@app.route('/api/ie/stages/<int:header_id>/<int:stage_id>/delete', methods=['POST'])
def ie_stage_delete(header_id, stage_id):
    # ★★C-1035(規格 10_SPEC 8-4-17【二】【三】①):★下面那一行【err = _require_manager()】
    #   ★已被 8-4-17 取代 · Jim · 2026-09-11 —— ★★原文不刪,★而★整行留成【註解】,
    #   ★★不得留成活碼(★G-207 那一條:C-1034 留成活碼 ⇒ 拿掉新那一行就會安靜地退回舊閘)。
    #       err = _require_manager()
    #   ⇒ ★★admin **403** · manager **403** · ★★editor ★由 403 改成★過得了閘。
    #   ★★業務規則那一層(通過過的版本 ⇒ 409)★在 db.delete_ie_stage() 裡,★本刀 0 位元。
    err = _require_stage_deleter()
    if err: return err
    err = _require_header_assigned(header_id, '刪版')                 # A-1 同型:header 路刪版也要是被指派的人
    if err: return err
    u = _auth_user()
    # ★★C-1037(規格 10_SPEC 8-4-19【三】【四】):★下面那一行★已被 8-4-19 取代 ——
    #   ★★原文不刪,★而★整行留成【註解】,★★不得留成活碼(★G-207 那一條:
    #   ★留成活碼的話,拿掉新那一行就會安靜地退回舊行為,★而沒有人會發現)。
    #       return jsonify(db.delete_ie_stage(stage_id, header_id, u.get('username') if u else ''))
    #   ⇒ ★★業務規則擋下來 ⇒ **409**(★不再是 200,★G-208);★那一版不存在 ⇒ **404**。
    #   ★★口徑與活路 api_model_ie_stage_delete() 逐字相同,★不另立第二份。
    res = db.delete_ie_stage(stage_id, header_id, u.get('username') if u else '')
    return jsonify(res), (200 if res.get('ok') else int(res.get('code', 400)))

# ── Health check ─────────────────────────────────────────────────────────────

# ── 第 10 批:更新鍵(規格 M1_IE\規格書修正單_20261005_更新鍵 條 3~6)──────────────
#   ★條 3:只有 manager 看得到、按得到 ⇒ viewer / editor / admin 一律 403(畫面那邊也不長出節點)。
def _require_updater():
    """更新鍵(權限總表第 31 列):只有 manager;editor / viewer / admin 一律 403(規格 2-05 129取包 條 6;2026-10-14 D-4)。
    ★往來 045 第一項:原本的「field_lock=True ⇒ 倒過來只准 admin」分支已拿掉 —— 它查不到任何條文(註解引的「規格條 16」查不到這句),
      而且出廠 true 時前端 admin 不建節點、後端 manager 403 ⇒ 沒有任何角色按得到更新。設定檔的 field_lock 鍵讀到也忽略。"""
    u = _auth_user()
    if not u or u['role'] != 'manager':
        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'}), 403
    return None


@app.route('/api/update/status', methods=['GET'])
def api_update_status():
    err = _require_updater()
    if err: return err
    import update_key
    return jsonify(update_key.status())


@app.route('/api/system_log', methods=['GET'])
def api_system_log():
    # 系統記錄(連不上更新來源等):manager / admin 查得到
    err = _require_manager()
    if err: return err
    return jsonify(db.system_log_list())


@app.route('/api/update/notice', methods=['GET'])
def api_update_notice():
    # 免登入、不含任何資料:每個開著的畫面都靠它顯示「系統將在 N 分鐘後更新,請先存檔」
    import update_common
    resp = jsonify(update_common.notice())
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@app.route('/atlas_upd.js')
def atlas_upd_js():
    try:
        with open(os.path.join(_repo_root(), 'atlas_upd.js'), 'r', encoding='utf-8') as f:
            body = f.read()
    except Exception:
        body = '/* atlas_upd.js unavailable */'
    resp = app.response_class(body, mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@app.after_request
def _inject_upd_script(resp):
    # 每一頁 HTML 都自動掛上更新通知腳本(倒數橫幅 / 更新中遮罩 / 更新完自動恢復),不必逐頁改
    try:
        if resp.status_code == 200 and resp.mimetype == 'text/html':
            resp.direct_passthrough = False          # send_from_directory 的檔案回應預設是直通串流,要先關掉才讀得到內容
            b = resp.get_data(as_text=True)
            if '</body>' in b and 'atlas_upd.js' not in b:
                resp.set_data(b.replace('</body>', '<script src="/atlas_upd.js"></script></body>', 1))
    except Exception:
        pass
    return resp


@app.route('/api/update/apply', methods=['POST'])
def api_update_apply():
    err = _require_updater()
    if err: return err
    import update_key
    # ★往來 045 第一項:field_lock(E-UPD-LOCK)分支已拿掉 —— 查不到條文;權限一律照條 6 由 _require_updater 判(只有 manager)。
    return jsonify(update_key.apply(os.environ.get('ATLAS_PORT', '5140'), db.DB_PATH if hasattr(db, 'DB_PATH') else os.environ.get('ATLAS_DB', '')))


@app.route('/api/update/source', methods=['GET', 'POST'])
def api_update_source():
    """更新取包 UNC（Jim extras #13／#14）。GET=目前設定(無密);POST=manager 寫入 update_source.json。
    缺檔時 GET 會先走 ensure_source_config 補預設 UNC（CHG-20261119-10）。"""
    err = _require_updater()
    if err:
        return err
    import update_key
    if request.method == 'GET':
        update_key.ensure_source_config()
        unc = update_key.source_dir()
        return jsonify({'ok': True, 'unc': unc, 'configured': bool(unc),
                        'has_file': os.path.isfile(update_key.CONF)})
    d = request.get_json(silent=True) or {}
    ok, err_msg = update_key.write_source_unc(d.get('unc'))
    if not ok:
        return jsonify({'ok': False, 'error': err_msg}), 400
    return jsonify({'ok': True, 'unc': update_key.source_dir()})


# 本站(這支程式行程)的啟動時間;health 印出來(2026-10-09 預防)
import time as _time_boot_mod
_time_boot = _time_boot_mod
_BOOT_AT = _time_boot.strftime('%Y-%m-%d %H:%M:%S')
# ★規格 20261009驗收要在上線版上做 三:版本標示由程式自己算(程式檔指紋,服務啟動這一刻固定),不讀手寫的 update_state.json
import version_info as _vi
_vi.startup()


@app.route('/api/health', methods=['GET'])
def health():
    # 車 1d（2026-07-21）：release_version 讀自 release_gate（非寫死），供前端版本橫幅顯示。
    # fetch=False：只讀本地 RELEASE_GATE.json + 已存在的 origin/<branch> ref，不打網路、不拖慢
    # health（health 要求快、且對外免登入，不能因為 fetch 卡住而變成假死探針）。
    # fail-safe：release_gate 讀不到/丟例外一律回空字串，health 永不因此 500（原 ok/version 兩鍵不變）。
    release_version = ''
    try:
        _, _info = release_gate.check_release(fetch=False)
        release_version = (_info.get('approved_commit') or '')[:7]
    except Exception:
        pass
    # 裁1（2026-07-21）：env＝目前環境判定（production/sample/baseline/test），供前端／
    # 監控辨識；fail-safe 已內建於 _env_kind()（讀不到一律回 production＝最保守）。
    env = _env_kind()
    # 2026-10-09 預防(中樞):健康頁(免登入)多印四樣 —— 批次 / 版本號 / 資料庫路徑 / 啟動時間。
    #   ★只印這四樣「這個站是哪一個」的識別資訊;★絕不印任何資料內容或帳號。
    #   用途:一眼看出這個埠上跑的是哪一批、讀的是哪顆庫、什麼時候起來的(查「舊系統還是新系統」不必登入)。
    #   fail-safe:讀不到就給空值,health 永不因此 500。
    batch = None
    try:
        batch = _vi.current()['batch']       # 只有「BUILD.json 的指紋 = 程式自己算的指紋」時才有批次號,否則 None(批次未驗證)
    except Exception:
        pass
    try:
        db_path = os.path.abspath(db.DB_PATH)
    except Exception:
        db_path = ''
    try:
        _vi_live = _vi.stale_report()
    except Exception as _e:    # fail-safe:算不出來也要明說,不得回假的『一致』
        _vi_live = {'build_live': _vi.current()['build'], 'stale': True, 'stale_note': '無法重算指紋(%s)' % type(_e).__name__}
    # 2026-10-09 規格 20261009_129台帳與可見性 第三節:approved_branch 拿掉(GitHub 已停用,永遠無意義);
    #   db_path 只印【檔名】,不印完整路徑(免登入看得到目錄結構不好)。ok / env 保留(服務存活判斷用)。
    return jsonify({'ok': True, 'version': '1.6',
                     'release_version': release_version,
                     'env': env,
                     'batch': batch,
                     'build': _vi_live['build_live'],      # ★版本碼 = 【請求時】重算的指紋,涵蓋程式檔 + 靜態檔(html/js/css)(中樞 20261010_1450 條 5)
                     'build_at_start': _vi.current()['build'],   # 行程啟動那一刻載入的那一份
                     'stale': _vi_live['stale'],                 # 磁碟上的檔與行程啟動時載入的不符
                     'stale_note': _vi_live['stale_note'],       # 不符時明示『靜態檔已變更,行程未重啟』,不得靜默(⑨ 第 6 條)
                     'batch_verified': _vi.current()['batch_verified'],
                     'db_file': os.path.basename(db_path) if db_path else '',
                     # ★2026-10-10 工單 步 5b → v3 條 6(C-1377):健康頁只印 commit 短雜湊 + 啟動時間 + DB【檔名】(db_file)。
                     #   commit = 程式自己問 git(服務啟動時算);★不印完整路徑(依 規格書修正單_20261009_129台帳與可見性 第三節;
                     #   中樞 09:50 要「DB 路徑」是下錯,已作廢);版本不讀 update_state.json。
                     'commit': _vi.current().get('commit'),
                     'started_at': _BOOT_AT})

# ── System update ─────────────────────────────────────────────────────────────

def _repo_root():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

@app.route('/api/system/version_status', methods=['GET'])
def system_version_status():
    """★2026-10-09(規格 20261009_129台帳與可見性 / 20261009_工具列按鈕與更新鈕 條 11):
    舊做法走 GitHub(release_gate.check_release(fetch=True)):git fetch 一失敗 ⇒ 沒有 up_to_date 這個鍵 ⇒ 前端當成「有新版本」。
    GitHub 已停用 ⇒ 那顆橘色鈕永遠亮,是假訊號。改成:讀【共享路徑的更新包】比目前批次。
      連得到、有比目前新的包 ⇒ up_to_date=False(真的有新版)
      連得到、沒有新包      ⇒ up_to_date=True
      連不到 / 認證被拒     ⇒ reachable=False、up_to_date=None(★不得回 False):前端反灰、顯示「連不到更新路徑」
    ★不得再有「無法判斷就當成有新版本」。"""
    err = _require_manager()
    if err: return err
    try:
        import update_key
        st = update_key.status()
        reach = bool(st.get('reachable'))
        avail = st.get('available')
        return jsonify({'ok': True, 'reachable': reach, 'reach_code': st.get('reach_code'),
                        'up_to_date': (None if not reach else (avail is None)),
                        'can_update': bool(reach and avail),
                        'current_batch': st.get('current'),
                        'available_batch': (avail or {}).get('batch'),
                        'message': ('連不到更新路徑' if not reach else ('可更新:第 %s 批' % avail['batch'] if avail else '已是最新'))})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500

@app.route('/api/system/update', methods=['POST'])
def system_update():
    # 【已失效 · 不呼叫】2026-10-20 中樞裁定(往來 022 第一項第 6 筆):不是現行合約。
    #   它要觸發的「每晚 git 更新排程」已從安裝鏈移除(1_規格\M1_IE\129部署基準.md L58);
    #   前端沒有任何一頁呼叫它(實查 2026-10-20)。端點保留不刪,紅向 4a 判作廢。
    err = _require_updater()
    if err: return err
    # ★單一通道（中樞 2026-07-20）：按更新鍵**不在服務進程內跑 git**。
    #   真 129 實戰證：本端點在**服務身分**（SYSTEM）內執行 git → 服務身分無 GCM 憑證
    #   → `fatal: unable to get password` → 更新永遠失敗；單補前端顯示層按下去仍會同樣失敗。
    #   改為**觸發 D-48 的 ie5 每晚更新排程**（schtasks /run；ie5 有憑證），由它跑同一條可逆
    #   安全鏈（備份→pull→migrate→開機守門→失敗自動回滾）並把結果寫 nightly_selfcheck.json；
    #   前端輪詢 /api/system/selfcheck 顯示（更新中/已更新到vX/已最新/失敗已退回/鑰匙失效）。
    #   全系統自此只剩 D-48 這一條更新鏈——服務內 git 更新路徑已移除。
    try:
        import nightly_update as _nu
        scpath = _selfcheck_path()
        prev = _nu.read_selfcheck_latest(scpath)          # 觸發前快照，供前端判定「有沒有新結果」
        prev_time = (prev or {}).get('time', '')
        ok, detail = _nu.trigger_scheduled_update()
        if not ok:
            # 觸發不成（多半＝排程未註冊）→ 明講，不靜默；服務照跑不中斷。
            return jsonify({'ok': False, 'blocked_by': 'trigger', 'error': detail,
                            'service': 'running'}), 503
        return jsonify({'ok': True, 'triggered': True,
                        'task': _nu.NIGHTLY_TASK_NAME,
                        'prev_time': prev_time,
                        'poll': '/api/system/selfcheck',
                        'message': detail})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500

# ── D-48 每晚自動更新自檢頁 ────────────────────────────────────────────────────
# 員工/manager 皆可見（不加 _require_manager；全域登入守門已擋未登入）。只讀 nightly_update.py
# 寫的 nightly_selfcheck.json：每晚排程成功/失敗/no-op 都會寫（版本、時間、結果），供現場自查。
def _selfcheck_path():
    return os.path.join(os.path.dirname(__file__), 'data', 'nightly_selfcheck.json')

@app.route('/api/system/selfcheck', methods=['GET'])
def system_selfcheck():
    path = _selfcheck_path()
    if not os.path.isfile(path):
        return jsonify({'ok': True, 'latest': None, 'history': [], 'app_version': '1.6',
                        'note': '尚無每晚自動更新紀錄'})
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = _json.load(f)
        return jsonify({'ok': True, 'latest': data.get('latest'),
                        'history': data.get('history', []), 'app_version': '1.6'})
    except Exception as e:
        return jsonify({'ok': False, 'error': '自檢紀錄讀取失敗：%s' % e}), 500

@app.route('/selfcheck')
def selfcheck_page():
    return send_from_directory('..', 'selfcheck.html')

# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    db.init_db()
    # 開機 schema 守門（G2）：程式比 DB 新就拒絕啟動，並印出一鍵回滾指令。
    # 寧可「起不來但講清楚原因」，也不要讓現場拿到白畫面查不出所以然。
    # SKIP_SCHEMA_GUARD=1 供閘門/測試在刻意製造的破庫上跑，正式現場不設此變數。
    if not os.environ.get('SKIP_SCHEMA_GUARD'):
        if not release_gate.guard_or_die(db.DB_PATH):
            sys.exit(3)
    print('Atlas Data System starting on http://0.0.0.0:5000')
    app.run(host='0.0.0.0', port=5000, debug=False)
