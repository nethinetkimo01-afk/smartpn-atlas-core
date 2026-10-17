# -*- coding: utf-8 -*-
"""A1 取數改接 真形狀驗收：編製表／CSA／xlsx 匯出的 C/S/A MP 一律取自所屬 Model。

真形狀＝跑在 **recon 真尺寸庫的隔離複本**上（264 真 ART／1454 真製令），不是玩具 fixture。
每條正向都配紅向：斷言若從未紅過，它可能根本沒在測東西（CLAUDE.md 坑#2）。

用法：
  set ATLAS_DB=<隔離複本>  &&  python tests/test_a1_takenumber_rewire.py
"""
import os, sys, shutil, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)

PASS, FAIL = [], []
VERDICTS = []


def red(nm, tgt, base_rows, red_rows):
    """壞輸入式紅向:base_rows = 好輸入那一輪、red_rows = 壞輸入那一輪,皆 [(fid, ok, got)],got = 產品實際回傳。"""
    v = RF.judge(nm, tgt, RF.observations(base_rows), red_rows)
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('%s → 框架判有效' % nm, v.counted, v.state)
    return v


def ck(name, cond, extra=''):
    (PASS if cond else FAIL).append(name)
    print('%s %s%s' % ('  [綠]' if cond else '  [紅]', name, ('  ← ' + str(extra)) if extra else ''))
    return cond


def setup_db():
    """隔離複本的複本（本測試會寫入：建 Model／掛 ART／填 MP／勾選）。絕不指本尊。"""
    src = os.environ.get('ATLAS_DB')
    recon = os.path.join(os.environ.get('ATLAS_RECON_DIR', ''), 'atlas.db')
    if not src or not os.path.exists(src):
        src = recon
    assert os.path.exists(src), 'no source DB; set ATLAS_DB or ATLAS_RECON_DIR'
    assert os.path.abspath(src) != os.path.abspath(recon), \
        '拒絕在 recon 本尊上跑寫入測試——請先 copy 出隔離複本再設 ATLAS_DB'
    tmp = os.path.join(tempfile.gettempdir(), 'a1_rewire_test.db')
    shutil.copy2(src, tmp)
    os.environ['ATLAS_DB'] = tmp
    return tmp


def main():
    db_path = setup_db()
    print('測試 DB（隔離複本的複本）=', db_path)
    import database as db
    import generate_bianche as gb
    import migrate
    _c = db.get_conn()
    migrate.apply_all(_c)
    _c.close()

    MONTH = '2026-06'
    conn = db.get_conn()
    # 挑「六月有製令」的真 ART（真形狀：不自己造 ART）。帶 header_id：transfer_arts 的鍵是 (art, header_id)。
    art_rows = conn.execute(
        '''SELECT oa.art AS art, MIN(oa.header_id) AS header_id FROM ds04_orders d
           JOIN ob_articles oa ON oa.art = d.art
           WHERE COALESCE(d.is_deleted,0)=0 GROUP BY oa.art ORDER BY oa.art LIMIT 4''').fetchall()
    items = [{'art': r['art'], 'header_id': r['header_id']} for r in art_rows]
    conn.close()
    print('真 ART 樣本 =', items)
    assert len(items) >= 3, '隔離庫裡有製令又有 ob_articles 的 ART 不足 3 個'
    I1, I2, I3 = items[0], items[1], items[2]
    A1, A2, A3 = I1['art'], I2['art'], I3['art']

    def mount(its, model_id):
        """掛 ART 到 Model，並**當場斷言掛成功**——不驗回傳的話，transfer 靜默失敗
        會讓後面每一條斷言都在測空氣（實得踩過：傳錯 items 型別，函式回 ok=False 沒人看）。"""
        res = db.transfer_arts(its, model_id, user='test')
        assert res.get('ok') and res.get('count') == len(its), \
            'transfer_arts 沒真的搬動：%s' % (res,)
        return res

    def row_of(art, month=MONTH):
        d = db.get_bianche_data(month)
        return next((r for r in d['rows'] if r['art'] == art), None)

    # ── 前置：改接前這些 ART 都還沒掛 Model ───────────────────────────────────
    print('\n【0】前置事實（斷言 X 真的發生了，才測「X 情況下 Y」）')
    r0 = row_of(A1)
    ck('0-1 樣本 ART 在編製表出得了列', r0 is not None, 'art=%s' % A1)
    ck('0-2 尚未掛 Model 時 mp_source=unmounted', r0 and r0['mp_source'] == 'unmounted',
       r0 and r0['mp_source'])
    ck('0-3 ★未掛 Model 的 MP 是 None 不是 0（fail-loud，不靜默頂替）',
       r0 and r0['cutting_ie_mp'] is None and r0['cutting_mp'] is None,
       r0 and (r0['cutting_ie_mp'], r0['cutting_mp']))
    ck('0-4 fail-loud 指名缺什麼', bool(r0 and r0['mp_missing']), r0 and r0['mp_missing'])

    # ── ① 掛 Model + 填 MP → 編製表取到 Model 的值 ───────────────────────────
    print('\n【1】正向：ART 掛 Model 並填 MP → 編製表 C/S/A ＝ 該 Model 的 MP')
    m1 = db.create_model('TAKENUM-M1', display_name='取數改接鞋名', user='test',
                         cutting_mp=11.5, stitching_mp=22.25, assembly_mp=33.0)
    m2 = db.create_model('TAKENUM-M2', display_name='取數改接鞋名', user='test',
                         cutting_mp=7.0, stitching_mp=8.0, assembly_mp=9.0)
    ck('1-0 建 Model 成功', m1.get('ok') and m2.get('ok'), (m1, m2))
    m1_id, m2_id = m1['model_id'], m2['model_id']
    mount([I1, I2], m1_id)
    mount([I3], m2_id)

    r1 = row_of(A1)
    ck('1-1 cutting_ie_mp ＝ Model.cutting_mp(11.5)', r1 and r1['cutting_ie_mp'] == 11.5,
       r1 and r1['cutting_ie_mp'])
    ck('1-2 stitching_ie_mp ＝ 22.25', r1 and r1['stitching_ie_mp'] == 22.25, r1 and r1['stitching_ie_mp'])
    ck('1-3 assembly_ie_mp ＝ 33.0', r1 and r1['assembly_ie_mp'] == 33.0, r1 and r1['assembly_ie_mp'])
    ck('1-4 mp_source=model 且無缺項', r1 and r1['mp_source'] == 'model' and not r1['mp_missing'],
       r1 and (r1['mp_source'], r1['mp_missing']))
    ck('1-5 回帶 model_key 供追溯', r1 and r1['model_key'] == 'TAKENUM-M1', r1 and r1['model_key'])

    # ── ② 同 Model 兩 ART 共用同一組 MP ──────────────────────────────────────
    print('\n【2】正向：同 Model 的兩個 ART 在編製表共用同一組 MP')
    r2 = row_of(A2)
    ck('2-1 A2 與 A1 三段 MP 全等', bool(r1 and r2) and all(
        r1[k] == r2[k] for k in ('cutting_ie_mp', 'stitching_ie_mp', 'assembly_ie_mp')),
       (r1 and r1['cutting_ie_mp'], r2 and r2['cutting_ie_mp']))
    r3 = row_of(A3)
    ck('2-2 ★異 Model 的 A3 拿到不同 MP（7.0，不是 11.5）',
       r3 and r3['cutting_ie_mp'] == 7.0, r3 and r3['cutting_ie_mp'])

    # ── ③ 真形狀：搬 ART → 取數跟著變 ────────────────────────────────────────
    print('\n【3】真形狀：把 A2 搬到 M2 → 編製表的值當場跟著變（不是快取/舊表）')
    before = row_of(A2)['cutting_ie_mp']
    mount([I2], m2_id)
    after = row_of(A2)['cutting_ie_mp']
    ck('3-1 搬家前 11.5 → 搬家後 7.0', before == 11.5 and after == 7.0, (before, after))
    mount([I2], m1_id)          # 搬回
    ck('3-2 搬回 M1 值回到 11.5', row_of(A2)['cutting_ie_mp'] == 11.5)

    print('\n【3b】真形狀：改 Model 的 MP → 編製表跟著改（源頭欄改即重算）')
    db.set_model_mp(m1_id, cutting_mp=99.5, user='test')
    ck('3b-1 改 MP 後編製表 ＝ 99.5', row_of(A1)['cutting_ie_mp'] == 99.5,
       row_of(A1)['cutting_ie_mp'])
    ck('3b-2 同 Model 的 A2 一起變 99.5', row_of(A2)['cutting_ie_mp'] == 99.5)
    ck('3b-3 ★異 Model 的 A3 不受影響（仍 7.0）', row_of(A3)['cutting_ie_mp'] == 7.0,
       row_of(A3)['cutting_ie_mp'])
    good_set = db.set_model_mp(m1_id, cutting_mp=11.5, user='test')   # 紅向 R2 的正向基準(合法值)

    # ── ④ 衍生欄：實際 MP ＝ Model MP − 已勾選移出 ──────────────────────────
    print('\n【4】衍生欄：實際 MP ＝ Model MP − 移出（源頭改→衍生跟著算）')
    r = row_of(A1)
    exp = round((r['cutting_ie_mp'] or 0) - (r['cutting_moved'] or 0), 4)
    ck('4-1 cutting_mp ＝ cutting_ie_mp − cutting_moved',
       r['cutting_mp'] == exp or (r['is_outsource'] and r['cutting_mp'] == 0.0),
       (r['cutting_ie_mp'], r['cutting_moved'], r['cutting_mp']))
    ck('4-2 assembly_mp ＝ assembly_ie_mp − assembly_moved',
       r['assembly_mp'] == round((r['assembly_ie_mp'] or 0) - (r['assembly_moved'] or 0), 4),
       (r['assembly_ie_mp'], r['assembly_moved'], r['assembly_mp']))

    # ── ④b 真扣減：拿**真的有勾選移出**的 ART 驗「源頭 − 移出」真的在算 ──────
    print('\n【4b】真扣減：挑真資料裡已勾選移出的 ART，驗 實際 MP ＝ Model MP − 移出')
    conn = db.get_conn()
    # 條件缺一不可：①該 ART 六月有訂單（CSA 才出得了列）②該 ART 有勾選移出（才有東西可扣）
    hot = conn.execute(
        '''SELECT ai.art AS art, SUM(ai.theory_mp) AS mv FROM allocation_item ai
           WHERE ai.is_checked=1 AND ai.month=? AND ai.zone='電腦針車'
             AND ai.art IN (SELECT art FROM ds04_orders WHERE COALESCE(is_deleted,0)=0)
             AND ai.art IN (SELECT art FROM ob_articles)
           GROUP BY ai.art ORDER BY mv DESC LIMIT 1''', (MONTH,)).fetchone()
    hid = conn.execute('SELECT MIN(header_id) h FROM ob_articles WHERE art=?',
                       (hot['art'],)).fetchone() if hot else None
    conn.close()
    ck('4b-0 真資料裡確實有已勾選移出的 ART（前提成立，否則下面在測空氣）',
       hot is not None and (hot['mv'] or 0) > 0, hot and (hot['art'], hot['mv']))
    if hot and hid and hid['h'] is not None:
        m3 = db.create_model('TAKENUM-M3', display_name='取數改接鞋名', user='test',
                             cutting_mp=5.0, stitching_mp=100.0, assembly_mp=5.0)
        mount([{'art': hot['art'], 'header_id': hid['h']}], m3['model_id'])
        csa4 = db.get_bianche_csa_data(MONTH)
        cr = next((r for r in csa4['rows']
                   if hot['art'] in (r['arts'] or '').split(',')
                   and r.get('mp_source') != 'unmounted'), None)
        ck('4b-1 該 ART 的 CSA 列吃到 Model MP', cr is not None and cr['stitching_ie_mp'] == 100.0,
           cr and cr['stitching_ie_mp'])
        ck('4b-2 ★該列移出量 > 0（真的有東西可扣，不是扣 0 也會綠）',
           bool(cr) and (cr['stitching_moved'] or 0) > 0, cr and cr['stitching_moved'])
        ck('4b-3 stitching_mp ＝ 100 − 移出（衍生欄真的在算）',
           bool(cr) and cr['stitching_mp'] == round(100.0 - (cr['stitching_moved'] or 0), 4),
           cr and (cr['stitching_moved'], cr['stitching_mp']))
        db.set_model_mp(m3['model_id'], stitching_mp=200.0, user='test')
        csa5 = db.get_bianche_csa_data(MONTH)
        cr5 = next((r for r in csa5['rows']
                    if hot['art'] in (r['arts'] or '').split(',')
                    and r.get('mp_source') != 'unmounted'), None)
        ck('4b-4 ★源頭改 100→200 → 衍生跟著 +100（不是靜態快照）',
           bool(cr5) and cr5['stitching_mp'] == round(200.0 - (cr5['stitching_moved'] or 0), 4)
           and cr5['stitching_mp'] == round((cr['stitching_mp'] or 0) + 100.0, 4),
           cr5 and cr5['stitching_mp'])

    # ── ⑤ 紅向 R1：某段未填 → 該段 None + 指名，其他段照給 ───────────────────
    print('\n【5】紅向 R1：Model 某段 MP 未填 → 該段 None ＋ 指名（不得填 0、不得沿用舊算法）')
    db.set_model_mp(m1_id, stitching_mp='', user='test')     # 明確清為未填
    r5 = row_of(A1)
    ck('5-1 stitching_ie_mp 變 None（不是 0）', r5['stitching_ie_mp'] is None, r5['stitching_ie_mp'])
    ck('5-2 mp_source=model_partial', r5['mp_source'] == 'model_partial', r5['mp_source'])
    ck('5-3 指名 stitching_mp 未填', any('stitching_mp' in s for s in r5['mp_missing']), r5['mp_missing'])
    ck('5-4 未填的段衍生欄也 None（不假裝算得出來）', r5['stitching_mp'] is None, r5['stitching_mp'])
    ck('5-5 ★同列 cutting 照給 11.5（一段缺不拖垮其他段）', r5['cutting_ie_mp'] == 11.5,
       r5['cutting_ie_mp'])
    red('紅向 R1:Model 針車段未填', '1-2',
        [('1-2', r1 and r1['stitching_ie_mp'] == 22.25, r1 and r1['stitching_ie_mp'])],
        [('1-2', r5['stitching_ie_mp'] == 22.25, r5['stitching_ie_mp'])])
    db.set_model_mp(m1_id, stitching_mp=22.25, user='test')

    # ── ⑥ 紅向 R2：負數/非數 拒收（源頭欄守門） ──────────────────────────────
    print('\n【6】紅向 R2：MP 負數／非數字拒收（源頭欄守門，壞值進不了取數）')
    bad1 = db.set_model_mp(m1_id, cutting_mp=-1, user='test')
    bad2 = db.set_model_mp(m1_id, cutting_mp='abc', user='test')
    ck('6-1 負數被拒', not bad1.get('ok'), bad1.get('error'))
    ck('6-2 非數字被拒', not bad2.get('ok'), bad2.get('error'))
    ck('6-3 ★拒收後編製表值沒被污染（仍 11.5）', row_of(A1)['cutting_ie_mp'] == 11.5,
       row_of(A1)['cutting_ie_mp'])
    _b = [('set_ok', bool(good_set.get('ok')), (good_set.get('ok'), good_set.get('error')))]
    red('紅向 R2a:MP 負數', 'set_ok', _b, [('set_ok', bool(bad1.get('ok')), (bad1.get('ok'), bad1.get('error')))])
    red('紅向 R2b:MP 非數字', 'set_ok', _b, [('set_ok', bool(bad2.get('ok')), (bad2.get('ok'), bad2.get('error')))])

    # ── ⑦ 只加不改：舊算法欄保留、且證明主欄真的換了來源 ─────────────────────
    print('\n【7】只加不改：舊算法值保留在 *_legacy_ie_mp，且主欄確實已非舊值')
    csa = db.get_bianche_csa_data(MONTH)
    ck('7-0 CSA 取得成功', csa.get('ok'), csa.get('error'))
    crows = csa.get('rows', [])
    has_legacy = [r for r in crows if r.get('cutting_legacy_ie_mp')]
    ck('7-1 CSA 仍有列帶著舊算法值（對得了帳）', len(has_legacy) > 0, '%d 列' % len(has_legacy))
    mounted = [r for r in crows if r.get('mp_source') != 'unmounted']
    ck('7-2 CSA 有列吃到 Model MP', len(mounted) > 0, '%d 列' % len(mounted))
    diff = [r for r in mounted
            if r.get('cutting_legacy_ie_mp') is not None
            and r.get('cutting_ie_mp') != r.get('cutting_legacy_ie_mp')]
    ck('7-3 ★主欄 ≠ 舊算法欄（證明取數真的改了來源，不是換個名字算同一件事）',
       len(diff) > 0 or all(r.get('cutting_legacy_ie_mp') is None for r in mounted),
       '差異列 %d' % len(diff))
    unmounted_csa = [r for r in crows if r.get('mp_source') == 'unmounted']
    ck('7-4 未掛 Model 的 CSA 列 MP 為 None（不因為 legacy 有值就頂上）',
       all(r.get('cutting_ie_mp') is None for r in unmounted_csa),
       '%d 列 unmounted' % len(unmounted_csa))

    # ── ⑧ 匯出與畫面同源 ─────────────────────────────────────────────────────
    print('\n【8】匯出 xlsx 與畫面同一支取數（不同源＝螢幕與檔案兩個真相）')
    ob = gb.get_ob_mp(A1)
    scr = row_of(A1)
    ck('8-1 get_ob_mp(A1) ＝ 畫面三段 MP', ob is not None and list(ob) == [
        scr['cutting_ie_mp'], scr['stitching_ie_mp'], scr['assembly_ie_mp']], (ob, scr and (
        scr['cutting_ie_mp'], scr['stitching_ie_mp'], scr['assembly_ie_mp'])))
    db.set_model_mp(m1_id, cutting_mp=55.5, user='test')
    ob2 = gb.get_ob_mp(A1)
    ck('8-2 ★改 Model MP → 匯出跟著變 55.5（未走舊 ob_epph）', ob2 and ob2[0] == 55.5, ob2)
    db.set_model_mp(m1_id, cutting_mp=11.5, user='test')

    print('\n【8b】紅向：未掛 Model 的 ART 匯出回 None（留白，不填 0）')
    conn = db.get_conn()
    orphan = conn.execute(
        'SELECT art FROM ob_articles WHERE model_id IS NULL LIMIT 1').fetchone()
    conn.close()
    ck('8b-1 隔離庫裡確實有未掛 Model 的 ART（前提成立）', orphan is not None)
    if orphan:
        ck('8b-2 get_ob_mp(未掛) is None', gb.get_ob_mp(orphan['art']) is None,
           gb.get_ob_mp(orphan['art']))
        _o = gb.get_ob_mp(orphan['art'])
        red('紅向 8b:未掛 Model 的 ART 匯出', '8-1',
            [('8-1', ob is not None, list(ob) if ob is not None else None)],
            [('8-1', _o is not None, list(_o) if _o is not None else None)])

    # ── ⑨ 紅向 R3：Model 被刪 → 取數立刻失去來源（無殘影） ───────────────────
    print('\n【9】紅向 R3：Model 刪掉後取數無殘影（不留最後一筆值）')
    db.transfer_arts([I3], None, user='test')       # 先抽走 ART
    dres = db.delete_model(m2_id, user='test')
    ck('9-1 抽空後可刪 Model', dres.get('ok'), dres)
    r9 = row_of(A3)
    ck('9-2 ★被抽走的 A3 MP 立刻回 None（不留 7.0 殘影）',
       r9['cutting_ie_mp'] is None and r9['mp_source'] == 'unmounted',
       (r9['cutting_ie_mp'], r9['mp_source']))
    red('紅向 R3:Model 刪掉後取數', '2-2',
        [('2-2', r3 and r3['cutting_ie_mp'] == 7.0, r3 and (r3['cutting_ie_mp'], r3['mp_source']))],
        [('2-2', r9['cutting_ie_mp'] == 7.0, (r9['cutting_ie_mp'], r9['mp_source']))])

    # ── ⑩ 畫面主取數 get_bianzhi_detail（Jim 真正看到的那張表）─────────────────
    print('\n【10】畫面主取數 get_bianzhi_detail：C/S/A 也吃 Model MP（不是只有 API 改了）')
    det = db.get_bianzhi_detail(MONTH)
    ck('10-0 取得成功', det.get('ok'), det.get('error'))
    all_models = [m for lg in det.get('leans', []) for m in lg['models']]
    ck('10-1 有列', len(all_models) > 0, '%d 列' % len(all_models))
    d1 = next((m for m in all_models if A1 in (m['arts'] or '').split(',')), None)
    ck('10-2 A1 那列吃到 Model MP（11.5）', d1 is not None and d1['cutting'] == 11.5,
       d1 and (d1.get('mp_source'), d1.get('cutting')))
    ck('10-3 合計 ＝ 裁斷+針車+成型+协理给',
       bool(d1) and d1['total_k'] == round((d1['cutting'] or 0) + (d1['stitching'] or 0)
                                           + (d1['assembly'] or 0) + (d1['xieligei'] or 0), 1),
       d1 and (d1['cutting'], d1['stitching'], d1['assembly'], d1['xieligei'], d1['total_k']))
    unm = [m for m in all_models if m.get('mp_source') == 'unmounted']
    ck('10-4 ★未掛 Model 的列 C/S/A 是 None（前端顯示「未掛Model」而不是空白）',
       len(unm) > 0 and all(m['cutting'] is None for m in unm), '%d 列 unmounted' % len(unm))
    ck('10-5 未掛的列合計也 None（沒把未填當 0 加出一個假合計）',
       all(m['total_k'] is None for m in unm))
    # legacy 欄照舊受「有沒有鎖定版 IE」節制 → 斷言得分兩種前提，不能盲斷「一定有值」。
    n_locked = sum(1 for m in all_models if m.get('has_locked'))
    n_legacy = sum(1 for m in all_models if m.get('cutting_legacy') is not None)
    if n_locked:
        ck('10-6 有鎖定版的列，舊算法值保留在 *_legacy（對得了帳）', n_legacy > 0,
           '鎖定版列 %d／legacy 有值 %d' % (n_locked, n_legacy))
    else:
        ck('10-6 此庫無任何鎖定版 IE → legacy 全 None 是對的（且 C/S/A 不受它牽連）',
           n_legacy == 0 and any(m['cutting'] is not None for m in all_models),
           '鎖定版列 0／legacy 有值 %d／C/S/A 有值 %d'
           % (n_legacy, sum(1 for m in all_models if m['cutting'] is not None)))

    print('\n【10b】紅向：某段未填 → 該段與合計 None，其餘段照給')
    db.set_model_mp(m1_id, assembly_mp='', user='test')
    det2 = db.get_bianzhi_detail(MONTH)
    d2 = next((m for lg in det2['leans'] for m in lg['models']
               if A1 in (m['arts'] or '').split(',')), None)
    ck('10b-1 assembly None', bool(d2) and d2['assembly'] is None, d2 and d2['assembly'])
    ck('10b-2 ★合計 None（不把未填的成型當 0）', bool(d2) and d2['total_k'] is None,
       d2 and d2['total_k'])
    ck('10b-3 cutting 仍 11.5（一段缺不拖垮其他段）', bool(d2) and d2['cutting'] == 11.5,
       d2 and d2['cutting'])
    ck('10b-4 指名缺 assembly_mp',
       bool(d2) and any('assembly_mp' in s for s in (d2.get('mp_missing') or [])),
       d2 and d2.get('mp_missing'))

    def _tot(d):
        return bool(d) and d['total_k'] is not None and d['total_k'] == round(
            (d['cutting'] or 0) + (d['stitching'] or 0) + (d['assembly'] or 0) + (d['xieligei'] or 0), 1)
    red('紅向 10b:成型段未填 → 合計', '10-3',
        [('10-3', _tot(d1), d1 and (d1['assembly'], d1['total_k']))],
        [('10-3', _tot(d2), d2 and (d2['assembly'], d2['total_k']))])
    db.set_model_mp(m1_id, assembly_mp=33.0, user='test')
    det3 = db.get_bianzhi_detail(MONTH)
    d3 = next((m for lg in det3['leans'] for m in lg['models']
               if A1 in (m['arts'] or '').split(',')), None)
    ck('10b-5 補填後合計又算得出來（源頭補上→衍生復活）',
       bool(d3) and d3['assembly'] == 33.0 and d3['total_k'] is not None,
       d3 and (d3['assembly'], d3['total_k']))

    print('\n' + '=' * 66)
    print('綠 %d／紅 %d' % (len(PASS), len(FAIL)))
    if FAIL:
        print('紅：')
        for f in FAIL:
            print('  -', f)
    print('=' * 66)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
