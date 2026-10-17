# -*- coding: utf-8 -*-
"""M2_編制表 合併規格草稿產生器(文件工具,不是產品程式;只讀來源,只寫一份草稿)。
來源四處(中樞 2026-10-15 續令三):
  a. 00_HANDOFF/28_BIANCHE_SPEC.md 與 SPEC_bianche_IE.md(repo 內,逐字)
  b. DC\\1_規格\\M2_編制表\\編制表規格書_Jim版.xlsx(與 D:\\smartpn-secrets\\0_原始檔_Jim 副本 sha256 相同;唯讀,逐頁逐格逐字;公式照公式字串)
  c. 00_HANDOFF/廠務編制表設計規格_20260620.md(逐字)
  d. DC\\1_規格\\M2_編制表\\10_SPEC.md
條的定義 / 類型(規則・紀錄)/ 狀態四選一 / 驗收 照 merge_v2.py(M1 v2)同一套函式。
"""
import collections
import hashlib
import os
import re
import runpy
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault('M1OUT', os.devnull)
G = runpy.run_path(os.path.join(HERE, 'merge_v2.py'))
read, HEAD, Tiao, classify, blocks, sp = G['read'], G['HEAD'], G['Tiao'], G['classify'], G['blocks'], G['sp']
code_check, removed_token, emit_block, num_id0, has_body = G['code_check'], G['removed_token'], G['emit_block'], G['num_id'], G['has_body']
REPO = G['REPO']
D2 = 'D:/smartpn-datacenter/DC/1_規格/M2_編制表/'
OUT = os.environ.get('M2OUT') or (D2 + '10_SPEC_合併版_草稿_v2.md')
if os.path.exists(OUT):
    raise SystemExit('★%s 已存在 —— 產出檔不得原地覆寫(00_中樞必讀 四 · 第 9 條),停手。' % OUT)
WO = 'D:/smartpn-datacenter/DC/2_指令/工單_20261015_真檔移出repo與規格回寫.md'   # 10-15 晚由中樞搬回 2_指令(原在 5_產出/更新包/SmartPN_Install_129/)
SRC = collections.OrderedDict([
    ('a1', ('a', REPO + '00_HANDOFF/28_BIANCHE_SPEC.md')),
    ('a2', ('a', REPO + 'SPEC_bianche_IE.md')),
    ('b', ('b', D2 + '編制表規格書_Jim版.xlsx')),
    ('c', ('c', REPO + '00_HANDOFF/廠務編制表設計規格_20260620.md')),
    ('d', ('d', D2 + '10_SPEC.md')),
    ('e1', ('e', D2 + '定案_20261015_編制表IE_EOLR欄位_取MP依據 (1).md')),
    ('e2', ('e', D2 + '定案_20261015_勾選員角色與勾選表兩張_外移MP回填_v2.md')),   # v1 已由中樞改名 _v1_作廢(10:03),v2 補上裁斷 MP 裁示、移除待裁
    ('e3', ('e', WO)),
])


def num_id(title):
    t = re.sub(r'^[★\*\s§　`【\[「]+', '', title).replace('**', '')
    m = re.match(r'^(\d+(?:\.\d+)+)(?=[\s·:：(（,，、]|$)', t)
    if m:
        return m.group(1), 'primary'
    m = re.match(r'^(區塊\s*[A-Z])', t)
    if m:
        return m.group(1).replace(' ', ''), 'primary'
    return num_id0(title)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


T, NON, COVER = [], [], collections.defaultdict(list)


def split_md(key, path):
    L = read(path)
    FL = sp.fence_flags(L)
    st = []
    for i, l in enumerate(L):
        m = HEAD.match(l)
        if m and not FL[i] and i > 0:
            lab, kind = num_id(m.group(2))
            if kind:
                st.append((i, lab, m.group(2)))
    if not st:
        t = Tiao('%s §全檔' % key, key, 0, len(L), L, L[0])
        t.cid = '全檔'
        T.append(t)
        COVER[key].append((0, len(L)))
        return L
    NON.append(('前言', key, 0, st[0][0], L[:st[0][0]]))
    COVER[key].append((0, st[0][0]))
    seen = collections.Counter()
    for k, (s, lab, ti) in enumerate(st):
        e = st[k + 1][0] if k + 1 < len(st) else len(L)
        COVER[key].append((s, e))
        if not has_body(L[s:e]):
            NON.append(('標題殼', key, s, e, L[s:e]))
            continue
        seen[lab] += 1
        t = Tiao('%s §%s' % (key, lab) if seen[lab] == 1 else '%s §%s(重複號#%d)' % (key, lab, seen[lab]), key, s, e, L[s:e], ti.strip())
        t.cid = lab
        T.append(t)
    return L


LINES = {}
for key in ('a1', 'a2', 'c', 'd', 'e1', 'e2'):
    LINES[key] = split_md(key, SRC[key][1])
# e3:工單第四項(滿載率裁定)那一節逐字
_W = read(WO)
_a = next(i for i, l in enumerate(_W) if l.startswith('## 第四項'))
_b = next(i for i in range(_a + 1, len(_W)) if _W[i].strip() == '---')
_t = Tiao('e3 §滿載率裁定', 'e3', _a, _b, _W[_a:_b], _W[_a].lstrip('# ').strip())
_t.cid = '滿載率裁定'
T.append(_t)
# e1 / e2 的檔級驗收與紅向(整節照抄進該檔每一條)
E_BLK = {}
for key in ('e1', 'e2'):
    _u = {'lines': LINES[key], 'l0': 1, 'nofence': False}
    E_BLK[key] = (sp.find_label_blocks(_u, sp.LABEL_ACC, maxlines=10 ** 6), sp.find_label_blocks(_u, sp.LABEL_RED, maxlines=10 ** 6))

# b:xlsx 逐頁逐格(唯讀)。一頁 = 一條(整張表是一條);⑯待Jim處理 一列一條(中樞裁:每題單獨裁)
import openpyxl  # noqa: E402
wb = openpyxl.load_workbook(SRC['b'][1], read_only=True, data_only=False)
XL = {}
for ws in wb.worksheets:
    cells = []
    rows = {}
    for row in ws.iter_rows():
        for c in row:
            if c.value not in (None, ''):
                v = str(c.value)
                cells.append('%s%d: %s' % (c.column_letter, c.row, v.replace('\r', '').replace('\n', ' ⏎ ')))
                rows.setdefault(c.row, []).append(cells[-1])
    XL[ws.title] = cells
    if '待Jim' in ws.title:
        hdr_rows = [r for r in sorted(rows) if not any(re.match(r'^A%d: \d+$' % r, x) for x in rows[r])]
        q_rows = [r for r in sorted(rows) if any(re.match(r'^A%d: \d+$' % r, x) for x in rows[r])]
        head = [x for r in hdr_rows for x in rows[r]]
        NON.append(('頁首 / 說明列', 'b', 0, 0, ['【%s】' % ws.title] + head))
        for r in q_rows:
            no = re.match(r'^A%d: (\d+)$' % r, next(x for x in rows[r] if x.startswith('A%d:' % r))).group(1)
            t = Tiao('b §%s #%s' % (ws.title, no), 'b', r - 1, r, ['【%s】第 %d 列' % (ws.title, r)] + rows[r], '%s 第 %d 列(#%s)' % (ws.title, r, no))
            t.cid = '⑯#' + no
            t.question = True
            T.append(t)
    else:
        t = Tiao('b §%s' % ws.title, 'b', 0, len(cells), ['【%s】(%d 格)' % (ws.title, len(cells))] + cells, ws.title)
        t.cid = ws.title
        T.append(t)
wb.close()

# a1 與 c 同號同文 ⇒ 併成一條(出處兩處);同號不同文 ⇒ 兩條都留、矛盾待裁
byc = {t.cid: t for t in T if t.file == 'c'}
for t in [x for x in T if x.file == 'a1']:
    o = byc.get(t.cid)
    if not o:
        continue
    A = [l.rstrip() for l in t.lines]
    B = [l.rstrip() for l in o.lines]
    while B and not B[-1]:
        B.pop()
    while A and not A[-1]:
        A.pop()
    if A == B or (len(A) > len(B) and A[:len(B)] == B):
        extra = '' if A == B else ';a 另多第 %d–%d 行(%d 行,c 沒有)' % (t.l0 + len(B) + 1, t.l0 + len(A), len(A) - len(B))
        t.also = 'c(`廠務編制表設計規格_20260620.md` 第 %d–%d 行,與 a 開頭逐字相同%s)' % (o.l0 + 1, o.l1, extra)
        o.absorbed = True
    else:
        t.contra.append('a(28_BIANCHE_SPEC.md)與 c(廠務編制表設計規格_20260620.md)同號「%s」文字不同,兩份都留(c 那份為 `c §%s`),取代關係查不清楚' % (t.cid, t.cid))
        o.contra.append('與 a(28_BIANCHE_SPEC.md)同號「%s」文字不同,兩份都留,取代關係查不清楚' % t.cid)
LIVE = [t for t in T if not t.absorbed]
_SUP2 = '`定案_20261015_勾選員角色與勾選表兩張_外移MP回填_v2.md`「取代關係」表逐字:「28_BIANCHE_SPEC 區塊 B | 外移 P / Q / R 在範本裡是**手工填算式**(`=1+2.5`、`=22/190*120`)| 範本 2026-06-20」;「- 「不得現在擋」與「外移 P/Q 手填」自本條起作廢。外移 R 不是改為勾選表帶出,而是**維持空白**。」'
for t in LIVE:
    if t.id == 'a1 §區塊B':
        t.notes.append('本條第 45–47 行(外移 P / Q / R 為手工填算式)已被定案取代(部分取代,原文不刪)。' + _SUP2)
    if t.id == 'a1 §二':
        t.notes.append('本條第 77 行(外移 P/Q/R 的算法是固定規則還是每月手工)已由定案作答並取代(部分取代,原文不刪)。' + _SUP2)
    if t.id == 'a1 §四':
        t.notes.append('本條第 126 行決策②的裁斷算式「裁斷=理論人數 ΣST×eolr/3600」已被 Jim 2026-10-15 10:00 取代(部分取代,原文不刪):'
                       '`定案_20261015_勾選員角色與勾選表兩張_外移MP回填_v2.md` 逐字「**決策②的裁斷算式作廢。** 裁斷不由編制表自己算,照第四節取 IE 算好的值再減外移。'
                       '決策②的另外半句「針車/成型/STF = 實際人數 − 勾走」與第四節一致,**保留**。」')
    if t.id == 'd §P-3':
        t.notes.append('本條第 52 行滿載率人數版已標【已被 Jim 2026-07-28 取代】,現行 = `e3 §滿載率裁定`(機台數版)。')

# 類型 / 狀態 / 驗收
for t in LIVE:
    if getattr(t, 'question', False):
        t.type, t.type_basis = '待Jim題目', '⑯待Jim處理 的一列(中樞裁:每題單獨裁;業務真相,不是規則也不是紀錄)'
        t.status = None
        t.acc_cls = t.red_cls = None
        continue
    if t.file in ('e1', 'e2', 'e3'):
        t.type, t.type_basis = '規則', '今日定案 / 中樞裁定;工單第七項指定 類型=規則'
        t.status = '未實作'
        t.status_basis = '工單第七項指定 狀態=未實作' + (';定案檔自載「狀態:未實作」' if t.file != 'e3' else '')
        acc, red = E_BLK.get(t.file, ([], []))
        t.acc, t.red = acc, red
        t.acc_cls = '照抄' if acc else '驗收缺'
        t.red_cls = '照抄' if red else '紅向缺'
        pi = next((i for i, l in enumerate(t.lines) if l.startswith('## 待裁')), None)
        if pi is not None:
            pj = next((j for j in range(pi + 1, len(t.lines)) if t.lines[j].startswith('## ')), len(t.lines))
            t.pending = t.lines[pi:pj]
            t.status_basis += ';★本條含待裁(裁斷 MP 的算式),裁示前裁斷 MP 不得實作'
        continue
    t.kind, t.kind_basis = classify(t)
    t.type = '規則' if t.kind == 'rule' else '紀錄'
    t.type_basis = t.kind_basis.replace('⇒ 行為規定', '⇒ 規則').replace('⇒ 事實陳述/背景說明', '⇒ 紀錄').replace('⇒ 事實陳述', '⇒ 紀錄')
    if t.type != '規則':
        t.status = None
        continue
    searched, found = code_check('\n'.join(t.lines))
    pre = '先查移除:無;L01~L23(IE 頁)與 11_功能總表(IE)對不上;'
    if found:
        t.status, t.status_basis = '已實作', pre + '程式入口查得到:' + '、'.join('`%s`(%s)' % f for f in found[:4]) + ('…等 %d 個' % len(found) if len(found) > 4 else '')
    elif searched:
        ev = next(((s, removed_token(s)) for s in searched if removed_token(s)), None)
        if ev:
            t.status, t.status_basis = '已移除', '先查移除:條文點名的 `%s` 在產品碼 0 命中,且 %s 寫收掉,逐字「%s」' % (ev[0], ev[1][0], ev[1][1][:160])
        else:
            t.status, t.status_basis = '未實作', pre + '條文點名的入口在產品碼 0 命中、也查不到收掉的記載:' + '、'.join('`%s`' % s for s in searched[:6])
    else:
        t.status, t.status_basis = '狀態待查', pre + '條文內沒有可查的端點 / 畫面檔 / 資料表欄位名'
    u = {'lines': t.lines, 'l0': t.l0 + 1, 'nofence': t.file == 'b'}
    t.acc = sp.find_label_blocks(u, sp.LABEL_ACC, maxlines=10 ** 6)
    t.red = sp.find_label_blocks(u, sp.LABEL_RED, maxlines=10 ** 6)
    t.acc_cls = '照抄' if t.acc else '驗收缺'
    t.red_cls = '照抄' if t.red else '紅向缺'

RULES = [t for t in LIVE if t.type == '規則']
RECS = [t for t in LIVE if t.type == '紀錄']
QS = [t for t in LIVE if t.type == '待Jim題目']
C = collections.Counter(t.status for t in RULES)
NC = sum(1 for t in RULES if t.contra)
NACC = sum(1 for t in RULES if t.acc_cls == '驗收缺')
SRCNAME = {'a1': 'a · 28_BIANCHE_SPEC.md', 'a2': 'a · SPEC_bianche_IE.md', 'b': 'b · 編制表規格書_Jim版.xlsx', 'c': 'c · 廠務編制表設計規格_20260620.md', 'd': 'd · M2 10_SPEC.md',
           'e1': 'e · 定案_20261015_編制表IE_EOLR欄位_取MP依據 (1).md(Jim 2026-10-15)', 'e2': 'e · 定案_20261015_勾選員角色與勾選表兩張_外移MP回填_v2.md(Jim 2026-10-15)',
           'e3': 'e · 工單_20261015_真檔移出repo與規格回寫.md 第四項(滿載率,中樞裁;依據 Jim 2026-07-28)'}


def where(t):
    if t.file == 'b':
        return '%s,分頁「%s」' % (SRCNAME['b'], t.title)
    s = '%s 第 %d–%d 行' % (SRCNAME[t.file], t.l0 + 1, t.l1)
    return s + (';另見 ' + t.also if getattr(t, 'also', None) else '')


o = ['# M2_編制表 合併規格 v2(草稿)', '',
     '> v2:加今日三份定案(來源 e),舊版改名 `10_SPEC_合併版_草稿_作廢.md`。', '',
     '> **草稿,不取代 `M2_編制表\\10_SPEC.md`。** 依中樞 2026-10-15 續令第三項:來源四處 a~d,逐條標出自哪一處;條的定義、類型、狀態、驗收照 M1 v2(`tools/spec_merge/merge_v2.py`)。產生器 `tools/spec_merge/merge_m2.py`,%s。' % time.strftime('%Y-%m-%d %H:%M'), '',
     '## 數字', '',
     '| 總條數(規則) | 已實作 | 未實作 | 已移除 | 狀態待查 | 矛盾待裁 | 驗收缺 | 紀錄(附錄,不計入) | ⑯待Jim題目(另計) |',
     '|---|---|---|---|---|---|---|---|---|',
     '| %d | %d | %d | %d | %d | %d | %d | %d | %d |' % (len(RULES), C['已實作'], C['未實作'], C['已移除'], C['狀態待查'], NC, NACC, len(RECS), len(QS)), '',
     '## 本版另加的切條規則(其餘同 M1 v2)', '',
     '- `1.1` 這類點號編號、`區塊 A` 這類字母標號也算編號。',
     '- b(xlsx):一頁是一條(整張表是一條),條文逐字 = 該頁每一個非空格「儲存格: 內容」(公式照公式字串,換行以 ⏎ 表示);⑯待Jim處理 一列一條(中樞裁),另計,不判狀態驗收。',
     '- a 的 `28_BIANCHE_SPEC.md` 與 c 的 `廠務編制表設計規格_20260620.md` 同號同文的條併成一條、出處寫兩處;同號不同文兩條都留,標矛盾待裁。',
     '- 狀態:M1 的功能清單 L01~L23 與 11_功能總表 都是 IE 頁,M2 對不上,直接走程式入口查(同 M1 v2 第 ③ 步)與移除查。', '',
     '## 來源(sha256)', '']
for k, (lab, p) in SRC.items():
    o.append('- %s:`%s` %s' % (SRCNAME[k], p, sha(p)[:16]))
o += ['', '---', '', '# 條文(規則類)', '']


def body(t):
    o.append('- **條文逐字**:')
    emit_block(o, t.lines)
    if t.notes:
        o.append('- **修改紀錄**:')
        for n in t.notes:
            o.append('  - ' + n)


for t in RULES:
    o.append('## 條號:%s' % t.id)
    o.append('')
    o.append('- **出自**:' + where(t))
    o.append('- **類型**:規則 — 分類依據:' + t.type_basis)
    if t.contra:
        o.append('- **狀態**:**矛盾待裁**(實作判定:%s — %s)' % (t.status, t.status_basis))
        for c in t.contra:
            o.append('  - 矛盾依據:' + c)
    else:
        o.append('- **狀態**:%s — 判定依據:%s' % (t.status, t.status_basis))
    if t.acc:
        o.append('- **驗收方式**:照抄(原文有寫)')
        for (ln, seg, _) in t.acc:
            emit_block(o, seg)
    else:
        o.append('- **驗收方式**:驗收缺 — 原文沒有驗收標示段,本條屬規則')
    if t.red:
        o.append('- **紅向**:照抄(原文有寫)')
        for (ln, seg, _) in t.red:
            emit_block(o, seg)
    else:
        o.append('- **紅向**:紅向缺')
    if getattr(t, 'pending', None):
        o.append('- **待裁**(照定案原文標「待裁」,不填任何預設值):')
        emit_block(o, t.pending)
    body(t)
    o.append('')
o += ['---', '', '# 附錄 A · ⑯待Jim處理(%d 題,一列一條)' % len(QS), '']
for t in QS:
    o.append('## %s' % t.id)
    o.append('')
    o.append('- **出自**:' + where(t))
    body(t)
    o.append('')
o += ['# 附錄 B · 紀錄類(%d 條;不計入總條數,不判狀態、不判驗收)' % len(RECS), '']
for t in RECS:
    o.append('## 紀錄:%s' % t.id)
    o.append('')
    o.append('- **出自**:' + where(t))
    o.append('- **類型**:紀錄 — 分類依據:' + t.type_basis)
    for c in t.contra:
        o.append('- **矛盾記載**:' + c)
    body(t)
    o.append('')
o += ['# 附錄 C · 非條文材料(前言 / 標題殼 / ⑯ 頁首)', '']
for (kind, key, a, b, seg) in NON:
    o.append('## %s · %s%s' % (kind, SRCNAME[key], '' if key == 'b' else ' 第 %d–%d 行' % (a + 1, b)))
    emit_block(o, seg)
    o.append('')
o += ['# 附錄 D · 狀態待查 / 驗收缺 清單', '', '## 狀態待查', '']
o += ['- %s(%s)' % (t.id, t.title[:60]) for t in RULES if t.status == '狀態待查']
o += ['', '## 待裁', '']
o += ['- %s:%s' % (t.id, next((l for l in t.pending if l.startswith('**')), t.pending[0])[:120]) for t in RULES if getattr(t, 'pending', None)]
o += ['', '## 驗收缺', '']
o += ['- %s(%s)' % (t.id, t.title[:60]) for t in RULES if t.acc_cls == '驗收缺']
o += ['', '# 附錄 E · 無損核對', '']
allok = True
for key in ('a1', 'a2', 'c', 'd', 'e1', 'e2'):
    n = len(LINES[key])
    pos, ok = 0, True
    for a, b in sorted(COVER[key]):
        ok &= a == pos
        pos = b
    ok &= pos == n
    allok &= ok
    o.append('- %s:來源 %d 行,逐行涵蓋 = %s' % (SRCNAME[key], n, ok))
nx = sum(len(v) for v in XL.values())
nx_out = sum(len(t.lines) - 1 for t in T if t.file == 'b') + sum(len(seg) - 1 for (k, key, a, b, seg) in NON if key == 'b')
o.append('- %s:非空格 %d 格,條文 + ⑯ 頁首逐格搬出 %d 格,相等 = %s' % (SRCNAME['b'], nx, nx_out, nx == nx_out))
allok &= nx == nx_out
o += ['', '全部來源無損:**%s**' % allok, '']
open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(o))
print('OUT', OUT, os.path.getsize(OUT))
print('規則', len(RULES), dict(C), '矛盾', NC, '驗收缺', NACC, '紀錄', len(RECS), '⑯', len(QS), '無損', allok)
print('依來源', collections.Counter((t.file, t.type) for t in LIVE))
