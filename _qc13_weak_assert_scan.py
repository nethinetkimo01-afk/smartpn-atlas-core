# -*- coding: utf-8 -*-
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2】F-051/F-073 生産目標斷言掃描已過期(歷史腳本,不再當回歸判準;不刪檔、斷言未改)
r"""Q3 全庫掃描：① 已作廢公式的活程式碼　② 弱斷言形狀（「有沒有東西」而非「是不是對的內容」）。

**側算基準（oracle）從哪來**：不是「我覺得這行看起來弱」——本檔用 **AST／正規式的形狀**
機械枚舉，形狀清單寫死在 `WEAK_SHAPES`／`DEAD_FORMULA`，**逐條附它為什麼是弱的理由**。
判準與清單分離：改判準要動清單，動清單會留 diff。

**紅向怎麼做**：本檔自帶自測（`--selftest`）—— 拿一段**故意寫弱**的程式碼餵進掃描器，
每一種形狀都必須被抓到；抓不到就代表該條規則沒在work。**掃描器自己也要被掃。**

★為什麼要按**類別**掃而不是按**點名**掃（R25，本專案連續失守六次的形狀）：
  稽核員只會點名它看到的那一處。修那一處 ≠ 修好那個缺陷。
  交接單點名了 c-2c 與 R11 兩例，本檔掃的是**這兩例的形狀**，不是這兩個檔名。

用法：
    python _qc13_weak_assert_scan.py            # 掃描並列出
    python _qc13_weak_assert_scan.py --selftest # 驗掃描器自己抓不抓得到
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))

# ── ① 已作廢／可疑公式：活程式碼（非註解）才算 ─────────────────────────────────
# (名稱, 正規式, 為什麼它是問題, 是不是 IE 表側的硬紅線)
DEAD_FORMULA = [
    ('F-051 生産目標 ＝ 3600÷標時（已作廢）',
     re.compile(r'3600\s*/\s*(?!cph\b)(?!eolr\b)(?!EOLR\b)(?!\(?\s*3600)([A-Za-z_][\w.]*)'),
     'F-051／F-073：生産目標不是 3600÷標時；IE 表側連這一欄都不該存在（F-076）',
     True),
]
# 這些分母是**合法**的（不是生産目標公式），逐個列出理由，避免誤傷（假紅比沒斷言更糟）
LEGIT_DENOM = {
    'eolr': 'mp_divisor：理論人數 ＝ 標時 ÷ (3600÷EOLR)，F-003 欄位鏈',
    'EOLR': '同上（前端常數）',
    'cph':  '裁斷機標時公式 3600÷刀數÷層數×件數÷連刀（F-022）',
    'ct':   '★不合法但屬**勾選表／STF 區**：D-23 明令 STF 邏輯零觸碰、待 Jim 專項定義 → 登錄不改',
}
IE_SIDE_FILES = ('ie_model_edit.html', 'ie_cell_detail.html', 'ie_list.html',
                 'ie_matrix.html', 'ie_sum.html', 'ie_detail.html')

# ── ② 弱斷言形狀 ────────────────────────────────────────────────────────────
WEAK_SHAPES = [
    ('W1 只驗「頁面有沒有這個字樣」',
     re.compile(r"""['"][^'"]{1,40}['"]\s+in\s+(body|html|txt|text|content|page_?text)\b"""),
     '原始碼／畫面含關鍵字 ≠ 功能是對的。要驗**實際內容**（數字幾、幾道、哪個值）。'
     '★實例：c-2c 只驗頁面有 ART 字樣、沒驗導入幾道 → 漏掉「導入 0 道」整整一輪。'),
    ('W2 只驗「有東西」不驗「是對的東西」',
     re.compile(r'\b(len\([^)]*\)\s*[>!]=?\s*0|\.count\(\)\s*>=?\s*[01]\b|'
                r'\.count\(\)\s*!=\s*0)'),
     '「至少有一筆」在資料錯掉時照樣成立。要驗**筆數等於幾**或**逐格內容**。'),
    ('W3 `.get(k) is None` 當成「這一欄沒有值」',
     re.compile(r"\.get\(\s*['\"][^'\"]+['\"]\s*\)\s+is\s+None"),
     '★欄位被整個移除後 `.get()` 一樣回 None ＝ 假綠。'
     '要驗的是**鍵不存在**（`k not in d`），那是兩個不同的世界。'),
    ('W4 只驗 HTTP 沒報錯',
     re.compile(r'\b(resp|r|res|rv)\.ok\b|assert\s+\w+\.status_code\s*==\s*200\s*$'),
     '200 只代表端點活著。R11 實得：鎖定後直打 API **回 200 而且真的寫進去了**。'),
    ('W5 兩角色共用同一個 browser context',
     re.compile(r'(pg2|page2|ctx2)\s*=\s*(br|browser)\.new_page\(\)'),
     '★共用 context ＝ 共用 cookie jar：後登入的人蓋掉前一個 session，'
     '所有「A 看到…」的斷言其實是 B 在看（D-R11-02 實得，兩條假綠）。'),
]

SKIP_DIRS = {'.git', 'node_modules', '__pycache__', '.claude', '_qb_backlog'}
EXEMPT = re.compile(r'#\s*WEAK-OK:|//\s*WEAK-OK:')
SELF = os.path.basename(os.path.abspath(__file__))

# ★「前提自證」用「有沒有東西」是**正確的**，不是弱斷言（R6：測「X 情況下 Y」之前，
#   先斷言 X 真的發生了）。把它一併判紅 ＝ 製造假紅，而假紅會逼人去關掉斷言，
#   比沒有斷言更糟。∴ 標題含「前提」的那一行豁免 —— 這是**形狀上的區分**，不是放寬。
PREMISE = re.compile(r'前提|premise|precondition', re.IGNORECASE)
# 同一行若已經在比**具體數量／具體值**，就不是「只驗有沒有」
ALSO_EXACT = re.compile(r'==\s*-?\d|!=\s*-?\d|==\s*[\'"]|\.count\(\)\s*==')


def walk(exts):
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            if fn.lower().endswith(exts):
                yield os.path.join(dp, fn)


def strip_comment(line, is_py):
    """去掉註解部分再比對——註解裡提到舊公式**不是**用它。"""
    if is_py:
        i = line.find('#')
        return line[:i] if i >= 0 else line
    i = line.find('//')
    return line[:i] if i >= 0 else line


def scan_formula():
    hits = []
    for p in walk(('.html', '.js')):
        rel = os.path.relpath(p, ROOT).replace('\\', '/')
        try:
            lines = open(p, encoding='utf-8').read().splitlines()
        except Exception:
            continue
        for i, raw in enumerate(lines, 1):
            code = strip_comment(raw, False)
            for name, rx, why, hard in DEAD_FORMULA:
                for m in rx.finditer(code):
                    denom = m.group(1)
                    hits.append((rel, i, name, denom, code.strip()[:90],
                                 hard and os.path.basename(p) in IE_SIDE_FILES))
    return hits


def scan_weak(text=None, label='<inline>'):
    out = []
    files = [(label, text)] if text is not None else [
        (os.path.relpath(p, ROOT).replace('\\', '/'), None)
        for p in walk(('.py',))
        if os.path.basename(p).startswith(('test_', '_qc'))
        and os.path.basename(p) != SELF]     # 掃描器自己的自測樣本不算命中
    for rel, src in files:
        if src is None:
            try:
                src = open(os.path.join(ROOT, rel), encoding='utf-8').read()
            except Exception:
                continue
        lines = src.splitlines()
        for i, raw in enumerate(lines, 1):
            if EXEMPT.search(raw):
                continue
            code = strip_comment(raw, True)
            # 斷言標題常寫在上一行（`ck('①-0 前提：…',` 換行接條件）→ 前後各看一行
            ctx = ' '.join(lines[max(0, i - 2):i + 1])
            for name, rx, why in WEAK_SHAPES:
                if not rx.search(code):
                    continue
                if name.startswith(('W1', 'W2')) and PREMISE.search(ctx):
                    continue                      # 前提自證：用「有沒有」是對的
                if name.startswith(('W1', 'W2')) and ALSO_EXACT.search(code):
                    continue                      # 同一行已在比具體值
                out.append((rel, i, name, code.strip()[:100], why))
    return out


def selftest():
    """★掃描器自己的紅向：故意寫弱的程式碼，每一種形狀都必須被抓到。"""
    bad = '''
def t(pg, resp, d, br):
    assert '已新增 ART' in body
    ck('x', len(rows) > 0)
    ck('y', pg.locator('tr').count() >= 1)
    ck('z', d.get('target_output') is None)
    ck('w', resp.ok)
    pg2 = br.new_page()
'''
    got = {h[2].split()[0] for h in scan_weak(bad, '<selftest>')}
    want = {'W1', 'W2', 'W3', 'W4', 'W5'}
    miss = want - got
    print('  掃描器自測：應抓到 %s／實得 %s' % (sorted(want), sorted(got)))
    if miss:
        print('  [紅] ★沒抓到：%s —— 這些規則等於沒有' % sorted(miss))
        return 1
    ok_line = "    ck('ok', body.count('ART') == 3)   # WEAK-OK: 驗的是次數不是字樣\n"
    if scan_weak(ok_line, '<selftest2>'):
        print('  [紅] WEAK-OK 豁免沒生效（會逼人去關掉斷言，比沒斷言更糟）')
        return 1
    print('  [綠] 五種形狀全部抓得到，且 WEAK-OK 豁免有效')
    return 0


def main():
    if '--selftest' in sys.argv:
        print('=' * 96)
        print('_qc13 掃描器自測（紅向：掃描器自己也要被掃）')
        print('=' * 96)
        return selftest()

    print('=' * 96)
    print('Q3 全庫掃描 ① 已作廢公式的**活程式碼**（註解不算）')
    print('=' * 96)
    fh = scan_formula()
    ie_side = [x for x in fh if x[5]]
    other = [x for x in fh if not x[5]]
    for rel, i, name, denom, code, hard in fh:
        why = LEGIT_DENOM.get(denom, '★分母 %r 不在合法清單內 —— 要查' % denom)
        tag = '★IE表側' if hard else '　其他頁'
        print('  %s %s:%d  分母=%s' % (tag, rel, i, denom))
        print('       %s' % code)
        print('       → %s' % why)
    illegal_ie = [x for x in ie_side if x[3] not in ('eolr', 'EOLR', 'cph')]
    print('\n  IE 表側活程式碼的**非法**分母：%d 處（硬紅線，必須 0）' % len(illegal_ie))
    print('  其他頁（勾選表／STF）：%d 處 —— D-23 STF 零觸碰，登錄不改' % len(other))

    print('\n' + '=' * 96)
    print('Q3 全庫掃描 ② 弱斷言形狀')
    print('=' * 96)
    wh = scan_weak()
    by = {}
    for rel, i, name, code, why in wh:
        by.setdefault(name, []).append((rel, i, code))
    for name, _, why in WEAK_SHAPES:
        lst = by.get(name, [])
        print('\n  【%s】命中 %d 處' % (name, len(lst)))
        print('   理由：%s' % why)
        for rel, i, code in lst[:12]:
            print('     %s:%d  %s' % (rel, i, code))
        if len(lst) > 12:
            print('     …（另 %d 處）' % (len(lst) - 12))

    print('\n' + '=' * 96)
    print('總計：作廢公式活程式碼 IE 表側 %d 處／其他頁 %d 處；弱斷言 %d 處'
          % (len(illegal_ie), len(other), len(wh)))
    print('=' * 96)
    return 1 if illegal_ie else 0


if __name__ == '__main__':
    sys.exit(main())
