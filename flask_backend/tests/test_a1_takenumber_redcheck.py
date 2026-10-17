# -*- coding: utf-8 -*-
r"""A1 取數改接【紅向實證：突變注入】——稽核 A3 要求的那一項。

主測試 `test_a1_takenumber_rewire.py` 曾真紅 20 條，但那批紅是**測試自己的缺陷**造成的
（`transfer_arts` 回 `ok=False` 沒人看）。修掉那個假紅之後，剩下一個問題沒被回答：

    這些斷言到底對「取數改接真的壞掉」敏感嗎？還是我只是把它們調成永遠綠燈？

本測試把改接**故意弄壞四種壞法**，每種都要求「該紅的斷言真的紅」。
某個突變下全部斷言照樣綠 ＝ 那組斷言根本沒在守這件事 → 本測試判紅。

跑法：set ATLAS_DB=<隔離複本> && python tests/test_a1_takenumber_redcheck.py
"""
import os, sys, shutil, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)

PASS, FAIL = [], []
VERDICTS = []


def ck(name, cond, extra=''):
    (PASS if cond else FAIL).append(name)
    print('%s %s%s' % ('  [綠]' if cond else '  [紅]', name, ('  ← %s' % (extra,)) if extra else ''))
    return cond


def main():
    src = os.environ.get('ATLAS_DB')
    recon = os.path.join(os.environ.get('ATLAS_RECON_DIR', ''), 'atlas.db')
    if not src or not os.path.exists(src):
        src = recon
    assert os.path.exists(src), 'no source DB'
    assert os.path.abspath(src) != os.path.abspath(recon), '拒絕在 recon 本尊上跑'
    work = os.path.join(tempfile.gettempdir(), 'a1_redcheck.db')
    shutil.copy2(src, work)
    os.environ['ATLAS_DB'] = work
    import database as db
    import generate_bianche as gb
    import migrate
    c = db.get_conn(); migrate.apply_all(c); c.close()
    MONTH = '2026-06'
    print('測試 DB =', work)

    conn = db.get_conn()
    rows = conn.execute(
        '''SELECT oa.art AS art, MIN(oa.header_id) AS hid FROM ds04_orders d
           JOIN ob_articles oa ON oa.art=d.art
           WHERE COALESCE(d.is_deleted,0)=0 GROUP BY oa.art ORDER BY oa.art LIMIT 2''').fetchall()
    conn.close()
    I1 = {'art': rows[0]['art'], 'header_id': rows[0]['hid']}
    I2 = {'art': rows[1]['art'], 'header_id': rows[1]['hid']}
    m1 = db.create_model('REDCHK-M1', display_name='紅向鞋', user='t',
                         cutting_mp=11.0, stitching_mp=22.0, assembly_mp=33.0)
    m2 = db.create_model('REDCHK-M2', display_name='紅向鞋', user='t',
                         cutting_mp=77.0, stitching_mp=88.0, assembly_mp=99.0)
    for it, mid in ((I1, m1['model_id']), (I2, m2['model_id'])):
        r = db.transfer_arts([it], mid, user='t')
        assert r.get('ok') and r.get('count') == 1, r

    def row_of(art):
        return next((r for r in db.get_bianche_data(MONTH)['rows'] if r['art'] == art), None)

    def det_of(art):
        d = db.get_bianzhi_detail(MONTH)
        return next((m for lg in d.get('leans', []) for m in lg['models']
                     if art in (m['arts'] or '').split(',')), None)

    def unmounted_art():
        conn = db.get_conn()
        r = conn.execute(
            '''SELECT oa.art AS art FROM ds04_orders d JOIN ob_articles oa ON oa.art=d.art
               WHERE oa.model_id IS NULL AND COALESCE(d.is_deleted,0)=0 LIMIT 1''').fetchone()
        conn.close()
        return r['art'] if r else None
    UA = unmounted_art()

    # ── 這四組就是主測試在守的性質。每個突變後重跑，看該紅的有沒有紅。 ──────────
    def assertions():
        """回 {名稱: 是否成立}。全部成立＝改接正常。"""
        r1, r2 = row_of(I1['art']), row_of(I2['art'])
        d1 = det_of(I1['art'])
        ru = row_of(UA) if UA else None
        db.set_model_mp(m1['model_id'], stitching_mp='', user='t')
        r1b = row_of(I1['art']); d1b = det_of(I1['art'])
        db.set_model_mp(m1['model_id'], stitching_mp=22.0, user='t')
        gx1 = gb.get_ob_mp(I1['art'])
        gxu = gb.get_ob_mp(UA) if UA else None
        _k = lambda r, *ks: None if r is None else tuple(r.get(k) for k in ks)  # noqa: E731
        # 紅向框架:每條性質的「被測產品行為實際值」(取數回傳),給行為層比對
        OBS.clear()
        OBS.update({
            'A 取到 Model 的值(11/22/33)': _k(r1, 'cutting_ie_mp', 'assembly_ie_mp'),
            'B 異 Model 值不同(77)': _k(r2, 'cutting_ie_mp'),
            'C 未掛 Model → None 不是 0': _k(ru, 'cutting_ie_mp', 'mp_source'),
            'D 未填的段 → None 不是 0': _k(r1b, 'stitching_ie_mp'),
            'E 未填 → 合計也 None（不假算）': _k(d1b, 'total_k'),
            'F 畫面主取數同樣吃 Model': _k(d1, 'cutting'),
            'G xlsx 匯出與畫面同源(11/22/33)': gx1,
            'H 未掛 Model 的 ART 匯出回 None（留白不填 0）': gxu,
        })
        return {
            'A 取到 Model 的值(11/22/33)': bool(r1) and r1['cutting_ie_mp'] == 11.0
                                            and r1['assembly_ie_mp'] == 33.0,
            'B 異 Model 值不同(77)': bool(r2) and r2['cutting_ie_mp'] == 77.0,
            'C 未掛 Model → None 不是 0': (ru is None) or (
                ru['cutting_ie_mp'] is None and ru['mp_source'] == 'unmounted'),
            'D 未填的段 → None 不是 0': bool(r1b) and r1b['stitching_ie_mp'] is None,
            'E 未填 → 合計也 None（不假算）': bool(d1b) and d1b['total_k'] is None,
            'F 畫面主取數同樣吃 Model': bool(d1) and d1['cutting'] == 11.0,
            # 第四個改接點：xlsx 匯出。它走 get_model_mp_for_art（與畫面不同的入口），
            # 所以打壞畫面那條路的突變不會動到它 —— 必須有自己的紅向。
            'G xlsx 匯出與畫面同源(11/22/33)': gb.get_ob_mp(I1['art']) == (11.0, 22.0, 33.0),
            'H 未掛 Model 的 ART 匯出回 None（留白不填 0）': (
                UA is None or gb.get_ob_mp(UA) is None),
        }

    OBS = {}

    def rows_of(got):
        return [(k, v, OBS.get(k)) for k, v in got.items()]

    print('\n【0】未突變：全部性質應成立（前提，否則後面在比爛）')
    base = assertions()
    base_obs = RF.observations(rows_of(base))
    for k, v in base.items():
        ck('0-%s' % k, v)

    orig_for, orig_map = db._model_mp_for, db._model_mp_map
    orig_gm = db.get_model_mp_for_art

    MUTS = [
        ('MUT-1 未掛 Model 時靜默填 0（最像「看起來正常」的壞法）',
         '_model_mp_for', lambda: setattr(db, '_model_mp_for', lambda mp_map, art: (
             ({'cutting': 0.0, 'stitching': 0.0, 'assembly': 0.0}, 'model', [])
             if art not in mp_map else orig_for(mp_map, art))),
         ['C 未掛 Model → None 不是 0']),
        # 只對「已掛 Model 但某段未填」注入 —— 突變越局部，證明力越精確：
        # 若連未掛的情境一起改 0，那 C 也會紅，就分不清是哪一條斷言在守哪件事。
        ('MUT-2 已掛 Model 但某段未填時當 0（把「還沒維護」讀成「這段不用人」）',
         '_model_mp_for', lambda: setattr(db, '_model_mp_for', lambda mp_map, art: (
             lambda t: (({k: (0.0 if v is None else v) for k, v in t[0].items()}, t[1], t[2])
                        if t[1] != 'unmounted' else t))(orig_for(mp_map, art))),
         ['D 未填的段 → None 不是 0', 'E 未填 → 合計也 None（不假算）']),
        ('MUT-3 取數整條失效（_model_mp_map 回空＝改接等於沒接）',
         '_model_mp_map', lambda: setattr(db, '_model_mp_map', lambda conn: {}),
         ['A 取到 Model 的值(11/22/33)', 'B 異 Model 值不同(77)',
          'F 畫面主取數同樣吃 Model']),
        ('MUT-4 不分 Model：所有 ART 都拿同一組 MP（歸屬被忽略）',
         '_model_mp_map', lambda: setattr(db, '_model_mp_map', lambda conn: (
             lambda m: {a: list(m.values())[0] for a in m} if m else m)(orig_map(conn))),
         ['B 異 Model 值不同(77)']),
        # ★第四個改接點的專屬紅向：xlsx 匯出走 get_model_mp_for_art，
        #   前四個突變都打不到它 —— 沒有這一條，匯出這條路等於沒被守。
        ('MUT-5 xlsx 匯出退回「不管掛沒掛都給一組值」（舊 ob_epph 那種行為）',
         'get_model_mp_for_art', lambda: setattr(db, 'get_model_mp_for_art', lambda art: {
             'model_id': 0, 'model_key': 'FAKE', 'display_name': '',
             'cutting_mp': 1.0, 'stitching_mp': 1.0, 'assembly_mp': 1.0}),
         ['G xlsx 匯出與畫面同源(11/22/33)',
          'H 未掛 Model 的 ART 匯出回 None（留白不填 0）']),
    ]

    ORIG = {'_model_mp_for': orig_for, '_model_mp_map': orig_map, 'get_model_mp_for_art': orig_gm}
    for title, attr, apply_mut, should_red in MUTS:
        print('\n【突變】%s' % title)
        db._model_mp_for, db._model_mp_map = orig_for, orig_map
        db.get_model_mp_for_art = orig_gm
        mech, red_rows = None, []
        apply_mut()
        try:
            # 機制層:屬性真的換掉了
            if getattr(db, attr) is ORIG[attr]:
                raise RF.RedInvalid('db.%s 沒被換掉' % attr)
            got = assertions()
            red_rows = rows_of(got)
        except RF.RedInvalid as e:
            mech = str(e)
            got = {k: True for k in base}
        except Exception as e:
            # 紅向框架:中斷 = 無效(原本當「全紅」,改掉)
            got = {k: True for k in base}
            print('  （突變下取數拋例外：%s → 中斷,框架判無效）' % e)
        finally:
            db._model_mp_for, db._model_mp_map = orig_for, orig_map
        db.get_model_mp_for_art = orig_gm
        reds = [k for k, v in got.items() if not v]
        v = RF.judge(title, tuple(should_red), base_obs, red_rows, mech)
        VERDICTS.append(v)
        print('  ' + v.line())
        ck('  ↳ 紅向框架判有效', v.counted, v.why)
        for want in should_red:
            ck('  ↳ 「%s」在此突變下真的紅了' % want, want in reds,
               '本次實際變紅的：%s' % (reds or '（一條都沒紅 ← 斷言沒在守這件事）'))
        # 不該被牽連的性質：突變是局部的，不能把不相干的斷言一起打紅（假紅同樣有害）
        collateral = [k for k in reds if k not in should_red]
        ck('  ↳ 沒有波及不相干斷言（假紅同樣有害）', not collateral, collateral)

    print('\n【9】突變全部還原後，性質恢復（證明剛才的紅是突變造成的，不是測試壞了）')
    db._model_mp_for, db._model_mp_map = orig_for, orig_map
    after = assertions()
    for k, v in after.items():
        ck('9-%s' % k, v)

    print('\n' + '=' * 66)
    print('綠 %d／紅 %d' % (len(PASS), len(FAIL)))
    for f in FAIL:
        print('  紅 -', f)
    print('紅向框架:' + RF.summary(VERDICTS))
    print('=' * 66)
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
