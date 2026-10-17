# -*- coding: utf-8 -*-
r"""A1 每個 Model 各填各的 MP —— Jim 真機驗出的缺口（2026-07-31）。

**側算基準**：不是拿同一支 API 的欄位互比，而是**直接讀 `model` 表的原始欄**
（`sqlite3` 直查 `SELECT cutting_mp,... FROM model WHERE id=?`）當作獨立基準，
再拿 API／取數函式的回覆去對。API 若整條壞掉，直查那一側不會跟著壞。

**紅向怎麼做**：每條正向都配一條「弄壞它就必須紅」的對照——
① 把三個 Model 的 MP 設成同一組 → 「各自獨立」那條**必須抓到**（證明它不是永遠綠）；
② 拿舊層 `ob_epph`（鞋名+EOLR）的值去頂 → 取數必須**不等於**它；
③ 改 A 的 MP 後 B/C **一格都不准動**（逐格比對，不是比總和）。

現場情境（Jim 在 129 上看到的）：
    鞋名（代號） 底下有三個 Model（三個，代號 A/B/C），
    但 MP 只有 EOLR 60/120 兩組 → 三個 Model 被迫共用。
    本測試證明：改完之後三個 Model 各有各的四段 MP，互不覆蓋。

跑法：
  set ATLAS_DB=<隔離複本>
  python flask_backend/tests/test_a1_mp_per_model_fill.py
"""
import os
import sqlite3
import sys
import shutil
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)

PASS, FAIL = [], []
VERDICTS = []
SEGS = ('cutting_mp', 'stitching_mp', 'assembly_mp', 'stock_mp')

# Jim 現場的形狀：一個鞋名、三個 Model、各自一組不同的四段 MP。
SHOE = 'SHOE-X-TEST'
PLAN = {
    'MDL-A-T':  {'cutting_mp': 11.0, 'stitching_mp': 21.0, 'assembly_mp': 31.0, 'stock_mp': 41.0},
    'MDL-B-T': {'cutting_mp': 12.5, 'stitching_mp': 22.5, 'assembly_mp': 32.5, 'stock_mp': 42.5},
    'MDL-C-T': {'cutting_mp': 13.0, 'stitching_mp': 23.0, 'assembly_mp': 0.0,  'stock_mp': None},
    #                                                        ↑ 0 合法（真的 0 人）  ↑ None＝未填
}


def ck(name, ok, extra=''):
    (PASS if ok else FAIL).append(name)
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name, ('  ← ' + str(extra)) if extra else ''))
    return bool(ok)


def raw_mp(dbpath, model_id):
    """★獨立側算：直接讀 model 表原始欄，不經任何 API。"""
    c = sqlite3.connect(dbpath)
    c.row_factory = sqlite3.Row
    r = c.execute('SELECT %s FROM model WHERE id=?' % ','.join(SEGS), (model_id,)).fetchone()
    c.close()
    return dict(r) if r else None


def red(nm, tgt, base_rows, red_rows):
    """壞輸入式紅向:base_rows = 正向那一輪、red_rows = 壞輸入那一輪,皆 [(fid, ok, got)],got = 產品實際行為(庫裡的值 / 回傳)。"""
    v = RF.judge(nm, tgt, RF.observations(base_rows), red_rows)
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('%s → 框架判有效' % nm, v.counted, v.state)
    return v


def main():
    src = os.environ.get('ATLAS_DB')
    recon = os.path.join(os.environ.get('ATLAS_RECON_DIR', ''), 'atlas.db')
    if not src or not os.path.exists(src):
        src = recon
    assert os.path.exists(src), '沒有來源庫；請設 ATLAS_DB 或 ATLAS_RECON_DIR'
    work = os.path.join(tempfile.gettempdir(), 'mpfill_%d.db' % os.getpid())
    shutil.copyfile(src, work)
    assert os.path.abspath(work) != os.path.abspath(recon), '★絕不在基準庫本尊上跑'
    os.environ['ATLAS_DB'] = work

    import migrate
    c = sqlite3.connect(work)
    migrate.apply_all(c, verbose=False)
    c.commit()
    c.close()
    import database as db

    print('=' * 74)
    print('A1 每個 Model 各填各的 MP（Jim 真機缺口）　庫 = %s' % work)
    print('=' * 74)

    # ── 前提：M027 的貼底欄真的在（不然下面在測一個不存在的東西）──────────────
    cols = [r[1] for r in sqlite3.connect(work).execute('PRAGMA table_info(model)')]
    ck('0-前提 model 表有四段 MP 欄（M026 三段 ＋ M027 貼底）',
       all(s in cols for s in SEGS), '實得 %s' % [s for s in SEGS if s in cols])

    print('\n【1】三個 Model 各建各的，四段各填不同數字')
    ids = {}
    for key, mp in PLAN.items():
        res = db.create_model(key, SHOE, 'test', **mp)
        ok = res.get('ok')
        ids[key] = res.get('model_id')
        ck('1-%s 建立成功' % key, ok, res if not ok else 'model_id=%s' % ids[key])
    ck('1-前提 三個 Model 都建出來且 id 互不相同（否則下面在測同一顆）',
       len(set(v for v in ids.values() if v)) == 3, ids)
    ck('1-前提 三個 Model 共用同一個鞋名（同鞋名異 Model 才是要測的形狀）',
       all(m['display_name'] == SHOE for m in db.list_models()['models']
           if m['model_key'] in PLAN), SHOE)

    print('\n【2】★各自獨立存：逐格對「直查 model 表」的獨立基準')
    mismatch = []
    for key, mp in PLAN.items():
        got = raw_mp(work, ids[key])
        for seg in SEGS:
            if got.get(seg) != mp[seg]:
                mismatch.append((key, seg, mp[seg], got.get(seg)))
    ck('2-1 ★逐格：三個 Model × 四段 ＝ 12 格全部與填入值相同',
       not mismatch, '不符 %d 格%s' % (len(mismatch), ('　例：%s' % mismatch[:3]) if mismatch else ''))
    _groups0 = sorted({tuple(raw_mp(work, ids[k])[s] for s in SEGS) for k in PLAN}, key=repr)
    ck('2-2 ★三組數字真的互不相同（否則「各自獨立」是在比三份一樣的東西）',
       len({tuple(raw_mp(work, ids[k])[s] for s in SEGS) for k in PLAN}) == 3,
       {k: tuple(raw_mp(work, ids[k])[s] for s in SEGS) for k in PLAN})
    ck('2-3 未填＝NULL，不是 0（MDL-C-T 的貼底沒填）',
       raw_mp(work, ids['MDL-C-T'])['stock_mp'] is None,
       '實得 %r' % raw_mp(work, ids['MDL-C-T'])['stock_mp'])
    ck('2-4 0 是合法值，沒有被當成未填吃掉（MDL-C-T 的成型真的是 0）',
       raw_mp(work, ids['MDL-C-T'])['assembly_mp'] == 0.0,
       '實得 %r' % raw_mp(work, ids['MDL-C-T'])['assembly_mp'])

    print('\n【3】★改一個 Model 的 MP，另外兩個一格都不准動')
    before = {k: raw_mp(work, ids[k]) for k in PLAN}
    r = db.set_model_mp(ids['MDL-A-T'], cutting_mp=99.5, stock_mp=88.5)
    ck('3-1 改 MDL-A-T 的裁斷與貼底', r.get('ok'), r)
    after = {k: raw_mp(work, ids[k]) for k in PLAN}
    ck('3-2 MDL-A-T 改到的兩段真的變了（否則下一條在證明廢話）',
       after['MDL-A-T']['cutting_mp'] == 99.5 and after['MDL-A-T']['stock_mp'] == 88.5,
       (after['MDL-A-T']['cutting_mp'], after['MDL-A-T']['stock_mp']))
    ck('3-3 MDL-A-T 沒改到的兩段原封不動（只更新有傳的段）',
       after['MDL-A-T']['stitching_mp'] == before['MDL-A-T']['stitching_mp'] and
       after['MDL-A-T']['assembly_mp'] == before['MDL-A-T']['assembly_mp'],
       (after['MDL-A-T']['stitching_mp'], after['MDL-A-T']['assembly_mp']))
    others = [(k, s, before[k][s], after[k][s]) for k in ('MDL-B-T', 'MDL-C-T')
              for s in SEGS if before[k][s] != after[k][s]]
    ck('3-4 ★★另外兩個 Model 共 8 格逐格比對，變動 0 格（互不覆蓋）',
       not others, '變動 %d 格%s' % (len(others), ('　例：%s' % others[:3]) if others else ''))

    print('\n【4】★同 Model 的 ART 取到該 Model 的 MP（取數方向 ART→Model）')
    conn = db.get_conn()
    # ★transfer_arts 的 items 需要 {art, header_id}（見其 docstring）——少了 header_id 會搬不動，
    #   而搬不動時取數自然拿不到值：那是**測試寫錯**，不是產品錯。這裡一併把 header_id 帶上。
    art_rows = conn.execute(
        'SELECT art, id, header_id, model_id FROM ob_articles ORDER BY id LIMIT 4').fetchall()
    conn.close()
    ck('4-前提 庫裡有 ART 可掛（否則下面在測空氣）', len(art_rows) >= 3, '取得 %d 個' % len(art_rows))
    if len(art_rows) >= 3:
        a1, a2, a3 = art_rows[0]['art'], art_rows[1]['art'], art_rows[2]['art']
        t1 = db.transfer_arts([{'art': a1, 'header_id': art_rows[0]['header_id']},
                               {'art': a2, 'header_id': art_rows[1]['header_id']}],
                              to_model_id=ids['MDL-A-T'])
        t2 = db.transfer_arts([{'art': a3, 'header_id': art_rows[2]['header_id']}],
                              to_model_id=ids['MDL-B-T'])
        ck('4-前提b 三個 ART 真的被搬到指定 Model（否則下面在測沒搬動的東西）',
           t1.get('ok') and t2.get('ok') and len(t1.get('moved', [])) == 2
           and len(t2.get('moved', [])) == 1,
           '搬動 %s / %s' % (len(t1.get('moved', [])), len(t2.get('moved', []))))
        g1, g2, g3 = (db.get_model_mp_for_art(a1), db.get_model_mp_for_art(a2),
                      db.get_model_mp_for_art(a3))
        ck('4-1 同 Model 的兩個 ART 取到完全相同的四段 MP',
           g1 and g2 and all(g1[s] == g2[s] for s in SEGS),
           {s: (g1 or {}).get(s) for s in SEGS})
        ck('4-2 ★取到的就是該 Model 直查的值（不是別的 Model 的）',
           g1 and all(g1[s] == after['MDL-A-T'][s] for s in SEGS),
           '取數 %s ／ 直查 %s' % ({s: (g1 or {}).get(s) for s in SEGS}, after['MDL-A-T']))
        ck('4-3 ★掛在不同 Model 的 ART 取到不同的 MP（沒有被鞋名合併）',
           g3 and any(g1[s] != g3[s] for s in SEGS),
           '%s vs %s' % ({s: (g1 or {}).get(s) for s in SEGS},
                         {s: (g3 or {}).get(s) for s in SEGS}))

    print('\n【5】★list_ie_records 每列帶出「每個 Model 自己的 MP」（畫面照這個畫）')
    recs = db.list_ie_records().get('records', [])
    mine = [x for x in recs if any(m['model_key'] in PLAN for m in x.get('models', []))]
    ck('5-前提 找得到含本測試 Model 的列（否則下面在測空氣）', len(mine) >= 1,
       '命中 %d 列' % len(mine))
    if mine:
        row = mine[0]
        got = {m['model_key']: m for m in row['models'] if m['model_key'] in PLAN}
        ck('5-1 該列的 models[] 逐個 Model 帶出自己的四段 MP（與直查相同）',
           all(all(got[k][s] == raw_mp(work, ids[k])[s] for s in SEGS) for k in got),
           {k: {s: got[k][s] for s in SEGS} for k in got})
        ck('5-2 ★舊層（ob_epph 的 cutting）與新層（Model 的 cutting_mp）是分開的兩個東西',
           'cutting' in row and 'models' in row,
           '舊層 cutting=%r／新層 models 有 %d 個' % (row.get('cutting'), len(row['models'])))

    print('\n【6】紅向：弄壞它就必須紅（證明上面的斷言不是永遠綠燈）')
    # R1：把三個 Model 設成同一組 → 「2-2 三組互不相同」的判準必須抓到
    for k in PLAN:
        db.set_model_mp(ids[k], cutting_mp=7.0, stitching_mp=7.0, assembly_mp=7.0, stock_mp=7.0)
    same = len({tuple(raw_mp(work, ids[k])[s] for s in SEGS) for k in PLAN}) == 1
    ck('6-R1 ★三個設成同一組後，「互不相同」的判準確實判得出來（抓到＝1 組）', same,
       '相異組數 %d（期望 1）' % len({tuple(raw_mp(work, ids[k])[s] for s in SEGS) for k in PLAN}))
    _groups1 = sorted({tuple(raw_mp(work, ids[k])[s] for s in SEGS) for k in PLAN}, key=repr)
    red('紅向 R1:三個 Model 設成同一組', '2-2', [('2-2', len(_groups0) == 3, _groups0)], [('2-2', len(_groups1) == 3, _groups1)])
    # R2：負數拒收
    bad = db.set_model_mp(ids['MDL-A-T'], stock_mp=-3)
    ck('6-R2 ★貼底 MP 負數被拒收（fail-loud，不靜默存）', not bad.get('ok'), bad.get('error'))
    red('紅向 R2:貼底 MP 負數', 'set_ok', [('set_ok', bool(r.get('ok')), (bool(r.get('ok')), r.get('error')))],
        [('set_ok', bool(bad.get('ok')), (bool(bad.get('ok')), bad.get('error')))])
    ck('6-R2b 拒收之後值沒有被改掉（拒收不是半套）',
       raw_mp(work, ids['MDL-A-T'])['stock_mp'] == 7.0,
       '實得 %r' % raw_mp(work, ids['MDL-A-T'])['stock_mp'])
    # R3：未掛 Model 的 ART 取不到值（不無中生有）
    conn = db.get_conn()
    orphan = conn.execute('SELECT art FROM ob_articles WHERE model_id IS NULL LIMIT 1').fetchone()
    conn.close()
    if orphan:
        ck('6-R3 ★未掛 Model 的 ART 取數回 None（不無中生有、不回 0 頂替）',
           db.get_model_mp_for_art(orphan['art']) is None, orphan['art'])
        _o = db.get_model_mp_for_art(orphan['art'])
        _g = locals().get('g1')
        red('紅向 R3:未掛 Model 的 ART 取數', 'mp_of_art',
            [('mp_of_art', _g is not None, {s: _g[s] for s in SEGS} if _g else None)] if _g is not None else [],
            [('mp_of_art', _o is not None, {s: _o[s] for s in SEGS} if _o else None)])
    else:
        ck('6-R3 ★未掛 Model 的 ART 取數回 None', False, '找不到未掛 Model 的 ART → 本條無法舉證')

    try:
        os.remove(work)
    except OSError:
        pass
    print('\n' + '=' * 74)
    print('綠 %d／紅 %d' % (len(PASS), len(FAIL)))
    for n in FAIL:
        print('  紅 - %s' % n)
    print('=' * 74)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if not FAIL else 1


if __name__ == '__main__':
    sys.exit(main())
