# -*- coding: utf-8 -*-
r"""F-074／F-075 守衛：兩條「現行沒有缺陷」的裁定，轉成機械守衛（防再犯）。

★為什麼是守衛而不是修復：
  2026-08-04 本輪對兩條都做了實查，結論都是**現行沒有缺陷**（實得寫在 F-074／F-075 條目內）。
  沒有缺陷 ≠ 不會發生 —— 這兩件事都是「哪天有人順手加一行就污染地基」的形態，
  而「現在沒有」這個事實**沒有任何測試在守**。本檔把它釘成不變式。

**F-074 機器數量拆成兩個不同的東西，不得混用**
  ① IE 表側「本道工序使用機台數」＝ `machine_qty`，**固有屬性**，留在 IE 表。
  ② 滿載率分母用的「當月開幾台」＝ **月度手填參數**，屬勾選表／月度參數側。
  守衛：`get_allocation_demand()`（需求人數／移出人數／滿載率那一支）
        **不得出現 `machine_qty`**；反向，`machine_qty` **必須仍在 IE 側**
        （只是把它刪掉也會讓「沒有混用」成立 —— 那是另一種壞法，一併釘住）。

**F-075 IE 列表頁三欄 ＝ IE 表實際人數加總，不得減移出**
  守衛：`zone_rollup()` 與 `list_ie_models()` **不得出現任何移出扣減語彙**
        （`allocation_item`／`is_checked`／`theory_mp`／`moved`／`transfer`）。
  減完移出的 MP **只出現在編制表側**（F-052）；移出是月度資料（F-062）。

★做法用 **AST 逐函式取原始碼片段**，不是整檔 grep ——
  整檔 grep 會被「別的函式提到這個字」騙成紅，也會被「本函式呼叫別人去讀」騙成綠。
  故：函式體內文字掃 ＋ **呼叫鏈一層展開**（本函式呼叫到的自家函式也一起掃）。
"""
import ast
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PY = os.path.join(FB, 'database.py')
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


SRC = io.open(DB_PY, encoding='utf-8').read()
TREE = ast.parse(SRC)
LINES = SRC.splitlines()
FUNCS = {n.name: n for n in ast.walk(TREE) if isinstance(n, ast.FunctionDef)}


def body_src(fname):
    """該函式的原始碼片段（含 docstring）。找不到 → None（呼叫端要判紅，不可當成綠）。"""
    n = FUNCS.get(fname)
    if n is None:
        return None
    return '\n'.join(LINES[n.lineno - 1:n.end_lineno])


def callees(fname):
    """本函式直接呼叫到的**自家**函式名（一層）。"""
    n = FUNCS.get(fname)
    if n is None:
        return []
    out = set()
    for x in ast.walk(n):
        if isinstance(x, ast.Call):
            f = x.func
            name = getattr(f, 'id', None) or getattr(f, 'attr', None)
            if name and name in FUNCS and name != fname:
                out.add(name)
    return sorted(out)


def scan(fname, words):
    """回傳 (是否找得到函式, 命中清單)。命中格式：函式名:行號:該行原文。"""
    if fname not in FUNCS:
        return False, []
    targets = [fname] + callees(fname)
    hits = []
    for t in targets:
        n = FUNCS[t]
        for i in range(n.lineno - 1, n.end_lineno):
            ln = LINES[i]
            code = ln.split('#', 1)[0]          # 註解不算命中（註解裡提到是說明，不是行為）
            for w in words:
                if w in code:
                    hits.append('%s:%d:%s' % (t, i + 1, ln.strip()[:90]))
                    break
    return True, hits


def main():
    print('=' * 96)
    print('F-074／F-075 守衛（AST 逐函式 ＋ 呼叫鏈一層）')
    print('=' * 96)

    # ── F-074 ────────────────────────────────────────────────────────────
    print('\n-- F-074 機器數量不得混用：滿載率側不得讀 machine_qty --')
    found, hits = scan('get_allocation_demand', ('machine_qty',))
    ck('F-074-a 前提自證：找得到 get_allocation_demand（找不到＝守衛在空掃）', found,
       '函式%s存在' % ('' if found else '**不**'))
    ck('F-074-b ★滿載率/需求人數那一支不得出現 machine_qty（含呼叫鏈一層）',
       found and not hits,
       ('命中 %d 處：%s' % (len(hits), '；'.join(hits[:4]))) if hits
       else '掃過 %s，零命中' % ('＋'.join(['get_allocation_demand'] + callees('get_allocation_demand'))))
    # 反向：machine_qty 必須仍在 IE 側（把它刪光也會讓上面那條成立，那是另一種壞法）
    ie_side = [i + 1 for i, ln in enumerate(LINES)
               if 'machine_qty' in ln.split('#', 1)[0]]
    ck('F-074-c ★反向：machine_qty **仍在** IE 側（不是被刪光才「沒有混用」）',
       len(ie_side) >= 2, 'database.py 命中行 %s' % ie_side)

    # ── F-075 ────────────────────────────────────────────────────────────
    print('\n-- F-075 IE 列表頁三欄不得減移出 --')
    MOVE_WORDS = ('allocation_item', 'is_checked', 'theory_mp', 'moved', 'transfer')
    for fn in ('zone_rollup', 'list_ie_models'):
        found, hits = scan(fn, MOVE_WORDS)
        ck('F-075-a[%s] 前提自證：找得到該函式' % fn, found,
           '函式%s存在' % ('' if found else '**不**'))
        ck('F-075-b[%s] ★不得出現移出扣減語彙 %s（含呼叫鏈一層）'
           % (fn, '/'.join(MOVE_WORDS)),
           found and not hits,
           ('命中 %d 處：%s' % (len(hits), '；'.join(hits[:4]))) if hits
           else '掃過 %s，零命中' % ('＋'.join([fn] + callees(fn))))
    # 反向：移出扣減本來就該存在於編制表側（整個系統都沒有＝功能沒做，也是紅）
    alloc_hits = [i + 1 for i, ln in enumerate(LINES)
                  if 'allocation_item' in ln.split('#', 1)[0]]
    ck('F-075-c ★反向：移出扣減**存在於編制表側**（全系統都沒有＝功能沒做，那是另一種紅）',
       len(alloc_hits) >= 2, 'allocation_item 命中行 %s' % alloc_hits[:8])

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('F-074／F-075 守衛結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
