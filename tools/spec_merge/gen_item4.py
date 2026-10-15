# -*- coding: utf-8 -*-
"""工單 20261015 第四項:M2 驗收盤點 v2 / 新版IE 功能規格 v2 / 編制表 功能規格 v2(文件工具,不是產品程式)。"""
import collections
import os
import re
import runpy
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
os.environ['M1OUT'] = os.devnull
G = runpy.run_path(os.path.join(HERE, 'merge_v2.py'))
LIVE, Tiao, classify, blocks, sp, read, HEAD = G['LIVE'], G['Tiao'], G['classify'], G['blocks'], G['sp'], G['read'], G['HEAD']
num_id, has_body, emit_block, provenance = G['num_id'], G['has_body'], G['emit_block'], G['provenance']
D1 = 'D:/smartpn-datacenter/DC/1_規格/M1_IE/'
D2 = 'D:/smartpn-datacenter/DC/1_規格/M2_編制表/'
NOW = time.strftime('%Y-%m-%d %H:%M')
SFX = os.environ.get('ITEM4_SFX', '')     # 試跑時給字尾,不覆蓋正式輸出


def outp(p):
    return os.path.join(HERE, os.path.basename(p).replace('.md', SFX + '.md')) if SFX else p


# ───────────── L01~L23 元素名(影響面用)─────────────
LKEY = []
n = 0
for row in read(D1 + '既有功能清單.md'):
    if re.match(r'^\|\s*L\d', row):
        c = [x.strip() for x in row.strip().strip('|').split('|')]
        toks = [t for t in re.findall(r'[\u4e00-\u9fff]{3,}', c[2]) if t not in ('看得到', '全角色')]
        toks += [t for t in re.findall(r'\b(?:CSA|C2B|PPH)\b', c[2])]
        if toks:
            LKEY.append((c[0], sorted(set(toks), key=toks.index)))
        n += 1
        if n >= 26:
            break


def impact(text):
    hits = []
    for lid, toks in LKEY:
        h = [t for t in toks if t in text]
        if h:
            hits.append('%s(「%s」)' % (lid, '」「'.join(h[:2])))
    return ('條文含 L01~L23 元素名:' + '、'.join(hits)) if hits else '對 L01~L23 元素名 0 命中(未見會動到的既有功能)'


def semantics(text):
    m = re.search(r'語意待裁|待裁|未定義|不確定|規格未定|沒定義', text)
    if m:
        return '語意待裁 — 原文自載「%s」' % m.group(0)
    return '原文未自標語意不清(本輪未逐條人工判語意)'


# ───────────── 舊檔(v1)條目解析 ─────────────
def parse_v1(path):
    L = read(path)
    ents, cur, i = [], None, 0
    while i < len(L):
        l = L[i]
        if l.startswith('## 【'):
            cur = {'head': l, 'rows': collections.OrderedDict(), 'text': [], 'start': i}
            ents.append(cur)
        elif l.startswith('## 附') or (l.startswith('## ') and not l.startswith('## 【') and cur is not None and cur.get('done')):
            cur = None
        elif cur is not None:
            m = re.match(r'^\| \*\*(.+?)\*\* \| (.*) \|$', l)
            if m:
                cur['rows'][m.group(1)] = m.group(2)
            if l.strip() == '**條文逐字**':
                j = i + 1
                while j < len(L) and not re.match(r'^~{3,}$', L[j]):
                    j += 1
                f = L[j]
                k = j + 1
                while k < len(L) and L[k] != f:
                    k += 1
                cur['text'] = L[j + 1:k]
                cur['done'] = True
                i = k
        i += 1
    return ents


def emit_entry(o, eid, title, rows, text, extra_blocks=()):
    o.append('## 【%s】%s' % (eid, title))
    o.append('')
    o.append('| 欄 | 內容 |')
    o.append('|---|---|')
    for k, v in rows.items():
        o.append('| **%s** | %s |' % (k, str(v).replace('\n', ' ').replace('|', '\\|') if k != '條號' else v))
    o.append('')
    for lab, seg in extra_blocks:
        o.append('**%s**' % lab)
        o.append('')
        emit_block(o, seg)
        o.append('')
    o.append('**條文逐字**')
    o.append('')
    emit_block(o, text)
    o.append('')
    o.append('---')
    o.append('')


def tmp_tiao(eid, lines, l0=0):
    t = Tiao(eid, 'v1', l0, l0 + len(lines), lines, lines[0] if lines else '')
    t.cid = eid
    return t


# ═════════════ 一、M2 驗收盤點 v2 ═════════════
m2p = D2 + '10_SPEC.md'
M2L = read(m2p)
G['SRCS']['M2_10_SPEC'] = m2p
st = []
for i, l in enumerate(M2L):
    m = HEAD.match(l)
    if m:
        lab, kind = num_id(m.group(2))
        if kind in ('primary', 'part'):
            st.append((i, lab, m.group(2)))
M2T, M2NON, cover = [], [], []
if st[0][0] > 0:
    M2NON.append(('前言', 0, st[0][0]))
    cover.append((0, st[0][0]))
for k, (s, lab, ti) in enumerate(st):
    e = st[k + 1][0] if k + 1 < len(st) else len(M2L)
    cover.append((s, e))
    if not has_body(M2L[s:e]):
        M2NON.append(('標題殼', s, e))
        continue
    t = Tiao('M2-SPEC §%s' % lab, 'M2_10_SPEC', s, e, M2L[s:e], ti.strip())
    t.cid = lab
    t.kind, t.kind_basis = classify(t)
    t.acc = blocks(t, sp.LABEL_ACC)
    t.red = blocks(t, sp.LABEL_RED)
    t.acc_cls = '照抄' if t.acc else ('驗收缺' if t.kind == 'rule' else '不需驗收')
    t.red_cls = '照抄' if t.red else ('紅向缺' if t.kind == 'rule' else '不適用(事實陳述)')
    M2T.append(t)
pos, ok = 0, True
for a, b in sorted(cover):
    ok &= a == pos
    pos = b
ok &= pos == len(M2L)
cnt = collections.Counter(t.acc_cls for t in M2T)
o = ['# M2_編制表 10_SPEC · 驗收盤點 v2(%s)' % NOW, '',
     '> 依 `工單_20261015_合併版重做_條的定義與狀態判法` 第四項:照 3-1 重切條(整張表是一條,P-5-2 規則表不再拆成 7 條)、照 3-4 三分類重標。**不合併、不改任何條文。**',
     '> 舊檔 `驗收盤點_20261014_20261014_作廢.md` 留作對照。判法同 `M1_IE\\10_SPEC_合併版_草稿_v2.md` 開頭「本版怎麼切條、怎麼判」。', '',
     '## 結果', '',
     '- 條數:**%d**(照抄 %d、**驗收缺 %d**、不需驗收 %d)' % (len(M2T), cnt['照抄'], cnt['驗收缺'], cnt['不需驗收']), '',
     '| 條號 | 標題 | 行 | 驗收方式 | 分類依據 | 紅向 |', '|---|---|---|---|---|---|']
for t in M2T:
    basis = '原文有寫(第 %s 行起)' % '、'.join(str(b[0]) for b in t.acc) if t.acc else t.kind_basis
    o.append('| %s | %s | %d–%d | %s | %s | %s |' % (t.id, t.title.replace('|', '\\|')[:60], t.l0 + 1, t.l1, t.acc_cls, basis.replace('|', '\\|'), t.red_cls))
o += ['', '## 驗收缺清單', '']
for t in M2T:
    if t.acc_cls == '驗收缺':
        o.append('- %s(第 %d–%d 行)— %s' % (t.id, t.l0 + 1, t.l1, t.kind_basis))
o += ['', '## 照抄的驗收原文', '']
for t in M2T:
    for (ln, seg, _) in t.acc:
        o.append('### %s · 原文第 %d 行起' % (t.id, ln))
        emit_block(o, seg)
        o.append('')
o += ['## 非條文(不算條)', '']
for kind, a, b in M2NON:
    o.append('- %s:第 %d–%d 行' % (kind, a + 1, b))
o += ['', '## 無損核對', '', '- `10_SPEC.md` 來源 %d 行,條與非條文逐行涵蓋、無重疊無缺漏 = %s' % (len(M2L), ok), '']
P_ACC = outp(D2 + '驗收盤點_v2.md')
if not os.environ.get('ITEM4_ONLY_IE'):
    open(P_ACC, 'w', encoding='utf-8', newline='\n').write('\n'.join(o))
print('M2 驗收盤點 v2', len(M2T), dict(cnt), '無損', ok, P_ACC)

# ═════════════ 二、新版 IE 功能規格 v2 ═════════════
srcA = [t for t in G['RULES'] if t.status in ('未實作', '狀態待查')]   # v3:只取規則類
IDS = {t.cid: t for t in LIVE if t.file == '10_SPEC'}
AID = {}
for k, t in enumerate(srcA, 1):
    AID[t.id] = 'A-%03d' % k
DEPRX = re.compile(r'先做|先完成|前置|之後才|依賴|相依|需先|要先|做完才|完成後才')
IDREF = re.compile(r'(?<![\d-])(\d{1,2}(?:-[0-9]+[a-z]?)+)(?![\d-])')


def deps(t):
    out = []
    for i, l in enumerate(t.lines):
        if DEPRX.search(l):
            for m in IDREF.finditer(l):
                c = m.group(1)
                if c in IDS and IDS[c].id != t.id:
                    out.append((IDS[c].id, t.l0 + i + 1, DEPRX.search(l).group(0)))
    return out


ents = []
for t in srcA:
    d = deps(t)
    dep_txt = ('原文載:' + ';'.join('第 %d 行「%s」提到 %s%s' % (ln, w, i, '(=%s)' % AID[i] if i in AID else '(已實作或不在本表)') for i, ln, w in d[:4])) if d else '原文未載相依'
    text = '\n'.join(t.lines)
    acc_txt = ('照抄(原文有寫,見下方「驗收原文」)' if t.acc_cls == '照抄' else '%s — 分類依據:%s' % (t.acc_cls, t.kind_basis))
    rows = collections.OrderedDict([
        ('條號', AID[t.id]), ('來源', 'a(`10_SPEC_合併版_草稿_v2.md` 條 `%s`,狀態=%s)' % (t.id, t.status)),
        ('出處', t.prov), ('驗收方式', acc_txt), ('紅向', '照抄(見下方「紅向原文」)' if t.red_cls == '照抄' else t.red_cls),
        ('狀態', '%s — %s' % (t.status, t.status_basis)), ('語意', semantics(text)),
        ('相依', dep_txt), ('影響面', impact(text))])
    xb = [('驗收原文(第 %d 行起)' % ln, seg) for (ln, seg, _) in t.acc] + [('驗收原文(本單驗收節,第 %d–%d 行)' % (a + 1, b), seg) for (a, b, seg) in t.acc_extra]
    xb += [('紅向原文(第 %d 行起)' % ln, seg) for (ln, seg, _) in t.red]
    ents.append((AID[t.id], '%s(%s)' % (t.id, t.title[:60]), rows, t.lines, xb, t, d))

v1ie = parse_v1(D1 + '新版IE_功能規格_草稿_20261014_作廢.md' if os.path.exists(D1 + '新版IE_功能規格_草稿_20261014_作廢.md') else D1 + '新版IE_功能規格_草稿.md')
bc = []
nb = nc = 0
for e in v1ie:
    src = e['rows'].get('來源', '')
    if src.startswith('b'):
        nb += 1
        eid = 'B-%02d' % nb
        rows = collections.OrderedDict(e['rows'])
        rows['條號'] = eid
        rows['驗收方式'] = '不需驗收 — 分類依據:本列是 ⑧待Jim處理 的問答紀錄,該頁自述「七項全部有答案了 … 本頁現行【0 項待 Jim】」⇒ 事實陳述(已答紀錄)'
        rows['紅向'] = '不適用(事實陳述)'
        bc.append((eid, e['head'][3:], rows, e['text'], [], None, []))
    elif src.startswith('c'):
        nc += 1
        eid = 'C-%02d' % nc
        rows = collections.OrderedDict(e['rows'])
        rows['條號'] = eid
        kind, kb = classify(tmp_tiao(eid, ['## ' + eid] + e['text']))
        rows['驗收方式'] = ('驗收缺' if kind == 'rule' else '不需驗收') + ' — 分類依據:' + kb.replace('第 ', '條文第 ')
        rows['紅向'] = '紅向缺' if kind == 'rule' else '不適用(事實陳述)'
        if eid == 'C-01':   # 人工覆核:機械判的「改成」在此句是過去式敘述
            rows['驗收方式'] = '不需驗收 — 分類依據(人工覆核,推翻機械判的「改成」):「改成」在此句是敘述匯出閘 2026-10-07 前的變更(歷史);全項是已知未修的現況紀錄(「依令不修」),沒有規定系統該怎麼做'
            rows['紅向'] = '不適用(事實陳述)'
        if eid == 'C-06':   # 人工覆核:條文自己寫了怎麼驗
            rows['驗收方式'] = '照抄(原文有寫)— 條文逐字:「權限總表第三節「驗三層」的第三層(入口節點數 0)」;另見 2026-10-14 夜間工單第八項實量結果(權限第三層_入口節點_20261014\\結果.md,【未全過】)'
        bc.append((eid, e['head'][3:], rows, e['text'], [], None, []))

allE = ents + bc
cA = collections.Counter(x[5].acc_cls for x in ents)
nAccMiss = sum(1 for x in allE if x[2]['驗收方式'].startswith('驗收缺'))
nSem = sum(1 for x in allE if x[2].get('語意', '').startswith('語意待裁'))
# 建議順序:相依先;再依 未實作 > 待查、照抄 > 驗收缺 > 不需驗收
rank = {'照抄': 0, '驗收缺': 1, '不需驗收': 2}
orderA = sorted(ents, key=lambda x: (0 if x[5].status == '未實作' else 1, rank[x[5].acc_cls], x[0]))
placed, seq = set(), []


def place(x):
    if x[0] in placed:
        return
    for (i, _, _) in x[6]:
        if i in AID:
            y = next(z for z in ents if z[0] == AID[i])
            place(y)
    placed.add(x[0])
    seq.append(x[0])


for x in orderA:
    place(x)
o = ['# 新版 IE 功能規格 v3 · 草稿(%s)' % NOW, '',
     '> **草稿。只寫規格,不寫程式、不改任何現有功能。** 依 `工單_20261015_合併版重做_條的定義與狀態判法` 第四項 + 中樞 2026-10-15 續令第四項(來源改規則類;⑧ 一列一條)。產生器 `tools/spec_merge/gen_item4.py`。',
     '> **來源限三處**:a = `10_SPEC_合併版_草稿_v2.md` 裡【規則類】狀態「未實作」與「狀態待查」的條(紀錄類不入);b = `IE規格書_Jim版.xlsx` 分頁「⑧待Jim處理」(逐字沿用 2026-10-14 草稿自 xlsx 唯讀抄出的那 7 列,本輪未再開 xlsx);c = 指揮中心第二段清單(同上沿用 7 項)。',
     '> 舊檔 `新版IE_功能規格_草稿_20261014_作廢.md` 留作對照。六欄判法同合併版 v2;另加:語意(只認原文自標「待裁 / 未定義 / 不確定」)、相依(只認原文同一行同時有「先 / 前置 / 依賴 / 之後才…」與條號)、影響面(條文是否含 `既有功能清單.md` L01~L23 的元素名)。', '',
     '## 總數', '',
     '- 總條數:**%d**(a:%d〔未實作 %d、狀態待查 %d〕、b:%d、c:%d)' % (len(allE), len(ents), sum(1 for x in ents if x[5].status == '未實作'), sum(1 for x in ents if x[5].status == '狀態待查'), nb, nc),
     '- 驗收缺:**%d**(a 的驗收:照抄 %d、驗收缺 %d、不需驗收 %d)' % (nAccMiss, cA['照抄'], cA['驗收缺'], cA['不需驗收']),
     '- 語意待裁:**%d**(只計原文自標)' % nSem,
     '- 有相依(原文載)的條:%d' % sum(1 for x in ents if x[6]), '',
     '## 建議順序(只建議,不執行)', '',
     '規則:原文載相依的先排被依賴者;其餘 未實作 先於 狀態待查,同狀態內 驗收照抄(拿得到驗收就能開工)> 驗收缺 > 不需驗收。b(已答已落地)不排;c 照 2026-10-14 草稿原排。', '',
     ' → '.join(seq), '',
     'L01~L23 元素名(影響面比對用,取自各列「元素」欄 3 字以上中文詞):' + ';'.join('%s %s' % (lid, '/'.join(t)) for lid, t in LKEY), '', '---', '']
for x in allE:
    emit_entry(o, x[0], x[1], x[2], x[3], x[4])
P_IE = outp(D1 + '新版IE_功能規格_草稿_v3.md')
open(P_IE, 'w', encoding='utf-8', newline='\n').write('\n'.join(o))
print('新版IE v2', len(allE), 'a', len(ents), 'b', nb, 'c', nc, '驗收缺', nAccMiss, '語意待裁', nSem, '有相依', sum(1 for x in ents if x[6]), P_IE)
print('順序前 15', seq[:15])

# ═════════════ 三、編制表 功能規格 v2 ═════════════
v1m2p = D2 + '編制表_功能規格_草稿_20261014_作廢.md' if os.path.exists(D2 + '編制表_功能規格_草稿_20261014_作廢.md') else D2 + '編制表_功能規格_草稿.md'
v1m2 = parse_v1(v1m2p)
stat_of = {}
for e in v1m2:
    m = re.search(r'P-5-(\d)', e['head'])
    if m and e['rows'].get('狀態'):
        stat_of.setdefault('P-5-' + m.group(1), e['rows']['狀態'])
entsB = []
k = 0
for t in M2T:
    if not t.cid.startswith('P-5-'):
        continue
    k += 1
    eid = 'M-%02d' % k
    text = '\n'.join(t.lines)
    t.prov = provenance(t)
    rows = collections.OrderedDict([
        ('條號', eid), ('來源', 'a(M2 `10_SPEC.md` §%s,%d–%d 行)' % (t.cid, t.l0 + 1, t.l1)), ('出處', t.prov),
        ('驗收方式', '照抄(原文有寫,見下方「驗收原文」)' if t.acc_cls == '照抄' else '%s — 分類依據:%s' % (t.acc_cls, t.kind_basis)),
        ('紅向', '照抄(見下方「紅向原文」)' if t.red_cls == '照抄' else t.red_cls),
        ('狀態', stat_of.get(t.cid, '未實作(沿用 2026-10-14 草稿判定)') + '(第四項只重標驗收,狀態沿用 2026-10-14 草稿)'),
        ('語意', semantics(text)), ('相依', '原文未載相依' if not DEPRX.search(text) else '原文載相依字樣「%s」,未指名條號' % DEPRX.search(text).group(0)),
        ('影響面', impact(text))])
    xb = [('驗收原文(第 %d 行起)' % ln, seg) for (ln, seg, _) in t.acc] + [('紅向原文(第 %d 行起)' % ln, seg) for (ln, seg, _) in t.red]
    entsB.append((eid, 'M2 10_SPEC %s' % t.title[:60], rows, t.lines, xb, t.acc_cls))
nq = 0
for e in v1m2:
    if e['rows'].get('來源', '').startswith('b'):
        nq += 1
        eid = 'Q-%02d' % nq
        rows = collections.OrderedDict(e['rows'])
        rows['條號'] = eid
        rows['驗收方式'] = '不需驗收 — 分類依據:本列是 ⑯待Jim處理 的業務真相題目(「實得 / 不確定的是什麼」),題目本身不是行為規定;Jim 裁定、落成條文時再定驗收'
        rows['紅向'] = '不適用(題目,不是行為規定)'
        entsB.append((eid, e['head'][3:], rows, e['text'], [], '不需驗收'))
cB = collections.Counter(x[5] for x in entsB)
o = ['# 編制表 功能規格 v2 · 草稿(%s)' % NOW, '',
     '> **草稿。只寫規格,不寫程式、不改任何現有功能。** 依 `工單_20261015_合併版重做_條的定義與狀態判法` 第四項:照 3-4 重標;切條照 3-1(P-5-2 規則表整張是一條,不再拆 7 條)。',
     '> 來源:(a) M2 `10_SPEC.md` §P-5(P-5-1 ~ P-5-6,狀態沿用 2026-10-14 草稿);(b) `編制表規格書_Jim版.xlsx`「⑯待Jim處理」16 列(逐字沿用 2026-10-14 草稿自 xlsx 唯讀抄出者,本輪未再開 xlsx)。',
     '> 舊檔 `編制表_功能規格_草稿_20261014_作廢.md` 留作對照。', '',
     '## 總數', '',
     '- 總條數:**%d**(a:%d、b:%d)' % (len(entsB), k, nq),
     '- 驗收缺:**%d**;照抄 %d;不需驗收 %d' % (cB['驗收缺'], cB['照抄'], cB['不需驗收']),
     '- 語意待裁:**%d**(只計原文自標)' % sum(1 for x in entsB if x[2].get('語意', '').startswith('語意待裁')), '',
     '## 建議順序(只建議,不執行)', '',
     '原文未載相依條號;依 P-5 節內次序:%s;b 的 16 題是業務真相,先由 Jim 裁,不排。' % ' → '.join(x[0] for x in entsB if x[0].startswith('M')), '', '---', '']
for x in entsB:
    emit_entry(o, x[0], x[1], x[2], x[3], x[4])
P_M2 = outp(D2 + '編制表_功能規格_草稿_v2.md')
if not os.environ.get('ITEM4_ONLY_IE'):
    open(P_M2, 'w', encoding='utf-8', newline='\n').write('\n'.join(o))
print('編制表 v2', len(entsB), 'a', k, 'b', nq, dict(cB), P_M2)
