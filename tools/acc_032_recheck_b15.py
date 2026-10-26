# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 15 批(第 211~225 條)判定工具。

判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
輸入:`9_待刪\\032_recheck\\b15_{api,ui}.json`(`tools\\acc_032_recheck_b15_probe.py`)、第 13 / 14 批落檔
     ＋ 當場現撈:10_SPEC、產品碼(HEAD)、那一刻落檔、DC git / 產品 git、DC 量表(唯讀那幾支原地跑,會寫檔的跑複本)。
輸出:每條一段 append 進 `第15批_結果.jsonl`。用法:python tools/acc_032_recheck_b15.py [--dry]
"""
import datetime
import hashlib
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13 as J13       # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
RESDIR = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(RESDIR, '第15批_清單.json')
JSONL = os.path.join(RESDIR, '第15批_結果.jsonl')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
ARC = os.path.join(DC, '3_過程', '封存', '落檔_202609')
HIS = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
TOOLS = os.path.join(DC, '3_過程', '工具')
S, rd, verdict, git = J13.S, J13.rd, J13.verdict, J13.git


def J(name):
    return json.load(io.open(os.path.join(BOX, name), encoding='utf-8'))


def JP(p):
    return json.load(io.open(p, encoding='utf-8'))


def dcgit(*a):
    r = subprocess.run(['git', '-C', r'D:\smartpn-datacenter'] + list(a), capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


API, UI = J('b15_api.json'), J('b15_ui.json')
P9 = J('b15_pages9.json')['43-6-a 九支頁']        # 43-6-a 母體:`_c972_muti.py` 今天現數 9 支,9 支 × 四角色逐頁量
SP = rd(SPEC)
ED = rd(os.path.join(ROOT, 'ie_model_edit.html'))
DB = rd(os.path.join(ROOT, 'flask_backend', 'database.py'))
APP = rd(os.path.join(ROOT, 'flask_backend', 'app.py'))
CL9 = rd(os.path.join(DC, '3_過程', '封存', '08_CHANGE_LOG_2026-09.md'))


def sec(head, nxt):
    i = SP.index(head)
    return SP[i:SP.index(nxt, i + len(head))]


# ── 211 §40-4 ───────────────────────────────────────────────────────────────
def i211():
    a = API['40-4 ① _c926_specscan']
    g = {x[0]: (int(x[1]), int(x[2])) for x in a['各組小計']}
    one = S('① 重跑 _c926_specscan.py,印母體份數 / 命中行 / 節次三格,重跑得出同一組數', '不合',
            '今天原地照跑(只讀、只印)rc %s:母體 %s 份;小數位那一組命中行 / 節次 %s(本節寫 32 份 / 90 行 / 28 節;今天那支還多兩組 %s)'
            % (a['rc'], a['母體行'], g.get('1-2 小數位'), [k for k in g if k != '1-2 小數位']))
    b36 = sec('## 36-3 ', '## 36-4 ')
    b364 = sec('## 36-4 ', '## 36-5 ')
    ok2 = '已被 2026-09-05 取代' in b36 and '`data-full` 留完整精度、`value` 照 Excel 小數位' in b36 and '已被 2026-09-05 取代' in b364 and '照【該欄 Excel 小數位】四捨五入的結果' in b364
    two = S('② 那張表逐列與現在寫的對得上;標已被取代的那幾節原文一個字沒刪', '過' if ok2 else '不合',
            '36-3:「已被 2026-09-05 取代」標記在、原文「data-full 留完整精度、value 照 Excel 小數位」還在;36-4 條四:標記在、原文「照【該欄 Excel 小數位】四捨五入的結果」還在(現撈 %s)' % ok2)
    P = 'DC/1_規格/M1_IE/13_GOLDEN_DATASET.md'
    _, old = dcgit('show', 'de943f95^:%s' % P)
    now = rd(os.path.join(DC, '1_規格', 'M1_IE', '13_GOLDEN_DATASET.md'))
    lo = [ln.strip() for ln in old.splitlines() if 'C-060' in ln]
    ln_ = [ln.strip() for ln in now.splitlines() if 'C-060' in ln]
    _, olds = dcgit('show', 'de943f95^:DC/1_規格/M1_IE/10_SPEC.md')

    def r3(s, h, n):
        i = s.index(h)
        b = s[i:s.index(n, i + 5)]
        return [x for x in b.splitlines() if '1e-9' in x and re.match(r'\s*(★?\s*)?三[ :、]', x)]
    ok3 = lo and lo == ln_ and r3(olds, '## 32-5 ', '## 32-6 ') == r3(SP, '## 32-5 ', '## 32-6 ') and r3(olds, '## 36-4 ', '## 36-5 ') == r3(SP, '## 36-4 ', '## 36-5 ')
    three = S('③ 標不動那幾列(13_GOLDEN_DATASET C-060 / 32-5 條三 / 36-4 條三)與錨上逐位元相同', '過' if ok3 else '不合',
              'DC git de943f95^(C-926 之前)vs 今天:13_GOLDEN_DATASET 帶 C-060 的 %d 行逐字相同 %s(整份檔 10-12 改寫過,行號變了);32-5 / 36-4 條三那一行相同' % (len(ln_), lo == ln_))
    return [one, two, three]


# ── 212 §41-1 ───────────────────────────────────────────────────────────────
def i212():
    m = API['41-1 machine_type 逐段']
    one = S('① 逐段現撈第二層選項數、印三格、合計等於它寫的那個數', '過' if (m.get('Stitching'), m.get('Assembly'), m.get('Stockfitting')) == (20, 29, 14) else '不合',
            '5140 複本 machine_type group by segment:%s,合計 %d(本節寫 20 / 29 / 14、合計 63)' % (m, sum(m.values())))
    hits = []
    for fn, src in (('ie_model_edit.html', ED), ('database.py', DB), ('app.py', APP)):
        for k, ln in enumerate(src.splitlines(), 1):
            s = ln.split('//')[0].split('#')[0]
            if re.search(r'(length|len\(|count|==|===|<|>)\s*\(?\s*(20|29|14)\b', s) and re.search(r'machine|mt|機台', s, re.I):
                hits.append('%s:%d' % (fn, k))
            if re.search(r'\b20\s*/\s*29\s*/\s*14\b|\[\s*20\s*,\s*29\s*,\s*14\s*\]', s):
                hits.append('%s:%d' % (fn, k))
    two = S('② 反面掃描:碼裡把 20 / 29 / 14 當清單長度用的處數 = 0', '過' if not hits else '不合', '掃 ie_model_edit.html / database.py / app.py(去掉註解):命中 %d %s' % (len(hits), hits[:5]))
    a = UI.get('41-1 ③ 加一台之後 針車頁') or {}
    three = S('③ 在 machine_type 加一台之後那一格要跟著變', '過' if a.get('第二層選項數(去重)') == [a.get('字典該段')] and a.get('字典該段') == m.get('Stitching', 0) + 1 else '不合',
              '今天沙盒:Stitching 字典直寫加一台(id %s)⇒ 針車頁每一格第二層選項數 %s = 字典該段 %s(加之前 20)' % (a.get('新 id'), a.get('第二層選項數(去重)'), a.get('字典該段')))
    return [one, two, three]


# ── 213 §41-4 ───────────────────────────────────────────────────────────────
def i213():
    mt = UI['41-4 機台下拉']
    m = API['41-1 machine_type 逐段']
    want = {'stitching': m.get('Stitching'), 'assembly': m.get('Assembly'), 'stf': m.get('Stockfitting')}
    before = os.path.exists(os.path.join(HIS, 'C946_機台兩層_實得_before.json'))
    rows = [
        ('① 裁斷段的機台格數 = 0', mt['cutting']['機台格數'] == 0, '裁斷頁 select.s-machine_type %d 顆' % mt['cutting']['機台格數']),
        ('② 三段每一顆下拉的第二層選項數 = 真庫該段的機器數', all(mt[s]['第二層選項數(去重)'] == [want[s]] for s in want), '%s vs 庫 %s' % ({s: mt[s]['第二層選項數(去重)'] for s in want}, want)),
        ('③ 兩層都在:每一顆下拉的 optgroup 組數恰好 1', all(mt[s]['optgroup 數(去重)'] == [1] for s in want), 'optgroup 組數逐段 %s(0 = 只有一層)' % {s: mt[s]['optgroup 數(去重)'] for s in want}),
        ('④ 第一層標籤含該段 machine segment', all(mt[s]['第一層標籤(去重)'] for s in want), '標籤逐段 %s' % {s: mt[s]['第一層標籤(去重)'] for s in want}),
        ('⑤ 對照組:三段機台格母體都 > 0', all(mt[s]['機台格數'] > 0 for s in want), '機台格數逐段 %s' % {s: mt[s]['機台格數'] for s in want}),
        ('⑥ 空值那一個 option 留著', all(mt[s]['空值 option 每格都有'] for s in want), '%s' % {s: mt[s]['空值 option 每格都有'] for s in want}),
    ]
    out = [S(a, '過' if b else '不合', '今天沙盒 NOMERGE(s7ed 真登入,逐段開 /ie-edit):' + c) for a, b, c in rows]
    out[0]['got'] += ';改前那一趟落檔 C946_機台兩層_實得_before.json 在(9_歸檔):%s' % before
    return out


# ── 214 §第42部(驗收欄 = 41-5 三件)───────────────────────────────────
def i214():
    _, a = git('show', 'ef4db53^:ie_cell_detail.html')
    _, b = git('show', 'ef4db53:ie_cell_detail.html')
    ha, hb = hashlib.sha256(a.encode()).hexdigest()[:16], hashlib.sha256(b.encode()).hexdigest()[:16]
    one = S('① ie_cell_detail.html sha256 刀前 = 刀後(印出來)', '過' if ha == hb else '不合', 'C-946 那一刀 commit ef4db53:刀前 %s / 刀後 %s(numstat 只動 ie_model_edit.html 27 / 3)' % (ha, hb))
    i = CL9.index('## C-946 ')
    blk = CL9[i:CL9.index('\n## C-', i + 10)]
    trips = re.search(r'匯出[^\n]{0,40}(\d+)\s*趟|趟數[^\n]{0,20}0', blk)
    two = S('② 匯出那一層本圈趟數 0 並印出來', '過' if trips else '不合',
            'C-946 那一條只逐字寫「② 匯出的 Excel 那一層沒碰」,沒有印趟數(現撈:趟數字樣 %s)' % bool(trips))
    _, d = git('show', 'ef4db53', '--', 'ie_model_edit.html')
    ch = [ln for ln in d.splitlines() if ln[:1] in '+-' and not ln.startswith(('+++', '---')) and re.search(r'machine_qty|\bmq\b|機器數量', ln)]
    three = S('③ 機器數量那一欄與錨上逐位元相同', '過' if not ch else '不合', 'ef4db53 對 ie_model_edit.html 的 +/- 行裡碰到 machine_qty / mq / 機器數量 的 %d 行' % len(ch))
    return [one, two, three]


# ── 215 §42-2 ───────────────────────────────────────────────────────────────
KZ = ('zone_theory', 'zone_ie_sec', 'zone_actual', 'zone_mp')
KS = ('seg_theory', 'seg_ie_sec', 'seg_actual', 'seg_mp')
FIVE = ('成型UV', '打粗', '水洗', '照射', '貼底')


def rel(a, b):
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def i215():
    ag = API['42-2 / 42-5 彙總鍵']
    miss = [(sg, k) for sg, x in ag.items() for k in KS if x['頂層鍵'].get(k) == '〔缺鍵〕'] + \
           [(sg, z['zone'], k) for sg, x in ag.items() for z in x['分區'] for k in KZ if z.get(k) == '〔缺鍵〕']
    one = S('① 打 ie 端點逐鍵印出回來的值(8 個鍵)', '過' if not miss else '不合',
            '今天沙盒 NOMERGE 四段:段層 %s;缺鍵 %d 處' % ({sg: x['頂層鍵'] for sg, x in ag.items()}, len(miss)))
    st = ag['stf']['頂層鍵']
    cu = ag['cutting']['頂層鍵']
    c1 = rel(st['seg_theory'], st['seg_ie_sec'] / (3600.0 / 190))
    c2 = rel(cu['seg_theory'], cu['seg_ie_sec'] / (3600.0 / 120))
    two = S('② 拿 seg_ie_sec 與貼底那個除數自己再算一次,與回來的值比到 1e-9', '過' if (c1 and c2) else '不合',
            'stf:seg_ie_sec %s ÷ (3600 ÷ 190) vs seg_theory %s ⇒ %s;cutting:%s ÷ 30 vs %s ⇒ %s' % (st['seg_ie_sec'], st['seg_theory'], c1, cu['seg_ie_sec'], cu['seg_theory'], c2))
    pz = all(z['zone_mp'] == z['zone_theory'] for x in ag.values() for z in x['分區'])
    ps = all(x['頂層鍵']['seg_mp'] == x['頂層鍵']['seg_theory'] for x in ag.values())
    three = S('③ seg_mp 與 seg_theory、zone_mp 與 zone_theory 逐位元相同', '過' if (pz and ps) else '不合',
              '四段段層 %s、分區 %d 個逐個 %s' % (ps, sum(len(x['分區']) for x in ag.values()), pz))
    return [one, two, three]


# ── 216 §42-4 ───────────────────────────────────────────────────────────────
def i216():
    a = API['42-4 ① _c951_specscan']
    one = S('① 跑 _c951_specscan,命中行與命中節次與本節逐字相同', '不合',
            '今天(複本,落檔改指沙盒)rc %s:命中行 / 命中節次 %s;本節寫 283 / 89 ⇒ 對不上(本節過期)' % (a['rc'], a['命中']))
    two = S('② 那 32 份母體:機械枚舉一次印出份數', '過' if a['母體份數'] else '不合', '那支現數母體 %s 份(本節寫 32;今天 1_規格 底下 .md / .csv 是 122 份)' % a['母體份數'])
    f = API['42-4 ③ 同一行兩者都有']
    three = S('③ 另造一行同時含兩者 ⇒ 那個數必須 +1', '過' if f['另造一行之後'] == f['現在(複本、改前)'] + 1 else '不合',
              '1_規格 沙盒複本:同一行同時含彙總鍵與精度字的行 %d → 另造一行之後 %d;那支在複本上重跑命中 %s(+1 行 / +1 節);本節寫的「只有 2 行」今天是 %d' % (f['現在(複本、改前)'], f['另造一行之後'], f['工具在複本上重跑 命中'], f['現在(複本、改前)']))
    return [one, two, three]


# ── 217 §42-5 ───────────────────────────────────────────────────────────────
def decs(v):
    if not isinstance(v, float):
        return 0
    s = repr(v)
    return 99 if 'e' in s else (len(s.split('.')[1]) if '.' in s else 0)


def i217():
    bf = JP(os.path.join(ARC, 'C951_彙總鍵_實得_before.json'))
    one = S('① 改前那一趟不得省略', '過' if bf.get('這一趟') == 'before' else '不合',
            '那一刻落檔 C951_彙總鍵_實得_before.json:母體 %s 格、小數位數 > 6 的 %s 格' % (bf.get('母體格數'), bf.get('條03 小數位數>6 的格數')))
    ag = API['42-2 / 42-5 彙總鍵']
    vals = [(sg, z['zone'], k, z[k]) for sg, x in ag.items() for z in x['分區'] for k in KZ] + [(sg, '段', k, x['頂層鍵'][k]) for sg, x in ag.items() for k in KS]
    N = len(vals)
    two = S('② 母體:四段 × 每一個分區機械枚舉,N 印出來且 > 0', '過' if N > 0 else '不合', '今天沙盒 NOMERGE:四段 %d 個分區 × 4 鍵 + 四段 × 4 段層鍵 = N %d' % (sum(len(x['分區']) for x in ag.values()), N))
    over6 = sum(1 for v in vals if decs(v[3]) > 6)
    three = S('③ 8 個鍵裡小數位數 > 6 的格數:改前 = 0、改後 > 0', '過' if (bf.get('條03 小數位數>6 的格數') == 0 and over6 > 0) else '不合',
              '改前(那一刻)%s;今天 %d(例 %s)' % (bf.get('條03 小數位數>6 的格數'), over6, [v for v in vals if decs(v[3]) > 6][:2]))
    bad = []
    for sg, x in ag.items():
        for z in x['分區']:
            if z['zone_theory'] is None or z['zone_ie_sec'] is None:
                continue
            e = 190 if z['zone'] in FIVE else x['eolr']
            if not rel(z['zone_theory'], z['zone_ie_sec'] / (3600.0 / e)):
                bad.append((sg, z['zone']))
    four = S('④ 同一格 zone_theory 與完整精度重算值(zone_ie_sec ÷ (3600 ÷ EOLR))相對誤差 <= 1e-9', '過' if not bad else '不合',
             '今天四段逐分區(五個 190 製程用 190、其餘用該頁 EOLR):不合 %d %s' % (len(bad), bad[:4]))
    pz = all(z['zone_mp'] == z['zone_theory'] for x in ag.values() for z in x['分區'])
    five = S('⑤ 對照組:zone_mp 與 zone_theory 逐格逐位元相同', '過' if pz else '不合', '四段 %d 個分區逐格 %s' % (sum(len(x['分區']) for x in ag.values()), pz))
    six = S('⑥ 出口:38-3-1-c 那張對照表重跑一次 ⇒ 不同 = 0', '跑不了',
            '那張對照表(`_c913_duizhao.py`)量的是 C879-STD(群 41)那一顆;那一顆與群 41 今天都不在 5140、沙盒重灌的那一顆沒有合併群(men_hebing 當場 YangbenBad,見第 14 批 b14_api.json)⇒ 母體查不到')
    return [one, two, three, four, five, six]


# ── 218 §43-1(驗收欄執行端自立 · 12 題)─────────────────────────────────
def i218():
    U = UI
    m1 = U['43-1 #1 manager 雙擊']
    d2 = API['43-2 /ie']
    v3 = U['43-1 #3 viewer']
    tsp = rd(os.path.join(DC, '1_規格', '測試站規格.md'))
    p6 = P9
    blocked6 = [(p, r) for p in p6 for r in ('editor', 'viewer') if p6[p][r]['http'] == 403]
    ok6 = blocked6 and all(p6[p][r]['你沒有權限'] == 1 and p6[p][r]['{"'] == 0 for p, r in blocked6)
    c913 = rd(os.path.join(TOOLS, '_c913_duizhao.py'))
    ag = API['42-2 / 42-5 彙總鍵']
    over6 = sum(1 for x in ag.values() for z in x['分區'] for k in KZ if decs(z[k]) > 6)
    zr = DB[DB.index('def zone_rollup('):DB.index('\ndef ', DB.index('def zone_rollup(') + 10)]
    hc_none = "hc = g.get('headcount')" in zr and re.search(r'if hc is None|hc is not None', zr)
    hard = ''.join(rd(p) for p in (os.path.join(DC, '1_規格', '00_制度_指揮中心.md'), os.path.join(DC, '1_規格', '04_HARD_RULES.md')) if os.path.exists(p))
    rows = [
        ('1 manager 雙擊被擋', not m1['進了 /ie-edit'] and m1['列數'] > 0, '今天沙盒 manager 在 /ie-list(%d 列)雙擊第一列 ⇒ 仍在 %s、沒有進 /ie-edit' % (m1['列數'], m1['雙擊後網址結尾'])),
        ('2 打舊網址 /ie 轉到新頁', all(d2[r]['http'] in (301, 302, 303, 307, 308) for r in d2), '四個角色 /ie ⇒ %s' % {r: d2[r]['http'] for r in d2}),
        ('3 viewer 讀得到那兩頁、帶不出資料', v3['列表列數'] > 0 and v3['編輯頁列數'] > 0 and v3['產能匯出 API'] == 403,
         'viewer:列表頁 %d 列、編輯頁 tr %d 個、/api/ie/export/capacity %s' % (v3['列表列數'], v3['編輯頁列數'], v3['產能匯出 API'])),
        ('4 匯出不插隊(不驗產品)', '押後' in tsp or '匯出' in tsp, '本題驗收欄逐字「不驗產品」;43-A 落地在 測試站規格.md(檔在、含匯出那一段 %s)' % ('匯出' in tsp)),
        ('5 實際人數預設 = 理論人數、可改', False, '2026-10-12(中樞 20261012_1045 條 1)那一刀「禁止頂替——實際人數未填就是空格…不放理論人數、不標 data-auto」;今天四頁 data-auto 節點 0(第 13 批 b13_ui36.json)'),
        ('6 被擋的頁只出現「你沒有權限」,不出現 API 回的 JSON 原文', bool(ok6), '43-6-a 母體九支頁被擋的 %d 格:你沒有權限 1 且「{\"」0 的 %s;不合的頁 %s(見第 221 / 222 條)' % (len(blocked6), bool(ok6), sorted(set(p for p, r in blocked6 if not (p6[p][r]['你沒有權限'] == 1 and p6[p][r]['{"'] == 0))))),
        ('7 驗收欄母體 = 10_SPEC 297 節', None, '驗收欄只寫「297 節」,沒寫哪一支工具、哪一種切法數「節」;今天 10_SPEC `## ` 標題 %d 個 ⇒ 數法不明,對不出' % len(re.findall(r'^## ', SP, re.M))),
        ('8 對照表沒有生產目標、電腦針車總共時間兩列', 'DROPPED_KINDS = (4, 6)' in c913, '對照表那一支 DROPPED_KINDS = (4, 6)(4 生產目標 / 6 總共時間):%s' % ('DROPPED_KINDS = (4, 6)' in c913)),
        ('9 分區小計不做四捨五入(完整精度,取位只在顯示層)', over6 > 0, '今天 ie 端點分區彙總鍵小數位數 > 6 的 %d 格(沒有被 round 到 6)' % over6),
        ('10 版本標「曾通過」', ED.count('曾通過') > 0, 'ie_model_edit.html「曾通過」%d 處' % ED.count('曾通過')),
        ('11 60 版沒填合計人數的群當作沒合併', bool(hc_none), 'zone_rollup():headcount 為 None 的群只記 seqs、不加人數(碼上那一句在:%s);總表那一條是 LEFT JOIN(群建了沒填也不消失)' % bool(hc_none)),
        ('12 相反兩則指令只認標了取代那一種,其餘寫判不出', '判不出' in hard, '00_制度_指揮中心.md / 04_HARD_RULES.md 含「判不出」:%s' % ('判不出' in hard)),
    ]
    out = []
    for a, b, c in rows:
        out.append(S(a, '跑不了' if b is None else ('過' if b else '不合'), c))
    return out


# ── 219 §43-A(驗收欄執行端自立)──────────────────────────────────────────
def i219():
    b = sec('### ★★43-A ', '### ★★43-2 ')
    rows = [ln for ln in b.splitlines() if re.match(r'\|\s*\d+\s*\|', ln)]
    blank = [ln.split('|')[1].strip() for ln in rows if not ln.split('|')[3].strip()]
    return [S('機械掃第三欄「落地在哪」,空格 = 0', '過' if (len(rows) == 12 and not blank) else '不合', '43-A 那張表 %d 列,第三欄空的 %d 列 %s(第四欄寫「要」的五題碼那一刀本條不涵蓋)' % (len(rows), len(blank), blank))]


# ── 220 §43-2 ───────────────────────────────────────────────────────────────
def i220():
    d = API['43-2 /ie']
    route = re.search(r"@app\.route\('/ie'\)\s*\ndef ie_interface\(\):\s*\n\s*return ([^\n]+)", APP)
    one = S('① 打舊網址 ⇒ 回 30x 且 Location 指到 /ie-list', '不合', '今天沙盒 /ie ⇒ HTTP %s、Location %s;app.py 那一支逐字「return %s」' % (d['viewer']['http'], d['viewer']['Location'], route.group(1).strip() if route else None))
    two = S('② 四個角色各量一次', '不合', '%s' % {r: (d[r]['http'], d[r]['Location']) for r in d})
    three = S('③ 反面:舊頁不得再自己畫一份表', '不合', '舊頁 /ie 標題「%s」、<th 共 %d 個(四個角色同一份)⇒ 還是兩份真相' % (d['viewer']['頁面標記']['title'], d['viewer']['頁面標記']['<th']))
    return [one, two, three]


# ── 221 §43-6 ───────────────────────────────────────────────────────────────
def i221():
    p6 = P9
    bl = [(p, r) for p in p6 for r in ('admin', 'manager', 'editor', 'viewer') if p6[p][r]['http'] == 403]
    ok1 = bl and all(p6[p][r]['{"'] == 0 and p6[p][r]['error'] == 0 and p6[p][r]['traceback'] == 0 for p, r in bl)
    ok2 = bl and all(p6[p][r]['你沒有權限'] == 1 for p, r in bl)
    one = S('① 被擋那幾頁 DOM 全文裡 error / traceback / 起頭符號三種痕跡命中 0', '過' if ok1 else '不合', '今天沙盒九支頁 × 四角色,被擋(403)的 %d 格逐格「{\"」/ error / traceback 都 0:%s;不合的頁 %s' % (len(bl), ok1, sorted(set(p for p, r in bl if not (p6[p][r]['{"'] == 0 and p6[p][r]['error'] == 0)))))
    two = S('② 同一頁「你沒有權限」命中 1(逐字)', '過' if ok2 else '不合', '被擋那 %d 格逐格命中 1:%s' % (len(bl), ok2))
    three = S('③ 與第 8 項分開算:這一句不讓第 8 項的命中變成 0', '跑不了', '驗收欄沒寫第 8 項是哪一支尺、讀哪一份落檔(白名單那一支本批找不到落點)⇒ 判準指向的東西沒寫明')
    return [one, two, three]


# ── 222 §43-6-a ─────────────────────────────────────────────────────────────
def i222():
    r = subprocess.run([sys.executable, os.path.join(TOOLS, '_c972_muti.py')], capture_output=True, encoding='utf-8', errors='replace',
                       env=dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1'))
    n = re.findall(r'母體【被擋的頁】\(送頁、不 jsonify\)= (\d+) 支', r.stdout or '')
    p6 = P9
    bl = [(p, rr) for p in p6 for rr in p6[p] if p6[p][rr]['http'] == 403]
    out = [S('N0 母體:機械枚舉支數 = 量表列的支數', '過' if n and int(n[0]) == 5 else '不合',
             '`_c972_muti.py` 今天原地照跑(只讀)⇒ %s 支;10_SPEC 43-6-a 寫實得 5 支(今天多了 /activity-log、/agent-log、/api/summary/import/template、/api/lc/import/template);本批 %d 支逐頁都量' % (n, len(p6)))]
    for k, lab, f in (('N1', '逐頁 DOM 全文命中 {" = 0', lambda x: x['{"'] == 0), ('N2', '逐頁命中 error = 0', lambda x: x['error'] == 0),
                      ('N3', '逐頁命中 traceback = 0', lambda x: x['traceback'] == 0), ('N4', '逐頁【你沒有權限】命中 = 1', lambda x: x['你沒有權限'] == 1)):
        ok = bl and all(f(p6[p][rr]) for p, rr in bl)
        out.append(S('%s %s' % (k, lab), '過' if ok else '不合', '被擋(403)的 %d 格(頁 × 角色)逐格:%s;不合的頁 %s' % (len(bl), ok, sorted(set(p for p, rr in bl if not f(p6[p][rr]))))))
    ad = {p: (p6[p]['admin']['http'], p6[p]['admin']['title'], p6[p]['admin']['len'], p6[p]['admin']['你沒有權限']) for p in p6}
    real = [p for p in p6 if not p.startswith(('/download/', '/api/'))]
    ok5 = all(p6[p]['admin']['http'] == 200 and p6[p]['admin']['你沒有權限'] == 0 and p6[p]['admin']['len'] > 1000 for p in real)
    out.append(S('N5 對照組 admin 開同樣 5 頁 ⇒ 開得到真頁(DOM 長度 + 標題),那一句命中 0', '過' if ok5 else '不合',
                 'admin 逐頁(http / 標題 / 長度 / 你沒有權限):%s;/download 與兩支 /api/…/template 是送檔(不是頁),不列進對照;'
                 '設備種類 / 標時重算那兩頁 admin 開得到真頁,但 DOM 全文裡有一塊預設隱藏的「你沒有權限」(43-6-b 第 2 · 3 處改出來的)⇒ 命中 1' % ad))
    blk = {p: sorted(set(p6[p][rr]['http'] for rr in ('editor', 'viewer'))) for p in p6}
    out.append(S('N6 逐頁 HTTP = 403(擋還在)', '過' if all(v == [403] for v in blk.values()) else '不合', 'editor / viewer 逐頁 %s;recalc-cutting 對 manager %s' % (blk, p6['/admin/recalc-cutting']['manager']['http'])))
    n7 = API['43-6-a N7 /api/users viewer']
    out.append(S('N7 /api/users 被擋時仍回 JSON 403', '過' if (n7['http'] == 403 and n7['是 JSON']) else '不合', 'viewer /api/users ⇒ %s' % n7))
    n8 = API['43-6-a N8 灰區 export viewer']
    out.append(S('N8 灰區 3 支 export 仍是 API 行為', '過' if all(v['是 JSON'] for v in n8.values()) else '不合', 'viewer ⇒ %s' % n8))
    return out


# ── 223 §43-6-b ─────────────────────────────────────────────────────────────
def i223():
    src = rd(os.path.join(TOOLS, '_c974_muti2.py'))
    tmp_out = os.path.join(BOX, 'b13_tools_out', 'C974_母體_頁內區塊被擋_實得.json')
    s2 = src.replace("OUT = os.path.join(PROC, 'C974_母體_頁內區塊被擋_實得.json')", "OUT = %r" % tmp_out)
    pth = os.path.join(BOX, 'b13_tools', '_c974_muti2_b15.py')
    io.open(pth, 'w', encoding='utf-8', newline='').write(s2.replace("HERE = os.path.dirname(os.path.abspath(__file__))", "HERE = %r" % TOOLS))
    r = subprocess.run([sys.executable, pth], capture_output=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1'))
    got = JP(tmp_out) if os.path.exists(tmp_out) else None
    old = JP(os.path.join(ARC, 'C974_母體_頁內區塊被擋_實得.json'))

    def abc(d):
        s = json.dumps(d, ensure_ascii=False)
        return {k: d.get(k) for k in d if isinstance(d.get(k), int)} if isinstance(d, dict) else len(s)
    out = [S('N0 母體:_c974_muti2.py 機械枚舉的支數 = 量表列的支數', '過' if (r.returncode == 0 and got is not None) else '不合',
             '今天(複本,落檔改指沙盒)rc %s;數字鍵 今天 %s / 那一刻 %s' % (r.returncode, abc(got) if got else None, abc(old)))]
    v = UI['43-6-b']
    out.append(S('N1 viewer 開 /ie/reviews ⇒【你沒有權限】= 1、【檢視審核佇列】= 0', '過' if (v['viewer /ie/reviews']['你沒有權限'] == 1 and v['viewer /ie/reviews']['檢視審核佇列'] == 0) else '不合',
                 '今天沙盒 viewer 開 /ie/reviews:你沒有權限 %d、檢視審核佇列 %d —— review_queue.html C-1233(10_SPEC 8-4-25 · Jim 2026-09-28 裁 A)起四個角色都看得到審核記錄,「你沒有權限」那一塊只剩沒登入會走到;43-6-b N1 沒有標取代'
                 % (v['viewer /ie/reviews']['你沒有權限'], v['viewer /ie/reviews']['檢視審核佇列'])))
    b = v['viewer /backup-admin']
    out.append(S('N2 viewer 開 /backup-admin ⇒ 畫面命中 API error 原文 = 0', '過' if (b['error'] == 0 and b['讀取狀態失敗'] == 0 and b['讀取失敗'] == 0) else '不合', 'viewer /backup-admin 畫面:%s' % b))
    a1, a2 = v['admin /ie/reviews'], v['admin /backup-admin']
    out.append(S('N3 對照組:admin 開同樣兩頁 ⇒ 看得到真內容,【你沒有權限】命中 0', '過' if (a1['你沒有權限'] == 0 and a2['你沒有權限'] == 0 and a2['內文長度'] > b['內文長度']) else '不合',
                 'admin /ie/reviews %s;admin /backup-admin %s' % (a1, a2)))
    eq = rd(os.path.join(ROOT, 'equipment_types_admin.html'))
    rc = rd(os.path.join(ROOT, 'recalc_cutting_admin.html'))
    ok4 = eq.count('你沒有權限') >= 1 and rc.count('你沒有權限') >= 1 and '限 manager／admin' not in eq and '（限 admin）' not in rc
    out.append(S('N4 第 2 · 3 處:碼裡【你沒有權限】命中、【限 manager／admin】= 0', '過' if ok4 else '不合',
                 'equipment_types_admin.html 你沒有權限 %d、限 manager／admin %d;recalc_cutting_admin.html 你沒有權限 %d、(限 admin)%d'
                 % (eq.count('你沒有權限'), eq.count('限 manager／admin'), rc.count('你沒有權限'), rc.count('（限 admin）'))))
    ii = rd(os.path.join(ROOT, 'ie_interface.html'))
    ok5 = "if(r.status === 403) msg = '你沒有權限';" in ii
    out.append(S('N5 第 4 處:碼裡那一行逐字 =【你沒有權限】', '過' if ok5 else '不合', 'ie_interface.html「if(r.status === 403) msg = \'你沒有權限\';」在:%s' % ok5))
    n6 = v['admin /backup-admin 狀態 API 假 500']
    out.append(S('N6 非 403 的錯誤路行為不變', '過' if (n6['讀取狀態失敗：B15假錯'] == 1 and n6['你沒有權限'] == 0) else '不合', '今天沙盒 admin 開 /backup-admin、狀態 API 假回 500 ⇒ 畫面「讀取狀態失敗：B15假錯」%d、你沒有權限 %d' % (n6['讀取狀態失敗：B15假錯'], n6['你沒有權限'])))
    out.append(S('N7 那 8 處改完之後白名單重掃 ⇒【權限被擋】那一族的命中不得比改前多', '跑不了', '驗收欄沒寫是哪一支白名單掃描、改前那個數在哪一份落檔 ⇒ 判準指向的東西沒寫明'))
    return out


# ── 224 §45-1 ───────────────────────────────────────────────────────────────
def i224():
    w = API['45-1 ① 三層']
    ok1 = all(w['寫入'][r]['http'] == 403 for r in ('admin', 'manager', 'viewer')) and w['寫入']['editor(對照)']['http'] == 200 and w['被擋那幾趟之後該版 model_ie_process 逐格相同']
    one = S('① 第 1 題三層現打站:該擋的 403、對照組 200、DB 逐格相同', '過' if ok1 else '不合', '今天沙盒 PUT ie_row:%s;被擋那幾趟之後該版 %d 列逐格相同 %s' % ({r: x['http'] for r, x in w['寫入'].items()}, w['列數'], w['被擋那幾趟之後該版 model_ie_process 逐格相同']))
    rc, o = git('grep', '-n', '-I', '-E', r"create_user\([^)]*'(s7ed|s7mgr|s7adm)'", '--', '.', ':!tools', ':!data')
    makers = [ln.split(':')[0] for ln in o.splitlines() if ln.strip()]
    two = S('② 第 2 題:全樹建那三個名字的只有 sim7_env 一支 + 刪列那一半照 8-4-7c 現數', '不合',
            '今天全樹(去 tools / data)`create_user(…\'s7ed|s7mgr|s7adm\'…)` %d 支 %s —— sim7_env.py 已改成建 admin / manager / editor / s7ed2 / viewer;表上「只有 sim7_env 一支」那一格過期、沒有更新標記'
            % (len(set(makers)), sorted(set(makers))))
    b = sec('### 45-1 ', '### 45-2 ')
    mk = b.count('【★**已更新** · `C-1082` · 2026-09-18】')
    keep = '`C-995` 仍是 0 項' in b
    three = S('③ 那一格已更新:原文不刪 + 更新標記命中 1', '過' if (mk == 1 and keep) else '不合', '45-1 表第 4 題那一格:原文「C-995 仍是 0 項」在 %s、更新標記【已更新 · C-1082 · 2026-09-18】%d 處' % (keep, mk))
    return [one, two, three]


# ── 225 §45-2(驗收欄執行端自立)──────────────────────────────────────────
def i225():
    rc, o = git('grep', '-n', '-I', '-E', 's7ed\\b|s7mgr|s7adm', '--', '.', ':!tools', ':!data')
    lines = [ln for ln in o.splitlines() if ln.strip()]
    mk = [ln for ln in lines if re.search(r"create_user\([^)]*'(s7ed|s7mgr|s7adm)'", ln)]
    one = S('① 全樹 grep s7ed / s7mgr / s7adm 逐行印、逐處分「種子在建它 / 只是提到」', '過' if lines else '不合', '今天全樹(去 tools / data)命中 %d 行:種子在建它 %d、只是提到 %d(清單機械產生)' % (len(lines), len(mk), len(lines) - len(mk)))
    st = rd(os.path.join(ROOT, 'station.py'))
    seed = len(re.findall(r"'(s7ed|s7mgr|s7adm)'", st))
    two = S('② 改種子後站重起,那三個帳號沒回來', '過' if (seed == 0 and all(not one_user(u) for u in ('s7ed', 's7mgr', 's7adm'))) else '不合',
            'station.py 裡那三個名字字面 %d 處;5140 現庫 sys_users 那三個名字命中 0(第 13 批 seed 段開場實查 s7ed 0 / s7mgr 0)' % seed)
    E = JP(os.path.join(ARC, 'C1081_出口量表.json'))
    es = json.dumps(E, ensure_ascii=False)
    sel = [x for x in E if re.search(r'sys_users|ie_assignments|s7|署名|列數|整表|快照|刪', x.get('量的是', ''))]
    ok3 = bool(sel) and all(x.get('判') == '合' for x in sel)
    three = S('③ 刪前整表快照、刪後逐格比:不見的恰好那 3 列、其餘一格沒動;s7view 不刪;刪前逐表數出署名欄', '過' if ok3 else '不合',
              '那一刻落檔 C1081_出口量表.json 30 條裡跟刪列 / 快照 / 署名有關的 %d 條 %s 全合 %s(另 2 條不合 E5 / E15 是那一圈收工對檔案範圍的檢查,與刪列無關);'
              '10_SPEC 45-2 實得段:sys_users 11 → 8、ie_assignments 24 → 13(CASCADE)、其餘 62 張不動、署名欄 766 列一列沒刪' % (len(sel), [x.get('#') for x in sel], ok3))
    return [one, two, three]


def one_user(u):
    import sqlite3
    c = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True)
    try:
        return c.execute('SELECT COUNT(*) FROM sys_users WHERE username=?', (u,)).fetchone()[0]
    finally:
        c.close()


FN = {211: i211, 212: i212, 213: i213, 214: i214, 215: i215, 216: i216, 217: i217, 218: i218, 219: i219, 220: i220,
      221: i221, 222: i222, 223: i223, 224: i224, 225: i225}


def main():
    lst = json.load(io.open(LIST, encoding='utf-8'))
    head = git('rev-parse', '--short', 'HEAD')[1].strip()
    tally = {'已實作': 0, '未實作': 0, '規格缺': 0, '已移除': 0}
    with io.open(os.devnull if '--dry' in sys.argv else JSONL, 'a', encoding='utf-8') as fo:
        for k, it in enumerate(lst['items']):
            n = it['n']
            print('第 %d 段 / 共 %d 段:第 %d 條 %s' % (k + 1, len(lst['items']), n, it['id']), flush=True)
            subs = FN[n]()
            v = verdict(subs)
            tally[v] += 1
            fo.write(json.dumps({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': subs, 'HEAD': head,
                                 '量測落檔': ['b15_api.json', 'b15_ui.json'], 'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False) + '\n')
            print('   %s  %s' % (v, ' / '.join('%s %s' % (x['項'][:3], x['結果']) for x in subs)), flush=True)
    print('合計', tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
