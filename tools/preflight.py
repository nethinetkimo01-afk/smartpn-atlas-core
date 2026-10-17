# -*- coding: utf-8 -*-
"""preflight —— 每次開工第一件事、任何工單開跑前先跑(工單_20261017_制度合併與資料中心整理 第五項 + 第六項 B/C + 第七項 1~3 + 第九項 + 第十五項 8)。
任一項不過 → exit 1,工單退回中樞,執行端不准動手。結果第一行印在每份回報第一行:
    preflight 1~11:過/過/不過(原因)/…

  1 工單每一項(## 第N項)至少引用一個規格檔,且該檔名在 1_規格\\00_索引.md 或 00_索引_逐節.md 查得到
    (只驗到檔名層;節次號碼本身不驗 —— 索引只到檔名與章節標題,逐節號碼對不齊)
  2 00_索引.md 的修改日 ≥ 1_規格\\ 底下任一檔的修改日(索引自己與 _一頁、作廢檔、歷史資料夾不算)
  3 DC 根目錄只有五個主檔;無同名重複(「 (1)」這種 Drive 副本)、無未歸檔的 _作廢
  4 每個模組 1_規格\\Mx\\ 頂層只有一份合併規格(10_SPEC_合併版*,不含作廢)
  5 五個主檔內無 sha256 / commit 號(git 短碼、C-編號)/ exit code / 日期戳(反引號內的路徑是指標,不算)
  6 1_規格\\Mx\\ 頂層不得有「定案_」「修正單_」「規格書修正單_」開頭的檔(不含作廢)
  7 1_規格\\00_索引_一頁.md 與「用 00_索引.md 重產」逐字相同(索引更新就要重產:tools\\index_onepage.py)
  8 3_過程\\中樞判定帳.md 每一筆有 模組 / 節次 / 依據 三欄,且節次指的檔在索引查得到;查不到的筆數點名
  9 今天的 DC 快照(tools\\dc_snapshot.py)跑過,且紅 = 無(讀 3_過程\\dc_snapshot\\<今天>_result.json;第七項 3)
 10 工單裡不得拿「較新/較舊」「有紅向/沒紅向」當取代理由(「」內的引述、帶「不構成/不得/不算/刪掉」的否定句不算;第九項第 11 條)
 11 3_過程\\錯誤帳.md「中樞錯誤」一節每一筆的「擋它的閘」欄非空(第十五項 8)

用法:python tools/preflight.py [--dc D:\\smartpn-datacenter\\DC] [--order 工單.md ...]
  不給 --order:檢查 2_指令\\ 頂層全部 工單_*.md / 夜間工單_*.md。
"""
import argparse
import datetime
import glob
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = ['00_中樞必讀.md', '00_流程_從0到驗收完成.md', '00_中樞工作法.md', '00_任務順序.md', '00_現在狀態.md']
DIRTY = [
    ('sha256', re.compile(r'(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])')),
    ('commit 號', re.compile(r'(?<![0-9A-Za-z])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{7,40}(?![0-9A-Za-z])')),
    ('commit 號', re.compile(r'(?<![A-Za-z])C-\d{3,4}(?!\d)')),
    ('exit code', re.compile(r'(?i)exit\s*(code)?\s*[=:]?\s*\d+|drill_exit\s*=\s*\d|rc\s*=\s*\d+|離開碼\s*[=:]?\s*\d+')),
    ('日期戳', re.compile(r'(?<!\d)20\d{2}[-/.]\d{1,2}[-/.]\d{1,2}(?!\d)|(?<!\d)20\d{2}(0[1-9]|1[0-2])([0-2]\d|3[01])(?!\d)'
                       r'|(?<![\d/])\d{1,2}[/-]\d{1,2}(?![\d/])(?=\s*(晚|早|上午|下午|中午|夜|在|被|起|那|的|之|前|後|Jim|\)|）|,|、|:|:))|(?<!\d)\d{1,2}:\d{2}(?!\d)')),
]
BACKTICK = re.compile(r'`[^`]*`')
SPECFILE = re.compile(r'([^\s`\\/「」()(),、:]+?(?: \(\d+\))?\.(?:md|xlsx|csv))')   # 認得 Drive 副本的「 (1)」檔名
SUPERSEDE_BAD = re.compile(r'(較新|較舊|有紅向|沒紅向|無紅向)')
SUPERSEDE_CTX = re.compile(r'取代|蓋過|蓋掉|為準|勝過|優先')
NEGATION = re.compile(r'不構成|不得|不算|不是|刪掉|不准|禁止|不可')


def read(p):
    with open(p, encoding='utf-8', errors='replace') as f:
        return f.read()


def day(ts):
    return datetime.date.fromtimestamp(ts)


def index_text(dc):
    t = ''
    for n in ('00_索引.md', '00_索引_逐節.md'):
        p = os.path.join(dc, '1_規格', n)
        if os.path.exists(p):
            t += read(p)
    return t


def orders(dc, given):
    if given:
        return given
    d = os.path.join(dc, '2_指令')
    return sorted(glob.glob(os.path.join(d, '工單_*.md')) + glob.glob(os.path.join(d, '夜間工單_*.md')))


def c1(dc, given):
    idx = index_text(dc)
    bad = []
    for o in orders(dc, given):
        secs = re.split(r'(?m)^##\s+', read(o))[1:]
        for s in secs:
            head = s.split('\n', 1)[0].strip()
            if not re.match(r'第\s*\S+\s*項', head):
                continue
            files = set(m.group(1) for m in SPECFILE.finditer(s))
            ok = any(f in idx for f in files)
            if not ok:
                bad.append('%s〈%s〉' % (os.path.basename(o), head[:20]))
    return (not bad), ('%d 項沒有查得到的規格節次,例 %s' % (len(bad), bad[:3]) if bad else '')


def c2(dc):
    idx = os.path.join(dc, '1_規格', '00_索引.md')
    if not os.path.exists(idx):
        return False, '找不到 00_索引.md'
    d0 = day(os.path.getmtime(idx))
    newer = []
    for root, dirs, files in os.walk(os.path.join(dc, '1_規格')):
        dirs[:] = [x for x in dirs if '歷史' not in x and '作廢' not in x]
        for f in files:
            if f.startswith('00_索引') or '作廢' in f:
                continue
            p = os.path.join(root, f)
            if day(os.path.getmtime(p)) > d0:
                newer.append(os.path.relpath(p, dc))
    return (not newer), ('索引 %s 之後還有 %d 個規格檔改過,例 %s' % (d0, len(newer), newer[:3]) if newer else '')


def c3(dc):
    files = sorted(f for f in os.listdir(dc) if os.path.isfile(os.path.join(dc, f)))
    extra = [f for f in files if f not in MAIN]
    missing = [f for f in MAIN if f not in files]
    dup = [f for f in files if re.search(r'\s\(\d+\)\.', f)]
    void = [f for f in files if '作廢' in f]
    why = []
    if extra:
        why.append('多 %d 檔 %s' % (len(extra), extra[:6]))
    if missing:
        why.append('缺 %s' % missing)
    if dup:
        why.append('同名副本 %s' % dup)
    if void:
        why.append('未歸檔作廢 %s' % void)
    return (not why), ';'.join(why)


def modules(dc):
    base = os.path.join(dc, '1_規格')
    return [os.path.join(base, d) for d in sorted(os.listdir(base)) if re.match(r'M\d', d) and os.path.isdir(os.path.join(base, d))]


def c4(dc):
    why = []
    for m in modules(dc):
        merged = [f for f in os.listdir(m) if f.startswith('10_SPEC_合併版') and '作廢' not in f and os.path.isfile(os.path.join(m, f))]
        if len(merged) > 1:
            why.append('%s 有 %d 份 %s' % (os.path.basename(m), len(merged), merged))
    return (not why), ';'.join(why)


def dirty_hits(text):
    hits = []
    for n, ln in enumerate(text.split('\n'), 1):
        bare = BACKTICK.sub('', ln)
        for name, p in DIRTY:
            for m in p.finditer(bare):
                hits.append((n, name, m.group(0)))
    return hits


def c5(dc):
    why = []
    for f in MAIN:
        p = os.path.join(dc, f)
        if not os.path.exists(p):
            continue
        h = dirty_hits(read(p))
        if h:
            why.append('%s %d 處(例 L%d %s「%s」)' % (f, len(h), h[0][0], h[0][1], h[0][2]))
    return (not why), ';'.join(why)


def c6(dc):
    bad = []
    for m in modules(dc):
        for f in os.listdir(m):
            if re.match(r'(定案_|修正單_|規格書修正單_)', f) and '作廢' not in f and os.path.isfile(os.path.join(m, f)):
                bad.append('%s\\%s' % (os.path.basename(m), f))
    return (not bad), ('%d 檔 %s' % (len(bad), bad[:4]) if bad else '')


def c7(dc):
    one = os.path.join(dc, '1_規格', '00_索引_一頁.md')
    if not os.path.exists(one):
        return False, '沒有 00_索引_一頁.md'
    r = subprocess.run([sys.executable, os.path.join(HERE, 'index_onepage.py'), '--dc', dc, '--stdout'],
                       capture_output=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        return False, '產生器失敗:' + r.stderr[-200:]
    return (r.stdout == read(one)), ('' if r.stdout == read(one) else '00_索引.md 改過而一頁版沒重產')


def c8(dc):
    p = os.path.join(dc, '3_過程', '中樞判定帳.md')
    if not os.path.exists(p):
        return False, '沒有 3_過程\\中樞判定帳.md'
    idx = index_text(dc)
    rows = [l for l in read(p).split('\n') if l.startswith('|') and not re.match(r'\|\s*(#|---)', l)]
    bad, n = [], 0
    for l in rows:
        c = [x.strip() for x in l.strip('|').split('|')]
        if len(c) < 5:
            bad.append(l[:30]); continue
        n += 1
        mod, sec, basis = c[2], c[3], c[4]
        files = [m.group(1) for m in SPECFILE.finditer(sec)]
        if not (mod and sec and basis) or not files or not any(f in idx for f in files):
            bad.append(c[0])
    return (not bad), ('%d 筆中 %d 筆節次查不到:%s' % (n, len(bad), bad[:5]) if bad else ('' if n else '0 筆(母體空)'))


def c9(dc, given):
    bad = []
    for o in orders(dc, given):
        for i, ln in enumerate(read(o).split('\n'), 1):
            bare = re.sub(r'「[^」]*」|“[^”]*”|"[^"]*"', '', ln)
            if SUPERSEDE_BAD.search(bare) and SUPERSEDE_CTX.search(bare) and not NEGATION.search(bare):
                bad.append('%s L%d' % (os.path.basename(o), i))
    return (not bad), ('%d 處 %s' % (len(bad), bad[:4]) if bad else '')


def c_snapshot(dc, today=None):
    import json
    today = today or datetime.date.today().strftime('%Y%m%d')
    p = os.path.join(dc, '3_過程', 'dc_snapshot', today + '_result.json')
    if not os.path.exists(p):
        return False, '今天(%s)還沒跑 tools\\dc_snapshot.py' % today
    r = json.load(open(p, encoding='utf-8'))
    return (not r.get('red')), ('紅:' + ';'.join(r['red']) if r.get('red') else '')


def c_errbook(dc):
    p = os.path.join(dc, '3_過程', '錯誤帳.md')
    if not os.path.exists(p):
        return False, '沒有 3_過程\\錯誤帳.md'
    t = read(p)
    if '## 中樞錯誤' not in t:
        return False, '錯誤帳沒有「中樞錯誤」一節'
    sec = t.split('## 中樞錯誤', 1)[1].split('\n## ', 1)[0]
    rows = [l for l in sec.split('\n') if l.startswith('|') and not re.match(r'\|\s*(#|日期|---)', l)]
    bad = []
    for l in rows:
        c = [x.strip() for x in l.strip().strip('|').split('|')]
        if len(c) < 5 or not c[4]:
            bad.append(c[0] if c else l[:20])
    return (not bad), ('%d 筆中 %d 筆「擋它的閘」空白:%s' % (len(rows), len(bad), bad[:5]) if bad else ('' if rows else '0 筆(母體空)'))


def run(dc, given=None, today=None):
    res = [c1(dc, given), c2(dc), c3(dc), c4(dc), c5(dc), c6(dc), c7(dc), c8(dc), c_snapshot(dc, today), c9(dc, given), c_errbook(dc)]
    return res


def line(res):
    return 'preflight 1~%d:' % len(res) + '/'.join(('過' + ('(%s)' % why if why else '')) if ok else '不過(%s)' % why for ok, why in res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dc', default=r'D:\smartpn-datacenter\DC')
    ap.add_argument('--order', nargs='*')
    a = ap.parse_args()
    res = run(a.dc, a.order)
    print(line(res))
    sys.exit(0 if all(ok for ok, _ in res) else 1)


if __name__ == '__main__':
    main()
