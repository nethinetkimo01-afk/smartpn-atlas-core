# -*- coding: utf-8 -*-
"""往來 038 第六項(第 3~6 點)+ 039 第一、二項:六個月清單 —— 明細九欄 + 一頁摘要,一律由本程式產,人不手改。

用法:python tools/inv_six_months.py [--dc <DC>] [--out-detail <明細.md>] [--out-summary <總表.md>]
  預設:明細 = DC\\5_產出\\038_六個月清單\\明細.md;摘要 = DC\\00_六個月總表.md(039 第一項第 1、3 點指定的路徑)
  每跑一次在 DC\\3_過程\\六個月清單_重跑.jsonl append 一筆(各數字 + 明細內容 sha256),重跑兩次比這一筆(039 第二項)。

母體(038 第六項第 3 點,逐個掃,不抽樣):
  C   3_過程\\08_CHANGE_LOG.md + 3_過程\\封存\\08_CHANGE_LOG_*.md 的「## C-N」(同號重複只算第一次出現,另計重複數;1~最大號缺的號列出)
  V3  1_規格\\M1_IE\\10_SPEC_合併版_草稿_v3.md 規則類「## 條號:」(狀態 未實作 / 狀態待查 / 矛盾待裁;已移除不列,另計)
  M2  1_規格\\M2_編制表\\M2_編制表_合併規格.md「## 條號:」
  G   3_過程\\07_GAP.md「## G-N」
  裁  5_產出\\待中樞裁_20261017起.md 表格「| N |」列(有「N-裁」列 = 已裁)
  檢  3_過程\\檢查點帳.md 表格「| N |」列
  丙  5_產出\\制度合併_丙堆147條分組_20261017.md「### 丙-N」
  產  5_產出\\ 底下全部 .md 結果檔(不含 `payload\\` 與 `更新包\\…\\tree\\` 底下 —— 那是安裝包裡打包的程式樹副本,不是結果檔;不含本程式自己的輸出)
  PF  preflight 第 1、13、15 項逐處清單(039 第一項第 4 點;用 preflight 自己的判法,只把「例 [:3]」改成全列)

九欄(039 第一項第 1 點)與判法(機械,跑前寫死):
  3 依據 Jim 哪一句:該筆內文找「Jim … <日期> …「<逐字>」」;逐字在 2_指令\\ 或 4_參考\\_ARCHIVE\\(.md / .txt,不進 *.git)
    找得到原句(逐字子字串;只容許空白與換行不同)⇒ 填「Jim 日期「…」— 檔:行」;找不到 ⇒ 空白
  4 規格節次:反引號裡的索引一頁條號(一頁查得到)或 §條號(v3 / M2 查得到「## 條號:… §X」)⇒ 填條號 + 位置;都沒有 ⇒ 空白
    (V3 / M2 那一列本身就是規格條文 ⇒ 填它自己的檔與行)
  5 哪一則指令:「往來 NNN 第X項」且往來資料夾有 NNN_中樞_ 檔;或 2_指令\\ 底下存在的工單檔名 ⇒ 填;沒有 ⇒ 空白
  6 誰執行:C / G / 檢 / 產 = 執行端;V3 / M2 / 裁 / PF = 中樞;丙 = Jim
  7 系統哪一行:C 列 = 自己的號(正文非空才算);其餘列 = 內文提到、且 CHANGE_LOG 查得到正文非空的 C 號;沒有 ⇒ 空白
  8 狀態(038 第六項第 2 點):已驗 = 有存在的結果檔且結果檔裡有「翻紅」與數字;未做 = v3 / M2 未實作、G 還開著;
    待裁 = 待裁清單沒裁的、丙堆、v3 矛盾待裁;其餘(含判不出來的)一律 做了未驗
  9 鏈斷在哪(六選一,由上而下取第一個):缺Jim逐字 > 缺規格節次 > 缺指令 > 缺C號(第 7 欄空白且狀態不是未做)>
    引用對不上(內文點名了 2_指令\\ 的某檔、逐字卻不在那一檔)> 完整
★ 讀不動的檔指名印出並 exit 2(不得 errors='replace' 安靜吞掉)。
"""
import hashlib
import inspect
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ARGS = sys.argv[1:]


def arg(k, d):
    return ARGS[ARGS.index(k) + 1] if k in ARGS else d


DC = arg('--dc', r'D:\smartpn-datacenter\DC')
OUT_D = arg('--out-detail', os.path.join(DC, '5_產出', '038_六個月清單', '明細.md'))
OUT_S = arg('--out-summary', os.path.join(DC, '00_六個月總表.md'))
RERUN = os.path.join(DC, '3_過程', '六個月清單_重跑.jsonl')
UNREADABLE = []


def read(path):
    try:
        with open(path, 'rb') as f:
            b = f.read()
    except OSError as e:
        UNREADABLE.append('%s(%s)' % (path, e.__class__.__name__))
        return ''
    try:
        return b.decode('utf-8-sig')
    except UnicodeDecodeError as e:
        UNREADABLE.append('%s(不是 UTF-8:%s)' % (path, e))
        return ''


def rel(path):
    return os.path.relpath(path, DC)


def oneline(s, n=40):
    s = re.sub(r'[`*★☆]+', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s[:n]


# ---------- 判法用的索引 ----------

def build_corpus():
    """2_指令\\ 與 4_參考\\_ARCHIVE\\ 底下的 .md / .txt(不進 *.git)→ [(相對路徑, 行串列, 去空白全文)]。"""
    out = []
    for top in (os.path.join(DC, '2_指令'), os.path.join(DC, '4_參考', '_ARCHIVE')):
        for dp, dns, fns in os.walk(top):
            dns[:] = sorted(d for d in dns if not d.endswith('.git'))
            for fn in sorted(fns):
                if fn.lower().endswith(('.md', '.txt')):
                    p = os.path.join(dp, fn)
                    t = read(p)
                    out.append((rel(p), t.split('\n'), re.sub(r'\s+', '', t)))
    return out


def find_quote(corpus, q, only=None):
    """逐字找;只容許空白 / 換行不同。回 '檔:行' 或 None。only = 只在這一檔找。"""
    qn = re.sub(r'\s+', '', q)
    if len(qn) < 4:
        return None
    for path, lines, flat in corpus:
        if only and os.path.basename(path) != only:
            continue
        if qn in flat:
            for i, ln in enumerate(lines, 1):
                if qn[:12] in re.sub(r'\s+', '', ln):
                    return '%s:%d' % (path, i)
            return '%s:?' % path
    return None


JIM_Q = re.compile(r'Jim[^「」\n]{0,40}?(\d{4}-\d{2}-\d{2})[^「」\n]{0,40}?「([^「」\n]{4,300})」')
ORDER_REF = re.compile(r'往來\s*(\d{3})\s*第\s*([一二三四五六七八九十百\d]+)\s*項')
ORDER_FILE = re.compile(r'((?:工單_|夜間工單_|01_IN_|\d{3}_中樞_)[^\s`|()（）「」,;]+?\.md)')
TICK = re.compile(r'`([^`\n]{1,60})`')
IDX_NO = re.compile(r'^(\d+-(?:[A-Z]-)?\d{2})$')
SEC_NO = re.compile(r'§\s*([0-9A-Za-z\u4e00-\u9fff][0-9A-Za-z\-\u4e00-\u9fff]*)')
C_REF = re.compile(r'(?<![A-Za-z0-9])C-?(\d{1,4})(?![\d])')
RESULT_REF = re.compile(r'(5_產出[\\/][^`\s|)）「」,;]+?\.md)')


def chain(row):
    """第 9 欄:由上而下取第一個。"""
    if not row['jim']:
        return '缺Jim逐字'
    if not row['spec']:
        return '缺規格節次'
    if not row['order']:
        return '缺指令'
    if not row['sys'] and row['state'] != '未做':
        return '缺C號'
    if row.get('mismatch'):
        return '引用對不上'
    return '完整'


class Ctx:
    def __init__(self):
        self.corpus = build_corpus()
        self.idx = self._idx()
        self.channel = set()
        ch = os.path.join(DC, '2_指令', '00_中樞與執行端往來')
        for fn in os.listdir(ch):
            m = re.match(r'^(\d{3})_中樞_', fn)
            if m:
                self.channel.add(m.group(1))
        self.order_files = set()
        for dp, dns, fns in os.walk(os.path.join(DC, '2_指令')):
            self.order_files.update(fns)
        self.q_seen = 0           # 內文寫了「Jim … 日期 …「逐字」」的筆數(診斷用:分清沒寫逐字 / 寫了但找不到原始檔)
        self.cbody = {}           # C 號 → 正文字數(建 C 列時填)
        self.secs = {}            # §條號 → '檔:行'

    def _idx(self):
        t = read(os.path.join(DC, '1_規格', '00_索引_一頁.md'))
        return set(re.findall(r'(?m)^\|\s*(\d+-(?:[A-Z]-)?\d{2})\s*\|', t))

    def jim(self, text):
        """回 (第 3 欄字串或 '', mismatch?)。"""
        m = JIM_Q.search(text)
        if not m:
            return '', False
        date, q = m.group(1), m.group(2)
        self.q_seen += 1
        named = [f for f in ORDER_FILE.findall(text) if f in self.order_files]
        if named:
            hit = find_quote(self.corpus, q, only=named[0])
            if hit:
                return 'Jim %s「%s」— %s' % (date, oneline(q, 30), hit), False
        hit = find_quote(self.corpus, q)
        if hit:
            return 'Jim %s「%s」— %s' % (date, oneline(q, 30), hit), False
        if named:
            return 'Jim %s「%s」— 點名 %s,逐字不在那一檔' % (date, oneline(q, 30), named[0]), True
        return '', False

    def spec(self, text):
        for b in TICK.findall(text):
            b = b.strip()
            if IDX_NO.match(b) and b in self.idx:
                return '`%s`(索引一頁)' % b
        for m in SEC_NO.finditer(text):
            k = m.group(1).rstrip('-')
            if k in self.secs:
                return '§%s(%s)' % (k, self.secs[k])
        return ''

    def order(self, text):
        for m in ORDER_REF.finditer(text):
            if m.group(1) in self.channel:
                return '往來 %s 第%s項' % (m.group(1), m.group(2))
        for f in ORDER_FILE.findall(text):
            if f in self.order_files:
                return f
        return ''

    def sysline(self, text):
        for m in C_REF.finditer(text):
            n = int(m.group(1))
            if self.cbody.get(n):
                return 'C-%d' % n
        return ''

    def results(self, text):
        out = []
        for r in RESULT_REF.findall(text):
            p = os.path.join(DC, r.replace('/', '\\'))
            if os.path.isfile(p):
                out.append(p)
        return out

    def verified(self, paths):
        for p in paths:
            t = read(p)
            if '翻紅' in t and re.search(r'\d', t):
                return True
        return False


def mk(src, no, what, ctx, text, who, state, jim=None, spec=None, order=None, sysl=None):
    j, mis = (jim, False) if jim is not None else ctx.jim(text)
    row = {'src': src, 'no': no, 'what': oneline(what), 'jim': j,
           'spec': spec if spec is not None else ctx.spec(text),
           'order': order if order is not None else ctx.order(text),
           'who': who, 'sys': sysl if sysl is not None else ctx.sysline(text), 'state': state, 'mismatch': mis}
    row['chain'] = chain(row)
    return row


def split_sections(text, pat):
    """回 [(標題列號, 標題, 內文)];pat 是標題的 regex(行首)。"""
    lines = text.split('\n')
    heads = [i for i, ln in enumerate(lines) if re.match(pat, ln)]
    out = []
    for k, i in enumerate(heads):
        j = heads[k + 1] if k + 1 < len(heads) else len(lines)
        # 內文到下一個同級以上標題為止
        end = j
        for t in range(i + 1, j):
            if re.match(r'^#{1,2} ', lines[t]):
                end = t
                break
        out.append((i + 1, lines[i], '\n'.join(lines[i + 1:end])))
    return out


# ---------- 各來源 ----------

def src_c(ctx, stat):
    files = [os.path.join(DC, '3_過程', '08_CHANGE_LOG.md')]
    arch = os.path.join(DC, '3_過程', '封存')
    files += [os.path.join(arch, f) for f in sorted(os.listdir(arch)) if f.startswith('08_CHANGE_LOG') and f.endswith('.md')]
    seen, dup, rows = {}, 0, []
    raw = []
    for f in files:
        t = read(f)
        n = 0
        for ln, head, body in split_sections(t, r'^## C-\d+'):
            num = int(re.match(r'^## C-(\d+)', head).group(1))
            n += 1
            if num in seen:
                dup += 1
                continue
            seen[num] = (f, ln)
            raw.append((num, f, ln, head, body))
        stat['C 讀到(%s)' % rel(f)] = n
    for num, f, ln, head, body in raw:
        ctx.cbody[num] = len(body.strip())
    for num, f, ln, head, body in sorted(raw):
        parts = head.split('·')
        what = parts[-1] if len(parts) >= 3 else head
        res = ctx.results(body)
        state = '已驗' if ctx.verified(res) else '做了未驗'
        text = head + '\n' + body
        rows.append(mk('C', 'C-%d' % num, what, ctx, text, '執行端', state,
                       sysl=('C-%d(正文 %d 字)' % (num, ctx.cbody[num])) if ctx.cbody[num] else ''))
    mx = max(seen) if seen else 0
    missing = [n for n in range(1, mx + 1) if n not in seen]
    stat['C 不重複'] = len(seen)
    stat['C 同號重複(只算第一次)'] = dup
    stat['C 1~%d 缺號數' % mx] = len(missing)
    stat['_C缺號'] = missing
    return rows


def spec_rows(ctx, path, src, stat):
    t = read(path)
    rows, removed = [], 0
    secs = split_sections(t, r'^## 條號:')
    for ln, head, body in secs:
        k = head.split(':', 1)[1].strip()
        m = SEC_NO.search(k)
        if m:
            ctx.secs.setdefault(m.group(1).rstrip('-'), '%s 第 %d 行' % (os.path.basename(path), ln))
    for ln, head, body in secs:
        k = head.split(':', 1)[1].strip()
        sm = re.search(r'^- \*\*狀態\*\*:\s*(\S+?)(?:\s|—|$)', body, re.M)
        st = sm.group(1) if sm else ''
        if st.startswith('已移除'):
            removed += 1
            continue
        if not re.search(r'^- \*\*類型\*\*:\s*規則', body, re.M) and src == 'V3':
            continue
        state = '未做' if st.startswith('未實作') else ('待裁' if st.startswith('矛盾待裁') else '做了未驗')
        om = re.search(r'^- \*\*出處\*\*:(.*)$', body, re.M)
        src_line = om.group(1) if om else ''
        jim = ''
        if src_line and '逐字:原文未載' not in src_line:
            jim, mis = ctx.jim(src_line + '\n' + body[:4000])
        else:
            mis = False
        r = mk(src, k, k, ctx, body, '中樞', state, jim=jim,
               spec='%s 第 %d 行' % (os.path.basename(path), ln))
        r['mismatch'] = mis
        r['chain'] = chain(r)
        rows.append(r)
    stat['%s 讀到條號' % src] = len(secs)
    stat['%s 已移除不列' % src] = removed
    return rows


def src_gap(ctx, stat):
    t = read(os.path.join(DC, '3_過程', '07_GAP.md'))
    rows = []
    secs = split_sections(t, r'^## G-\d+')
    for ln, head, body in secs:
        no = re.match(r'^## (G-\d+)', head).group(1)
        closed = bool(re.search(r'已關閉|已結案|結案|✅|已修(好|復|正)|關閉', head + body[:3000]))
        rows.append(mk('G', no, head.split('·', 1)[-1], ctx, head + '\n' + body, '執行端',
                       '做了未驗' if closed else '未做'))
    stat['G 讀到'] = len(secs)
    return rows


def table_items(text):
    out = []
    for ln in text.split('\n'):
        m = re.match(r'^\|\s*([0-9]+(?:-裁)?)\s*\|(.*)\|\s*$', ln)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def src_ruling(ctx, stat):
    t = read(os.path.join(DC, '5_產出', '待中樞裁_20261017起.md'))
    items = table_items(t)
    ruled = set(k[:-2] for k, _ in items if k.endswith('-裁'))
    rows = []
    for k, rest in items:
        if k.endswith('-裁'):
            continue
        rows.append(mk('裁', '待裁 %s' % k, rest.split('|')[1] if '|' in rest else rest, ctx, rest, '中樞',
                       '做了未驗' if k in ruled else '待裁'))
    stat['待裁 讀到'] = len(rows)
    stat['待裁 已裁'] = sum(1 for k, _ in items if k.endswith('-裁'))
    return rows


def src_checkpoint(ctx, stat):
    t = read(os.path.join(DC, '3_過程', '檢查點帳.md'))
    rows = []
    for k, rest in table_items(t):
        cells = [c.strip() for c in rest.split('|')]
        name = cells[1] if len(cells) > 1 else rest
        res = ctx.results(rest.replace('/', '\\'))
        rows.append(mk('檢', '檢查點 %s' % k, name, ctx, rest, '執行端', '已驗' if ctx.verified(res) else '做了未驗'))
    stat['檢查點 讀到'] = len(rows)
    return rows


def src_bing(ctx, stat):
    t = read(os.path.join(DC, '5_產出', '制度合併_丙堆147條分組_20261017.md'))
    rows = []
    secs = split_sections(t, r'^### 丙-\d+')
    for ln, head, body in secs:
        no = re.match(r'^### (丙-\d+)', head).group(1)
        rows.append(mk('丙', no, head.split('·', 1)[-1], ctx, body, 'Jim', '待裁'))
    stat['丙 讀到'] = len(secs)
    return rows


def src_results(ctx, stat):
    root = os.path.join(DC, '5_產出')
    skip_out = os.path.normcase(os.path.abspath(os.path.dirname(OUT_D)))
    rows, skipped = [], 0
    for dp, dns, fns in os.walk(root):
        dns.sort()
        if os.path.normcase(os.path.abspath(dp)).startswith(skip_out):
            continue
        parts = rel(dp).split(os.sep)
        for fn in sorted(fns):
            if not fn.lower().endswith('.md'):
                continue
            if 'payload' in parts or ('更新包' in parts and 'tree' in parts):   # 安裝包裡打包的程式樹副本
                skipped += 1
                continue
            p = os.path.join(dp, fn)
            t = read(p)
            h = re.search(r'^#\s+(.+)$', t, re.M)
            rows.append(mk('產', rel(p), h.group(1) if h else fn, ctx, t[:20000], '執行端',
                           '已驗' if ('翻紅' in t and re.search(r'\d', t)) else '做了未驗'))
    stat['產 讀到 .md'] = len(rows)
    stat['產 payload\\ 與 更新包\\…\\tree\\ 底下不算(安裝包裡的程式樹副本)'] = skipped
    return rows


def src_preflight(ctx, stat):
    import preflight as PF
    rows = []

    def full(fn):
        src = inspect.getsource(fn).replace('bad[:3]', 'bad').replace('bad[:4]', 'bad')
        ns = dict(PF.__dict__)
        exec(compile(src, '<pf>', 'exec'), ns)
        return ns[fn.__name__]
    try:
        ok, msg = full(PF.c1)(DC, None)
        lst = re.findall(r"'([^']+)'", msg)
        for x in lst:
            rows.append(mk('PF', 'PF1 ' + x, x, ctx, '', '中樞', '做了未驗', jim='', spec='', order=x.split('〈')[0]))
        stat['PF 第 1 項'] = len(lst)
        ok, msg = full(PF.c_cite)(DC, None)
        lst = re.findall(r"'([^']+)'", msg.split(':', 1)[1] if ':' in msg else '')
        for x in lst:
            o = x.split(' L')[0]
            rows.append(mk('PF', 'PF13 ' + x[:60], x, ctx, '', '中樞', '做了未驗', jim='', spec='', order=o))
            rows[-1]['mismatch'] = True
            rows[-1]['chain'] = '引用對不上'
        stat['PF 第 13 項'] = len(lst)
        ok, msg = full(PF.c_judge)(DC, None)
        lst = re.findall(r"'([^']+)'", msg.split('處:', 1)[1] if '處:' in msg else '')
        for x in lst:
            o = x.split('〈')[0]
            spec = '' if '規格節次' in x else '(有)'
            rows.append(mk('PF', 'PF15 ' + x[:60], x, ctx, '', '中樞', '做了未驗', jim='', spec=spec, order=o))
        stat['PF 第 15 項'] = len(lst)
    except Exception as e:
        UNREADABLE.append('preflight 第 1 / 13 / 15 項重用失敗:%s: %s' % (type(e).__name__, e))
    return rows


# ---------- 輸出 ----------

LIMITS = ('★「C 號 1,568 筆」不等於 1,568 件任務 —— 一件任務常跨好幾個 C 號。\n'
          '  本表的「件數」是粗的;要精確要逐筆判,量與抽驗那 326 條相當。\n'
          '★本表能說出「有沒有驗」,不能說出「驗的是對的」。\n'
          '  「已驗」只代表當時有實得與紅向紀錄;那一條現在還成不成立,要重跑才知道。')


def cell(s):
    return (s or '').replace('|', '/').replace('\n', ' ')


def main():
    t0 = time.time()
    ctx = Ctx()
    stat = {}
    segs = [('C 號', src_c), ('v3', lambda c, s: spec_rows(c, os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC_合併版_草稿_v3.md'), 'V3', s)),
            ('M2', lambda c, s: spec_rows(c, os.path.join(DC, '1_規格', 'M2_編制表', 'M2_編制表_合併規格.md'), 'M2', s)),
            ('GAP', src_gap), ('待裁', src_ruling), ('檢查點', src_checkpoint), ('丙堆', src_bing),
            ('5_產出 結果檔', src_results), ('preflight 1/13/15', src_preflight)]
    rows = []
    for i, (name, fn) in enumerate(segs, 1):
        print('第 %d 段 / 共 %d 段:%s' % (i, len(segs), name), flush=True)
        rows += fn(ctx, stat)
    if UNREADABLE:                                    # 指名印出、指名寫進摘要第一塊;不安靜吞掉,也不讓一檔擋掉整份
        print('讀不動的檔(指名):')
        for u in UNREADABLE:
            print('  ' + u)
    N = len(rows)
    jim_filled = sum(1 for r in rows if r['jim'] and not r.get('mismatch'))
    stat['診斷:內文寫了「Jim … 日期 …「逐字」」的筆數'] = ctx.q_seen
    stat['診斷:其中在 2_指令 / _ARCHIVE 找到原句(第 3 欄填得出)'] = jim_filled
    by_src = {}
    for r in rows:
        by_src[r['src']] = by_src.get(r['src'], 0) + 1
    st = {k: sum(1 for r in rows if r['state'] == k) for k in ('已驗', '做了未驗', '未做', '待裁')}
    ch = {k: sum(1 for r in rows if r['chain'] == k) for k in ('完整', '缺Jim逐字', '缺規格節次', '缺指令', '缺C號', '引用對不上')}
    assert sum(st.values()) == N and sum(ch.values()) == N, '狀態或鏈斷有第五 / 第七種'
    # 斷點最多的前 10 個來源(檔)
    def src_file(r):
        if r['src'] == 'C':
            return '3_過程\\08_CHANGE_LOG(含封存)'
        if r['src'] in ('V3', 'M2'):
            return {'V3': '1_規格\\M1_IE\\10_SPEC_合併版_草稿_v3.md', 'M2': '1_規格\\M2_編制表\\M2_編制表_合併規格.md'}[r['src']]
        if r['src'] == '產':
            return os.path.dirname(r['no']) or '5_產出'
        if r['src'] == 'PF':
            return r['order'] or 'preflight'
        return {'G': '3_過程\\07_GAP.md', '裁': '5_產出\\待中樞裁_20261017起.md', '檢': '3_過程\\檢查點帳.md',
                '丙': '5_產出\\制度合併_丙堆147條分組_20261017.md'}[r['src']]
    brk = {}
    for r in rows:
        if r['chain'] != '完整':
            k = src_file(r)
            brk.setdefault(k, {}).setdefault(r['chain'], 0)
            brk[k][r['chain']] += 1
    top = sorted(brk.items(), key=lambda kv: (-sum(kv[1].values()), kv[0]))[:10]

    L = ['# 六個月清單 · 明細(由 `tools\\inv_six_months.py` 產,人不手改)', '',
         '> 往來 038 第六項 + 039 第一、二項。九欄判法寫在程式檔頭。第 3、4、5、7 欄空白就是空白。', '',
         '| # | 編號 | 是什麼 | 依據 Jim 哪一句 | 規格節次 | 哪一則指令 | 誰執行 | 系統哪一行 | 狀態 | 鏈斷在哪 |',
         '|---:|---|---|---|---|---|---|---|---|---|']
    for i, r in enumerate(rows, 1):
        L.append('| %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            i, cell(r['no']), cell(r['what']), cell(r['jim']), cell(r['spec']), cell(r['order']), r['who'],
            cell(r['sys']), r['state'], r['chain']))
    detail = '\n'.join(L) + '\n'
    sha = hashlib.sha256(detail.encode('utf-8')).hexdigest()

    S = ['# 00_六個月總表(由 `tools\\inv_six_months.py` 產,人不手改)', '',
         '> 往來 038 第六項 + 039 第一項第 3 點 + 040 第一項第 3 點。明細 `5_產出\\038_六個月清單\\明細.md`(sha256 前 12 碼 `%s`)。' % sha[:12], '',
         '## 一 · 母體:%d 筆' % N, '',
         '| 來源 | 筆數 |', '|---|---:|']
    names = {'C': 'C 號(CHANGE_LOG + 封存)', 'V3': 'v3 規則(未實作 / 狀態待查 / 矛盾待裁)', 'M2': 'M2 合併規格',
             'G': '07_GAP G 號', '裁': '待中樞裁', '檢': '檢查點帳', '丙': '丙堆', '產': '5_產出 結果檔(.md)',
             'PF': 'preflight 第 1 / 13 / 15 項逐處'}
    for k in ('C', 'V3', 'M2', 'G', '裁', '檢', '丙', '產', 'PF'):
        S.append('| %s | %d |' % (names[k], by_src.get(k, 0)))
    S += ['', '讀到的細數:', '']
    for k, v in stat.items():
        if not k.startswith('_'):
            S.append('- %s:%s' % (k, v))
    miss = stat.get('_C缺號', [])
    S.append('- C 缺號(1~最大號裡 CHANGE_LOG 與封存都沒有的):%s' % (('%d 個,前 30 個 %s' % (len(miss), miss[:30])) if miss else '無'))
    S.append('- 讀不動的檔(指名,沒有算進任何一欄的判法):%s' % ('、'.join('`%s`' % u for u in UNREADABLE) if UNREADABLE else '無'))
    S += ['', '## 二 · 狀態:已驗 %d / 做了未驗 %d / 未做 %d / 待裁 %d' % (st['已驗'], st['做了未驗'], st['未做'], st['待裁']), '',
          '## 三 · 追溯鏈:完整 %d 筆' % ch['完整'], '',
          '| 鏈斷在哪 | 筆數 |', '|---|---:|']
    for k in ('缺Jim逐字', '缺規格節次', '缺指令', '缺C號', '引用對不上'):
        S.append('| %s | %d |' % (k, ch[k]))
    S += ['', '- 040 第一項第 3 點:已補回(甲)0 / 已作廢(乙)0 / 交 Jim 裁(丙)0 —— **還沒開始處置**',
          '- ★★未處置 %d 筆 —— 這一格不是 0,本份**不算做完**(040 第一項第 3 點)' % (N - ch['完整']),
          '- 假逐字全量(029 第三項)還沒跑 ⇒ 缺Jim逐字 那一類的「指的是假逐字」那一部分【抽查 3 筆 · 全量未跑】', '',
          '## 四 · 斷點最多的前 10 個來源', '', '| 檔 | 斷幾筆 | 各類 |', '|---|---:|---|']
    for k, v in top:
        S.append('| `%s` | %d | %s |' % (k, sum(v.values()), '、'.join('%s %d' % (a, b) for a, b in sorted(v.items()))))
    S += ['', '## 五 · 兩個限制(038 第六項第 4 點,逐字)', '', '```', LIMITS, '```', '']
    summary = '\n'.join(S)

    os.makedirs(os.path.dirname(OUT_D), exist_ok=True)
    open(OUT_D, 'w', encoding='utf-8', newline='\n').write(detail)
    open(OUT_S, 'w', encoding='utf-8', newline='\n').write(summary)
    rec = {'at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'N': N, 'by_src': by_src, 'state': st, 'chain': ch,
           'detail_sha256': sha, 'secs': round(time.time() - t0, 1)}
    if RERUN:
        with open(RERUN, 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    print(json.dumps(rec, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
