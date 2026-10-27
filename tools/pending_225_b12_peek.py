# -*- coding: utf-8 -*-
"""第 12 批探路(只讀,只印數字,不印 ART / 鞋型名):180 ART 重複在真的撈回檔裡長什麼樣、5140 線上複本裡匯成什麼樣。"""
import io, json, os, sys, sqlite3, collections, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OLD = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
RAW = os.path.join(OLD, 'raw')
LIVE = r'D:\smartpn-station\station.db'
TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)
L = lambda *p: json.load(io.open(os.path.join(RAW, *p), encoding='utf-8'))
cfg = json.load(io.open(os.path.join(OLD, '_遷移設定.json'), encoding='utf-8'))
recs = L('ie_list.json')['records']
H = {}
for r in recs:
    det = L('header_%d' % r['id'], 'detail.json')['header']
    nm = TAIL.sub('', det.get('model_name') or r['model_name']).strip()
    H[r['id']] = dict(name=nm, eolr=int(r['eolr']), arts=list(r['arts']))
ex = [h for h, v in H.items() if v['name'].upper().startswith(cfg['exclude_name_prefix'].upper())]
kept = {h: v for h, v in H.items() if h not in ex}
am = collections.defaultdict(set)
for h, v in kept.items():
    for x in v['arts']:
        am[x].add(v['name'])
otm = {x for x, s in am.items() if len(s) > 1}
print('header', len(H), '排除', len(ex), '一對多 ART', len(otm), '= 設定', otm == set(cfg['expect_one_to_many']))
def rows(h):
    d = os.path.join(RAW, 'header_%d' % h)
    return sum(len(z.get('rows') or []) for f in os.listdir(d) if f.startswith('cell_') and f.endswith('_e%d.json' % H[h]['eolr'])
               for z in (json.load(io.open(os.path.join(d, f), encoding='utf-8')).get('zones') or []) if z.get('zone') != '_summary')
mix, alld = [], []
for h, v in sorted(kept.items()):
    d = [x for x in v['arts'] if x in otm]
    if d:
        (alld if len(d) == len(v['arts']) else mix).append(h)
print('含一對多 ART 的 header:混(還有別的 ART)', len(mix), ' 全是一對多', len(alld))
cx = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
tabs = [r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type='table'")]
print('ob_articles 欄', [r[1] for r in cx.execute('PRAGMA table_info(ob_articles)')])
print('model 欄', [r[1] for r in cx.execute('PRAGMA table_info(model)')])
print('有 model_art 類表', [t for t in tabs if 'art' in t.lower()])
for grp, hs in (('混', mix), ('全', alld)):
    for h in hs:
        v = kept[h]
        mid = cx.execute('SELECT id FROM model WHERE display_name=?', (v['name'],)).fetchone()
        mid = mid[0] if mid else None
        db_arts = {r[0] for r in cx.execute('SELECT art FROM ob_articles WHERE model_id=?', (mid,))} if mid else set()
        nd = [x for x in v['arts'] if x not in otm]
        hdr_in = cx.execute('SELECT COUNT(*) FROM ob_header WHERE id=?', (100000 + h,)).fetchone()[0]
        pr = cx.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (mid,)).fetchone()[0] if mid else None
        print(grp, 'h=%d eolr=%d 來源 ART %d(一對多 %d)來源工序列 %d | Model 在 %s 庫 ART %d 一對多在庫 %d 非一對多在庫 %d/%d | header 在 %d | Model 工序列 %s' % (
            h, v['eolr'], len(v['arts']), len(v['arts']) - len(nd), rows(h), mid is not None, len(db_arts),
            sum(1 for x in v['arts'] if x in otm and x in db_arts), sum(1 for x in nd if x in db_arts), len(nd), hdr_in, pr))
print('一對多 ART 在庫 ob_articles 任一列', sum(1 for x in otm if cx.execute('SELECT 1 FROM ob_articles WHERE art=?', (x,)).fetchone()))
