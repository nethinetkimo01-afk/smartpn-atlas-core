# -*- coding: utf-8 -*-
"""舊資料 → 新系統【重新計算】(演練複本,不碰 5140):
  把撈回來的舊系統資料(原樣檔)灌進【複製出來的資料庫】的舊結構表(ob_header / ob_articles / ie_stage / ie_process,欄位與舊系統相同),
  每個 header 建一個 Model,走新系統自己的橋 `materialize_model_ie_from_art`(= 新系統「把第一個掛上的 ART 的 IE 導成 Model 本體」那條),
  再用新系統自己的算法 `get_model_mp_derived` 重算每段人數。結果存 JSON 給後面出差異表與逐格對帳用。
  ★這一步不做任何「選擇」:一個 header 一個 Model(不合併同名、不去尾巴、不排除 1609、不處理 ART 一對多),所以不會踩到「ART 一對多」的停止條件;
    真正的匯入(合併、去尾巴、排除)是另一步。
  只讀 raw 檔;寫的是複本 DB(station.db 的複本),原 5140 不動。"""
import os, sys, json, shutil, sqlite3, time, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
RAW = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009\raw'
OUTDIR = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
SCR = os.environ.get('SCRATCH_DB') or os.path.join(os.environ.get('TEMP', '.'), '_recompute_scratch.db')
src = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True)
for p in (SCR, SCR + '-wal', SCR + '-shm'):
    if os.path.exists(p): os.remove(p)
dst = sqlite3.connect(SCR); src.backup(dst); dst.commit(); dst.close(); src.close()
os.environ['ATLAS_DB'] = SCR
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as d   # noqa: E402
assert os.path.abspath(d.DB_PATH) == os.path.abspath(SCR), (d.DB_PATH, SCR)
L = lambda *p: json.load(open(os.path.join(RAW, *p), encoding='utf-8'))
recs = L('ie_list.json')['records']
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
conn = d.get_conn()
leg_cols = {r[1] for r in conn.execute('PRAGMA table_info(ie_process)')}
OFF = 100000
res = {}
t0 = time.time()
for r in recs:
    h = r['id']; e = r['eolr']; hn = OFF + h
    det = L('header_%d' % h, 'detail.json')['header']
    conn.execute("INSERT INTO ob_header(id, model_name, season, material, category, eolr, run, created_at, updated_at) VALUES (?,?,?,?,?,?,?,datetime('now'),datetime('now'))",
                 (hn, r['model_name'], r.get('season'), r.get('material'), det.get('category'), e, det.get('run')))
    arts = list(r['arts'])
    for a in arts:
        conn.execute('INSERT INTO ob_articles(header_id, art) VALUES (?,?)', (hn, a))
    rows_by_seg = {}
    n_in = 0
    sid = None
    for sg in SEGS:
        c = L('header_%d' % h, 'cell_%s_e%d.json' % (sg, e))
        rows = [x for z in c['zones'] if z['zone'] != '_summary' for x in z['rows']]
        rows_by_seg[sg] = len(rows)
        if rows and sid is None:
            sid = conn.execute('INSERT INTO ie_stage(header_id, stage_name, is_approved) VALUES (?,?,0)', (hn, '初版')).lastrowid
        art0 = arts[0] if arts else None
        for x in rows:
            dd = {k: v for k, v in x.items() if k in leg_cols and k not in ('id',)}
            dd.update({'header_id': hn, 'art': art0, 'segment': sg, 'stage_id': sid})
            for k in list(dd):
                if isinstance(dd[k], (dict, list)): dd[k] = json.dumps(dd[k], ensure_ascii=False)   # group_info 等
            ks = list(dd)
            conn.execute('INSERT INTO ie_process (%s) VALUES (%s)' % (','.join(ks), ','.join('?' * len(ks))), [dd[k] for k in ks])
            n_in += 1
    conn.commit()
    mk = 'H%d' % h
    cm = d.create_model(mk, display_name=r['model_name'], user='recompute-scratch')
    assert cm['ok'], cm
    mid = cm['model_id']
    conn.commit()
    info = {'old_rows': rows_by_seg, 'rows_in': n_in, 'model_id': mid}
    if arts and n_in:
        mat = d.materialize_model_ie_from_art(conn, mid, hn, arts[0], user='recompute-scratch')
        conn.commit()
        info['materialize'] = {k: mat[k] for k in ('imported', 'reseq', 'coerced', 'unreadable_n') if k in mat}
        info['materialize']['source_header_id'] = mat.get('source_header_id')
        nr = {sg: conn.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND segment=?', (mid, sg)).fetchone()[0] for sg in SEGS}
        info['new_rows'] = nr
        der = d.get_model_mp_derived(mid, e)
        info['derived'] = {'theory': der['theory'], 'actual': der['actual'], 'seg': {sg: der.get(sg) for sg in SEGS},
                           'total_mp': der.get('total_mp'), 'total_mp_actual': der.get('total_mp_actual')}
        # 另一個 EOLR 版本也算(為了對照舊 sum 60 / 120 兩版;實際人數只有 header 自己那版有值)
        oth = 120 if e == 60 else 60
        d2 = d.get_model_mp_derived(mid, oth)
        info['derived_other_eolr'] = {'eolr': oth, 'theory': d2['theory'], 'actual': d2['actual']}
    res[h] = info
conn.close()
json.dump({'scratch_db': SCR, 'built_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'headers': res}, open(os.path.join(OUTDIR, '重算結果_新系統.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
okh = [h for h, v in res.items() if v.get('new_rows')]
mis = [(h, v['old_rows'], v['new_rows']) for h, v in res.items() if v.get('new_rows') and v['old_rows'] != v['new_rows']]
print('完成 %.0f 秒;header %d;有工序並已搬成 Model 本體 %d;沒有工序 %d' % (time.time() - t0, len(res), len(okh), len(res) - len(okh)))
print('工序列數(舊 cell 每段 vs 新 model_ie_process 每段)不同的 header:', len(mis), mis[:6])
print('materialize reseq(同分區 seq 重複被重新編號)>0 的 header:', [(h, v['materialize']['reseq']) for h, v in res.items() if v.get('materialize', {}).get('reseq')][:10])
print('複本資料庫:', SCR)
