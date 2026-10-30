# -*- coding: utf-8 -*-
"""preflight —— 每次開工第一件事、任何工單開跑前先跑(工單_20261017_制度合併與資料中心整理 第五項 + 第六項 B/C + 第七項 1~3 + 第九項 + 第十五項 8)。
任一項不過 → exit 1,工單退回中樞,執行端不准動手。結果第一行印在每份回報第一行:
    preflight 1~11:過/過/不過(原因)/…

  1 工單每一項(## 第N項)至少引用一個規格檔,且該檔名在 1_規格\\00_索引.md 或 00_索引_逐節.md 查得到;
    或引用索引一頁的條號(反引號內,例 `2-27`;往來協定四),且該條號在 00_索引_一頁.md 查得到
    (只驗到檔名層;節次號碼本身不驗 —— 索引只到檔名與章節標題,逐節號碼對不齊)
  2 00_索引.md 的修改日 ≥ 1_規格\\ 底下任一檔的修改日(索引自己與 _一頁、作廢檔、歷史資料夾不算)
  3 DC 根目錄只有五個主檔;無同名重複(「 (1)」這種 Drive 副本)、無未歸檔的 _作廢;
    且全位置(往來 005 第三項)現行層頂層無 作廢_ / _暫停_ / _舊 / _重產前 / _初稿:①共享資料夾(_歷史包 除外;
    連不上 → 未檢查、不得當過;ATLAS_SHARE_UPDATE_DIR 可改路徑)②5_產出 ③2_指令 ④1_規格\\Mx ⑤_ARCHIVE ⑦工作樹;⑥9_待刪、⑧129 不適用
  4 每個模組 1_規格\\Mx\\ 頂層只有一份合併規格(10_SPEC_合併版* 或 *_合併規格.md,不含作廢)
  5 五個主檔內無 sha256 / commit 號(git 短碼、C-編號)/ exit code / 日期戳(反引號內的路徑是指標,不算)/ 控制字元(反引號內也算);
    3_過程 頂層各帳(.md)無控制字元
  6 1_規格\\Mx\\ 頂層不得有「定案_」「修正單_」「規格書修正單_」開頭的檔(不含作廢)
  7 1_規格\\00_索引_一頁.md 與「用 00_索引.md 重產」逐字相同(索引更新就要重產:tools\\index_onepage.py);
    且條號不得位移(既有條號改指別的檔、原檔仍在索引 → 不過;基準 3_過程\\00_索引_條號基準.json)
  8 3_過程\\中樞判定帳.md 每一筆有 模組 / 節次 / 依據 三欄,且節次指的檔在索引查得到;查不到的筆數點名
  9 今天的 DC 快照(tools\\dc_snapshot.py)跑過,且紅 = 無(讀 3_過程\\dc_snapshot\\<今天>_result.json;第七項 3)
 10 工單裡不得拿「較新/較舊」「有紅向/沒紅向」當取代理由(「」內的引述、帶「不構成/不得/不算/刪掉」的否定句不算;第九項第 11 條)
 11 3_過程\\錯誤帳.md「中樞錯誤」一節每一筆的「擋它的閘」欄非空(第十五項 8)
 —— 以下依 工單_20261017_48小時無人看管_預防優先 ——
 12 檢查點(全程紀律一、預防五):3_過程\\檢查點帳.md 最後一筆的結果檔存在,00_現在狀態.md 的修改時間在它之後、
    且寫到該子項名稱,Drive 檔 id 欄非空
 13 引用驗證(預防二):工單 / 判定帳引用檔案內容(檔名 + 「逐字片段」+ 寫/原文/逐字…)必須附行號或 sha256;
    逐筆回原檔驗:檔不存在、檔名不唯一、行號超出、片段不在那幾行、sha256 不符 → 不過。
    工單本文沒附的,可在 3_過程\\引用補註.md 補(工單 / 行 / 該行開頭 / 引用檔 / 行號),一樣回原檔驗
 14 條文源頭擋(預防三):每個模組的合併規格,類型 = 規則 的每一條「驗收方式」「紅向」兩欄都要有字
    (原文沒寫就標「驗收缺」「紅向缺」,標了也算填;沒標類型的當規則查);認得「## 條號」區塊式與六欄表格式(要有「條號」欄)兩種
 15 判定三欄擋(預防四):中樞判定帳每一筆 模組 / 節次 / 依據 Jim 哪一句 三欄缺一 → 該筆無效;
    工單引用(判定帳 #N、判定 #N)無效或不存在的判定 → 不過;
    往來資料夾(2_指令\\00_中樞與執行端往來\\NNN_中樞_*.md)每個「## 第N項」三欄缺一 → 該項無效 → 不過(往來協定四)
    工單某行把「中樞裁」當出處、那一行沒帶判定帳編號、判定帳也沒有一筆寫「<工單檔名> 行<行號>」→ 不過
    (往來 022 第一項第 1 筆;流程用語 待/要/等/請中樞裁、中樞裁定/裁示、「中樞裁:」當場裁定 不算)
  第 1、10、13、15 項的工單範圍都含往來資料夾的中樞指令檔
 17 封閉清單(00_流程〈規格書規矩〉第 13 條,往來 015 從 00_中樞必讀 搬去;往來 003 第一項 4):5_產出\\更新包\\包清單\\*.json 每一份,
    git rev-list base_commit..MANIFEST 的 target_commit 裡每個 commit 都要在清單某一項的 commits 裡;多一個 → 不過
 18 禁止 heredoc 寫檔(往來 003 第五項;heredoc 吃反斜線第四次):掃 Claude Code 對話紀錄(~\\.claude\\projects\\<本專案>\\*.jsonl
    與 subagents\\*.jsonl),生效時間(2026-10-19T03:10Z = 003 開立)之後執行過的 Bash 指令出現 heredoc(<<EOF / <<'EOF' / <<-EOF)→ 不過
 19 事實表是唯一真相(往來 006 第四項):DC 根目錄 + 1_規格 現行層的 .md,凡出現 00_事實表.md 涵蓋的事的值(FACT_RULES 有樣式的那幾件),
    與表裡「Jim確認 / 中樞裁定」那一列的現行值不同 → 不過,印哪個檔哪一行對表裡哪一列;待確認或現行值留空的事不比對,只記「未定」
 16 閘自檢(預防一第 3 點):今天的 tools\\gate_selfcheck.py 跑過,且每道閘都翻紅(讀 3_過程\\閘自檢\\<今天>.json)
 21 密碼字串出現即紅(往來 043 第四項;另立,不改第 19 項):受管檔案(1_規格 / 2_指令 / 3_過程 / 5_產出 / 9_歸檔 / 程式樹)
    出現密碼字串 → 不過;比對字串不在本檔,由 tools\\pw_presence.py 從 D:\\smartpn-secrets\\pw_scan\\ 讀(DPAPI);讀不到 → 不過。
    全樹約 4.4 萬檔、實測 5 分 41 秒。往來 052 第 43 筆:preflight 不在 018 A-4 封閉清單裡,不算類 1 重活,直接跑、不經 heavy.py
 22 未回報的中樞工單(051 起)要有「## 中樞自驗」段(往來 051 第一項)
 23 未回報的中樞工單(060 起)每一項:具體數字 / 行號 / 檔案路徑那一行要帶出處(實得: / 推導:…沒驗過 / 【未量】 / 【要先查】);
    三欄、``` 區塊、乾跑表、紅向與結果檔小節不算(往來 060 第一項;order_gate check 同一支 prov_problems)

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
    ('控制字元', re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]')),   # heredoc 吃反斜線把 \2026 變成八進位跳脫(實得三次)
    ('exit code', re.compile(r'(?i)exit\s*(code)?\s*[=:]?\s*\d+|drill_exit\s*=\s*\d|rc\s*=\s*\d+|離開碼\s*[=:]?\s*\d+')),
    ('日期戳', re.compile(r'(?<!\d)20\d{2}[-/.]\d{1,2}[-/.]\d{1,2}(?!\d)|(?<!\d)20\d{2}(0[1-9]|1[0-2])([0-2]\d|3[01])(?!\d)'
                       r'|(?<![\d/])\d{1,2}[/-]\d{1,2}(?![\d/])(?=\s*(晚|早|上午|下午|中午|夜|在|被|起|那|的|之|前|後|Jim|\)|）|,|、|:|:))|(?<!\d)\d{1,2}:\d{2}(?!\d)')),
]
BACKTICK = re.compile(r'`[^`]*`')
SPECFILE = re.compile(r'([^\s`\\/「」()(),、:]+?(?: \(\d+\))?\.(?:md|xlsx|csv))')   # 認得 Drive 副本的「 (1)」檔名
CHANNEL = '00_中樞與執行端往來'       # 往來協定(2026-10-19):中樞指令只從這裡來,每一項要帶三欄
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
    return sorted(glob.glob(os.path.join(d, '工單_*.md')) + glob.glob(os.path.join(d, '夜間工單_*.md'))
                  + glob.glob(os.path.join(d, CHANNEL, '[0-9][0-9][0-9]_中樞_*.md')))


INDEX_NO = re.compile(r'(?<![\d-])(\d-(?:[A-Z]-)?\d{2})(?![\d-])')


def onepage_numbers(dc):
    p = os.path.join(dc, '1_規格', '00_索引_一頁.md')
    if not os.path.exists(p):
        return set()
    return set(re.findall(r'(?m)^\|\s*(\d+-(?:[A-Z]-)?\d{2})\s*\|', read(p)))


C1_ITEM_FROM = 40   # 往來 057「040 第二項」:生效時點照 040「從 040 之後落檔的工單起」(含 040 本檔)


def c1(dc, given):
    idx = index_text(dc)
    nums = onepage_numbers(dc)
    bad = []
    for o in orders(dc, given):
        text = read(o)
        m40 = re.match(r'(\d{3})_中樞_', os.path.basename(o))
        if m40 and CHANNEL in o and int(m40.group(1)) >= C1_ITEM_FROM:
            # 往來 057(040 第二項保守版):新格式「## 一 · 第一項…」舊判法一項都不查、恆過 ⇒ 040 起改逐項(order_items)看
            secs = [t + '\n' + (item_text(text, t) or '') for t, _m in order_items(text)]
        else:
            secs = re.split(r'(?m)^##\s+', text)[1:]
        for s in secs:
            head = s.split('\n', 1)[0].strip()
            if not (m40 and CHANNEL in o and int(m40.group(1)) >= C1_ITEM_FROM) and not re.match(r'第\s*\S+\s*項', head):
                continue
            files = set(m.group(1) for m in SPECFILE.finditer(s))
            # 往來協定四:規格節次可寫「索引一頁的條號」(例 `2-27`);只認反引號裡、且一頁索引查得到的條號
            refs = set(m.group(1) for b in re.findall(r'`([^`]+)`', s) for m in INDEX_NO.finditer(b))
            ok = any(f in idx for f in files) or bool(refs & nums)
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
    extra = [f for f in files if f not in MAIN and f not in (FACTS, HEART)]   # 00_事實表.md = 乾淨區(往來 006 第二項);00_心跳.md(往來 012 第一項 B)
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
    hits, unchecked = layer_dirty(dc)
    if hits:
        why.append('現行層有髒標記 %d 個 %s' % (len(hits), ['%s %s' % h for h in hits[:6]]))
    if unchecked:
        why.append('未檢查 %s' % unchecked)
    return (not why), ';'.join(why)


# 第 3 項擴到全位置(往來 005 第三項;階段 9 第 5 條):現行層不得有這些前綴 / 後綴
LAYER_MARK = re.compile(r'作廢_|_暫停_|_舊|_重產前|_初稿')
SHARE_UPDATE = r'\\172.16.1.222\ME_Storage\ME Library\IE系統更新'


def layer_dirty(dc):
    """回傳 ([(位置, 檔名)], [未檢查的位置])。只看各位置現行層頂層(檔與資料夾),歷史層不看。
    ⑥ 9_待刪 本身是待刪層、⑧ 129 不碰 → 不適用,不列。共享資料夾連不上 → 未檢查(不得當過)。"""
    def scan(label, path, skip=()):
        out = []
        for f in sorted(os.listdir(path)):
            if f in skip:
                continue
            if LAYER_MARK.search(f):
                out.append((label, f))
        return out
    hits, unchecked = [], []
    share = os.environ.get('ATLAS_SHARE_UPDATE_DIR', SHARE_UPDATE)
    try:
        hits += scan('①共享資料夾', share, ('_歷史包',))
    except OSError:
        unchecked.append('①共享資料夾(連不上)')
    hits += scan('②5_產出', os.path.join(dc, '5_產出'), ('_歷史',))
    hits += scan('③2_指令', os.path.join(dc, '2_指令'), ('歷史', '00_中樞與執行端往來'))
    for m in modules(dc):
        hits += scan('④' + os.path.basename(m), m, ('9_歸檔',))
    arc = os.path.join(dc, '_ARCHIVE')
    if os.path.isdir(arc):
        hits += scan('⑤_ARCHIVE', arc)
    try:
        r = subprocess.run(['git', '-C', os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'worktree', 'list', '--porcelain'],
                           capture_output=True, encoding='utf-8', errors='replace', timeout=60)
        for ln in r.stdout.split('\n'):
            if ln.startswith('worktree ') and LAYER_MARK.search(os.path.basename(ln[9:].strip())):
                hits.append(('⑦工作樹', ln[9:].strip()))
    except (OSError, subprocess.SubprocessError):
        unchecked.append('⑦工作樹(git 叫不起來)')
    return hits, unchecked


def modules(dc):
    base = os.path.join(dc, '1_規格')
    return [os.path.join(base, d) for d in sorted(os.listdir(base)) if re.match(r'M\d', d) and os.path.isdir(os.path.join(base, d))]


def is_merged_spec(f):
    """合併規格的檔名:草稿期 10_SPEC_合併版*;收成後 <模組>_合併規格.md(往來 007 第四項 4)。作廢不算。"""
    return (f.startswith('10_SPEC_合併版') or f.endswith('_合併規格.md')) and '作廢' not in f and f.endswith('.md')


def c4(dc):
    why = []
    for m in modules(dc):
        merged = [f for f in os.listdir(m) if is_merged_spec(f) and os.path.isfile(os.path.join(m, f))]
        if len(merged) > 1:
            why.append('%s 有 %d 份 %s' % (os.path.basename(m), len(merged), merged))
    return (not why), ';'.join(why)


def dirty_hits(text):
    hits = []
    for n, ln in enumerate(text.split('\n'), 1):
        bare = BACKTICK.sub('', ln)
        for name, p in DIRTY:
            for m in p.finditer(ln if name == '控制字元' else bare):
                hits.append((n, name, m.group(0)))
    return hits


CTRL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]')


def c5(dc):
    why = []
    for f in MAIN:
        p = os.path.join(dc, f)
        if not os.path.exists(p):
            continue
        h = dirty_hits(read(p))
        if h:
            why.append('%s %d 處(例 L%d %s「%s」)' % (f, len(h), h[0][0], h[0][1], h[0][2]))
    # 3_過程 頂層的帳(工具與執行端天天寫):只查控制字元(錯誤帳第 7 筆;2026-10-19 引用補註又寫進一個 NUL)。
    # 8~9 月就壞掉的 6 本(原文是 \\3、\\03 還是 \\003 已無從確定,不猜著修)記在 3_過程\\控制字元_既有.json:
    # 照報不照擋;某本的個數變多、或出現基準外的帳有控制字元 → 不過。
    base = {}
    bp = os.path.join(dc, '3_過程', '控制字元_既有.json')
    if os.path.exists(bp):
        import json
        base = json.load(open(bp, encoding='utf-8'))
    known = []
    for p in sorted(glob.glob(os.path.join(dc, '3_過程', '*.md'))):
        t = read(p)
        n = len(CTRL.findall(t))
        if not n:
            continue
        f = os.path.basename(p)
        if n <= base.get(f, 0):
            known.append(f)
            continue
        m = CTRL.search(t)
        ln = t.count('\n', 0, m.start()) + 1
        why.append('3_過程\\%s 控制字元 %d 個(基準 %d;例 L%d 0x%02x)' % (f, n, base.get(f, 0), ln, ord(m.group(0))))
    if why:
        return False, ';'.join(why)
    return True, ('3_過程 既有控制字元 %d 本照報' % len(known)) if known else ''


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
    if r.stdout != read(one):
        return False, '00_索引.md 改過而一頁版沒重產'
    bp = os.path.join(dc, '3_過程', '00_索引_條號基準.json')
    if os.path.exists(bp):
        import json
        sys.path.insert(0, HERE)
        import index_onepage as IO
        bad = IO.shifts(json.load(open(bp, encoding='utf-8')), IO.mapping(read(one)))
        if bad:
            return False, '索引條號位移 %d 個(例 %s 原指 %s,現指 %s)' % (len(bad), bad[0][0], bad[0][1], bad[0][2])
    return True, ''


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


def table_rows(text):
    """markdown 表格的資料列(跳過表頭與分隔線),每列切成去空白的格。"""
    out = []
    lines = text.split('\n')
    for i, l in enumerate(lines):
        if not l.startswith('|') or re.match(r'\|\s*:?-{3}', l):
            continue
        if i + 1 < len(lines) and re.match(r'\|\s*:?-{3}', lines[i + 1]):
            continue                                            # 表頭
        out.append([x.strip() for x in l.strip().strip('|').split('|')])
    return out


def newest_mtime(p):
    if os.path.isfile(p):
        return os.path.getmtime(p)
    ts = [os.path.getmtime(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs]
    return max(ts) if ts else os.path.getmtime(p)


def c_checkpoint(dc):
    p = os.path.join(dc, '3_過程', '檢查點帳.md')
    if not os.path.exists(p):
        return False, '沒有 3_過程\\檢查點帳.md'
    rows = [c for c in table_rows(read(p)) if len(c) >= 5 and c[0] not in ('#',)]
    if not rows:
        return True, '0 筆(母體空)'
    no, when, item, res, drive = rows[-1][:5]
    res_p = os.path.join(dc, res.strip('`').replace('/', os.sep))
    st = os.path.join(dc, '00_現在狀態.md')
    why = []
    if not res or not os.path.exists(res_p):
        why.append('第 %s 筆「%s」的結果檔不存在:%s' % (no, item, res))
    elif not os.path.exists(st) or os.path.getmtime(st) < newest_mtime(res_p):
        why.append('00_現在狀態.md 的修改時間在第 %s 筆「%s」的結果檔之前(檢查點沒寫狀態)' % (no, item))
    if os.path.exists(st) and item and item not in read(st):
        why.append('00_現在狀態.md 沒寫到第 %s 筆的子項「%s」' % (no, item))
    if not re.fullmatch(r'[A-Za-z0-9_-]{10,}', drive.strip('`')):
        why.append('第 %s 筆「%s」Drive 檔 id 空白或不像 id' % (no, item))
    return (not why), ';'.join(why)


# ── 13 引用驗證 ──────────────────────────────────────────────────────────────
CITE_FILE = re.compile(r'([^\s`\\/「」()(),、:;*|]+?\.(?:md|csv|txt|xlsx))')
CITE_LINE = re.compile(r'(?<![A-Za-z0-9])L(\d+)(?:\s*[~～–-]\s*L?(\d+))?(?!\d)|第\s*(\d+)\s*(?:[~～–-]\s*(\d+)\s*)?行')
CITE_SHA = re.compile(r'sha256\s*[=:：]?\s*`?([0-9a-fA-F]{12,64})')
CITE_QUOTE = re.compile(r'「([^「」]{6,})」')
CITE_CLAIM = re.compile(r'寫著?|原文|逐字|載明|記載|那句|這句|一句|那一?段|這一?段|有一段|沒有那段|段落|條文')
SKIP_DIRS = ('_ARCHIVE', '9_待刪', 'node_modules', '.git', '__pycache__')
_FILE_INDEX = {}


def _norm(s):
    import unicodedata
    return re.sub(r'[\s★*`>]+', '', unicodedata.normalize('NFKC', s))


def file_index(dc):
    key = os.path.abspath(dc)
    if key not in _FILE_INDEX:
        idx = {}
        for base in (dc, os.path.dirname(HERE)):
            for r, ds, fs in os.walk(base):
                ds[:] = [d for d in ds if d not in SKIP_DIRS and not d.startswith('worktrees')]
                for f in fs:
                    if f.endswith(('.md', '.csv', '.txt', '.xlsx')):
                        idx.setdefault(f, []).append(os.path.join(r, f))
        _FILE_INDEX[key] = idx
    return _FILE_INDEX[key]


def file_lines(p):
    with open(p, encoding='utf-8', errors='replace') as f:
        return f.read().split('\n')


def sha256_of(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def verify_cite(dc, fname, rng, sha, quote):
    """回傳 None = 對得上;否則回傳原因。rng = (起, 迄) 或 None。"""
    if '\\' in fname or '/' in fname:                       # 補註寫的是 DC 相對路徑
        p = os.path.join(dc, fname.replace('/', os.sep))
        cands = [p] if os.path.isfile(p) else []
        fname = os.path.basename(fname)
    else:
        cands = file_index(dc).get(fname, [])
    pref = [c for c in cands if '9_歸檔' not in c and '歷史' not in c] or cands
    if not pref:
        return '引用的檔不存在:%s' % fname
    ok = []
    for c in pref:
        if sha:
            if sha256_of(c).startswith(sha.lower()):
                ok.append(c)
            continue
        if fname.endswith('.xlsx'):
            continue                                            # 試算表只認 sha256
        ls = file_lines(c)
        a, b = rng
        if b > len(ls):
            continue
        if quote and _norm(quote) not in _norm(''.join(ls[a - 1:b])):
            continue
        ok.append(c)
    if not ok:
        if sha:
            return '%s sha256 對不上(引 %s…)' % (fname, sha[:12])
        if fname.endswith('.xlsx'):
            return '%s 是試算表,只認 sha256,不認行號' % fname
        return '%s 第 %d~%d 行對不上(%s)' % (fname, rng[0], rng[1], '片段「%s」不在那幾行' % quote[:20] if quote else '行號超出')
    if len(ok) > 1 and len(set(sha256_of(c) for c in ok)) > 1:
        return '%s 檔名不唯一(%d 份內容不同),請寫路徑' % (fname, len(ok))
    return None


def cite_sources(dc, given):
    srcs = list(orders(dc, given))
    jd = os.path.join(dc, '3_過程', '中樞判定帳.md')
    if os.path.exists(jd):
        srcs.append(jd)
    return srcs


def cite_notes(dc):
    p = os.path.join(dc, '3_過程', '引用補註.md')
    notes = {}
    if os.path.exists(p):
        for c in table_rows(read(p)):
            if len(c) >= 5 and c[1].isdigit():
                notes[(c[0], int(c[1]))] = (c[2], c[3].strip('`'), c[4])
    return notes


def parse_rng(s):
    m = re.fullmatch(r'L?(\d+)(?:\s*[~～–-]\s*L?(\d+))?', s.strip())
    if not m:
        return None
    a = int(m.group(1))
    return a, int(m.group(2) or a)


def c_cite(dc, given=None):
    notes = cite_notes(dc)
    bad, n = [], 0
    for src in cite_sources(dc, given):
        sn = os.path.basename(src)
        for i, ln in enumerate(read(src).split('\n'), 1):
            fms = [m for m in CITE_FILE.finditer(ln) if not m.group(1).startswith(('工單_', '夜間工單_'))]
            if not fms:
                continue
            q = CITE_QUOTE.search(ln)
            quote = q.group(1) if q else ''
            note = notes.get((sn, i))
            if note:                                            # 補註優先(含更正工單本文寫錯的錨點)
                n += 1
                head, nf, nr = note
                if head[:10] not in ln:
                    bad.append('%s L%d:引用補註那一列的「該行開頭」對不上(工單改過,補註要重對)' % (sn, i))
                    continue
                rng = parse_rng(nr)
                why = verify_cite(dc, nf, rng, None if rng else nr.replace('sha256', '').strip(' =:'), quote)
                if why:
                    bad.append('%s L%d(補註):%s' % (sn, i, why))
                continue
            anchored = False
            for j, fm in enumerate(fms):                        # 每個檔名配它後面、下一個檔名之前那一段的行號 / sha256
                seg = ln[fm.end():fms[j + 1].start() if j + 1 < len(fms) else len(ln)]
                lm = CITE_LINE.search(seg)
                sm = CITE_SHA.search(seg)
                if not (lm or sm):
                    continue
                anchored = True
                n += 1
                rng = None
                if lm:
                    a = int(lm.group(1) or lm.group(3))
                    rng = (a, int(lm.group(2) or lm.group(4) or a))
                sq = CITE_QUOTE.search(seg)
                why = verify_cite(dc, fm.group(1), rng, sm.group(1) if sm else None, sq.group(1) if sq else '')
                if why:
                    bad.append('%s L%d:%s' % (sn, i, why))
            if anchored:
                continue
            outside = re.sub(r'「[^「」]*」', '', ln)            # 宣稱用語只看引號外(引號裡的「寫死」「一句話」不算)
            if quote and (CITE_CLAIM.search(outside) or re.search(r'[—─-]{2}\s*「', ln)):
                n += 1
                bad.append('%s L%d:引用「%s」沒附行號或 sha256' % (sn, i, quote[:16]))
    return (not bad), ('%d 筆引用中 %d 筆對不上:%s' % (n, len(bad), bad[:4]) if bad else ('%d 筆' % n if n else '0 筆(母體空)'))


# ── 14 條文源頭擋 ────────────────────────────────────────────────────────────
def merged_specs(dc):
    out = []
    for m in modules(dc):
        for f in sorted(os.listdir(m)):
            if is_merged_spec(f):
                out.append(os.path.join(m, f))
    return out


def clause_gaps(text):
    """回傳 (規則條數, [(條號, 缺哪欄)])。"""
    gaps, n = [], 0
    blocks = re.split(r'(?m)^## 條號[:：]?', text)[1:]
    for b in blocks:
        no = b.split('\n', 1)[0].strip()
        typ = re.search(r'(?m)^- \*\*類型\*\*[:：]\s*(\S+)', b)
        if typ and not typ.group(1).startswith('規則'):        # 沒標類型的當規則查(保守;不讓缺類型的條文漏網)
            continue
        n += 1
        for col in ('驗收方式', '紅向'):
            m = re.search(r'(?m)^- \*\*%s\*\*[:：]?(.*)$' % col, b)
            if not m or not m.group(1).strip():
                gaps.append((no, col))
    # 六欄表格式(第三段 M1 合併規格):表頭有「驗收」與「紅向」
    lines = text.split('\n')
    for i, l in enumerate(lines[:-1]):
        if not (l.startswith('|') and re.match(r'\|\s*:?-{3}', lines[i + 1])):
            continue
        head = [x.strip() for x in l.strip().strip('|').split('|')]
        ia = next((k for k, h in enumerate(head) if h.startswith('驗收')), None)
        ir = next((k for k, h in enumerate(head) if h.startswith('紅向')), None)
        it = next((k for k, h in enumerate(head) if h == '類型'), None)
        ino = next((k for k, h in enumerate(head) if h.startswith('條號')), None)
        if ia is None or ir is None or ino is None:             # 沒有「條號」欄的是統計表,不是條文表
            continue
        for l2 in lines[i + 2:]:
            if not l2.startswith('|'):
                break
            c = [x.strip() for x in l2.strip().strip('|').split('|')]
            c += [''] * (len(head) - len(c))
            if it is not None and not c[it].startswith('規則'):
                continue
            n += 1
            for k, col in ((ia, '驗收方式'), (ir, '紅向')):
                if not c[k]:
                    gaps.append((c[ino], col))
    return n, gaps


def c_clause(dc):
    why, total = [], 0
    specs = merged_specs(dc)
    for p in specs:
        n, gaps = clause_gaps(read(p))
        total += n
        if gaps:
            why.append('%s %d 處空白(例 %s)' % (os.path.relpath(p, os.path.join(dc, '1_規格')), len(gaps), gaps[:3]))
    if why:
        return False, ';'.join(why)
    return True, ('%d 份 %d 條' % (len(specs), total) if total else '0 條(母體空)')


# ── 15 判定三欄擋 ────────────────────────────────────────────────────────────
JUDGE_REF = re.compile(r'(?:中樞)?判定帳?\s*#\s*(\d+)|中樞判定帳[^\n|]{0,8}第\s*(\d+)\s*筆')
EMPTY_CELL = re.compile(r'^(|-|—|無|原文未載|未載|待補|\?|？)$')


# 2026-10-20 加(往來 022 第一項第 1 筆中樞裁定「工單寫『中樞裁』卻沒進判定帳 ⇒ 等同引用無效判定」):
# 工單某一行把「中樞裁」當出處用,那一行要嘛自己帶判定帳編號,要嘛判定帳有一筆寫明「<工單檔名> 行<行號>」
# (不用「L<行號>」:判定帳那一列同時有節次檔名,第 13 項會把 L 號當成引那個檔的行號)。
# 不算引用的(流程用語 / 狀態詞 / 當場下的裁定 / 引號裡只講這個詞):待中樞裁、要中樞裁、等中樞裁、請中樞裁、
# 中樞裁定、中樞裁示、「中樞裁:…」「中樞裁逐詞:」、「中樞裁」(前後都是引號)。
ZSC_CITE = re.compile(r'(?<![待要等請])中樞裁(?![定示])(?![^\s,，。、]{0,3}[:：])')


def judge_text(dc):
    p = os.path.join(dc, '3_過程', '中樞判定帳.md')
    return read(p) if os.path.exists(p) else ''


def zsc_uncited(dc, given=None):
    """工單裡把「中樞裁」當出處、卻沒掛判定帳的行 → ['檔 Lnn', …]。"""
    jt = judge_text(dc)
    bad = []
    for o in orders(dc, given):
        bn = os.path.basename(o)
        for i, ln in enumerate(read(o).split('\n'), 1):
            if ZSC_CITE.search(ln.replace('「中樞裁」', '')) and not JUDGE_REF.search(ln) and ('%s 行%d' % (bn, i)) not in jt:
                bad.append('%s L%d' % (bn, i))
    return bad


def judge_rows(dc):
    p = os.path.join(dc, '3_過程', '中樞判定帳.md')
    rows = {}
    if os.path.exists(p):
        for c in table_rows(read(p)):
            if c and c[0].isdigit():
                c += [''] * (5 - len(c))
                bad = [nm for nm, v in (('模組', c[2]), ('節次', c[3]), ('依據 Jim 哪一句', c[4])) if EMPTY_CELL.match(v)]
                rows[int(c[0])] = bad
    return rows


COLS3 = ('模組', '規格節次', '依據 Jim 哪一句')
ITEM_HEAD = re.compile(r'(?m)^(#{2,4})\s+(.+?)\s*$')
ITEM_NO = re.compile(r'第\s*[0-9０-９一二三四五六七八九十百零]+\s*項')


def col_value(sec, col):
    """一欄的值:表格列 `| **模組** | 值 |` 或條列 `- **模組**:值`(全形 / 半形冒號)。沒有這一欄 → None。"""
    m = re.search(r'(?m)^\|\s*\**%s\**\s*\|\s*(.*?)\s*\|\s*$' % re.escape(col), sec)
    if not m:
        m = re.search(r'(?m)^\s*[-*]\s*\**%s\**\s*[::]\s*(.*?)\s*$' % re.escape(col), sec)
    return None if not m else m.group(1).strip()


def order_items(text):
    """一則中樞指令裡的「執行項」與各缺哪幾欄 → [(標題, [缺的欄])]。
    執行項 = 二~四級標題,且 ①它自己那一段(到下一個標題為止)出現三欄任一欄;或 ②標題寫「第X項」而整段(含子標題)一欄都沒有。
    2026-10-20 改(往來 011 第 24 筆根因):原本只認「## 」開頭、標題以「第X項」起頭、表格格式 ——
    「### 第一項」「## 一 · 第一項」「- **模組**:」三種寫法都看不到,008~013 的三欄等於從沒被查過。"""
    hs = [(m.start(), len(m.group(1)), m.group(2), m.end()) for m in ITEM_HEAD.finditer(text)]
    out = []
    anc = []                                  # [(級, 是不是執行項)]:祖先標題
    for i, (pos, lv, title, end) in enumerate(hs):
        while anc and anc[-1][0] >= lv:
            anc.pop()
        inside_item = any(a[1] for a in anc)  # 已在某個執行項底下 → 是那一項的一部分(例 010「### 008 第三項怎麼改」),不另算一項
        nxt = hs[i + 1][0] if i + 1 < len(hs) else len(text)
        stop = next((h[0] for h in hs[i + 1:] if h[1] <= lv), len(text))
        own, full = text[end:nxt], text[end:stop]
        has_own = any(col_value(own, c) is not None for c in COLS3)
        if inside_item:
            is_item = has_own             # 執行項底下的子標題:自己帶欄才是另一項,否則是母項的一部分
        else:
            is_item = has_own or bool(ITEM_NO.search(title) and not any(col_value(full, c) is not None for c in COLS3))
        anc.append((lv, is_item))
        if not is_item:
            continue
        miss = [c for c in COLS3 if col_value(own, c) is None or EMPTY_CELL.match(col_value(own, c))]
        out.append((title, miss))
    return out


def channel_items(dc, given=None):
    """往來資料夾的中樞指令:每個執行項要有 模組 / 規格節次 / 依據 Jim 哪一句 三欄且有字。回傳 [(檔, 項, 缺哪欄)](只列缺的)。"""
    bad = []
    for o in orders(dc, given):
        if CHANNEL not in o:
            continue
        for title, miss in order_items(read(o)):
            if miss:
                bad.append((os.path.basename(o), title[:24], '/'.join(miss)))
    return bad


def c_judge(dc, given=None):
    chan = channel_items(dc, given)
    rows = judge_rows(dc)
    invalid = {k: v for k, v in rows.items() if v}
    bad = []
    for o in orders(dc, given):
        for i, ln in enumerate(read(o).split('\n'), 1):
            for m in JUDGE_REF.finditer(ln):
                k = int(m.group(1) or m.group(2))
                if k not in rows:
                    bad.append('%s L%d 引用判定 #%d,判定帳沒有這一筆' % (os.path.basename(o), i, k))
                elif rows[k]:
                    bad.append('%s L%d 引用判定 #%d,它缺 %s(無效)' % (os.path.basename(o), i, k, '/'.join(rows[k])))
    head = '判定帳 %d 筆、三欄齊 %d、無效 %d%s' % (len(rows), len(rows) - len(invalid), len(invalid),
                                         (' %s' % sorted(invalid)) if invalid else '')
    if chan:
        bad += ['%s〈%s〉缺 %s(該項無效,不得執行)' % c for c in chan]
    bad += ['%s 寫「中樞裁」當出處,判定帳沒有這一筆(等同引用無效判定)' % z for z in zsc_uncited(dc, given)]
    if bad:
        return False, head + ';%d 處:%s' % (len(bad), bad[:3])
    return True, head if rows else '0 筆(母體空)'


def c_selfcheck(dc, today=None):
    import json
    today = today or datetime.date.today().strftime('%Y%m%d')
    p = os.path.join(dc, '3_過程', '閘自檢', today + '.json')
    if not os.path.exists(p):
        return False, '今天(%s)還沒跑 tools\\gate_selfcheck.py' % today
    r = json.load(open(p, encoding='utf-8'))
    if r.get('red'):
        return False, '閘沒翻紅:' + ';'.join(r['red'])[:300]
    return True, '%d 道閘' % r.get('gates', 0)


def c_packlist(dc, repo=None):
    import json
    repo = repo or os.path.dirname(HERE)
    files = sorted(glob.glob(os.path.join(dc, '5_產出', '更新包', '包清單', '*.json')))
    if not files:
        return True, '0 份清單(母體空)'
    why, n = [], 0
    for f in files:
        L = json.load(open(f, encoding='utf-8'))
        mp = os.path.join(dc, L['manifest'].replace('/', os.sep))
        if not os.path.exists(mp):
            why.append('%s:找不到包的 MANIFEST %s' % (os.path.basename(f), L['manifest']))
            continue
        tgt = json.load(open(mp, encoding='utf-8')).get('target_commit')
        r = subprocess.run(['git', '-C', L.get('repo') or repo, 'rev-list', '%s..%s' % (L['base_commit'], tgt)],
                           capture_output=True, encoding='utf-8', errors='replace')
        if r.returncode != 0:
            why.append('%s:git rev-list 失敗 %s' % (os.path.basename(f), r.stderr.strip()[:120]))
            continue
        allowed = set(c[:7] for it in L['items'] for c in it.get('commits', []))
        rng = [c[:7] for c in r.stdout.split()]
        n += len(rng)
        extra = [c for c in rng if c not in allowed]
        if extra:
            why.append('%s:包裡多了清單外的 %d 個 commit %s' % (os.path.basename(f), len(extra), extra[:5]))
    return (not why), (';'.join(why) if why else '%d 份清單、%d 個 commit 全在清單內' % (len(files), n))


HEREDOC = re.compile(r"<<-?\s*['\"]?[A-Za-z_][A-Za-z0-9_]*['\"]?")
HEREDOC_SINCE = '2026-10-19T03:10:00Z'
TRANSCRIPTS = os.path.join(os.path.expanduser('~'), '.claude', 'projects', 'D--smartpn-mp-model-wt')


def heredoc_in(cmd):
    """Bash 指令裡有沒有 heredoc。第 18 項(事後掃)與 tools\\hooks\\block_heredoc.py(事前擋)共用這一個判法。
    雙引號字串裡的「<<'EOF'」是被引用的字,不是 shell 的 heredoc(例:python -c "...<<'EOF'...")。"""
    bare = re.sub(r'"(?:' + chr(92) + chr(92) + r'.|[^"' + chr(92) + chr(92) + r'])*"', '""', cmd or '')
    return bool(HEREDOC.search(bare))


def c_heredoc(dc, root=None, since=None):
    import json
    root = root or os.environ.get('PREFLIGHT_TRANSCRIPTS') or TRANSCRIPTS
    since = since or HEREDOC_SINCE
    files = glob.glob(os.path.join(root, '*.jsonl')) + glob.glob(os.path.join(root, '*', 'subagents', '*.jsonl'))
    if not files:
        return False, '找不到對話紀錄(%s),無從證明沒用 heredoc' % root
    hits, n = [], 0
    for f in files:
        if datetime.datetime.fromtimestamp(os.path.getmtime(f), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') < since:
            continue
        with open(f, encoding='utf-8', errors='replace') as fh:
            for ln in fh:
                if '"Bash"' not in ln:
                    continue
                try:
                    d = json.loads(ln)
                except ValueError:
                    continue
                ts = d.get('timestamp') or ''
                if ts < since:
                    continue
                msg = d.get('message') or {}
                for c in (msg.get('content') if isinstance(msg, dict) and isinstance(msg.get('content'), list) else []):
                    if c.get('type') == 'tool_use' and c.get('name') == 'Bash':
                        n += 1
                        cmd = (c.get('input') or {}).get('command', '')
                        if heredoc_in(cmd):
                            hits.append('%s %s「%s」' % (os.path.basename(f)[:12], ts[:19], cmd[:60].replace('\n', ' ')))
    if hits:
        return False, '生效後用了 heredoc %d 次:%s' % (len(hits), hits[:3])
    return True, '生效後 Bash 指令 %d 筆,heredoc 0' % n


# ── 19 事實表是唯一真相(往來 006 第四項)──────────────────────────────────────
FACTS = '00_事實表.md'
HEART = '00_心跳.md'          # 門鈴每輪原地覆寫的現況檔(往來 012 第一項 B)
# 事 → (抓值的樣式(第 1 組 = 值), 正規化)。只放能機械判定、不會把合法引述誤判的樣式;
# 表裡有、這裡沒有的事 = 「不比對(無樣式)」照報,不當過也不當紅。
_lo = lambda s: s.lower().rstrip('\\/')  # noqa: E731
FACT_RULES = {
    '129 的電腦名稱': (re.compile(r'(?i)\b(ME-?129)\b'), lambda s: s.upper()),
    '129 的正式入口埠': (re.compile(r'(?i)\b(?:ME-?129|172\.16\.1\.29):(\d{2,5})\b'), str),
    '129 的正式入口網址': (re.compile(r'(?i)\b(https?://(?:ME-?129|172\.16\.1\.29)(?::\d{2,5})?)'), _lo),
    '開發站的測試帳號與密碼': (re.compile(r'(?:5140|測試站)[^\n]{0,120}?密碼\s*/?\s*`?([A-Za-z0-9._-]+)'), str),
    '共享資料夾(更新)': (re.compile(r'(\\\\[\w.-]+\\[^\s`|]*?IE系統更新)'), _lo),
    '共享資料夾(備份)': (re.compile(r'(\\\\[\w.-]+\\[^\s`|]*?IE系統備份)'), _lo),
    'Jim 真檔存放處(本機)': (re.compile(r'([A-Za-z]:\\[^\s`|]*?0_原始檔_Jim)'), _lo),
}


def fact_rows(dc):
    """回傳 {事: (列號, 現行值, 確認狀態)};讀不到表 → None。"""
    p = os.path.join(dc, FACTS)
    if not os.path.exists(p):
        return None
    out = {}
    for c in table_rows(read(p)):
        if len(c) < 4 or c[0] in ('#', '---') or c[1] == '事':
            continue
        out[c[1]] = (c[0], c[2], c[3].strip('`'))
    return out


def fact_value(name, cell):
    """表格的現行值格 → 正規化後的值(取第一個反引號內的字;密碼取 密碼 後面那個)。"""
    rule = FACT_RULES[name]
    vals = re.findall(r'`([^`]+)`', cell)
    if not vals:
        return None
    v = vals[-1] if name == '開發站的測試帳號與密碼' else vals[0]
    return rule[1](v)


def clean_layer(dc):
    out = [os.path.join(dc, f) for f in sorted(os.listdir(dc)) if f.endswith('.md') and f != FACTS and os.path.isfile(os.path.join(dc, f))]
    for root, dirs, files in os.walk(os.path.join(dc, '1_規格')):
        dirs[:] = sorted(d for d in dirs if d != '9_歸檔' and '歷史' not in d and '作廢' not in d)
        out += [os.path.join(root, f) for f in sorted(files) if f.endswith('.md') and '作廢' not in f]
    return out


def c_facts(dc):
    rows = fact_rows(dc)
    if rows is None:
        return False, '沒有 %s(乾淨區),無從比對' % FACTS
    want, undecided, norule = {}, [], []
    for name, (no, val, st) in rows.items():
        if st not in ('Jim確認', '中樞裁定') or not val.strip():
            undecided.append(no)
        elif name not in FACT_RULES:
            norule.append(no)
        else:
            want[name] = (no, fact_value(name, val))
    bad = []
    for p in clean_layer(dc):
        rel = os.path.relpath(p, dc)
        for i, ln in enumerate(read(p).split('\n'), 1):
            for name, (no, v) in want.items():
                for m in FACT_RULES[name][0].finditer(ln):
                    got = FACT_RULES[name][1](m.group(1))
                    if got != v:
                        bad.append('%s L%d「%s」≠ 事實表第 %s 列 %s' % (rel, i, m.group(1), no, v))
    tail = '比對 %d 件、未定 %d 件(%s)、不比對(無樣式)%d 件' % (len(want), len(undecided), ','.join(undecided), len(norule))
    if bad:
        return False, '%d 處與事實表不同:%s;%s' % (len(bad), bad[:5], tail)
    return True, tail


# ── 第 20 項 · 已讀閘(往來 033 第四項)──────────────────────────────────────────────
#   中樞工單第一行必須是「已讀:中樞必讀 <modifiedTime> / 索引一頁 <modifiedTime>」,兩個時間戳與那兩個檔的現值逐字相符;
#   缺行、對不上、寫成日期(猜得到,不算證據)⇒ 該則工單不得執行。現值 = 本機檔 mtime 換 UTC、毫秒截斷
#   (Drive 的 modifiedTime 就是同步這個值;2026-10-24 實測 00_中樞必讀.md 2026-10-20T05:06:04.064Z 兩邊逐字相同)。
#   生效時點:編號 033 起(033 第四項第 2 點「不是例外清單」);027~032 不補登。
READ_FROM = 33
READ_LINE = re.compile(r'^已讀[::]\s*中樞必讀\s+(\S+)\s*/\s*索引一頁\s+(\S+)\s*$')


def drive_ts(p):
    t = os.stat(p).st_mtime
    d = datetime.datetime.fromtimestamp(t, datetime.timezone.utc)
    return d.strftime('%Y-%m-%dT%H:%M:%S') + '.%03dZ' % (d.microsecond // 1000)


def readline_problem(order_path, dc):
    """回 None(已讀行齊且時間戳逐字相符)或缺什麼的一句話。"""
    try:
        first = read(order_path).lstrip('﻿').split('\n', 1)[0].strip()
    except Exception as e:
        return '讀不到工單第一行(%s)' % type(e).__name__
    m = READ_LINE.match(first)
    if not m:
        return '第一行不是「已讀:中樞必讀 <時間戳> / 索引一頁 <時間戳>」(實得「%s」)' % first[:60]
    try:
        want = (drive_ts(os.path.join(dc, '00_中樞必讀.md')), drive_ts(os.path.join(dc, '1_規格', '00_索引_一頁.md')))
    except OSError as e:
        return '讀不到 00_中樞必讀.md / 00_索引_一頁.md 的現值(%s),不能判 ⇒ 不過' % type(e).__name__
    bad = []
    for name, got, w in (('中樞必讀', m.group(1), want[0]), ('索引一頁', m.group(2), want[1])):
        if got != w:
            bad.append('%s 寫 %s、現值 %s' % (name, got, w))
    return ('已讀行時間戳對不上:' + ';'.join(bad)) if bad else None


def c_readline(dc):
    ch = os.path.join(dc, '2_指令', CHANNEL)
    if not os.path.isdir(ch):
        return False, '沒有往來資料夾'
    names = os.listdir(ch)
    done = {n[:3] for n in names if re.match(r'\d{3}_執行端_回報_', n)}
    bad, n_chk = [], 0
    for n in sorted(names):
        m = re.match(r'(\d{3})_中樞_.*\.md$', n)
        if not m or int(m.group(1)) < READ_FROM or m.group(1) in done:
            continue
        n_chk += 1
        why = readline_problem(os.path.join(ch, n), dc)
        if why:
            bad.append('%s:%s' % (n[:3], why))
    if bad:
        return False, '未回報的中樞工單 %d 則中 %d 則已讀閘不過:%s' % (n_chk, len(bad), bad[:5])
    return True, '未回報的中樞工單(033 起)%d 則已讀行都對' % n_chk


# ── 第 22 項 · 中樞自驗段(往來 051 第一項)──────────────────────────────────────────
#   中樞工單(NNN_中樞_*.md)全文要有一段標題逐字是「## 中樞自驗」,底下至少 4 條編號項(「1.」起頭),每一條非空。
#   閘只看有沒有、空不空,不判內容對不對。缺段 / 條數少於 4 / 任一條空白 ⇒ 該則工單整則不得執行(order_gate 比照三欄缺)。
#   ``` 程式碼區塊裡的一律不算(抄錄不構成自驗段)。回報檔(NNN_執行端_回報_*.md)不適用。
#   生效時點:編號 051 起(051 第二節「不得回頭重發 050 以前的舊工單;050 照原樣跑」);`order_gate.py hubself` 不看編號(紅向用)。
HUBSELF_FROM = 51
# 標題後面只准跟一個括號說明(051 本檔是「## 中樞自驗(本則自己先照做一次)」,051 紅向 1 要它綠);「## 中樞自驗段落」之類不算
HUBSELF_HEAD = re.compile(r'(?m)^##[ \t]+中樞自驗[ \t]*(?:[(（][^\n()（）]*[)）])?[ \t]*$')
HUBSELF_NEXT = re.compile(r'(?m)^#{1,2}[ \t]')
HUBSELF_NUM = re.compile(r'(?m)^[ \t]*\d+\.(?=\s|$)')


def no_fence(text):
    """拿掉 ``` 區塊(整行以 ``` 開頭才是開 / 關;沒關上的一路算到尾)。"""
    out, inside = [], False
    for ln in text.split('\n'):
        if ln.lstrip().startswith('```'):
            inside = not inside
            continue
        if not inside:
            out.append(ln)
    return '\n'.join(out)


def hubself_problem(path):
    """回 None(有「## 中樞自驗」段且 ≥ 4 條編號項都非空,或不是中樞工單)或缺什麼的一句話。"""
    if not re.match(r'\d{3}_中樞_', os.path.basename(path)):
        return None
    try:
        text = no_fence(read(path))
    except Exception as e:
        return '讀不到工單(%s)' % type(e).__name__
    m = HUBSELF_HEAD.search(text)
    if not m:
        return '缺「## 中樞自驗」段'
    nx = HUBSELF_NEXT.search(text, m.end())
    sec = text[m.end():nx.start() if nx else len(text)]
    marks = list(HUBSELF_NUM.finditer(sec))
    bodies = []
    for i, k in enumerate(marks):
        body = sec[k.end():marks[i + 1].start() if i + 1 < len(marks) else len(sec)]
        body = '\n'.join(ln for ln in body.split('\n') if not re.fullmatch(r'\s*([-*_]\s*){3,}\s*', ln))   # 分隔線不算內容
        bodies.append(body.strip())
    empty = [i + 1 for i, b in enumerate(bodies) if not b]
    why = []
    if len(bodies) < 4:
        why.append('「## 中樞自驗」段只有 %d 條編號項(要 4 條)' % len(bodies))
    if empty:
        why.append('第 %s 條空白' % '、'.join(map(str, empty)))
    return ';'.join(why) or None


def c_hubself(dc):
    """22 未回報的中樞工單(051 起)要有「## 中樞自驗」段(往來 051 第一項)。"""
    ch = os.path.join(dc, '2_指令', CHANNEL)
    if not os.path.isdir(ch):
        return False, '沒有往來資料夾'
    names = os.listdir(ch)
    done = {n[:3] for n in names if re.match(r'\d{3}_執行端_回報_', n)}
    bad, n_chk = [], 0
    for n in sorted(names):
        m = re.match(r'(\d{3})_中樞_.*\.md$', n)
        if not m or int(m.group(1)) < HUBSELF_FROM or m.group(1) in done:
            continue
        n_chk += 1
        why = hubself_problem(os.path.join(ch, n))
        if why:
            bad.append('%s:%s' % (n[:3], why))
    if bad:
        return False, '未回報的中樞工單 %d 則中 %d 則中樞自驗段不過:%s' % (n_chk, len(bad), bad[:5])
    return True, '未回報的中樞工單(051 起)%d 則中樞自驗段都齊' % n_chk


def run(dc, given=None, today=None):
    res = [c1(dc, given), c2(dc), c3(dc), c4(dc), c5(dc), c6(dc), c7(dc), c8(dc), c_snapshot(dc, today), c9(dc, given), c_errbook(dc),
           c_checkpoint(dc), c_cite(dc, given), c_clause(dc), c_judge(dc, given), c_selfcheck(dc, today), c_packlist(dc), c_heredoc(dc), c_facts(dc),
           c_readline(dc), c_pw(dc), c_hubself(dc), c_prov(dc)]
    return res


# ── 23 數字與引用要帶出處(往來 060 第一項;只加,第 1~22 項一字不動)──────────────
# 工單(060 起)每一個執行項裡,出現具體數字(檔數 / 位元組 / 筆數 / 行號 / 百分比 / 時間長度)或檔案路徑的那一行,
# 同一行要有出處三種寫法之一:`實得:…` / `推導:…沒驗過` / 【未量】或【要先查】。缺 ⇒ 該項不過(order_gate exit 1)。
# 不算的行:三欄那三行、``` 區塊、乾跑表兩個標記之間、標題含「紅向」或「結果檔」的小節(寫的是測試動作與要產出的檔,不是事實斷言)。
# 「第 N 筆 / 項 / 條…」是編號不是量值;「」裡的字是引語不是量值 —— 兩者先抹掉再判數字。
PROV_FROM = 60
PROV_OK = re.compile(r'實得\s*[::]|推導\s*[::].*沒驗過|【未量】|【要先查】')
PROV_ID = re.compile(r'第\s*[\d,~～\-、\s]+\s*(?:筆|項|條|節|點|批|輪|部|段|道|件|次|則|欄|層|步|類|號|格|章|組|台|版|天|列)')
PROV_NUM = re.compile(r'(?<![\w.])\d[\d,]*(?:\.\d+)?\s*(?:個檔|筆|檔|位元組|bytes?|[KMG]B|b(?![A-Za-z])|%|％|分鐘|秒|小時|列|天)')
PROV_LINENO = re.compile(r'第\s*\d+\s*(?:[~～\-]\s*\d+\s*)?行|(?<![A-Za-z0-9])L\d+')
PROV_PATH = re.compile(r'[A-Za-z]:\\|[^\s`\\「」()(),、:;*|〈〉<>]+\\[^\s`「」]|[^\s`\\/「」()(),、:;*|〈〉<>]+?\.(?:md|py|csv|txt|json|bat|html|js|xlsx|db)(?![A-Za-z])')
PROV_COLS = re.compile(r'^\s*(?:[-*]\s*|\|\s*)\**(?:模組|規格節次|依據 Jim 哪一句)\**')
# 往來 071 第一項收窄:只有【描述現況】的子句要出處;【指派動作】【禁止動作】【工單要產生的新檔名】不要。
# 一行先抹掉「」引語,再照全形逗號 / 分號 / 句號 / 全形冒號切子句(半形逗號 / 冒號不切:數字千分位、磁碟代號);
# 子句有指派 / 禁止語(PROV_ACT)且沒有現況語(PROV_STATE)⇒ 該子句不判;其餘子句照 060 原判法判數字 / 行號 / 路徑。
# 兩者都有(例「現在已寫進 X 共 50 筆」)⇒ 照判,寧可多擋。
PROV_CLAUSE = re.compile('[，；;。：]')   # 全形逗號 / 全形分號 / 半形分號 / 句號 / 全形冒號
PROV_CODE = re.compile(r'`[^`]*`')                        # 反引號裡是路徑 / 檔名本身,不拿來判指派 / 現況語(例 `_已結案\`)
PROV_ACT = re.compile(r'不得|不要|不准|禁止|不碰|不殺|不關|不刪|不進|勿|一律|只留|把|將|請|寫|移|放|建|存|搬|落檔|量|跑|截圖|照抄|標出|列出|打開|改|刪|產生|⇒')
PROV_STATE = re.compile(r'現在|目前|現行|現有|共\s*\d|已|了|讀到|量到|實測|還剩|剩下|是|有\s*\d')


def item_text(text, title):
    """該項標題之後到下一個同級或更高級標題之前的全文(與 order_gate.item_section 同一判法)。"""
    hs = [(m.start(), len(m.group(1)), m.group(2), m.end()) for m in ITEM_HEAD.finditer(text)]
    for i, (pos, lv, t, end) in enumerate(hs):
        if t == title:
            stop = next((h[0] for h in hs[i + 1:] if h[1] <= lv), len(text))
            return text[end:stop]
    return None


def prov_problems(text, title):
    """回 [(該項內第幾行, 缺出處的東西, 那一行前 60 字)]。"""
    sec = item_text(text, title) or ''
    out, fence, dry, skip = [], False, False, False
    for i, ln in enumerate(sec.split('\n'), 1):
        if ln.lstrip().startswith('```'):
            fence = not fence
            continue
        if fence:
            continue
        if re.match(r'\s*<!--\s*乾跑表', ln):
            dry = '開始' in ln
            continue
        if dry:
            continue
        if re.match(r'\s*#{2,6}\s', ln):
            skip = bool(re.search(r'紅向|結果檔', ln))
            continue
        if skip or PROV_COLS.match(ln) or PROV_OK.search(ln):
            continue
        what = []
        for cl in PROV_CLAUSE.split(re.sub(r'「[^「」]*」', '', ln)):   # 往來 071 第一項:逐子句判,指派 / 禁止子句不要出處
            talk = PROV_CODE.sub('', cl)
            if PROV_ACT.search(talk) and not PROV_STATE.search(talk):
                continue
            bare = PROV_ID.sub('', cl)
            what += [m.group(0) for m in PROV_NUM.finditer(bare)] + [m.group(0) for m in PROV_LINENO.finditer(bare)]
            what += [m.group(0) for m in PROV_PATH.finditer(cl)]
        if what:
            out.append((i, what[:3], ln.strip()[:60]))
    return out


def c_prov(dc):
    """23 未回報的中樞工單(060 起)每一項:數字與引用要帶出處(往來 060 第一項)。"""
    ch = os.path.join(dc, '2_指令', CHANNEL)
    if not os.path.isdir(ch):
        return False, '沒有往來資料夾'
    names = os.listdir(ch)
    done = {n[:3] for n in names if re.match(r'\d{3}_執行端_回報_', n)}
    bad, n_chk = [], 0
    for n in sorted(names):
        m = re.match(r'(\d{3})_中樞_.*\.md$', n)
        if not m or int(m.group(1)) < PROV_FROM or m.group(1) in done:
            continue
        n_chk += 1
        t = read(os.path.join(ch, n))
        for title, _miss in order_items(t):
            for i, what, s in prov_problems(t, title):
                bad.append('%s〈%s〉項內第 %d 行 %s 沒有出處' % (n, title[:16], i, what))
    if bad:
        return False, '%d 處數字 / 引用沒有出處,例 %s' % (len(bad), bad[:3])
    return True, '' if n_chk else '0 則(母體空)'


def c_pw(dc):
    """21 密碼字串出現即紅(往來 043 第四項;另立,不改第 19 項):受管檔案(1_規格 / 2_指令 / 3_過程 / 5_產出 / 9_歸檔 / 程式樹)
    出現密碼字串 ⇒ 不過。比對字串不寫進本檔:由 tools\\pw_presence.py 從 D:\\smartpn-secrets\\pw_scan\\ 讀(DPAPI)。
    讀不到 / 解不開 ⇒ 不能舉證 ⇒ 不過。全樹約 4.4 萬檔、實測 5 分 41 秒(往來 052 第 43 筆:preflight 直接跑,不經 heavy.py)。"""
    import pw_presence
    ok, why, _hits = pw_presence.scan(dc)
    return ok, why


def line(res):
    return 'preflight 1~%d:' % len(res) + '/'.join(('過' + ('(%s)' % why if why else '')) if ok else '不過(%s)' % why for ok, why in res)


# 往來 035 第四項第 1 點:佇列空的輪只跑第 3、5、12 項(落檔與狀態一致性),其餘十六項跳過。項號 = run() 裡的順序。
ITEMS = {3: lambda dc, given, today: c3(dc), 5: lambda dc, given, today: c5(dc), 12: lambda dc, given, today: c_checkpoint(dc),
         21: lambda dc, given, today: c_pw(dc),         # 往來 043 第四項:可單獨跑(往來 052 第 43 筆:直接跑,不經 heavy.py)
         22: lambda dc, given, today: c_hubself(dc),    # 往來 051 第一項
         23: lambda dc, given, today: c_prov(dc)}       # 往來 060 第一項


def run_items(dc, items, given=None, today=None):
    """只跑指定項號(目前只開放 ITEMS 裡的三項);回 [(項號, ok, why)]。項號不在 ITEMS ⇒ 該項判不過(不默默略過)。"""
    out = []
    for n in items:
        f = ITEMS.get(n)
        if f is None:
            out.append((n, False, '項號 %d 沒有開放單獨跑' % n))
            continue
        try:
            ok, why = f(dc, given, today)
        except Exception as e:                      # 一項炸掉不得拖垮其餘兩項;照實判不過
            ok, why = False, '這一項跑到一半丟例外 %s: %s' % (type(e).__name__, str(e)[:120])
        out.append((n, ok, why))
    return out


def line_items(res):
    return 'preflight 簡化 %s:' % '、'.join(str(n) for n, _o, _w in res) + '/'.join(
        ('第 %d 項過' % n + ('(%s)' % why if why else '')) if ok else '第 %d 項不過(%s)' % (n, why) for n, ok, why in res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dc', default=r'D:\smartpn-datacenter\DC')
    ap.add_argument('--order', nargs='*')
    ap.add_argument('--items', help='只跑這幾項(逗號分隔,例 3,5,12;往來 035 第四項第 1 點)')
    a = ap.parse_args()
    if a.items:
        res = run_items(a.dc, [int(x) for x in a.items.split(',') if x.strip()], a.order)
        print(line_items(res))
        sys.exit(0 if all(ok for _n, ok, _w in res) else 1)
    res = run(a.dc, a.order)
    print(line(res))
    sys.exit(0 if all(ok for ok, _ in res) else 1)


if __name__ == '__main__':
    main()
