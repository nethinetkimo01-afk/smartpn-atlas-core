# -*- coding: utf-8 -*-
r"""S2 守衛（靜態）：**每一個 `await AtlasDialog.*` 的外層函式都必須宣告 `async`**。

**為什麼需要一支專門的守衛**（實得根因，2026-08-05）：
  把 `prompt()` 換成 `await AtlasDialog.prompt()` 時**漏改外層 `async`**，
  JS 不會拋 `SyntaxError` 給你看在畫面上——它變成**未處理的 promise rejection**，
  而 Playwright 的 `page.on('pageerror')` **收不到**這種東西。
  ∴ 這個漏改在既有測試架構下**是靜默的**：畫面看起來就是「按了沒反應」，
  而所有斷言照樣綠。**這正是本輪要根治的那個病的翻版。**

**側算基準（oracle）從哪來**：
  · 「外層函式是誰」＝ 從該行往上找**第一個函式起始行**（本庫全站的函式都寫在
    inline script 的頂層，沒有巢狀函式包 AtlasDialog 呼叫的寫法——本檔 T-3 會驗這件事）。
  · 「它是不是 async」＝ 該行是否含 `async` 關鍵字。**不是靠讀起來像不像。**

**紅向怎麼做**：本檔內建 `--selftest`：
  合成一段「有 await 但外層沒有 async」的假 HTML 餵給同一支檢查函式 →
  **必須判紅**；再餵一段正確的 → 必須判綠。
  ★沒有這一步，這支守衛可能根本沒在檢查東西（R6：斷言若從未紅過…）。
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
R = []

# 函式起始的所有寫法（本庫實際用到的）：
#   function f(...)            /  async function f(...)
#   f: function (...)          /  f: async function (...)
#   const f = (...) => {       /  const f = async (...) => {
#   f(...) {                   （物件/類別方法簡寫）
FN_START = re.compile(
    r'^\s*(?:'
    r'(?P<a1>async\s+)?function\s*\w*\s*\('              # function f( / async function f(
    r'|(?:const|let|var)\s+\w+\s*=\s*(?P<a2>async\s+)?(?:function\s*\(|\([^)]*\)\s*=>|\w+\s*=>)'
    r'|\w+\s*:\s*(?P<a3>async\s+)?function\s*\('         # f: function(
    r'|(?P<a4>async\s+)\w+\s*\([^)]*\)\s*\{'            # async f(...) {
    r')'
)
AWAIT_DLG = re.compile(r'\bawait\s+AtlasDialog\s*\.')
# 只呼叫、沒有 await —— 一樣是缺陷（回 Promise，`if(!promise)` 永遠是 false ＝ 永遠當成「按了確定」）
BARE_DLG = re.compile(r'(?<!await\s)(?<![.\w])AtlasDialog\s*\.\s*(prompt|confirm|alert)\s*\(')


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def scan_text(text):
    """回 (missing_async, bare_calls)：兩張清單，元素為 (行號, 行內容, 外層函式行)。"""
    lines = text.split('\n')
    missing, bare = [], []
    for i, ln in enumerate(lines):
        if AWAIT_DLG.search(ln):
            owner_idx, owner = None, None
            for j in range(i, -1, -1):
                if FN_START.match(lines[j]):
                    owner_idx, owner = j, lines[j]
                    break
            if owner is None or not re.search(r'\basync\b', owner):
                missing.append((i + 1, ln.strip(),
                                '(找不到外層函式)' if owner is None
                                else '%d: %s' % (owner_idx + 1, owner.strip())))
        # 裸呼叫：排除註解行與本檔說明
        stripped = ln.strip()
        if BARE_DLG.search(ln) and not stripped.startswith(('//', '*', '/*')):
            bare.append((i + 1, stripped, ''))
    return missing, bare


def selftest():
    print('=' * 96)
    print('--selftest（紅向）：假的壞碼必須判紅、好碼必須判綠')
    print('=' * 96)
    bad = '\n'.join([
        'function doThing(){',
        '  const v = await AtlasDialog.prompt({title:"x"});',   # ★沒有 async
        '  if (v === null) return;',
        '}',
    ])
    good = '\n'.join([
        'async function doThing(){',
        '  const v = await AtlasDialog.prompt({title:"x"});',
        '  if (v === null) return;',
        '}',
    ])
    bare = '\n'.join([
        'async function doThing(){',
        '  if (!AtlasDialog.confirm({title:"x"})) return;',     # ★漏 await
        '}',
    ])
    m1, _ = scan_text(bad)
    m2, b2 = scan_text(good)
    _, b3 = scan_text(bare)
    # 紅向框架(壞輸入式):觀測值 = 被測檢查器 scan_text 對好碼(正向基準)vs 壞碼的實際輸出;
    #   被測 T-2 = 「沒有 await 但外層非 async」、T-3 = 「沒有裸呼叫」。紅向-2 是正向基準,不是紅向。
    base = RF.observations([('T-2', not m2, m2), ('T-3', not b2, b2)])
    v1 = RF.judge('紅向-1 有 await 但外層沒 async', 'T-2', base, [('T-2', not m1, m1)])
    v3 = RF.judge('紅向-3 漏 await 的裸呼叫', 'T-3', base, [('T-3', not b3, b3)])
    for v in (v1, v3):
        VERDICTS.append(v)
        print('  ' + v.line())
    ck('紅向-1 「有 await 但外層沒 async」被抓到，框架判有效', len(m1) == 1 and v1.counted, '實得 %d 筆 %s' % (len(m1), v1.state))
    ck('紅向-2 正確寫法不被誤判（假紅同樣有害）', len(m2) == 0, '實得 %d 筆' % len(m2))
    ck('紅向-3 「漏 await 的裸呼叫」被抓到，框架判有效', len(b3) == 1 and v3.counted, '實得 %d 筆 %s' % (len(b3), v3.state))


def main():
    argv = sys.argv[1:]
    print('=' * 96)
    print('S2 靜態守衛：await AtlasDialog 的外層函式必須是 async')
    print('=' * 96)

    if '--selftest' in argv:
        selftest()
    else:
        pages = sorted(f for f in os.listdir(ROOT)
                       if f.endswith('.html'))
        total_await, checked_pages = 0, 0
        all_missing, all_bare = [], []
        for f in pages:
            p = os.path.join(ROOT, f)
            with open(p, 'r', encoding='utf-8') as fh:
                text = fh.read()
            if 'AtlasDialog' not in text:
                continue
            checked_pages += 1
            n_await = len(AWAIT_DLG.findall(text))
            total_await += n_await
            missing, bare = scan_text(text)
            all_missing += [(f,) + t for t in missing]
            all_bare += [(f,) + t for t in bare]

        ck('T-1 有頁面真的在用元件（否則本檔什麼都沒檢查）',
           checked_pages >= 14 and total_await >= 48,
           '實得 %d 頁／%d 處 await AtlasDialog' % (checked_pages, total_await))
        ck('T-2 ★★沒有任何「await AtlasDialog 但外層不是 async」',
           not all_missing,
           '實得 %d 筆：%s' % (len(all_missing), all_missing[:5]))
        ck('T-3 ★沒有任何「漏 await 的裸呼叫」（回 Promise，if 判斷永遠成立）',
           not all_bare,
           '實得 %d 筆：%s' % (len(all_bare), all_bare[:5]))

        # ★載入方式：一律絕對路徑。相對路徑在多段路由下會解到 /admin/atlas_dialog.js，
        #   被登入守門轉址 → 拿到一頁 HTML 當 JS 執行（本輪實得的第三個根因）。
        rel = []
        for f in pages:
            p = os.path.join(ROOT, f)
            with open(p, 'r', encoding='utf-8') as fh:
                text = fh.read()
            for mm in re.finditer(r'<script[^>]+src\s*=\s*["\']([^"\']*atlas_dialog\.js[^"\']*)["\']', text):
                if not mm.group(1).startswith('/'):
                    rel.append((f, mm.group(1)))
        ck('T-4 ★元件一律用絕對路徑載入（相對路徑在多段路由下會拿到 HTML）',
           not rel, '實得相對路徑 %d 處：%s' % (len(rel), rel[:5]))

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('S2 async 靜態守衛： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
