# -*- coding: utf-8 -*-
"""verify_visible.py —— 匯入後「畫面可見列數」逐格對帳(工單 20261012 清空重匯 第二項 4;唯一值重複修正單 v2 條 5):
  應搬總列數 = 匯入後畫面可見列數;缺漏 0、多出 0、值不同 0。

  「畫面可見」= 畫面真正在讀的那支 `get_model_ie_sheet(model_id, 本尊 EOLR, 段)`(editor 進 Model 編輯頁看到的列),不是直接數資料表。
  來源 = raw\\ 的本尊 header(120 優先,同 EOLR 先到先留 = header id 升冪),分區名經 ZONE_ALIAS(水蜘蛛 → 其它直工)。
  對帳分兩段(舊欄→新欄的搬欄對照已由 verify_segments 逐格驗過 0 不符,這裡驗的是「庫 → 畫面」這一段,且列數對回來源):
    列數:來源本尊 header 該(段,分區)的列數 = 畫面可見列數;缺漏 = 來源有、畫面沒有;多出 = 畫面有、來源沒有。
    值:同一(Model, 段, 分區)內依序逐列,規格該分區所有【手填】欄(Excel 欄位表,168 欄定義)畫面值 = 庫值;不同 = 值不同。
  YINGHUI 區標時依 60_120取版與標時處置 三 條8 留空;公式欄由系統算,不在比對內。
用法: python verify_visible.py --db <庫> [--expect 8530] [--out <json>]"""
import argparse
import collections
import json
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
RAW = os.path.join(OUT, 'raw')
ap = argparse.ArgumentParser()
ap.add_argument('--db', required=True)
ap.add_argument('--expect', type=int, default=8530)
ap.add_argument('--out', default='')
a = ap.parse_args()
os.environ['ATLAS_DB'] = a.db
os.environ['SKIP_SCHEMA_GUARD'] = '1'
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as d  # noqa: E402

CFG = json.load(open(os.path.join(OUT, '_遷移設定.json'), encoding='utf-8'))
L = lambda *p: json.load(open(os.path.join(RAW, *p), encoding='utf-8'))
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)
ALIAS = {tuple(k): v for k, v in getattr(d, 'ZONE_ALIAS', {}).items()}
X = d._XLS.EXCEL_ZONE_COLS


def canon(seg, z):
    return ALIAS.get((seg, z)) or ('其它直工' if z == '水蜘蛛' else z)


def norm(v):
    if v is None or v == '':
        return None
    try:
        return round(float(v), 6)
    except (TypeError, ValueError):
        return str(v).strip()


recs = L('ie_list.json')['records']
H = {}
for r in recs:
    det = L('header_%d' % r['id'], 'detail.json')['header']
    H[r['id']] = dict(name=TAIL.sub('', det.get('model_name') or r['model_name']).strip(), eolr=int(r['eolr']), arts=list(r['arts']))
excl = {h for h, v in H.items() if v['name'].upper().startswith(CFG['exclude_name_prefix'].upper())}
am = collections.defaultdict(set)
for h, v in H.items():
    if h not in excl:
        for x in v['arts']:
            am[x].add(v['name'])
o2m = {x for x, s in am.items() if len(s) > 1}
imp = {h: v for h, v in H.items() if h not in excl and [x for x in v['arts'] if x not in o2m]}
by_name = collections.defaultdict(list)
for h in sorted(imp):
    by_name[imp[h]['name']].append(h)
chosen = {nm: sorted(hs, key=lambda h: (0 if imp[h]['eolr'] == 120 else 1, h))[0] for nm, hs in by_name.items()}

conn = sqlite3.connect(a.db)
conn.row_factory = sqlite3.Row
models = {r['display_name']: r['id'] for r in conn.execute("SELECT id, display_name FROM model WHERE created_by='migration'")}
tot_src = tot_vis = miss = extra = diff = 0
p_src = p_vis = p_miss = p_extra = p_diff = p_notdisp = 0     # post 組格(中樞 1620 條 8:導入前有值格數 = 導入後畫面可見格數)
per_model = {}
samples = []
for nm, ch in sorted(chosen.items()):
    mid = models[nm]
    e = imp[ch]['eolr']
    m_src = m_vis = 0
    for sg in SEGS:
        c = L('header_%d' % ch, 'cell_%s_e%d.json' % (ch and sg, e)) if False else L('header_%d' % ch, 'cell_%s_e%d.json' % (sg, e))
        src = collections.defaultdict(list)
        for z in c['zones']:
            if z['zone'] == '_summary':
                continue
            for x in z['rows']:
                src[canon(sg, z['zone'])].append(x)
        sh = d.get_model_ie_sheet(mid, e, sg)
        assert sh.get('ok'), (nm, sg, sh)
        vis = {z['zone']: z['rows'] for z in sh['zones']}
        for z in set(src) | set(vis):
            s_n = len(src.get(z, []))
            v_rows = vis.get(z, [])
            m_src += s_n
            m_vis += len(v_rows)
            if len(v_rows) < s_n:
                miss += s_n - len(v_rows)
                samples.append(('缺漏', nm, sg, z, s_n - len(v_rows)))
            elif len(v_rows) > s_n:
                extra += len(v_rows) - s_n
                samples.append(('多出', nm, sg, z, len(v_rows) - s_n))
            # ── post 組格:畫面該分區有幾個 post 組(post_fields),來源這些欄有值的格 = 畫面可見的格(逐 Model×分區×組,比個數與值的多重集)──
            _pf = [f['key'] for f in (next((zz for zz in sh['zones'] if zz['zone'] == z), {}).get('post_fields') or [])]
            for k in ('post_marking', 'post_skiving', 'post_attach', 'post_edge', 'post_heat', 'post_polish'):
                sv = [norm(x.get(k + '_std')) for x in src.get(z, []) if x.get(k + '_std') not in (None, '')]
                if k in _pf:
                    vv = [norm(r_.get(k + '_std')) for r_ in v_rows if r_.get(k + '_std') is not None]
                    p_src += len(sv)
                    p_vis += len(vv)
                    if sorted(map(repr, sv)) != sorted(map(repr, vv)):
                        if len(vv) < len(sv):
                            p_miss += len(sv) - len(vv)
                        elif len(vv) > len(sv):
                            p_extra += len(vv) - len(sv)
                        else:
                            p_diff += 1
                        samples.append(('post 格不符', nm, sg, z, k, len(sv), len(vv)))
                else:
                    p_notdisp += len(sv)                    # 該 Model 該分區沒有這個 post 組(Excel C-512:該分區無 post 欄群 ⇒ 本來就不顯示)
            hand = [k for _n, k, nat, _f in X.get((sg, z), []) if nat == '手填']
            db_rows = conn.execute('SELECT * FROM model_ie_process WHERE model_id=? AND segment=? AND zone=? AND stage_id=? ORDER BY seq, id',
                                   (mid, sg, z, sh['stage_id'])).fetchall()
            for i in range(min(len(v_rows), len(db_rows))):
                bad = {k: (db_rows[i][k] if k in db_rows[i].keys() else '(庫無此欄)', v_rows[i].get(k)) for k in hand
                       if k in v_rows[i] and k in db_rows[i].keys() and norm(db_rows[i][k]) != norm(v_rows[i].get(k))}
                if bad:
                    diff += 1
                    samples.append(('值不同', nm, sg, z, i + 1, bad))
            if len(db_rows) != len(v_rows):
                extra += abs(len(v_rows) - len(db_rows)) if len(v_rows) > len(db_rows) else 0
                miss += (len(db_rows) - len(v_rows)) if len(db_rows) > len(v_rows) else 0
                samples.append(('庫與畫面列數不同', nm, sg, z, len(db_rows), len(v_rows)))
    per_model[nm] = {'header': ch, 'eolr': e, 'source_rows': m_src, 'visible_rows': m_vis}
    tot_src += m_src
    tot_vis += m_vis
res = {'post_格': {'來源有值': p_src, '畫面可見': p_vis, '缺漏': p_miss, '多出': p_extra, '值不同': p_diff, '不顯示(該分區無此組,不計)': p_notdisp},
       'models': len(per_model), 'source_rows': tot_src, 'visible_rows': tot_vis, 'expect': a.expect, '缺漏': miss, '多出': extra, '值不同': diff,
       'ok': tot_vis == a.expect and tot_src == a.expect and miss == 0 and extra == 0 and diff == 0 and p_src == p_vis and p_miss == 0 and p_extra == 0 and p_diff == 0, 'samples': samples[:30], 'per_model': per_model}
if a.out:
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != 'per_model'}, ensure_ascii=False, indent=1))
print('畫面可見 %d / 來源 %d / 應搬 %d;缺漏 %d、多出 %d、值不同 %d;post 格 來源 %d / 畫面 %d(缺 %d 多 %d 異 %d;不顯示 %d)→ %s' % (
    tot_vis, tot_src, a.expect, miss, extra, diff, p_src, p_vis, p_miss, p_extra, p_diff, p_notdisp, '通過' if res['ok'] else '不符'))
sys.exit(0 if res['ok'] else 1)
