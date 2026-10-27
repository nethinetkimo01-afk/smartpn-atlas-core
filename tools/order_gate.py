# -*- coding: utf-8 -*-
"""往來工單「逐項三欄」閘 —— 由報改成擋(往來 011 第一節第 24 筆根因;00_中樞必讀 四 第 12 條)。

preflight 第 15 項以前只「報」:每次開工都印,執行端沒逐項看就動手(錯誤帳第 12、14 筆)。
現在每一項動手前先問這支,缺欄就在執行端這一側拒絕:

  python tools/order_gate.py check <NNN 或工單路徑> <標題片段>
      找到那一項:三欄齊 → exit 0「可執行」;缺欄 → exit 1「拒絕執行:哪一則、哪一項、缺哪一欄」
      找不到 / 片段對到不只一項 → exit 2(不得當成可執行)
  python tools/order_gate.py list [<往來資料夾>]
      列出往來資料夾所有工單的執行項,缺欄的逐條印「拒絕執行:…」;有任何一項缺 → exit 1(回報第一行用)
  python tools/order_gate.py claims <NNN> <標題片段>
      往來 060 第一項動工前重量:列出該項每一筆「實得:」;「<路徑> 是 N b」由本支量,不同 / 量不了 ⇒ exit 1(停手)
  python tools/order_gate.py hubself <工單或回報路徑>
      只判「## 中樞自驗」段(preflight 第 22 項同一支 hubself_problem;不看編號;回報檔一律過)→ 過 exit 0 / 不過 exit 1

判法與 preflight 第 15 項是同一支 `preflight.order_items()`(單一表述,不另寫一套)。
門鈴派出去的 claude 的指示裡也要求每一項先跑 check(tools/doorbell.py PROMPT)。
"""
import glob
import re
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import preflight as P            # noqa: E402

CH_DEFAULT = os.path.join(os.environ.get('DOORBELL_DC') or r'D:\smartpn-datacenter\DC', '2_指令', P.CHANNEL)   # 門鈴沙盒驗收指到沙盒 DC(往來 017)


def resolve(order, ch):
    if os.path.isfile(order):
        return order
    hits = sorted(glob.glob(os.path.join(ch, '%s_中樞_*.md' % order)))
    return hits[0] if len(hits) == 1 else None


def reject_line(fname, title, miss):
    return '拒絕執行:%s〈%s〉缺 %s' % (fname, title, '/'.join(miss))


# ── 往來 034 第一項:判準乾跑閘(標記法;_協定.md 四-2)────────────────────────────────
#   改判準 / 門檻 / 排序 / 封閉清單的項,該項標題底下(到下一個同級或更高級標題為止)要有
#   <!-- 乾跑表:<編號> 開始 --> … <!-- 乾跑表:<編號> 結束 -->,中間至少一列以 | 起頭的表格。
#   ★``` 程式碼區塊裡的一律不算(抄錄條文不構成乾跑表);判準不比對表頭文字,錨是那一對標記。
#   ★判斷「是不是改判準」:``` 外出現 判準 / 門檻 / 排序 / 封閉清單 任一 ⇒ 是;有沒有改動語判不出來的一律當成是(034 第一項第 3 點)。
#   ★生效時點:編號 034 起(034 第一項第 4 點「不是例外清單」);`dryrun` 子命令不看編號,紅向 RG-9 用。
DRY_FROM = 34
DRY_KW = re.compile(r'判準|門檻|排序|封閉清單')
# 標記必須單獨佔一行(真的 HTML 註解);寫在行內程式碼裡講到它(例 034 第一項第 3 點)不算
MARK_S = re.compile(r'(?m)^[ \t]*<!--\s*乾跑表[::]\s*\S+?\s*開始\s*-->[ \t]*$')
MARK_E = re.compile(r'(?m)^[ \t]*<!--\s*乾跑表[::]\s*\S+?\s*結束\s*-->[ \t]*$')


def item_section(text, title):
    """該項標題之後到下一個同級或更高級標題之前的全文(含子標題)。找不到 → None。"""
    hs = [(m.start(), len(m.group(1)), m.group(2), m.end()) for m in P.ITEM_HEAD.finditer(text)]
    for i, (pos, lv, t, end) in enumerate(hs):
        if t == title:
            stop = next((h[0] for h in hs[i + 1:] if h[1] <= lv), len(text))
            return text[end:stop]
    return None


def strip_fences(sec):
    """拿掉 ``` 程式碼區塊:只有【整行以 ``` 開頭】才是區塊的開 / 關(Markdown 規則);行內寫到 ``` 不算。
    沒關上的區塊一路算到段尾(寧可多拿掉,不讓抄錄條文漏進來當成乾跑表)。"""
    out, inside = [], False
    for ln in sec.split('\n'):
        if ln.lstrip().startswith('```'):
            inside = not inside
            continue
        if not inside:
            out.append(ln)
    return '\n'.join(out)


def dryrun_problem(text, title):
    """回 None(不需要或有乾跑表)或缺什麼的一句話。"""
    sec = item_section(text, title)
    if sec is None:
        return '找不到該項的段落'
    bare = strip_fences(sec)
    if not (DRY_KW.search(title) or DRY_KW.search(bare)):
        return None
    s = MARK_S.search(bare)
    if not s:
        return '缺 判準乾跑表(該項底下沒有「乾跑表 開始」標記;``` 內的不算)'
    e = MARK_E.search(bare, s.end())
    if not e:
        return '缺 判準乾跑表(有「開始」沒有「結束」標記)'
    if not re.search(r'(?m)^\s*\|', bare[s.end():e.start()]):
        return '缺 判準乾跑表(兩個標記之間沒有表格)'
    return None


def order_no(path):
    m = re.match(r'(\d{3})_', os.path.basename(path))
    return int(m.group(1)) if m else None




def check(order, frag, ch=CH_DEFAULT, force_dry=False):
    p = resolve(order, ch)
    if not p:
        print('找不到工單:%s(往來資料夾 %s)' % (order, ch))
        return 2
    text = P.read(p)
    n0 = order_no(p)
    if n0 is not None and n0 >= P.READ_FROM:          # 往來 033 第四項:已讀閘不過 ⇒ 該則工單整則不得執行
        dc = os.environ.get('ORDER_GATE_DC') or os.environ.get('DOORBELL_DC') or r'D:\smartpn-datacenter\DC'   # 現值永遠讀這一個 DC 的兩個檔
        why = P.readline_problem(p, dc)
        if why:
            print('拒絕執行:%s 已讀閘不過 —— %s' % (os.path.basename(p), why))
            return 1
    if n0 is not None and n0 >= P.HUBSELF_FROM:       # 往來 051 第一項:中樞自驗段不過 ⇒ 該則工單整則不得執行(比照三欄缺)
        why = P.hubself_problem(p)
        if why:
            print('拒絕執行:%s 中樞自驗閘不過 —— %s' % (os.path.basename(p), why))
            return 1
    items =[(t, m) for t, m in P.order_items(text) if frag in t]
    if not items:
        print('找不到這一項:%s 裡沒有標題含「%s」的執行項 → 不得當成可執行' % (os.path.basename(p), frag))
        return 2
    if len(items) > 1:
        print('「%s」對到 %d 項:%s → 請給更精確的片段' % (frag, len(items), [t for t, _ in items]))
        return 2
    t, miss = items[0]
    if miss:
        print(reject_line(os.path.basename(p), t, miss))
        return 1
    if order_no(p) is not None and order_no(p) >= P.PROV_FROM:   # 往來 060 第一項:preflight 第 23 項同一支
        pp = P.prov_problems(text, t)
        if pp:
            for i, what, s in pp:
                print('拒絕執行:%s〈%s〉項內第 %d 行 %s 沒有出處(實得: / 推導:…沒驗過 / 【未量】 / 【要先查】):%s'
                      % (os.path.basename(p), t, i, what, s))
            return 1
    n = order_no(p)
    if force_dry or (n is not None and n >= DRY_FROM):
        why = dryrun_problem(text, t)
        if why:
            print('拒絕執行:%s〈%s〉%s' % (os.path.basename(p), t, why))
            return 1
        print('可執行:%s〈%s〉三欄齊;判準乾跑閘過' % (os.path.basename(p), t))
        return 0
    print('可執行:%s〈%s〉三欄齊' % (os.path.basename(p), t))
    return 0


CLAIM_SIZE = re.compile(r'`?((?:[A-Za-z]:\\|DC\\)[^`\s「」]+?)`?\s*(?:是|為|=)\s*([\d,]+)\s*(?:b|B|位元組|bytes?)(?![A-Za-z])')


def claims(order, frag, ch=CH_DEFAULT, dc=None):
    """往來 060 第一項「執行端動工前重量」:列出該項每一筆「實得:」。
    「<路徑> 是 N b」這一型由本支直接量本機檔案大小;其餘印出來由執行端照它寫的方法重量。
    量到不同 / 量不了 ⇒ exit 1(執行端停手,寫進回報與待中樞裁,取下一項);全部相同或沒有可自動量的 ⇒ exit 0。"""
    p = resolve(order, ch)
    if not p:
        print('找不到工單:%s' % order)
        return 2
    text = P.read(p)
    items = [t for t, _m in P.order_items(text) if frag in t]
    if len(items) != 1:
        print('「%s」對到 %d 項 → 不得當成可執行' % (frag, len(items)))
        return 2
    dc = dc or os.environ.get('ORDER_GATE_DC') or r'D:\smartpn-datacenter\DC'
    bad = 0
    for i, ln in enumerate((P.item_text(text, items[0]) or '').split('\n'), 1):
        if not re.search(r'實得\s*[::]', ln):
            continue
        m = CLAIM_SIZE.search(ln)
        if not m:
            print('要人工重量:項內第 %d 行:%s' % (i, ln.strip()[:120]))
            continue
        path = m.group(1)
        if path.startswith('DC\\'):
            path = os.path.join(dc, path[3:])
        want = int(m.group(2).replace(',', ''))
        if not os.path.isfile(path):
            bad += 1
            print('停手:項內第 %d 行 工單寫 %s 是 %d b / 量不了(檔不存在)/ 量法:os.path.getsize' % (i, m.group(1), want))
            continue
        got = os.path.getsize(path)
        if got != want:
            bad += 1
            print('停手:項內第 %d 行 工單寫 %s 是 %d b / 實際量到 %d b / 量法:os.path.getsize(%s)' % (i, m.group(1), want, got, path))
        else:
            print('相同:項內第 %d 行 %s %d b' % (i, m.group(1), got))
    return 1 if bad else 0


def list_all(ch=CH_DEFAULT):
    bad = 0
    for p in sorted(glob.glob(os.path.join(ch, '[0-9][0-9][0-9]_中樞_*.md'))):
        for t, miss in P.order_items(P.read(p)):
            if miss:
                bad += 1
                print(reject_line(os.path.basename(p), t, miss))
    print('缺欄 %d 項' % bad)
    return 1 if bad else 0


def main(argv):
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if len(argv) >= 3 and argv[0] == 'check':
        return check(argv[1], argv[2], argv[3] if len(argv) > 3 else CH_DEFAULT)
    if len(argv) >= 3 and argv[0] == 'dryrun':          # 不看編號,一律套判準乾跑閘(往來 034 紅向 RG-9 用)
        return check(argv[1], argv[2], argv[3] if len(argv) > 3 else CH_DEFAULT, force_dry=True)
    if len(argv) >= 2 and argv[0] == 'hubself':         # 不看編號,只判一個檔的「## 中樞自驗」段(往來 051 紅向用;回報檔一律過)
        why = P.hubself_problem(argv[1])
        print(('中樞自驗閘不過:%s —— %s' % (os.path.basename(argv[1]), why)) if why else ('中樞自驗閘過:%s' % os.path.basename(argv[1])))
        return 1 if why else 0
    if len(argv) >= 3 and argv[0] == 'claims':          # 往來 060 第一項:動工前重量
        return claims(argv[1], argv[2], argv[3] if len(argv) > 3 else CH_DEFAULT)
    if argv and argv[0] == 'list':
        return list_all(argv[1] if len(argv) > 1 else CH_DEFAULT)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
