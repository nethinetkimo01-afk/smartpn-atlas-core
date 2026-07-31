# -*- coding: utf-8 -*-
"""A1 取數改接：改前/改後快照探針（反臆測，印真實數字）。

用法：set ATLAS_DB=<隔離複本> && python probe_a1_takenumber_before.py [--tag before]
只讀，不寫任何資料（除 migrate 由呼叫端自行決定）。
"""
import os, sys, json, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database as db


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', default='before')
    ap.add_argument('--month', default='2026-06')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()

    print('ATLAS_DB =', os.environ.get('ATLAS_DB'))
    conn = db.get_conn()
    # 結構事實
    tabs = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
    has_model = 'model' in tabs
    mcols = [r[1] for r in conn.execute('PRAGMA table_info(model)').fetchall()] if has_model else []
    acols = [r[1] for r in conn.execute('PRAGMA table_info(ob_articles)').fetchall()]
    print('model 表存在 =', has_model, '| model 欄 =', mcols)
    print('ob_articles 有 model_id =', 'model_id' in acols)
    n_art = conn.execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
    n_mounted = (conn.execute(
        'SELECT COUNT(*) FROM ob_articles WHERE model_id IS NOT NULL').fetchone()[0]
        if 'model_id' in acols else 0)
    n_model = conn.execute('SELECT COUNT(*) FROM model').fetchone()[0] if has_model else 0
    n_mp_filled = (conn.execute(
        'SELECT COUNT(*) FROM model WHERE cutting_mp IS NOT NULL '
        'OR stitching_mp IS NOT NULL OR assembly_mp IS NOT NULL').fetchone()[0]
        if mcols and 'cutting_mp' in mcols else 0)
    print('ART 總數 =%d｜已掛 Model =%d｜Model 數 =%d｜有填 MP 的 Model =%d'
          % (n_art, n_mounted, n_model, n_mp_filled))
    n_ord = conn.execute('SELECT COUNT(*) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0').fetchone()[0]
    print('ds04 有效製令 =', n_ord)
    conn.close()

    snap = {'tag': a.tag, 'month': a.month,
            'struct': {'n_art': n_art, 'n_mounted': n_mounted, 'n_model': n_model,
                       'n_mp_filled': n_mp_filled, 'n_orders': n_ord,
                       'model_cols': mcols}}

    d = db.get_bianche_data(a.month)
    rows = d.get('rows', [])
    print('\n=== get_bianche_data(%s) ok=%s rows=%d totals=%s' % (
        a.month, d.get('ok'), len(rows), d.get('totals')))
    keys = ('cutting_ie_mp', 'stitching_ie_mp', 'assembly_ie_mp',
            'cutting_mp', 'stitching_mp', 'assembly_mp')
    snap['bianche'] = {'n_rows': len(rows), 'totals': d.get('totals'),
                       'rows': [{'lean': r['lean'], 'art': r['art'],
                                 **{k: r.get(k) for k in keys},
                                 'mp_source': r.get('mp_source')} for r in rows]}
    nonnull = sum(1 for r in rows if r.get('cutting_ie_mp') is not None)
    print('cutting_ie_mp 非 None 列數 =%d / %d' % (nonnull, len(rows)))
    for r in rows[:5]:
        print('  %-10s %-14s C=%s S=%s A=%s | act C=%s S=%s A=%s | src=%s' % (
            r['lean'], r['art'], r.get('cutting_ie_mp'), r.get('stitching_ie_mp'),
            r.get('assembly_ie_mp'), r.get('cutting_mp'), r.get('stitching_mp'),
            r.get('assembly_mp'), r.get('mp_source')))

    c = db.get_bianche_csa_data(a.month)
    crows = c.get('rows', [])
    print('\n=== get_bianche_csa_data(%s) ok=%s rows=%d' % (a.month, c.get('ok'), len(crows)))
    if not c.get('ok'):
        print('  error =', c.get('error'))
    snap['csa'] = {'n_rows': len(crows),
                   'rows': [{'lean': r['lean'], 'model_name': r['model_name'],
                             'arts': r['arts'],
                             **{k: r.get(k) for k in keys},
                             'mp_source': r.get('mp_source')} for r in crows]}
    for r in crows[:5]:
        print('  %-10s %-16s C=%s S=%s A=%s | src=%s' % (
            r['lean'], r['model_name'], r.get('cutting_ie_mp'),
            r.get('stitching_ie_mp'), r.get('assembly_ie_mp'), r.get('mp_source')))

    # ★快照內含真 ART／真鞋型名 → **預設寫到 repo 外**（寫進 tests/ 會被順手 git add，
    #   而 leak gate 是 push 前才擋，那時已經在 commit 歷史裡了）。
    import tempfile
    # 畫面主表（Jim 真正看到的那張）——改前它的 C/S/A 鍵名是 cutting/stitching/assembly
    det = db.get_bianzhi_detail(a.month)
    dms = [m for lg in det.get('leans', []) for m in lg.get('models', [])]
    print('\n=== get_bianzhi_detail(%s) ok=%s 列=%d' % (a.month, det.get('ok'), len(dms)))
    snap['detail'] = {'n_rows': len(dms),
                      'rows': [{'lean': lg['lean'], 'model_name': m['model_name'],
                                'arts': m['arts'], 'has_locked': m.get('has_locked'),
                                'cutting': m.get('cutting'), 'stitching': m.get('stitching'),
                                'assembly': m.get('assembly'),
                                'cutting_legacy': m.get('cutting_legacy'),
                                'stitching_legacy': m.get('stitching_legacy'),
                                'assembly_legacy': m.get('assembly_legacy'),
                                'total_k': m.get('total_k'),
                                'mp_source': m.get('mp_source')}
                               for lg in det.get('leans', []) for m in lg.get('models', [])]}
    nn_d = sum(1 for m in dms if m.get('cutting') is not None)
    print('主表 cutting 非 None 列數 =%d / %d｜has_locked 為真 =%d' % (
        nn_d, len(dms), sum(1 for m in dms if m.get('has_locked'))))

    out = a.out or os.path.join(tempfile.gettempdir(), '_a1_snap_%s.json' % a.tag)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
    print('\n快照寫出 =', out)


if __name__ == '__main__':
    main()
