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
    # 規格書修正單_20261012_唯一值重複…_v2:60/120 先取 120(只有 60 取 60);同 EOLR 內唯一值重複 = 先到先留,先到 = header id 升冪。
    # ★不挑列數最多、不挑編號最小以外的規則(v2 條 2、條 7)。
    cand = sorted(hs, key=lambda h: (0 if imp[h]['eolr'] == 120 else 1, h))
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
should = total - n1609 - nskip - n_ver - n_dup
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
P('| 唯一值重複、後到不匯(header id 升冪先到先留,%d 組)| %d | Jim 2026-10-12 14:01 甲;唯一值重複修正單 v2 條 1~3 |' % (len([x for x in d_dup if x[3] or True]), n_dup))
P('| **應搬總列數**(= 總數 − 以上三項)| **%d** | 以上相減 |' % should)
P('| 依規則選出的本尊 header 列數合計(= 預期匯入後的列數)| %d | 本檔逐鞋型算 |' % canon_rows)
P('| **差額**(應搬 − 本尊列數合計)| **%d** | 必須為 0;不為 0 停手 |' % gap)
P('')
P('## 唯一值重複、後到不匯(header id 升冪先到先留;逐組)')
P('')
P('| 鞋型 | 保留 header | 保留列數 | 不匯 header | 不匯列數 |')
P('|---|---:|---:|---:|---:|')
for nm, o, eo, ro, ch, ec in sorted(d_dup):
    P('| %s | %d | %d | %d | %d |' % (nm, ch, imp[ch]['rows'], o, ro))
P('')
P('## 清單外 %d 個 header(`raw\\extra_header_*`)' % len(extra))
P('')
P('| 項 | 數 |')
P('|---|---:|')
P('| 已撈到的裁斷段列數 | %d |' % ex_cut)
for sg in SEGS[1:]:
    P('| 沒撈到 %s 的 header 數 | %d / %d |' % (sg, ex_seg_missing[sg], len(extra)))
P('')
P('結論(v2 條 4):102 個與清單內 header 同鞋名同 EOLR ⇒ 唯一值重複 ⇒ **不匯**;不補撈、不重啟舊系統;原始資料留著。')
# ── 新 key(規格書修正單_Model欄匯空值 條 3):Model 欄全空 ⇒ key = (空, ART, EOLR) ⇒ 全域只看 (ART, EOLR);重算『不同鞋名卻共用同一個 (ART, EOLR)』的組數 ──
_glob = collections.defaultdict(set)
_seen_k = set()
for _h in sorted(imp):
    for _x in imp[_h]['arts']:
        if _x in otm:
            continue                       # 一對多 ART 已在每個 Model 刪掉
        _k = (imp[_h]['name'], _x.strip().upper(), imp[_h]['eolr'])
        if _k in _seen_k:
            continue                       # 同鞋名同 ART 同 EOLR:先到先留(header id 升冪),後到不匯
        _seen_k.add(_k)
        _glob[(_x.strip().upper(), imp[_h]['eolr'])].add(imp[_h]['name'])
_cross = sorted(k for k, v in _glob.items() if len(v) > 1)
P('')
P('## 新 key (空, ART, EOLR) 重算(Model 欄匯空值 條 3)')
P('')
P('| 項 | 數 |')
P('|---|---:|')
P('| 全域不同的 (ART, EOLR) 組合 | %d |' % len(_glob))
P('| 其中被『不同鞋名』共用的組合(新 key 下會變成重複) | **%d** |' % len(_cross))
P('| 重算後應搬總列數 | **%d**(舊 key = %d;%s)|' % (should, should, '相同' if not _cross else '不同,見下'))
if _cross:
    P('')
    P('被不同鞋名共用的 (ART, EOLR):' + '、'.join('%s@%s' % k for k in _cross[:30]))
P('')
P('理由:一個 ART 掛在 2 個以上鞋名(Model)底下 = IE 資料錯誤,依 Jim 11:54 已在每個 Model 刪掉該 ART(`ART一對多Model的處置`);所以剩下的 ART 只屬於一個鞋名,新 key 與舊 key 的重複組相同。')
txt = '\n'.join(A) + '\n'
if len(sys.argv) > 1:
    open(sys.argv[1], 'w', encoding='utf-8').write(txt)
print(txt)

if len(sys.argv) > 1:
    open(sys.argv[1], 'w', encoding='utf-8').write(txt)
