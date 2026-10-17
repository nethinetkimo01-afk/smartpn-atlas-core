# -*- coding: utf-8 -*-
"""
test_enter_input_guard.py — 類別掃（非點名掃）：全 App 每個輸入介面的鍵盤防呆閘門

R-129 ENTER 修復（Jim 2026-07-18 於 ME129 實測：IE表按 + 新增工序、打字、按 Enter → 該列消失）。
根因分級（實證見 STATUS / commit message）：
  - IE表「內聯 + 新增工序」按 Enter：本 release candidate 早已「存檔＋重繪」（Playwright 實測
    ie_process 5→6→7→8，新列可見、無對話框、資料未遺失）。
  - IE表「新增/插入 Modal」（addProcessName/addPartName/addTCT）按 Enter：本次修復前是「靜默 no-op」
    ——輸入不丟（留在 Modal），但也不存。本次補上 onkeydown Enter → submitAddRow（Enter＝存這一列）。

本檔是 D-32 授權的「類別掃」：不是只釘 IE 那一格，而是機械枚舉**每一個** App 頁面的
每一個 keydown 分支，斷言 Enter / Esc / Tab **絕不清空未存輸入、絕不摧毀該列、絕不整頁重載**。
含紅向自證（故意植入違規片段，證明本閘門真的會擋，不是 no-op 綠燈）。

規則（機械判準，不靠人判斷）：
  E1  任一 Enter 分支不得呼叫「摧毀/清空/重載」動作（見 DESTRUCTIVE_ENTER）。
  E2  任一 Enter 分支必須落在「存檔/提交/commit/blur」動作（見 SAVE_VERBS）——
      Enter 不得是「什麼都不做」的假鍵（那正是 Modal 修復前的 bug 類別）。
  X1  任一 Esc / Tab 分支不得呼叫「硬摧毀」（deleteRow/reload/href/removeChild）——
      Esc 取消「尚未存檔的新增列」(cancelAdd*) 是設計行為，允許。
  F1  任一 <form> 必須以 onsubmit 攔截並 preventDefault（或 return false），
      否則預設送出＝整頁重載＝新列連同未存輸入一起消失（就是本 bug 的經典成因 (a)）。

執行：  python test_enter_input_guard.py
"""
import os, re, sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)

# 掃描範圍＝repo 根的所有 App 頁面（docs/preview 是靜態簡報，非 App，排除）。
def app_html_files():
    files = []
    for name in sorted(os.listdir(ROOT)):
        if name.lower().endswith('.html') and os.path.isfile(os.path.join(ROOT, name)):
            files.append(name)
    return files

# 這些關鍵輸入介面**必須**在掃描集合內；缺一即代表 App 被搬動而本閘門靜默失效。
REQUIRED_SURFACES = {
    'ie_cell_detail.html',   # IE表 / 製程工序表（本 bug 現場）
    'ie_detail.html',        # IE 型體明細（新增 ART）
    'ds03_ob_interface.html',# DS-03 OB 介面（新增 ART）
    'ds04.html',             # DS-04 新增製令
    'bianche.html',          # 編製/手填（月度參數/協理給/編制）
    'allocation.html',       # 撥人（登入 + 參數）
    'admin_users.html',      # 帳號管理 Modal
    'review_queue.html',     # 送審佇列
}

# ── 鍵分支動作分類（全小寫子字串比對；針對本 codebase 的實際命名） ──────────────
SAVE_VERBS = ['save', 'submit', 'commit', 'confirm', 'blur', 'addart', 'dologin', 'flush', 'editkey']

DESTRUCTIVE_ENTER = [
    r'\.remove\s*\(',            # element.remove() —— 摧毀該列
    r'removeChild',
    r'deleteRow',
    r'cancelAdd',                # Enter 觸發「取消新增」＝丟掉正在輸入的新列
    r'\breload\b',               # location.reload —— 整頁重載
    r'location\s*\.\s*href',     # 導航離開 —— 丟未存
    r'\.reset\s*\(',             # form.reset() —— 清空
    r"\.value\s*=\s*(['\"])\s*\1",       # 把輸入框清成空字串
    r"innerHTML\s*=\s*(['\"])\s*\1",     # 把容器清空
    r'\.submit\s*\(',            # form.submit() —— 預設送出重載
]

# Esc / Tab 只擋「硬摧毀已存資料」；cancelAdd*（取消未存新增列）與 close* 是合法行為。
HARD_DESTROY = [
    r'deleteRow',
    r'\breload\b',
    r'location\s*\.\s*href',
    r'removeChild',
]

KEY_GUARD = re.compile(r"key\s*===?\s*['\"](Enter|Escape|Esc|Tab)['\"]")


def _action_after(text, start):
    """從一個鍵守衛之後，擷取該分支的動作片段（截到下一個鍵守衛/屬性結束/handler 結束）。"""
    window = text[start:start + 200]
    # 截斷點：下一個 key 守衛、onkeydown 屬性收尾 ">、或 addEventListener 收尾 });
    cut = len(window)
    m2 = KEY_GUARD.search(window, 1)
    if m2:
        cut = min(cut, m2.start())
    for tok in ('">', '});'):
        i = window.find(tok)
        if i != -1:
            cut = min(cut, i + len(tok))
    return window[:cut]


def scan_key_branches(text):
    """回傳 [(key, action, rule, reason)] 違規清單。"""
    viols = []
    for m in KEY_GUARD.finditer(text):
        key = m.group(1)
        action = _action_after(text, m.end())
        low = action.lower()
        if key == 'Enter':
            for pat in DESTRUCTIVE_ENTER:
                if re.search(pat, action):
                    viols.append((key, action.strip(), 'E1', f'Enter 分支含摧毀/清空/重載動作: /{pat}/'))
            if not any(v in low for v in SAVE_VERBS):
                viols.append((key, action.strip(), 'E2', 'Enter 分支未落在任何存檔/提交動作（假鍵）'))
        else:  # Escape / Esc / Tab
            for pat in HARD_DESTROY:
                if re.search(pat, action):
                    viols.append((key, action.strip(), 'X1', f'{key} 分支硬摧毀已存資料: /{pat}/'))
    return viols


def scan_forms(text):
    """回傳 [(form_tag, reason)]；任一 <form> 未攔截預設送出即違規。"""
    viols = []
    for m in re.finditer(r'<form\b[^>]*>', text):
        tag = m.group(0)
        om = re.search(r'onsubmit\s*=\s*"([^"]*)"', tag)
        if not om:
            viols.append((tag, 'F1: <form> 無 onsubmit 攔截 → 預設送出＝整頁重載'))
            continue
        handler = om.group(1)
        if 'return false' in handler or 'preventDefault' in handler:
            continue
        # onsubmit="fn(event)" → 檢查該 fn 定義是否 preventDefault
        fn = re.match(r'\s*([A-Za-z_]\w*)\s*\(', handler)
        ok = False
        if fn:
            name = fn.group(1)
            dm = re.search(r'function\s+' + re.escape(name) + r'\s*\([^)]*\)\s*\{', text)
            if dm:
                body = text[dm.end():dm.end() + 400]
                if 'preventDefault' in body or 'return false' in body:
                    ok = True
        if not ok:
            viols.append((tag, f'F1: onsubmit="{handler}" 未見 preventDefault'))
    return viols


# ── 迴歸鎖：本次 ENTER 修復的具體錨點；被還原就變紅（針對本 bug 的紅向） ──────────
# （E2 只能檢查「已接的 Enter 分支是否存檔」；「Modal 輸入根本沒接 Enter」屬缺漏，
#   靠這組錨點鎖住——IE 新增/插入 Modal 的三個輸入都必須 Enter→submitAddRow。）
REGRESSION_LOCKS = [
    ('ie_cell_detail.html',
     r"id=\"addProcessName\"[^>]*onkeydown=\"if\(event\.key==='Enter'\)\{event\.preventDefault\(\);submitAddRow\(\);\}\"",
     'IE 新增Modal 工序名稱輸入 Enter→submitAddRow'),
    ('ie_cell_detail.html',
     r"id=\"addTCT\"[^>]*onkeydown=\"if\(event\.key==='Enter'\)\{event\.preventDefault\(\);submitAddRow\(\);\}\"",
     'IE 新增Modal TCT 輸入 Enter→submitAddRow'),
    ('ie_cell_detail.html',
     r"if\(e\.key==='Enter'\)\{ e\.preventDefault\(\); confirmAddCuttingRow\(zone\); \}",
     'IE 內聯裁斷新增列 Enter→preventDefault+confirm'),
    ('ie_cell_detail.html',
     r"if \(e\.key === 'Enter'\)  \{ e\.preventDefault\(\); confirmAddRowInline\(zone, seg\); \}",
     'IE 內聯一般新增列 Enter→preventDefault+confirm'),
]


def check_regression_locks():
    viols = []
    for name, pat, desc in REGRESSION_LOCKS:
        with open(os.path.join(ROOT, name), encoding='utf-8', errors='replace') as f:
            text = f.read()
        if not re.search(pat, text):
            viols.append((name, desc))
    return viols


# ── 紅向自證：故意壞掉的片段，本閘門必須全部抓到 ────────────────────────────────
# 紅向框架(壞輸入式):每個紅向配一個「好輸入」對照片段(只差在違規那一段)。
#   被測斷言 'gate:<label>' = 「閘門判這段片段乾淨」;觀測值 = 閘門對該片段實際回的規則集合。
#   正向 = 好輸入(閘門應回空集合、斷言過);紅向 = 壞輸入(閘門應回期望規則、斷言翻紅)。
RED_FIXTURES = {
    'row.remove on Enter': (
        'onkeydown="if(event.key===\'Enter\')this.closest(\'tr\').remove()"',
        'onkeydown="if(event.key===\'Enter\')saveRow(this.closest(\'tr\'))"', scan_key_branches, 'E1'),
    'clear value on Enter': (
        'onkeydown="if(event.key===\'Enter\')this.value=\'\'"',
        'onkeydown="if(event.key===\'Enter\')saveCell(this.value)"', scan_key_branches, 'E1'),
    'Enter is a no-op (no save)': (
        'onkeydown="if(event.key===\'Enter\')doNothing()"',
        'onkeydown="if(event.key===\'Enter\')submitAddRow()"', scan_key_branches, 'E2'),
    'deleteRow on Esc': (
        "el.addEventListener('keydown', e => { if(e.key==='Escape') deleteRow(pid); });",
        "el.addEventListener('keydown', e => { if(e.key==='Escape') cancelAddRow(pid); });", scan_key_branches, 'X1'),
    'page reload on Enter': (
        "inp.addEventListener('keydown', e => { if(e.key==='Enter') location.reload(); });",
        "inp.addEventListener('keydown', e => { if(e.key==='Enter') saveRow(); });", scan_key_branches, 'E1'),
    'bare form default-submit': (
        '<form action="/x" method="post"><input id="q"></form>',
        '<form action="/x" method="post" onsubmit="return false"><input id="q"></form>', scan_forms, 'F1'),
}


def _gate_rules(fn, fixture):
    """閘門對一段片段的實際輸出 → 規則集合(被測行為的觀測值)。"""
    res = fn(fixture)
    return sorted({(r[2] if fn is scan_key_branches else 'F1') for r in res}) if res else []


def main():
    print('=== R-129 ENTER 輸入防呆 類別掃 ===')
    files = app_html_files()
    scanned = set(files)
    print(f'掃描 App 頁面：{len(files)} 個')

    # 完整性：關鍵介面一個都不能漏
    missing = REQUIRED_SURFACES - scanned
    if missing:
        print(f'[FAIL] 關鍵輸入介面未被掃描（App 被搬動？）: {sorted(missing)}')
        return 1

    total = 0
    for name in files:
        with open(os.path.join(ROOT, name), encoding='utf-8', errors='replace') as f:
            text = f.read()
        kv = scan_key_branches(text)
        fv = scan_forms(text)
        for (key, action, rule, reason) in kv:
            total += 1
            print(f'[FAIL] {name}: [{rule}] {reason}\n         → {action[:120]}')
        for (tag, reason) in fv:
            total += 1
            print(f'[FAIL] {name}: {reason}\n         → {tag[:120]}')

    # 迴歸鎖：本次修復的具體錨點被還原就變紅
    for (name, desc) in check_regression_locks():
        total += 1
        print(f'[FAIL] {name}: 迴歸鎖遺失（修復被還原？）→ {desc}')

    # 紅向自證：閘門若抓不到植入的違規＝閘門是 no-op，同樣算 FAIL
    print('--- 紅向自證（每個植入違規都必須被抓到；紅向框架判有效才算）---')
    red_fail = 0
    verdicts = VERDICTS
    for label, (fixture, good, fn, want_rule) in RED_FIXTURES.items():
        tid = 'gate:' + label
        mech, base, red_res, r_rules = None, {}, [], []
        try:
            g_rules = _gate_rules(fn, good)
            base = RF.observations([(tid, g_rules == [], g_rules)])
            r_rules = _gate_rules(fn, fixture)
            red_res = [(tid, r_rules == [], r_rules)]
        except Exception as ex:   # 中斷 = 無效(不是紅)
            mech = '中斷 %s: %s' % (ex.__class__.__name__, ex)
        v = RF.judge('紅向「%s」' % label, tid, base, red_res, mech)
        verdicts.append(v)
        print('  ' + v.line())
        caught = v.counted and (want_rule in r_rules)
        mark = 'PASS' if caught else 'FAIL'
        if not caught:
            red_fail += 1
        print(f'  [{mark}] red-向「{label}」→ 期望 {want_rule}，抓到 {r_rules or "無"}（框架 {v.state}）')

    print('=' * 56)
    if total == 0 and red_fail == 0:
        print(f'[PASS] {len(files)} 頁面全數通過；紅向自證 {len(RED_FIXTURES)}/{len(RED_FIXTURES)} 命中。')
        return 0
    print(f'[FAIL] 真實違規 {total} 項；紅向漏抓 {red_fail} 項。')
    return 1


VERDICTS = []


if __name__ == '__main__':
    _rc = main()
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(_rc)
