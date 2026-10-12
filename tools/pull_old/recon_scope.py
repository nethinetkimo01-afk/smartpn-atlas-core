# -*- coding: utf-8 -*-
"""recon_scope.py —— 唯讀對平「全搬完」的範圍(工單 20261012 清空重匯與129上線 第一項)。

只讀 raw\\(舊系統原樣檔),不寫任何庫、不連任何網路。算:
  舊系統工序總列數 / 依 1609 排除 / 依 ART 一對多排除 / 依 60-120 取版排除 / 同 EOLR 重複 header / 應搬總列數 / 剩餘差額,
  並單獨列出清單外 102 個 header(只撈到裁斷段)。每一類標依據;查不到依據的列成清單。
用法: python tools\\pull_old\\recon_scope.py [輸出.md]
"""
import collections
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
RAW = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009\raw'
OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)
CFG = json.load(open(os.path.join(OUT, '_遷移設定.json'), encoding='utf-8'))
EXPECT = set(CFG['expect_one_to_many'])
L = lambda *p: json.load(open(os.path.join(RAW, *p), encoding='utf-8'))


def rows_of(folder, sg, e=None):
    fn = 'cell_%s_e%d.json' % (sg, e) if e else 'cell_%s.json' % sg
    p = os.path.join(RAW, folder, fn)
    if not os.path.exists(p):
        return None
    c = json.load(open(p, encoding='utf-8'))
    return [x for z in c['zones'] if z['zone'] != '_summary' for x in z['rows']]


recs = L('ie_list.json')['records']
H = {}
for r in recs:
    det = L('header_%d' % r['id'], 'detail.json')['header']
    nm = TAIL.sub('', det.get('model_name') or r['model_name']).strip()
    H[r['id']] = dict(id=r['id'], name=nm, eolr=int(r['eolr']), arts=list(r['arts']))
    n = {}
    for sg in SEGS:
        rr = rows_of('header_%d' % r['id'], sg, int(r['eolr']))
        n[sg] = len(rr) if rr is not None else None
    H[r['id']]['n'] = n
    H[r['id']]['rows'] = sum(v or 0 for v in n.values())
    H[r['id']]['missing_seg'] = [s for s, v in n.items() if v is None]

total = sum(v['rows'] for v in H.values())
excl_1609 = [h for h, v in H.items() if v['name'].upper().startswith(CFG['exclude_name_prefix'].upper())]
kept = {h: v for h, v in H.items() if h not in excl_1609}
art_models = collections.defaultdict(set)
for h, v in kept.items():
    for x in v['arts']:
        art_models[x].add(v['name'])
otm = {x for x, s in art_models.items() if len(s) > 1}
assert otm == EXPECT, sorted(otm ^ EXPECT)
skipped = [h for h, v in kept.items() if not [x for x in v['arts'] if x not in otm]]
imp = {h: v for h, v in kept.items() if h not in skipped}
by_name = collections.defaultdict(list)
for h, v in sorted(imp.items()):
    by_name[v['name']].append(h)
canon, dropped = {}, []
for nm, hs in by_name.items():
    cand = sorted(hs, key=lambda h: (0 if imp[h]['eolr'] == 120 else 1, -imp[h]['rows'], h))
    canon[nm] = cand[0]
    for o in cand[1:]:
        dropped.append((nm, o, imp[o]['eolr'], imp[o]['rows'], cand[0], imp[cand[0]]['eolr']))
n1609 = sum(H[h]['rows'] for h in excl_1609)
nskip = sum(H[h]['rows'] for h in skipped)
d_ver = [x for x in dropped if x[2] != x[5]]
d_dup = [x for x in dropped if x[2] == x[5]]
n_ver = sum(x[3] for x in d_ver)
n_dup = sum(x[3] for x in d_dup)
canon_rows = sum(imp[h]['rows'] for h in canon.values())
should = total - n1609 - nskip - n_ver
gap = should - canon_rows
# 清單外 102
extra = sorted(d for d in os.listdir(RAW) if d.startswith('extra_header_'))
ex_rows = {}
ex_seg_missing = collections.Counter()
for d in extra:
    n = {}
    for sg in SEGS:
        rr = rows_of(d, sg)
        n[sg] = len(rr) if rr is not None else None
        if rr is None:
            ex_seg_missing[sg] += 1
    ex_rows[d] = n
ex_cut = sum(v['cutting'] or 0 for v in ex_rows.values())
A = []
P = A.append
P('# 對平「全搬完」範圍(唯讀)· recon_scope.py')
P('')
P('只讀 `raw\\`;沒寫任何庫、沒連任何網路。每個 header 的列數 = 該 header 自己 EOLR 視圖四段相加(不含 `_summary`)。')
P('')
P('| 項 | 列數 | 依據 |')
P('|---|---:|---|')
P('| 舊系統工序總列數(清單內 %d 個 header) | **%d** | `ie_list.json` + 各 header `cell_<段>_e<EOLR>.json` |' % (len(H), total))
P('| 依 1609 排除(%d 個 header)| %d | Jim 2026-10-09 10:10;`20261009遷移規格` 三 條5 |' % (len(excl_1609), n1609))
P('| 依 ART 一對多排除(整個 header 的 ART 全在名單內,%d 個 header)| %d | Jim 11:54;`ART一對多Model的處置` 二 條3、條5(ART 不存在,工序無處可掛)|' % (len(skipped), nskip))
P('| 依 60/120 取版排除(非本尊且 EOLR 與本尊不同,%d 個 header)| %d | Jim 16:14「匯入 120」;`60_120取版與標時處置` 二 條2、條4 |' % (len(d_ver), n_ver))
P('| **應搬總列數**(= 總數 − 以上三項)| **%d** | 以上相減 |' % should)
P('| 實際進 Model 本體的列(各鞋型一個本尊 header 的列)| %d | 本尊選法同 `import_old_ie.py` |' % canon_rows)
P('| **剩餘差額**(應搬 − 進本體)| **%d** | 全是「同 EOLR 重複 header」(%d 個 header)|' % (gap, len(d_dup)))
P('')
P('## 剩餘差額逐筆:同鞋型同 EOLR 內重複建過的 header(%d 列)' % n_dup)
P('')
P('**★查不到依據**:`60_120取版` 只寫「60 與 120 → 取 120;只有 60 → 取 60」,沒寫「同 EOLR 重複」該留哪一個;`規格缺清單_20261009` #7 列為規格缺,至今沒有裁示。匯入程式當時用「列數最多、再取編號小」是自補規則,不是依據。')
P('')
P('| 鞋型 | 沒進本體的 header | EOLR | 列數 | 本尊 header | 本尊列數 |')
P('|---|---:|---:|---:|---:|---:|')
for nm, o, eo, ro, ch, ec in sorted(d_dup):
    P('| %s | %d | %d | %d | %d | %d |' % (nm, o, eo, ro, ch, imp[ch]['rows']))
P('')
P('## 清單外 %d 個 header(`raw\\extra_header_*`)' % len(extra))
P('')
P('| 項 | 數 |')
P('|---|---:|')
P('| 已撈到的裁斷段列數 | %d |' % ex_cut)
for sg in SEGS[1:]:
    P('| 沒撈到 %s 的 header 數 | %d / %d |' % (sg, ex_seg_missing[sg], len(extra)))
P('')
P('結論:**「沒撈完」,不是「依裁示排除」**。依據:`00_現行有效條文總表_20261009` 寫的是「**暫不匯,查清楚再決定**」(`20261009遷移規格` 三 條12),不是排除裁示;`102個header查證_20261009` 明載「針車/成型/STF 三段當時沒撈」。這 102 個與清單內 header 同鞋名同 EOLR(查證檔結論),進新系統就是同一問題:同 Model+EOLR 只能一套工序,留哪一套規格沒寫(規格缺 #7、#15 乙)。')
P('')
P('★**「全搬完」的總數因此算不出來**:102 個 header 的針車/成型/STF 列數是未知(未撈),補撈要對舊系統做 HTTP GET。')
txt = '\n'.join(A) + '\n'
if len(sys.argv) > 1:
    open(sys.argv[1], 'w', encoding='utf-8').write(txt)
print(txt)

# ── 20261012 唯一值重複修正單 條2:先到先留、header id 升冪(不挑列數最多、不挑編號最小)的重算 ──
fc_ver, fc_dup, fc_rows = 0, 0, []
for nm, hs in by_name.items():
    e_keep = 120 if any(imp[h]['eolr'] == 120 for h in hs) else 60
    same = sorted(h for h in hs if imp[h]['eolr'] == e_keep)
    fc_ver += sum(imp[h]['rows'] for h in hs if imp[h]['eolr'] != e_keep)
    for h in same[1:]:
        fc_dup += imp[h]['rows']
        fc_rows.append((nm, same[0], imp[same[0]]['rows'], h, imp[h]['rows']))
fc_should = total - n1609 - nskip - fc_ver - fc_dup
B = ['', '## 依修正單 條2「header id 升冪、先到先留」重算(與條3 表對照)', '',
     '| 項 | 列數 |', '|---|---:|', '| 60/120 取版排除 | %d |' % fc_ver,
     '| 同 EOLR 重複、後到不匯(id 升冪)| **%d**(修正單 條3 表寫 130)|' % fc_dup,
     '| 應搬總列數 | **%d**(修正單 條5 要求 8707;差 %d)|' % (fc_should, fc_should - 8707), '',
     '| 鞋型 | 先到(保留)header | 列數 | 後到(不匯)header | 列數 |', '|---|---:|---:|---:|---:|']
for nm, k, kr, h, hr in sorted(fc_rows):
    B.append('| %s | %d | %d | %d | %d |' % (nm, k, kr, h, hr))
B += ['', '修正單 條3 表列的「不匯 header」是 231/3/53/8/184/174(= 舊程式『列數最多』留下的另一套),與條2 的 id 升冪先到先留互相矛盾;兩者無法同時成立。']
print(chr(10).join(B))
if len(sys.argv) > 1:
    open(sys.argv[1], 'a', encoding='utf-8').write(chr(10).join(B) + chr(10))
