# -*- coding: utf-8 -*-
"""往來工單「逐項三欄」閘 —— 由報改成擋(往來 011 第一節第 24 筆根因;00_中樞必讀 四 第 12 條)。

preflight 第 15 項以前只「報」:每次開工都印,執行端沒逐項看就動手(錯誤帳第 12、14 筆)。
現在每一項動手前先問這支,缺欄就在執行端這一側拒絕:

  python tools/order_gate.py check <NNN 或工單路徑> <標題片段>
      找到那一項:三欄齊 → exit 0「可執行」;缺欄 → exit 1「拒絕執行:哪一則、哪一項、缺哪一欄」
      找不到 / 片段對到不只一項 → exit 2(不得當成可執行)
  python tools/order_gate.py list [<往來資料夾>]
      列出往來資料夾所有工單的執行項,缺欄的逐條印「拒絕執行:…」;有任何一項缺 → exit 1(回報第一行用)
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


# ── 往來 058 第二項:跨工單比對(只加;既有三欄 / 乾跑表 / 已讀 / 中樞自驗判準一字不動)──
# 母體 = 往來資料夾裡已落檔、還沒有成對回報的 NNN_中樞_*.md(含本則)。被 check 的那一項,逐一對別則的每一項比:
#   ① 兩項要改同一個檔 ② 一項要改的檔是另一項三欄(規格節次 / 依據)引的檔 ③ 兩項的規格節次指到同一節
# 命中 ⇒ 兩則之中要有一則有一行同時寫到對方編號與「取代」或「排在 / 排到 … 之後 / 之前」;都沒有 ⇒ exit 1。
X_FILE = re.compile(r'([^\s`\\/「」()(),、:;*|〈〉<>]+?\.(?:md|py|csv|txt|json|bat|html|js|xlsx))')
X_MOD = re.compile(r'改|加|寫進|寫入|刪|搬|移|擴|標|重產|append|覆寫')
X_NEG = re.compile(r'不得|不准|禁止|不改|不動|不碰|不刪|不必|不另|沒有')
X_COLS = re.compile(r'^\s*(?:[-*]\s*|\|\s*)\**(?:模組|規格節次|依據 Jim 哪一句)\**')


def unreplied(ch):
    names = os.listdir(ch)
    out = []
    for n in sorted(names):
        m = re.match(r'(\d{3})_中樞_.*\.md$', n)
        if m and not any(x.startswith('%s_執行端_回報_' % m.group(1)) for x in names):
            out.append(os.path.join(ch, n))
    return out


def spec_sections(spec):
    """規格節次欄 → 節的集合。以 ;;、, 切段;只寫節號沒寫檔的段,接前一段的檔(例「`_協定.md` 四、五」= 四 / 五 兩節)。"""
    out, last = set(), ''
    for seg in re.split(r'[;;、,,]', spec or ''):
        s = re.sub(r'[`\s·*]', '', seg)
        if not s:
            continue
        f = X_FILE.search(seg)
        if f:
            last = f.group(1)
        elif P.INDEX_NO.search(seg):
            pass
        elif last:
            s = last + s
        else:
            continue
        out.add(s)
    return out


def item_profile(text, title):
    """(要改的檔, 三欄引的檔, 規格節次的節)"""
    sec = item_section(text, title) or ''
    spec = P.col_value(sec, '規格節次') or ''
    basis = P.col_value(sec, '依據 Jim 哪一句') or ''
    cited = set(X_FILE.findall(spec + ' ' + basis))
    bare = strip_fences(sec)
    s, e = MARK_S.search(bare), MARK_E.search(bare)
    if s and e and e.start() > s.end():
        bare = bare[:s.start()] + bare[e.end():]
    mod, red = set(), False
    for ln in bare.split('\n'):
        if re.match(r'\s*#{2,6}\s', ln):
            red = '紅向' in ln                 # 紅向段寫的是測試動作(例「正常的 python tools\x.py」),不是要改的檔
            continue
        if red or X_COLS.match(ln) or not X_MOD.search(ln) or X_NEG.search(ln):
            continue
        mod.update(X_FILE.findall(ln))
    for f, g in X_IMPLIED.items():
        if f in mod:
            mod.add(g)
    if text.lstrip().startswith('已讀'):
        cited |= set(X_READ_LINE)
    return mod, cited, spec_sections(spec)


# 每則第一行「已讀:中樞必讀 … / 索引一頁 …」等於把這兩檔引為依據(往來 033 第四項已讀閘);
# 改 00_索引.md 就要重產 00_索引_一頁.md(該檔檔頭:「索引更新就重產」)⇒ 算一起改。
X_READ_LINE = ('00_中樞必讀.md', '00_索引_一頁.md')
X_IMPLIED = {'00_索引.md': '00_索引_一頁.md'}


def resolves(text, nnn):
    """text 裡有沒有一行同時寫到 nnn 與順序 / 取代:取代、排在 / 排到 … 之後 / 之前、或「→」順序鏈(各則「順序」節的寫法)。"""
    for ln in text.split('\n'):
        if re.search(r'(?<!\d)%s(?!\d)' % nnn, ln) and ('取代' in ln or '→' in ln
                                                       or (re.search(r'排[在到]', ln) and re.search(r'之後|之前', ln))):
            return True
    return False


def cross_conflicts(path, title, ch):
    """回 [(對方檔名, 對方項, 撞在哪)] —— 只列沒有取代 / 順序句的。"""
    me = P.read(path)
    n0 = '%03d' % order_no(path)
    mod, cited, secs = item_profile(me, title)
    out = []
    for q in unreplied(ch):
        if os.path.abspath(q) == os.path.abspath(path):
            continue
        other = P.read(q)
        n1 = '%03d' % order_no(q)
        if resolves(me, n1) or resolves(other, n0):
            continue
        for t, _m in P.order_items(other):
            om, oc, osx = item_profile(other, t)
            hit = (['兩項都改 %s' % f for f in sorted(mod & om)] + ['本項改 %s、對方三欄引它' % f for f in sorted(mod & oc)]
                   + ['對方改 %s、本項三欄引它' % f for f in sorted(om & cited)] + ['規格節次同一節 %s' % x for x in sorted(secs & osx)])
            if hit:
                out.append((os.path.basename(q), t, hit))
    return out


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
    if order_no(p) is not None and os.path.isdir(ch):  # 往來 058 第二項:跨工單比對
        cc = cross_conflicts(p, t, ch)
        if cc:
            for q, qt, hit in cc:
                print('拒絕執行:跨工單衝突 —— %s〈%s〉× %s〈%s〉撞在:%s;兩則都沒有「取代〈哪一則〉第幾項」或「排在〈哪一則〉第幾項之後」那一句'
                      % (os.path.basename(p), t, q, qt, ';'.join(hit)))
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
    if argv and argv[0] == 'list':
        return list_all(argv[1] if len(argv) > 1 else CH_DEFAULT)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
