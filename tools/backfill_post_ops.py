# -*- coding: utf-8 -*-
"""依「實際有值的組」回填 model_post_op(中樞 2026-10-10 處置順序一;C-1381)。
  規則:某 (Model, 段, 分區) 的某一組 post(post_marking 等六個舊 key 之一)在該 Model 該分區的任何一列,
        舊寬欄 `<key>_std` 或 `<key>_act` 有非空值 ⇒ 為這一組建一列 model_post_op(名稱 = 程式內建預設名,legacy_key = 舊 key,
        seq 依 POST_ALL 順序、連號);**沒有值的組不建**(★與舊 migrate_post_to_long「整組種齊」不同)。
        值搬進長表 model_ie_post_value(std/act;舊寬欄一列未動 —— 只加不改)。
  冪等:已有的 model_post_op(以 model_id+segment+zone+name_zh 判)與已有的長表列(row_id+post_op_id)略過。
  預設 dry-run;--apply 才寫。--apply 前先備份(<備份夾>\\<時間>_回填post_op前.db,integrity_check 過才動)。
  --verify:對一顆(複本)庫,逐 Model × EOLR(60/120)比對回填前後 get_model_ie_sheet 的 post 欄值與分區小計。
用法:python tools\\backfill_post_ops.py --db <庫> [--apply] [--backup-dir 夾]    |    --db <回填前庫> --after <回填後庫> --verify"""
import argparse, collections, json, os, shutil, sqlite3, sys, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
CREATED_BY = 'backfill_post_op_20261010'


def plan(db):
    os.environ['ATLAS_DB'] = db
    import database as d
    c = sqlite3.connect('file:' + db.replace('\\', '/') + '?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    have = {(r['model_id'], r['segment'], r['zone']) for r in c.execute('select distinct model_id,segment,zone from model_post_op')}
    out = {}                                       # (model, seg, zone) -> {legacy_key: {'rows': n, 'cells': n}}
    for r in c.execute('select * from model_ie_process'):
        zt = d.zone_type_of(r['segment'], r['zone'])
        for lk, nm in d.post_seed_for(zt):
            has = [k for k in (lk + '_std', lk + '_act') if k in r.keys() and r[k] is not None and str(r[k]).strip() != '']
            if has:
                g = out.setdefault((r['model_id'], r['segment'], r['zone']), {}).setdefault(lk, {'name': nm, 'rows': set(), 'cells': 0})
                g['rows'].add(r['id']); g['cells'] += len(has)
    c.close()
    return out, have


def apply(db, out):
    import database as d
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    made_ops = made_vals = skipped = 0
    for (mid, seg, zone), groups in sorted(out.items()):
        order = [lk for lk, _ in d.post_seed_for(d.zone_type_of(seg, zone))]
        keys = [k for k in order if k in groups]
        ids = {}
        for lk in keys:
            nm = groups[lk]['name']
            ex = c.execute('select id from model_post_op where model_id=? and segment=? and zone=? and name_zh=?', (mid, seg, zone, nm)).fetchone()
            if ex:
                ids[lk] = ex['id']; continue
            seq = c.execute('select coalesce(max(seq),0)+1 from model_post_op where model_id=? and segment=? and zone=?', (mid, seg, zone)).fetchone()[0]
            cur = c.execute("insert into model_post_op(model_id,segment,zone,seq,name_zh,name_vi,legacy_key,active,created_by) values(?,?,?,?,?,NULL,?,1,?)", (mid, seg, zone, seq, nm, lk, CREATED_BY))
            ids[lk] = cur.lastrowid; made_ops += 1
        for r in c.execute('select * from model_ie_process where model_id=? and segment=? and zone=?', (mid, seg, zone)).fetchall():
            for lk in keys:
                sv = r[lk + '_std'] if (lk + '_std') in r.keys() else None
                av = r[lk + '_act'] if (lk + '_act') in r.keys() else None
                if sv is None and av is None:
                    continue
                if c.execute('select 1 from model_ie_post_value where row_id=? and post_op_id=?', (r['id'], ids[lk])).fetchone():
                    skipped += 1; continue
                c.execute("insert into model_ie_post_value(row_id,post_op_id,std,act,updated_by) values(?,?,?,?,?)", (r['id'], ids[lk], sv, av, CREATED_BY))
                made_vals += 1
    c.commit(); c.close()
    return made_ops, made_vals, skipped


def snapshot(db):
    os.environ['ATLAS_DB'] = db
    import importlib, database as d
    importlib.reload(d)
    c = sqlite3.connect('file:' + db.replace('\\', '/') + '?mode=ro', uri=True)
    mids = [r[0] for r in c.execute("select distinct model_id from model_ie_process where segment='cutting' and zone='裁斷機'")]
    c.close()
    snap = {}
    for m in mids:
        for e in (60, 120):
            sh = d.get_model_ie_sheet(m, e, 'cutting')
            z = next((z for z in (sh.get('zones') or []) if z.get('zone') == '裁斷機'), None)
            if not z:
                continue
            keys = [p['key'] for p in (z.get('post_fields') or [])]
            rows = {}
            for r in z.get('rows') or []:
                rows[r['seq']] = {k: (r.get(k + '_std'), r.get(k + '_ops'), r.get(k + '_act')) for k in ('post_marking', 'post_skiving', 'post_attach', 'post_edge', 'post_heat', 'post_polish') if (k + '_std') in r or (k + '_ops') in r}
                rows[r['seq']]['_row'] = (r.get('standard_time_calc'), r.get('theory_operators'), r.get('actual_operators'))
            snap[(m, e)] = {'keys': keys, 'labels': [p['label'] for p in (z.get('post_fields') or [])], 'rows': rows,
                            'tot': (z.get('zone_ie_sec'), z.get('zone_theory'), z.get('zone_actual'))}
    return snap


def verify(before_db, after_db):
    a, b = snapshot(before_db), snapshot(after_db)
    bad, n_cells, n_dropped_ok, only_defaults = [], 0, 0, 0
    for k in sorted(a):
        sa, sb = a[k], b.get(k)
        if sb is None:
            bad.append((k, '回填後取不到這個 Model/EOLR 的裁斷機')); continue
        if sa['tot'] != sb['tot']:
            bad.append((k, '分區小計不同 %s → %s' % (sa['tot'], sb['tot'])))
        for seq, ra in sa['rows'].items():
            rb = sb['rows'].get(seq)
            if rb is None:
                bad.append((k, 'seq %s 不見了' % seq)); continue
            if ra['_row'] != rb['_row']:
                bad.append((k, 'seq %s 列結果不同 %s → %s' % (seq, ra['_row'], rb['_row'])))
            for key, va in ra.items():
                if key == '_row':
                    continue
                if key in sb['keys']:
                    n_cells += 1
                    if va != rb.get(key):
                        bad.append((k, 'seq %s %s 值不同 %s → %s' % (seq, key, va, rb.get(key))))
                else:                                   # 回填後不再顯示的組:回填前這一組在這個 Model 必須整組都沒值
                    if any(x not in (None, '') for x in va):
                        bad.append((k, 'seq %s %s 有值卻被回填後的清單漏掉了 %s' % (seq, key, va)))
                    else:
                        n_dropped_ok += 1
    return {'pairs': len(a), 'cells_compared': n_cells, 'empty_cells_of_dropped_groups': n_dropped_ok, 'bad': bad}


def dump(db, path, backend=None):
    """把 get_model_ie_sheet 的 post 相關結果存成 json(可用不同版本的後端各跑一次,再 --compare)。"""
    if backend:
        sys.path.insert(0, backend)
    snap = snapshot(db)
    json.dump({'%d|%d' % k: v for k, v in snap.items()}, open(path, 'w', encoding='utf-8'), ensure_ascii=False, default=list)


def compare(pa, pb, mode='switch'):
    """mode=switch:A = 切換前程式 + 回填前庫(畫面顯示 6 個預設組 + 值),B = 切換後程式 + 回填後庫。
       規則:B 顯示的每一組,值必須與 A 相同;A 有、B 沒顯示的組,A 裡該組必須整組都沒值;分區小計相同;
             B 沒有任何組的 Model,A 裡必須所有 post 欄都沒值。"""
    a = json.load(open(pa, encoding='utf-8')); b = json.load(open(pb, encoding='utf-8'))
    bad, n_cells, n_empty, n_models_nopost = [], 0, 0, set()
    for k in sorted(a, key=lambda x: tuple(map(int, x.split('|')))):
        sa, sb = a[k], b.get(k)
        if sb is None:
            bad.append((k, '切換後取不到'))
            continue
        if list(sa['tot']) != list(sb['tot']):
            bad.append((k, '分區小計不同 %s → %s' % (sa['tot'], sb['tot'])))
        if not sb['keys']:
            n_models_nopost.add(k.split('|')[0])
        for seq, ra in sa['rows'].items():
            rb = sb['rows'].get(seq)
            if rb is None:
                bad.append((k, 'seq %s 不見' % seq)); continue
            if list(ra['_row']) != list(rb['_row']):
                bad.append((k, 'seq %s 列結果不同' % seq))
            for key, va in ra.items():
                if key == '_row':
                    continue
                if key in sb['keys']:
                    n_cells += 1
                    if list(va) != list(rb.get(key) or []):
                        bad.append((k, 'seq %s %s 值不同 %s → %s' % (seq, key, va, rb.get(key))))
                elif any(x not in (None, '') for x in va):
                    bad.append((k, 'seq %s %s 有值卻不顯示 %s' % (seq, key, va)))
                else:
                    n_empty += 1
    return {'pairs': len(a), 'cells_compared': n_cells, 'empty_cells_of_dropped_groups': n_empty, 'models_with_no_post_cols_after': len(n_models_nopost), 'bad': bad}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump', default='')
    ap.add_argument('--backend', default='')
    ap.add_argument('--compare', nargs=2, default=None)
    ap.add_argument('--db', default='')
    ap.add_argument('--after', default='')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--verify', action='store_true')
    ap.add_argument('--backup-dir', default=r'D:\smartpn-station\backup\開發站動工前')
    a = ap.parse_args()
    if a.dump:
        dump(a.db, a.dump, a.backend or None)
        print('dump ->', a.dump); sys.exit(0)
    if a.compare:
        r = compare(*a.compare)
        print(json.dumps({k: (v if k != 'bad' else len(v)) for k, v in r.items()}, ensure_ascii=False))
        for b_ in r['bad'][:20]:
            print('  ✗', b_)
        sys.exit(1 if r['bad'] else 0)
    if a.verify:
        r = verify(a.db, a.after)
        print(json.dumps({k: (v if k != 'bad' else len(v)) for k, v in r.items()}, ensure_ascii=False))
        for b in r['bad'][:20]:
            print('  ✗', b)
        sys.exit(1 if r['bad'] else 0)
    out, have = plan(a.db)
    todo = {k: v for k, v in out.items()}
    nm = len({k[0] for k in todo}); ng = sum(len(v) for v in todo.values()); nc = sum(g['cells'] for v in todo.values() for g in v.values())
    print('計畫:%d 個 Model × 分區、%d 組、%d 格有值;其中已有 model_post_op 的 Model:%s' % (len(todo), ng, nc, sorted({k[0] for k in todo if k in have})))
    hist = collections.Counter(len(v) for v in todo.values())
    print('各 Model 要建的組數分佈:', dict(sorted(hist.items())))
    if not a.apply:
        print('(dry-run,沒寫任何東西)'); sys.exit(0)
    os.makedirs(a.backup_dir, exist_ok=True)
    bk = os.path.join(a.backup_dir, time.strftime('%Y%m%d_%H%M') + '_回填post_op前.db')
    s = sqlite3.connect('file:' + a.db.replace('\\', '/') + '?mode=ro', uri=True); t = sqlite3.connect(bk); s.backup(t); t.commit()
    ic = t.execute('pragma integrity_check').fetchone()[0]; s.close(); t.close()
    assert ic == 'ok', ic
    print('備份:', bk, 'integrity_check =', ic)
    mo, mv, sk = apply(a.db, out)
    print('回填完成:建 model_post_op %d 列、長表 %d 格、略過已存在 %d 格' % (mo, mv, sk))
