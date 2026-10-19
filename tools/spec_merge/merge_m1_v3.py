# -*- coding: utf-8 -*-
"""M1_IE 合併規格草稿 v3 產生器(文件工具,不是產品程式;只讀來源,只寫一份草稿)。
由 merge_v2.py 衍生(切條、類型、狀態、驗收、取代判法逐字沿用),依往來 001 第三項(46 張 + 10_SPEC)與 48 小時工單第三段改四處:
  ① 出處欄加「逐字」:誰 / 哪天 是從哪一行抓到的,附檔名 + 行號 + 原句;
  ② 10-17 手動折入 v2 的 5 條(定案_20261017、中樞裁示 C1、中樞裁示_0850 條 1、中樞裁 C7、C2)從 v2 原樣帶進來、插回原位、計入數字;
  ③ C9 三方矛盾(2026-10-19 重判):SPEC §5-6、SPEC §47-2、表格對齊基準 §一、定案_20261017 都標矛盾待裁;
  ④ 輸出 10_SPEC_合併版_草稿_v3.md。"""
import collections
import glob
import hashlib
import os
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import specparse as sp

D = 'D:/smartpn-datacenter/DC/1_規格/M1_IE/'
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')).replace(os.sep, '/') + '/'
OUT = os.environ.get('M1OUT') or (D + '10_SPEC_合併版_草稿_v3.md')
V2 = 'D:/smartpn-datacenter/DC/9_歸檔/10_SPEC_合併版_草稿_v2_作廢_被v3涵蓋.md'   # 2026-10-19 v3 涵蓋後歸檔;5 條手動條文從這裡帶
HEAD = re.compile(r'^(#{1,6})\s+(.*)$')


def read(p):
    with open(p, encoding='utf-8', newline='') as f:
        t = f.read()
    return [l.rstrip('\r') for l in t.split('\n')]


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


# ───────────── 3-1 編號判定 ─────────────
STRIP = re.compile(r'^[★\*\s§　`【\[「]+')
CN = '零一二三四五六七八九十百'


def num_id(title):
    """回 (label, kind);kind ∈ primary / part / ordinal / None。"""
    t = STRIP.sub('', title).replace('**', '')
    if re.match(r'^\d{4}[-/]\d{1,2}[-/]\d{1,2}', t):
        return None, None
    m = re.match(r'^第\s*([0-9%s]+)\s*部' % CN, t)
    if m:
        return '第%s部' % m.group(1), 'part'
    for rx in (r'^(條\s*\d+[a-z]?)', r'^(頁簽\s*\d+)', r'^(PR-\d+)', r'^(§?P-\d+(?:-\d+)*)', r'^(C-\d{2,5})(?!\d)', r'^(BT-\d+)'):
        m = re.match(rx, t)
        if m:
            return m.group(1).replace(' ', ''), 'primary'
    m = re.match(r'^功能\s*(\d+)', t)
    if m:
        return '功能%02d' % int(m.group(1)), 'primary'
    m = re.match(r'^(\d+(?:-[0-9A-Za-z]+)*)(?=[\s·:：(（,，.、]|$)', t)
    if m:
        return m.group(1), 'primary'
    m = re.match(r'^(第[%s]+節)' % CN, t)
    if m:
        return m.group(1), 'ordinal'
    m = re.match(r'^([%s]+(?:之[%s]+)?)\s*[·、.．]' % (CN, CN), t)
    if m:
        return m.group(1), 'ordinal'
    return None, None


def is_acc_title(title):
    t = STRIP.sub('', title).replace('**', '')
    lab, kind = num_id(title)
    if lab:
        t = re.sub(r'^[^·、.．:：\s]*[\s·、.．:：]+', '', t, count=1)
    t = STRIP.sub('', t)
    return bool(re.match(r'^驗收', t))


def has_body(lines):
    return any(l.strip() and not HEAD.match(l) for l in lines[1:])


# ───────────── 切條 ─────────────
TIAO = []        # 條
NONTIAO = []     # 非條文材料(前言、標題殼)
COVER = collections.defaultdict(list)   # file -> [(l0,l1)] 0-based 半開
SRCS = {}


class Tiao:
    def __init__(s, tid, file, l0, l1, lines, title):
        s.id, s.file, s.l0, s.l1, s.lines, s.title = tid, file, l0, l1, lines, title
        s.hist = []        # [(note, file, l0, l1, lines)]
        s.notes = []       # 修改紀錄的文字註記(結案記錄等)
        s.contra = []      # 矛盾待裁依據
        s.acc_extra = []   # 檔級驗收節(照抄)
        s.absorbed = False


def add_nontiao(kind, file, l0, l1, lines):
    NONTIAO.append((kind, file, l0, l1, lines))
    COVER[file].append((l0, l1))


# 10_SPEC
spec_p = D + '10_SPEC.md'
SL = read(spec_p)
SRCS['10_SPEC'] = spec_p
starts = []
for i, l in enumerate(SL):
    m = HEAD.match(l)
    if not m:
        continue
    lab, kind = num_id(m.group(2))
    if kind in ('primary', 'part'):
        starts.append((i, lab, m.group(2)))
seen = collections.Counter()
if starts[0][0] > 0:
    add_nontiao('前言', '10_SPEC', 0, starts[0][0], SL[:starts[0][0]])
for k, (s, lab, title) in enumerate(starts):
    e = starts[k + 1][0] if k + 1 < len(starts) else len(SL)
    seg = SL[s:e]
    if not has_body(seg):
        add_nontiao('標題殼', '10_SPEC', s, e, seg)
        continue
    seen[lab] += 1
    tid = 'SPEC §%s' % lab if seen[lab] == 1 else 'SPEC §%s(重複號#%d,行%d)' % (lab, seen[lab], s + 1)
    t = Tiao(tid, '10_SPEC', s, e, seg, title.strip())
    t.cid = lab
    TIAO.append(t)
    COVER['10_SPEC'].append((s, e))

# 修正單
AMEND_FILE_ACC = {}   # file -> [lines...] 檔級驗收節
amend_files = sorted(glob.glob(D + '歷史修正單/規格書修正單_*.md'), key=os.path.basename)
for f in amend_files:
    key = os.path.basename(f)[:-3]
    L = read(f)
    SRCS[key] = f
    FL = sp.fence_flags(L)
    hs = [(i, len(HEAD.match(l).group(1)), HEAD.match(l).group(2)) for i, l in enumerate(L) if not FL[i] and HEAD.match(l)]
    st = []
    accs = []
    for i, lv, ti in hs:
        if i == 0:
            continue
        if is_acc_title(ti):
            j = next((h[0] for h in hs if h[0] > i and h[1] <= lv), len(L))
            accs.append((i, j))
            continue
        lab, kind = num_id(ti)
        if kind:
            st.append((i, lab, ti))
    AMEND_FILE_ACC[key] = [(a, b, L[a:b]) for a, b in accs]
    if not st:
        t = Tiao(key, key, 0, len(L), L, L[0].lstrip('# ').strip())
        t.cid = key
        TIAO.append(t)
        COVER[key].append((0, len(L)))
        continue
    add_nontiao('前言', key, 0, st[0][0], L[:st[0][0]])
    sn = collections.Counter()
    for k, (s, lab, ti) in enumerate(st):
        e = st[k + 1][0] if k + 1 < len(st) else len(L)
        sn[lab] += 1
        tid = '%s §%s' % (key, lab) if sn[lab] == 1 else '%s §%s(重複號#%d)' % (key, lab, sn[lab])
        t = Tiao(tid, key, s, e, L[s:e], ti.strip())
        t.cid = lab
        TIAO.append(t)
        COVER[key].append((s, e))

# 權限總表 = 一條
pp = D + '權限總表.md'
PL = read(pp)
SRCS['權限總表'] = pp
t = Tiao('權限總表', '權限總表', 0, len(PL), PL, PL[0].lstrip('# ').strip())
t.cid = '權限總表'
TIAO.append(t)
COVER['權限總表'].append((0, len(PL)))

BYID = {t.id: t for t in TIAO}
assert len(BYID) == len(TIAO)


def find(pred):
    return [t for t in TIAO if pred(t)]


# ───────────── 3-2 取代(整條) ─────────────
REL_LOG = []
for t in TIAO:
    if t.file != '10_SPEC' or not t.cid.endswith('-1'):
        continue
    h = t.lines[0]
    if '已被' in h and '取代' in h and re.search(r'一個字不刪|一字不刪|原文', h):
        pc = t.cid[:-2]
        par = [p for p in TIAO if p.file == '10_SPEC' and p.cid == pc and p.l0 < t.l0 and not p.absorbed]
        if not par:
            continue
        p = par[-1]
        note = ('被取代的舊文字(原 %s 第 %d–%d 行)。取代依據 = 原 %s 標題逐字:「%s」。'
                '取代標記自述「上面原文一個字不刪」;本條條文欄已改寫最新版(原 %s 全文)。原文中未被該標題點名的部分,取代標記未說被取代。'
                % (p.id, p.l0 + 1, p.l1, t.id, h.lstrip('# ').strip(), t.id))
        p.hist.append((note, p.file, p.l0, p.l1, p.lines))
        p.lines, p.l0, p.l1 = t.lines, t.l0, t.l1
        p.cur_from = t.id
        t.absorbed = True
        REL_LOG.append((p.id, t.id, '10_SPEC 內取代標記'))


def absorb(old_id, new_id, basis):
    o, n = BYID[old_id], BYID[new_id]
    n.hist.append(('被取代的舊文字(原 %s,%s 第 %d–%d 行)。取代依據:%s' % (o.id, o.file, o.l0 + 1, o.l1, basis), o.file, o.l0, o.l1, o.lines))
    o.absorbed = True
    REL_LOG.append((new_id, old_id, basis))


absorb('SPEC §41-2', '規格書修正單_20261007_機器名稱 §一',
       '10_SPEC 41-2 標記「已被 2026-10-07 規格書修正單_20261007_機器名稱 ④ 取代」;該單第 9 行逐字「★④ 取代 `10_SPEC.md` 第 41 部 41-2」;第 11 行標題「一 · 二層選單的做法(★依 ④ 定案,取代 41-2)」')
absorb('規格書修正單_20261008b_總表頁簽補正 §一', '規格書修正單_20261008c_60與120對照表更正',
       '10-08b 第 6 行逐字「本節那張表與下面的防呆,已被 2026-10-08 規格書修正單_20261008c 取代」;10-08c 第 3 行逐字「★取代 `規格書修正單_20261008b_總表頁簽補正.md` 第一節那張表,以及該單第六節 (p)」;00_索引 C6 註「已標以 10-08c 為準」')

LIVE = [t for t in TIAO if not t.absorbed]

# ───────────── 3-2 單元內取代標記(部分取代)→ 解得開就記修改紀錄,解不開=矛盾待裁 ─────────────
SUP_RX = re.compile(r'(?<![·\w])已被[^\n]{0,100}?取代|已被本節取代|被本節取代')
RESOLVE = [re.compile(r'規格書修正單_\d{8}[bc]?'), re.compile(r'(?<!\d)\d{8}[bc]?'), re.compile(r'本節'),
           re.compile(r'第\s*\*{0,2}\s*\d+(?:\s*/\s*\d+)*\s*\*{0,2}\s*條'), re.compile(r'(?:C|BT|G)-\d{2,4}'),
           re.compile(r'(?<![\d-])\d{1,2}(?:-[0-9]+[a-z]?)+(?![\d-])'), re.compile(r'取代[:：]\s*$')]
for t in LIVE:
    for i, l in enumerate(t.lines):
        m = SUP_RX.search(l)
        if not m or '舊層 · 已被' in l:
            continue
        if re.search(r'標[:：]?\s*【\s*[★\*]*\s*已被|多了一行【已被|標【已被|只在它上面標|標[^\n]{0,3}【已被取代】|舊的標【', l):
            continue
        ctx = '\n'.join(t.lines[i:i + 4])
        res = None
        if re.search(r'取代\**\s*[:：]\s*$', l.rstrip()):
            res = '本條下文(該行以冒號接著寫取代後的處置)'
        for rx in ([] if res else RESOLVE):
            mm = rx.search(ctx)
            if mm:
                res = mm.group(0)
                break
        ln = t.l0 + i + 1
        if res:
            t.notes.append('本條內含部分取代標記(第 %d 行,逐字:「%s」),指向 %s;被標部分以指向處為準,其餘不受影響。' % (ln, l.strip()[:160], res.strip()))
        else:
            t.contra.append('第 %d 行取代標記逐字「%s」沒寫被誰取代,查不出取代關係' % (ln, l.strip()[:160]))

# 00_索引 矛盾清單
CL = '`3_過程\\08_CHANGE_LOG.md` C-1468 逐字:「依據:`中樞裁示_20261014_走查九項缺陷歸屬與四條矛盾結案` 五 · C1(帳號管理條 6 逐字「不得寫進任何檔案或程式碼」勝)。make_db.py 只建空結構(0 帳號)、install_129.py 拿掉預設密碼常數與 admin 登入檢查…」'
STEP = '`5_產出\\更新包\\SmartPN_Install_129\\00_逐步記錄.md` 第 244 行逐字:「五 C1:安裝不建 admin、原始碼 0 處預設密碼字面值(追蹤檔 944 個),5140 刪 7 帳號(…);C3、C7 結案;C8:10-04 單第 4 條(僅 YINGHUI)與第 9 條(僅成型 UV)標【已被…取代】,其餘 9 條標【仍有效】。」'
for t in LIVE:
    if t.file == '規格書修正單_20261007_帳號管理' and re.search('條\\s*6|條\\s*9|\\|\\s*(6|9)\\s*\\|', '\n'.join(t.lines)):
        t.notes.append('00_索引 矛盾 C1(帳號管理 條 6、條 9 vs 129 安裝包預設密碼)2026-10-14 已結案,照結案結果:帳號管理條 6 勝。' + CL)
    if t.file == '規格書修正單_20261007_預設版本與資料清理':
        t.notes.append('00_索引 矛盾 C3(5140 不放測試資料 vs Jim 10-08 口頭例外)2026-10-14 已結案。' + STEP + '(結案內容的中樞裁示原文本機未找到,只有此結案記錄。)')
    if t.id == '權限總表':
        t.notes.append('00_索引 矛盾 C7(第 36 列 vs 程式)2026-10-14 已結案:同日逐步記錄第 243 行逐字「二 權限總表:第 24 列補 editor 掛 ART(F-028);第 36 列拆 36a 檔案匯入 / 36b 分區匯入,出處 15-6a-1 更正;補「共 32 列(1~12、20~39)」。」')
    if t.file == '規格書修正單_20261004':
        t.notes.append('00_索引 矛盾 C8(20261004 vs 後續單)2026-10-14 已結案:' + STEP + ' 本單表內各列已逐列加註【仍有效】/【已被…取代】。')
    if t.id == '規格書修正單_20261007_正式站與上線順序 §二':
        t.contra.append('00_索引 矛盾 C2(未結案)逐字:「20261007_正式站與上線順序 第二節(備份:129 本機+共享兩份) vs 20261008 當日做法(本機一份,共享暫未開通)| 備份份數 | 規格要兩份,現場先只存本機;現況偏離規格,無明文豁免」')

# ───────────── 3-3 狀態 ─────────────
def norm(s):
    return re.sub(r'[★\s#*`「」『』【】〈〉\[\]\(\)（）:：·,，。;;、\-—_/\\|.]+', '', s)


def tiao_at(file, line1):
    """file 的第 line1 行(1-based)現在屬於哪一條(含被吸收者 → 吸收它的條)。"""
    for t in TIAO:
        if t.file == file and t.l0 < line1 <= t.l1 and not t.absorbed:
            return t
        for (_, hf, a, b, _) in t.hist:
            if hf == file and a < line1 <= b and not t.absorbed:
                return t
    for t in TIAO:
        if t.absorbed:
            continue
        for (_, hf, a, b, _) in t.hist:
            if hf == file and a < line1 <= b:
                return t
    # 被吸收但吸收者記在 hist
    for t in LIVE:
        if t.file == file and getattr(t, 'cur_from', None):
            pass
    return None


def heading_line(file, cite):
    L = read(SRCS[file])
    nc = norm(cite)[:14]
    for i, l in enumerate(L):
        m = HEAD.match(l)
        if m and nc and norm(m.group(2)).startswith(nc):
            return i + 1
    return None


AMEND_KEYS = [k for k in SRCS if k.startswith('規格書修正單_')]


def amend_key(tok):
    t = tok.strip('`').replace('.md', '').replace('規格書修正單_', '').replace('修正單_', '')
    for k in AMEND_KEYS:
        if k.replace('規格書修正單_', '') == t:
            return k
    for k in AMEND_KEYS:
        if t and t in k:
            return k
    return None


IMPL = collections.defaultdict(list)
FEATLIST = os.environ.get('FEATLIST') or (D + '既有功能清單.md')
fl = read(FEATLIST)
for row in fl:
    mL = re.match(r'^\|\s*L(\d+)', row)
    if not mL or int(mL.group(1)) > 23:     # 只認 L01~L23
        continue
    cells = [c.strip() for c in row.strip().strip('|').split('|')]
    lid, cite = cells[0], cells[6]
    for part in re.split(r';|;', cite):
        hit = []
        m = re.search(r'10_SPEC\.md 行(\d+)〈(.*?)〉', part)
        if m:
            ln = heading_line('10_SPEC', m.group(2))
            if ln:
                tt = tiao_at('10_SPEC', ln)
                if tt:
                    hit.append(tt)
        if '權限總表' in part:
            hit.append(BYID['權限總表'])
        m = re.search(r'`?(?:規格書)?修正單_([^\s`〈]+?)\.md`?', part)
        if m and '權限總表' not in part:
            k = amend_key(m.group(1))
            if k:
                units = [t for t in LIVE if t.file == k]
                pick = []
                for mm in re.finditer(r'頁簽\s*(\d+)', part):
                    pick += [t for t in units if t.cid == '頁簽%s' % mm.group(1)]
                if not pick:
                    for mm in re.finditer(r'第([%s]+)節' % CN, part):
                        pick += [t for t in units if t.cid == mm.group(1)]
                if not pick:
                    mm = re.search(r'行(\d+)', part)
                    if mm:
                        tt = tiao_at(k, int(mm.group(1)))
                        if tt:
                            pick.append(tt)
                if not pick and len(units) == 1:
                    pick = units
                hit += pick
        for tt in hit:
            if lid not in IMPL[tt.id]:
                IMPL[tt.id].append(lid)

FUNC = {}
for row in read(D + '11_功能總表.md'):
    m = re.match(r'^\|\s*(\d+)\s*\|', row)
    if m:
        FUNC[int(m.group(1))] = row
for t in LIVE:
    m = re.match(r'功能(\d+)$', t.cid)
    if m and int(m.group(1)) in FUNC:
        r = FUNC[int(m.group(1))]
        if re.search(r'實作未做|實作無此端點|壞的', r):
            t.func_note = '11_功能總表 列 %s 自載「%s」⇒ 對不上,改查程式' % (m.group(1), re.search(r'實作未做|實作無此端點|壞的', r).group(0))
        else:
            IMPL[t.id].append('11_功能總表 列%s' % m.group(1))

# 程式入口語料
def git_ls():
    p = subprocess.run(['git', '-C', REPO, 'ls-files'], capture_output=True, encoding='utf-8', errors='replace')
    return p.stdout.splitlines()


files = git_ls()
app_src = open(REPO + 'flask_backend/app.py', encoding='utf-8', errors='replace').read()
mods = set(re.findall(r'^\s*(?:from|import)\s+([A-Za-z_]\w*)', app_src, re.M))
py = ['flask_backend/app.py', 'flask_backend/database.py', 'flask_backend/migrate.py'] + \
     ['flask_backend/%s.py' % m for m in mods if 'flask_backend/%s.py' % m in files]
fe = [f for f in files if '/' not in f and f.endswith(('.html', '.js')) and not re.search(r'test|spec_gate|bfs', f)]
CORPUS = {}
for f in sorted(set(py + fe)):
    try:
        CORPUS[f] = open(REPO + f, encoding='utf-8', errors='replace').read()
    except OSError:
        pass
ROUTES = {}
for m in re.finditer(r'@app\.route\(\s*[\'"]([^\'"]+)[\'"]', app_src):
    ROUTES[re.sub(r'<[^>]+>', '<>', m.group(1)).rstrip('/')] = m.group(1)
HTMLS = {f for f in files if '/' not in f and f.endswith('.html')}
BAD_TOK = re.compile(r'^(test_|verify_|_c\d|drill|tools|check_|run_|scan_|tmp|_tmp)|\.(py|md|json|txt|csv|db|bat|ps1)$')


def word_in_corpus(tok):
    rx = re.compile(r'(?<![\w-])%s(?![\w-])' % re.escape(tok))
    for f, s in CORPUS.items():
        if rx.search(s):
            return f
    return None


def code_check(text):
    searched, found = [], []
    for m in re.finditer(r'(?<![\w\\.:/])(/api/[\w\-<>/:.]+|/[a-z][\w\-]*(?:/[\w\-<>:]+)*)', text):
        tok = m.group(1).rstrip('/.,:')
        nk = re.sub(r'<[^>]+>', '<>', tok)
        if nk in ROUTES:
            searched.append(tok)
            found.append((tok, 'app.py 路由'))
        elif tok.startswith('/api/'):
            # 前綴不完整的(如 /api/ie/import/search 寫法)也算查過
            pref = [r for r in ROUTES if r.startswith(nk)]
            searched.append(tok)
            if pref:
                found.append((tok, 'app.py 路由 %s' % ROUTES[pref[0]]))
    for m in re.finditer(r'(?<![\w\-])([\w\-]+\.html)\b', text):
        tok = m.group(1)
        searched.append(tok)
        if tok in HTMLS:
            found.append((tok, '畫面檔'))
    for m in re.finditer(r'`([A-Za-z_][A-Za-z0-9_]*_[A-Za-z0-9_]+)(?:\(\))?`', text):
        tok = m.group(1)
        if len(tok) < 4 or BAD_TOK.search(tok) or tok in searched:
            continue
        # 只有【小寫 snake、不像帳號 / 日期 / 資料夾】的才當資料表欄位名,可做反向證據;其餘只做正向證據
        tablish = bool(re.match(r'^[a-z][a-z0-9_]*$', tok)) and len(re.findall(r'\d', tok)) <= 2 and \
            not re.match(r'^(mgr|editor|admin|viewer|manager|agent|bk|shots|snap|pack|ie\d)_', tok)
        if tablish:
            searched.append(tok)
        w = word_in_corpus(tok)
        if w:
            found.append((tok, w.replace('flask_backend/', '')))
    for m in re.finditer(r'`([a-z][a-z0-9]*(?:-[a-z0-9]+)+)`', text):
        tok = m.group(1)
        if re.match(r'^(c|bt|g|pr|f)-\d', tok) or tok in searched:
            continue
        w = word_in_corpus(tok)
        if w and not w.endswith('.py'):
            found.append((tok, w))
    # 畫面字面(「」內 3~10 字、無標點):只當正向證據 —— 找到 = 畫面上有這個節點;找不到不算「點名了卻沒有」
    for m in re.finditer(r'「([^「」\s,，。;;:：、!?！？]{3,10})」', text):
        tok = m.group(1)
        for f, s in CORPUS.items():
            if f.endswith(('.html', '.js')) and tok in s:
                found.append(('「%s」' % tok, f + ' 畫面字面'))
                break
    # 去重
    seenf, fo = set(), []
    for x in found:
        if x[0] not in seenf:
            seenf.add(x[0])
            fo.append(x)
    return list(dict.fromkeys(searched)), fo


# ───────────── 狀態(四選一:已實作 / 未實作 / 已移除 / 狀態待查;只對規則類)─────────────
# 只認【已完成】的移除語(收掉了 / 拿掉了 / 已移除 / 已被產品移除 / 不再使用…);前 20 字內有否定(不得 / 沒有被 / 不是 / 未)的不算
RM_W = re.compile(r'收掉了|拿掉了|移除了|刪掉了|已(?:經)?(?:被)?(?:產品)?(?:收掉|拿掉|移除|刪掉|廢除|下架)|不再使用')
NEG = re.compile(r'不得|沒有被|沒被|不是|不能|不可|未|別|勿|免得|讀成')


def rm_hit(l, start=0, window=None):
    seg = l[start:start + window] if window else l[start:]
    for m in RM_W.finditer(seg):
        a = start + m.start()
        if not NEG.search(l[max(0, a - 20):a]):
            return m
    return None


SRC_LINES = {k: read(p) for k, p in SRCS.items()}
RM_LINES = [(k, i + 1, l) for k, LL in SRC_LINES.items() for i, l in enumerate(LL) if RM_W.search(l)]
CORPUS_RM = [(f, i + 1, l) for f, s in CORPUS.items() for i, l in enumerate(s.splitlines()) if RM_W.search(l)]
REMOVED_FUNC = {}
for row in read(D + '11_功能總表.md'):
    m = re.match(r'^\|\s*(\d+)\s*·[^|]*已被[^|]*取代', row)
    if m:
        REMOVED_FUNC[int(m.group(1))] = row


def removed_by_ref(t):
    """別處(不是本條自己)用條號點名本條,條號後 6 字內緊接已完成的移除語,且前面沒有否定。"""
    if t.file != '10_SPEC' or not re.match(r'\d+-', t.cid):     # 單一數字條號(如「4」)會撞到 H4、第 4 列,不做引用比對
        return None
    rx = re.compile(r'(?<![A-Za-z0-9\-.])%s(?![\d\-]|[a-z])' % re.escape(t.cid))
    for (k, ln, l) in RM_LINES:
        for m in rx.finditer(l):
            if NEG.search(l[max(0, m.start() - 20):m.start()]):
                continue
            if rm_hit(l, m.end(), 6 + 8) and tiao_at(k, ln) is not t:
                return k, ln, l.strip()
    return None


def removed_token(tok):
    for (f, ln, l) in CORPUS_RM:
        i = l.find(tok)
        if i >= 0 and rm_hit(l, i):
            return '%s 第 %d 行' % (f.replace('flask_backend/', ''), ln), l.strip()
    for (k, ln, l) in RM_LINES:
        i = l.find(tok)
        if i >= 0 and rm_hit(l, i, len(tok) + 20):
            return '%s 第 %d 行' % (os.path.basename(SRCS[k]), ln), l.strip()
    return None


def judge(t):
    m = re.match(r'功能(\d+)$', t.cid)
    if m and int(m.group(1)) in REMOVED_FUNC:
        return '已移除', '先查移除:`11_功能總表.md` 列 %s 逐字「%s」' % (m.group(1), REMOVED_FUNC[int(m.group(1))].strip()[:160])
    r = removed_by_ref(t)
    if r:
        return '已移除', '先查移除:`%s` 第 %d 行點名本條並寫收掉,逐字「%s」' % (os.path.basename(SRCS[r[0]]), r[1], r[2][:160])
    if IMPL.get(t.id):
        return '已實作', '先查移除:無;對上 ' + '、'.join(IMPL[t.id]) + '(`%s` L01~L23 出處欄 / `11_功能總表.md`)' % os.path.basename(FEATLIST)
    searched, found = code_check('\n'.join(t.lines))
    pre = '先查移除:無;' + ((getattr(t, 'func_note', '') + ';') if getattr(t, 'func_note', '') else 'L01~L23、11_功能總表 對不上;')
    if found:
        return '已實作', pre + '程式入口查得到:' + '、'.join('`%s`(%s)' % f for f in found[:4]) + ('…等 %d 個' % len(found) if len(found) > 4 else '')
    if searched:
        for s in searched:
            ev = removed_token(s)
            if ev:
                return '已移除', '先查移除:條文點名的 `%s` 在產品碼 0 命中,且 %s 寫收掉,逐字「%s」' % (s, ev[0], ev[1][:160])
        return '未實作', pre + '條文點名的入口在產品碼 0 命中、也查不到收掉的記載:' + '、'.join('`%s`' % s for s in searched[:6]) + ('…等 %d 個' % len(searched) if len(searched) > 6 else '')
    return '狀態待查', pre + '條文內沒有可查的端點 / 畫面檔 / 資料表欄位名'

# ───────────── 3-4 驗收、紅向 ─────────────
FACT_H = re.compile(r'實得|現況|據實|沒有\W{0,6}做|不涵蓋|依據|出處|原話|為什麼|根因|已知限制|動了哪|改了什麼|改前|證據|母體是|母體 —|追記|總計|從哪裡來|在解什麼|定義|背景|歷史|紀錄|記錄|量表|行號|爆炸半徑|現有測試|螢幕實得|來源逐份|這一輪動了|做的是哪一條|落到哪|說明|對照表|三案|三個實例|清單')
NORM_W = re.compile(r'必須|不得|一律|禁止|不可|不准|只能|才准|才能|須|應該|應當|規定|規則|裁定|定版|寫死|要改|改成|擋|公式|算法|計算|加總|更正')


def classify(t):
    head = t.lines[0] if t.lines else ''
    hm = HEAD.match(head)
    ht = hm.group(2) if hm else head
    ht = re.sub(r'[(（][^()（）]*[)）]', '', ht)          # 括號裡的出處註(依據①、C-xxx…)不算標題本義
    fm = None if str(t.cid).startswith(('條', '功能')) else FACT_H.search(ht)   # 修正單「條 N」與 31 部「功能 NN」是條文 / 功能定義,不吃標題判
    if fm and not re.search(r'條文|規則|規定|裁定|定版|規矩', ht):
        return 'fact', '標題含「%s」⇒ 事實陳述/背景說明' % fm.group(0)
    FL = sp.fence_flags(t.lines)
    for i, l in enumerate(t.lines):
        if FL[i]:
            continue
        m = NORM_W.search(l)
        if m:
            return 'rule', '第 %d 行有規範用語「%s」⇒ 行為規定' % (t.l0 + i + 1, m.group(0))
    return 'fact', '全條(非程式碼段)沒有規範用語(必須/不得/一律/禁止/不可/只能/規定/規則/裁定…)⇒ 事實陳述'


def blocks(t, rx):
    u = {'lines': t.lines, 'l0': t.l0 + 1, 'nofence': t.file == '10_SPEC'}
    return sp.find_label_blocks(u, rx, maxlines=10 ** 6)


for t in LIVE:
    t.kind, t.kind_basis = classify(t)
    t.type = '規則' if t.kind == 'rule' else '紀錄'
    t.type_basis = t.kind_basis.replace('⇒ 行為規定', '⇒ 規則(規定系統該怎麼做 / 該擋什麼 / 該算什麼)').replace('⇒ 事實陳述/背景說明', '⇒ 紀錄').replace('⇒ 事實陳述', '⇒ 紀錄')
    if t.type == '規則':
        t.status, t.status_basis = judge(t)
    else:
        t.status, t.status_basis = None, ''
    t.acc = blocks(t, sp.LABEL_ACC)
    t.red = blocks(t, sp.LABEL_RED)
    if t.file in AMEND_FILE_ACC and AMEND_FILE_ACC[t.file]:
        own = [b for b in t.acc if not any(a < b[0] <= bb for a, bb, _ in AMEND_FILE_ACC[t.file])]
        if not own:
            t.acc_extra = AMEND_FILE_ACC[t.file]
    if t.acc or t.acc_extra:
        t.acc_cls = '照抄'
    elif t.kind == 'rule':
        t.acc_cls = '驗收缺'
    else:
        t.acc_cls = '不需驗收'
    if t.red:
        t.red_cls = '照抄'
    elif t.kind == 'rule':
        t.red_cls = '紅向缺'
    else:
        t.red_cls = '不適用(事實陳述)'


# ───────────── 出處 ─────────────
def provenance(t):
    """誰 / 哪天 / 節次 + 逐字:先找本條前 10 行,再找該單開頭 10 行,再找檔名;抓到的那一行原句照錄。"""
    fn = os.path.basename(SRCS[t.file])
    blobs = [(t.l0 + i + 1, l) for i, l in enumerate(t.lines[:10])]
    pre = []
    if t.file != '10_SPEC' and t.file != '權限總表':
        pre = [(i + 1, l) for i, l in enumerate(read(SRCS[t.file])[:10])]
    pats_who = [r'誰[:：]\s*\**\s*(Jim|中樞|執行端)', r'(Jim|中樞)\s*(?:20\d\d-\d\d-\d\d|裁|定稿|逐字|親|拍板|口頭)', r'·\s*(中樞|Jim)\s*·']
    who = wsrc = None
    for seq in (blobs, pre):
        for ln, l in seq:
            for pt in pats_who:
                m = re.search(pt, l)
                if m:
                    who, wsrc = m.group(1), (ln, l)
                    break
            if who:
                break
        if who:
            break
    date = dsrc = None
    for seq in (blobs, pre):
        for ln, l in seq:
            m = re.search(r'20\d\d-\d\d-\d\d', l) or re.search(r'(20\d\d)(\d\d)(\d\d)', l)
            if m:
                date = m.group(0) if '-' in m.group(0) else '%s-%s-%s' % m.groups()
                dsrc = (ln, l)
                break
        if date:
            break
    if not date:
        m = re.search(r'(20\d\d)(\d\d)(\d\d)', fn)
        if m:
            date, dsrc = '%s-%s-%s' % m.groups(), ('檔名', fn)
    cn = None
    for seq in (blobs, pre):
        for ln, l in seq:
            m = re.search(r'C-\d{2,5}', l)
            if m:
                cn = m.group(0)
                break
        if cn:
            break
    quotes = []
    for src in (wsrc, dsrc):
        if src and src not in quotes:
            quotes.append(src)
    q = ';'.join(('`%s` %s「%s」' % (fn, '檔名' if a == '檔名' else '第 %d 行' % a, b.strip().replace('|', '/')[:120])) for a, b in quotes)
    head = '誰:%s;哪天:%s;節次:%s' % (who or '原文未載', date or '原文未載', cn or '原文未載')
    return head + (' — 逐字:' + q if q else ' — 逐字:原文未載(查了本條前 10 行%s)' % ('、該單開頭 10 行、檔名' if pre else ''))


for t in LIVE:
    t.prov = provenance(t)

# ───────────── 輸出 ─────────────
def fence(lines):
    mx = 3
    for l in lines:
        m = re.match(r'^\s*(~+|`+)', l)
        if m:
            mx = max(mx, len(m.group(1)))
    return '~' * (mx + 1)


def emit_block(out, lines):
    f = fence(lines)
    out.append(f)
    out.extend(lines)
    out.append(f)


C9_TXT = ('C9 欄位對齊三方矛盾(2026-10-19 往來 001 第七項重判,`5_產出\\C9欄位對齊_三方並列重判_20261019.md`):'
          '① `2-27` 表格對齊基準 條 1~3「文字欄靠左…數字欄靠右…操作欄置中」(全系統)、'
          '② 10_SPEC L1095 §5-6「窄數值 右對齊」與 L19296 §47-2 條 3「數字靠右」、'
          '③ 定案_20261017 Jim「數字類的都居中」(IE 總表);三份都沒有明文取代語點名對方 → 三方都留,交 Jim 裁')
for t in LIVE:
    if t.id in ('SPEC §5-6', 'SPEC §47-2', '規格書修正單_20261009_表格對齊基準 §一') and t.type == '規則':
        t.contra.append(C9_TXT)
RULES = [t for t in LIVE if t.type == '規則']
RECS = [t for t in LIVE if t.type == '紀錄']
MANUAL_ANCHOR = {'SPEC §5-7-a': ['定案_20261017 §一'],
                 '規格書修正單_20261007_帳號管理 §二': ['中樞裁示_20261014 §五 C1', '中樞裁示_20261012_0850 條 1'],
                 '權限總表': ['中樞裁_20261017 C7', '中樞裁_20261017 C2']}


def v2_blocks():
    t2 = read(V2)
    starts = [i for i, l in enumerate(t2) if l.startswith('## 條號:')]
    end_rules = next(i for i, l in enumerate(t2) if l.startswith('# 附錄 A'))
    out = {}
    for k, a in enumerate(starts):
        b = starts[k + 1] if k + 1 < len(starts) and starts[k + 1] < end_rules else end_rules
        out[t2[a][len('## 條號:'):]] = t2[a:b]
    return out


V2B = v2_blocks()
MANUAL = {}
for anc, pref in MANUAL_ANCHOR.items():
    lst = []
    for p in pref:
        hit = [k for k in V2B if k.startswith(p)]
        assert len(hit) == 1, (p, hit)
        blk = list(V2B[hit[0]])
        while blk and blk[-1].strip() in ('', '---'):
            blk.pop()
        if hit[0].startswith('定案_20261017'):
            i = next(j for j, l in enumerate(blk) if l.startswith('- **狀態**'))
            blk.insert(i + 1, '  - 矛盾依據(2026-10-19 加):' + C9_TXT)
        lst.append((hit[0], blk))
    MANUAL[anc] = lst
MAN_ALL = [b for v in MANUAL.values() for b in v]


def man_field(blk, name):
    for l in blk:
        if l.startswith('- **%s**' % name):
            return l
    return ''


MAN_STATUS = collections.Counter()
MAN_CONTRA = 0
for _, blk in MAN_ALL:
    st = man_field(blk, '狀態')
    if '矛盾待裁' in st:
        MAN_CONTRA += 1
    for k in ('已實作', '未實作', '已移除', '狀態待查'):
        if k in st:
            MAN_STATUS[k] += 1
            break
C = collections.Counter(t.status for t in RULES) + MAN_STATUS
NC = sum(1 for t in RULES if t.contra) + MAN_CONTRA
NACC = sum(1 for t in RULES if t.acc_cls == '驗收缺') + sum(1 for _, b in MAN_ALL if '驗收缺' in man_field(b, '驗收方式'))
NCP = sum(1 for t in RULES if t.acc_cls == '照抄') + sum(1 for _, b in MAN_ALL if '照抄' in man_field(b, '驗收方式'))
NRED = sum(1 for t in RULES if t.red_cls == '紅向缺') + sum(1 for _, b in MAN_ALL if '紅向缺' in man_field(b, '紅向'))
RECC = [t for t in RECS if t.contra]
o = []
o.append('# M1_IE 合併規格 v3(草稿)')
o.append('')
o.append('> **草稿,不取代 `10_SPEC.md`。** 依往來 `2_指令\\00_中樞與執行端往來\\001_中樞_復工與兩處查錯_20261019.md` 第三項(來源 = `10_SPEC.md` + `歷史修正單\\` 46 張;另含 `權限總表.md` 與 10-17 手動折入 5 條)產生,%s。產生器 `tools/spec_merge/merge_m1_v3.py`(由 merge_v2.py 衍生,切條 / 類型 / 狀態 / 驗收 / 取代判法逐字沿用;改的四處見產生器檔頭)。' % time.strftime('%Y-%m-%d %H:%M'))
o.append('> 上一版 `10_SPEC_合併版_草稿_v2.md`(10-15 產、10-17 手動加 5 條)。本版與它的差別:出處欄加逐字、C9 三方矛盾、5 條手動條文改由產生器帶入並計數。')
o.append('> 舊版 `10_SPEC_合併版_草稿_20261014_粒度錯誤作廢.md` 留作對照。狀態判定所用功能清單:`%s`。' % os.path.basename(FEATLIST))
o.append('')
o.append('## 數字')
o.append('')
o.append('| 總條數(規則) | 已實作 | 未實作 | 已移除 | 狀態待查 | 矛盾待裁 | 驗收缺(不含不需驗收) | 驗收照抄 | 紅向缺 | 紀錄(附錄 C,不計入) |')
o.append('|---|---|---|---|---|---|---|---|---|---|')
o.append('| %d | %d | %d | %d | %d | %d | %d | %d | %d | %d |' % (len(RULES) + len(MAN_ALL), C['已實作'], C['未實作'], C['已移除'], C['狀態待查'], NC, NACC, NCP, NRED, len(RECS)))
o.append('')
o.append('規則類的驗收只有兩種:照抄或驗收缺(「不需驗收」的都已歸紀錄)。「矛盾待裁」與狀態並存:該條狀態欄寫「矛盾待裁」,實作判定照寫在後面,四種狀態仍各自計數(不留空)。')
o.append('')
o.append('## 本版怎麼切條、怎麼判(逐條寫死)')
o.append('')
for s in [
    '一條 = 標題帶編號的單位。認的編號:`8-4-12` 這類數字連號、`第 N 部`、`條 N`、`頁簽 N`、`§P-N`、`PR-N`、`C-N`、`BT-N`、`功能 NN`;修正單裡的中文序號(`一 ·`、`第一節`)也是編號。',
    '10_SPEC 裡的中文序號小節(`#### 三 · 驗收` 這類)是有編號條文底下的分段,不獨立,附在最近的有編號條文底下;沒有編號的標題與段落同樣附上去。',
    '表格每一列不是一條,整張表跟著它所在的條走。整份只有一張表、沒有編號標題的修正單(如 `規格書修正單_20261004`)整份算一條;`權限總表` 整份一條。',
    '標題殼(有編號但底下沒有任何內文)、各檔開頭的前言 / 依據 / 出處註記不是條,原文逐字放在附錄 A。',
    '修正單裡標題是「驗收」的節不是條,是該單的驗收:原文留在最近的上一條裡(不搬動),並在該單每一條的驗收欄照抄。',
    '取代:10_SPEC 內「X-1 已被修正單…取代 —— 上面原文一個字不刪」這種,X-1 是最新版,條文欄寫 X-1,舊 X 全文進該條修改紀錄;10_SPEC 41-2 → 機器名稱單 一;10-08b 一 → 10-08c。其餘部分取代的標記留在原條,修改紀錄寫指向;標記沒寫被誰取代的,狀態寫「矛盾待裁」。',
    '00_索引 矛盾 C1、C3、C7、C8 照 10-14 結案寫進該條修改紀錄,不列矛盾;C2 未結案,列矛盾待裁;C4、C5 的兩方都不在本合併來源內,不適用;C6 由 10-08c 第 3 行明文取代,查得清楚。',
    '類型(規則 / 紀錄):標題(去掉括號裡的出處註)含「實得 / 現況 / 據實 / 依據 / 出處 / 原話 / 為什麼 / 根因 / 沒有做的 / 已知限制 / 動了哪 / 改了什麼 / 證據 / 歷史 / 紀錄 / 說明…」且不含「條文 / 規則 / 規定 / 裁定 / 定版」⇒ 紀錄(修正單的「條 N」、31 部的「功能 NN」不吃標題判);否則條內(程式碼段除外)出現「必須 / 不得 / 一律 / 禁止 / 不可 / 只能 / 規定 / 規則 / 裁定 / 擋 / 公式 / 計算 / 加總 / 更正…」⇒ 規則;都沒有 ⇒ 紀錄。每條寫了判在哪一個字、哪一行。紀錄類放附錄 C,不計入總條數,不判狀態、不判驗收。',
    '狀態(只判規則類,四選一,依序):① 先查移除 —— `11_功能總表.md` 該功能列寫「已被…取代」(沒有這個功能),或別處用條號點名本條、條號後緊接已完成的移除語(收掉了 / 拿掉了 / 已移除 / 已被產品移除 / 不再使用…;前 20 字內有「不得 / 沒有被 / 不是 / 未 / 讀成」的不算)⇒ 已移除;② 被功能清單 L01~L23 的出處欄指到,或 `功能 NN` 且 `11_功能總表.md` 第 NN 列沒寫「實作未做 / 無此端點 / 壞的」⇒ 已實作;③ 抽條文點名的端點(對 app.py 路由)、畫面檔、反引號裡的資料表 / 欄位 / 函式名 / 畫面節點 id,在產品碼(app.py、database.py、migrate.py、app.py 匯入的模組、根目錄畫面 html/js)裡找,有一個找到 ⇒ 已實作;點名了但全 0 命中 ⇒ 再查該名字在產品碼或規格裡有沒有「收掉…」的記載,有 ⇒ 已移除,沒有 ⇒ 未實作(只有端點、畫面檔、小寫 snake 名算「點名」;其餘只當找到時的正向證據);④ 條文沒點名任何可查的入口 ⇒ 狀態待查(附錄 B)。',
    '驗收:條內有「驗收 / 驗法 / 怎麼驗 / 機械判準」標示的段落或子節 ⇒ 照抄;沒有 ⇒ 驗收缺。紅向:有「紅向」標示段 ⇒ 照抄;沒有 ⇒ 紅向缺。',
]:
    o.append('- ' + s)
o.append('')
o.append('## 來源(sha256)')
o.append('')
for k, p in SRCS.items():
    o.append('- `%s` %s' % (p.replace(D, ''), sha(p)[:16]))
o.append('')
o.append('---')
o.append('')
o.append('# 條文(規則類)')
o.append('')


def emit_text_and_hist(o, t):
    o.append('- **條文逐字**%s:' % ('(最新版 = 原 %s)' % t.cur_from if getattr(t, 'cur_from', None) else ''))
    emit_block(o, t.lines)
    if t.hist or t.notes:
        o.append('- **修改紀錄**:')
        for n in t.notes:
            o.append('  - ' + n)
        for (note, hf, a, b, seg) in t.hist:
            o.append('  - ' + note)
            emit_block(o, seg)


for t in RULES:
    o.append('## 條號:%s' % t.id)
    o.append('')
    o.append('- **出自**:`%s` 第 %d–%d 行' % (os.path.basename(SRCS[t.file]), t.l0 + 1, t.l1))
    o.append('- **類型**:規則 — 分類依據:%s' % t.type_basis)
    o.append('- **出處**:' + t.prov)
    if t.contra:
        o.append('- **狀態**:**矛盾待裁**(實作判定:%s — %s)' % (t.status, t.status_basis))
        for c in t.contra:
            o.append('  - 矛盾依據:' + c)
    else:
        o.append('- **狀態**:%s — 判定依據:%s' % (t.status, t.status_basis))
    if t.acc_cls == '照抄':
        o.append('- **驗收方式**:照抄(原文有寫)')
        for (ln, seg, cut) in t.acc:
            o.append('  - 原文第 %d 行起:' % ln)
            emit_block(o, seg)
        for (a, b, seg) in t.acc_extra:
            o.append('  - 本單驗收節(整節,適用全單;`%s` 第 %d–%d 行):' % (os.path.basename(SRCS[t.file]), a + 1, b))
            emit_block(o, seg)
    else:
        o.append('- **驗收方式**:驗收缺 — 原文沒有驗收標示段,本條屬規則')
    if t.red_cls == '照抄':
        o.append('- **紅向**:照抄(原文有寫)')
        for (ln, seg, cut) in t.red:
            o.append('  - 原文第 %d 行起:' % ln)
            emit_block(o, seg)
    else:
        o.append('- **紅向**:紅向缺')
    emit_text_and_hist(o, t)
    o.append('')
    for mid, blk in MANUAL.get(t.id, []):
        o.extend(blk)
        o.append('')

o.append('---')
o.append('')
o.append('# 附錄 A · 非條文材料(前言 / 標題殼,原文逐字)')
o.append('')
for (kind, file, a, b, seg) in NONTIAO:
    o.append('## %s · `%s` 第 %d–%d 行' % (kind, os.path.basename(SRCS[file]), a + 1, b))
    emit_block(o, seg)
    o.append('')
o.append('# 附錄 B · 狀態待查清單(規則類,%d 條)' % C['狀態待查'])
o.append('')
o.append('| 條號 | 標題 | 出自 |')
o.append('|---|---|---|')
for t in RULES:
    if t.status == '狀態待查':
        o.append('| %s | %s | `%s` 第 %d 行 |' % (t.id, t.title.replace('|', '\\|')[:80], os.path.basename(SRCS[t.file]), t.l0 + 1))
o.append('')
o.append('# 附錄 C · 紀錄類(%d 條;不計入總條數,不判狀態、不判驗收)' % len(RECS))
o.append('')
for t in RECS:
    o.append('## 紀錄:%s' % t.id)
    o.append('')
    o.append('- **出自**:`%s` 第 %d–%d 行' % (os.path.basename(SRCS[t.file]), t.l0 + 1, t.l1))
    o.append('- **類型**:紀錄 — 分類依據:%s' % t.type_basis)
    o.append('- **出處**:' + t.prov)
    for c in t.contra:
        o.append('- **矛盾記載**(紀錄類不判狀態,只照記):' + c)
    emit_text_and_hist(o, t)
    o.append('')
o.append('# 附錄 D · 矛盾待裁清單(規則類 %d 條;紀錄類有矛盾記載 %d 條)' % (NC, len(RECC)))
o.append('')
for t in RULES + RECC:
    for c in t.contra:
        o.append('- `%s`(%s):%s' % (t.id, t.type, c))
for mid, blk in MAN_ALL:
    for l in blk:
        if l.lstrip().startswith('- 矛盾依據') or (l.startswith('- **狀態**') and '矛盾待裁' in l):
            o.append('- `%s`(規則,手動折入):%s' % (mid, l.strip()[:400]))
o.append('')
o.append('# 附錄 E · 無損核對')
o.append('')
allok = True
for k, p in SRCS.items():
    n = len(read(p))
    cov = sorted(COVER[k])
    pos, ok = 0, True
    for a, b in cov:
        if a != pos:
            ok = False
        pos = b
    ok = ok and pos == n
    allok &= ok
    o.append('- `%s`:來源 %d 行,條文 / 紀錄 / 修改紀錄 / 附錄 A 合起來逐行涵蓋、無重疊無缺漏 = %s' % (os.path.basename(p), n, ok))
o.append('')
o.append('全部來源無損:**%s**' % allok)
o.append('')
with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(o))
print('OUT', OUT, os.path.getsize(OUT))
print('規則', len(RULES) + len(MAN_ALL), '(其中手動帶入', len(MAN_ALL), ')', '紀錄', len(RECS), dict(C), '矛盾', NC, '紀錄矛盾', len(RECC), '驗收缺', NACC, '照抄', NCP, '紅向缺', NRED, '無損', allok)
