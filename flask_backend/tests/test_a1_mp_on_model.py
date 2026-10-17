# -*- coding: utf-8 -*-
"""test_a1_mp_on_model.py — A1 結構地基：MP 掛在 Model 層（中樞裁定 2026-07-29，Jim 兩次確認）。

驗收（真形狀 recon 複本、每條紅向、逐格）：
  結構：鞋名(顯示分組) → Model → 【C/S/A MP 是 Model 屬性】 → ART 掛 Model(model_id 指標)。
  取數：ART → ob_articles.model_id → model.C/S/A MP（不再從 ie_process 算、不掛鞋名）。
  ① 建 Model 填 MP → 掛兩個 ART → 兩 ART 取到的 MP 完全相同（共用驗證）
  ② 同鞋名(display_name) 建兩個不同 Model → MP 不同（不誤合併）
  ③ 搬 ART 到另一 Model → 取數跟著變
  紅向：R1 未掛 Model 的 ART 取數回 None（不假裝有 MP）；R2 負數 MP 拒收；
        R3 未填 MP 段回 None（fail-loud，不靜默填 0）；R4 MP 不掛 ART/鞋名（改鞋名不動 MP、
        同 Model 兩 ART 必同源）。

跑法：ATLAS_D24_TEST_DB=<真形狀庫> python flask_backend/tests/test_a1_mp_on_model.py
"""
import os, shutil, sqlite3, sys, tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get('ATLAS_D24_TEST_DB') or r'D:\smartpn-secrets\real_db_for_recon\atlas.db'
WORK = os.path.join(tempfile.gettempdir(), 'a1mp_test_%d.db' % os.getpid())
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
R = []


def _mp3(m):
    return (m['cutting_mp'], m['stitching_mp'], m['assembly_mp']) if m else None


def red(nm, tgt, base_rows, red_rows):
    """壞輸入 / 擾動式紅向:base_rows = 正向那一輪、red_rows = 擾動後那一輪,皆 [(fid, ok, got)],got = 產品實際回傳。"""
    v = RF.judge(nm, tgt, RF.observations(base_rows), red_rows)
    VERDICTS.append(v)
    print('  ' + v.line())
    check('%s → 框架判有效' % nm, v.counted, v.state)
    return v


def check(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', n, ('  -- %s' % d) if d else ''))
    return bool(ok)


def main():
    if not os.path.isfile(SRC):
        print('[X] 找不到真形狀庫：%s（R21 換機視同未測）' % SRC)
        return 2
    shutil.copyfile(SRC, WORK)
    for s in ('-shm', '-wal'):
        try: os.remove(WORK + s)
        except OSError: pass
    os.environ['ATLAS_DB'] = WORK
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, ROOT)
    conn = sqlite3.connect(WORK)
    import migrate
    migrate.apply_all(conn, verbose=False)
    conn.commit()
    conn.row_factory = sqlite3.Row
    import database as db

    print('=' * 74)
    print('test_a1_mp_on_model — MP 掛在 Model 層（真形狀複本）')
    print('=' * 74)

    # 前提：M026 已套（model 表有 C/S/A MP 欄）
    cols = {r[1] for r in conn.execute('PRAGMA table_info(model)')}
    check('前提 M026：model 表有 cutting_mp/stitching_mp/assembly_mp 三欄',
          {'cutting_mp', 'stitching_mp', 'assembly_mp'} <= cols, str(sorted(cols)))

    # 取三個真 ART（真形狀 ob_articles）作素材
    arts = conn.execute('SELECT art, header_id FROM ob_articles WHERE art IS NOT NULL AND art!="" '
                        'GROUP BY art ORDER BY id LIMIT 3').fetchall()
    check('前提：真形狀庫取得 ≥3 個真 ART 可用', len(arts) >= 3, '取得 %d 個' % len(arts))
    if len(arts) < 3:
        return _summary()
    A1, A2, A3 = [dict(a) for a in arts[:3]]

    # ── ① 建 Model 填 MP → 掛兩個 ART → 兩 ART 取到的 MP 完全相同 ──────────────
    print('\n-- (1) 建 Model 填 MP，掛兩 ART，共用同一組 MP ' + '-' * 20)
    m1 = db.create_model('A1TST-M1', display_name='鞋名共用', user='t',
                         cutting_mp=10, stitching_mp=20, assembly_mp=30)
    check('①建 Model+MP 成功', m1.get('ok'), str(m1))
    mid1 = m1.get('model_id')
    db.transfer_arts([{'art': A1['art'], 'header_id': A1['header_id']},
                      {'art': A2['art'], 'header_id': A2['header_id']}], to_model_id=mid1, user='t')
    mp_a1 = db.get_model_mp_for_art(A1['art'])
    mp_a2 = db.get_model_mp_for_art(A2['art'])
    check('①ART1 取到 MP = 10/20/30（ART→model_id→Model.MP）',
          mp_a1 and (mp_a1['cutting_mp'], mp_a1['stitching_mp'], mp_a1['assembly_mp']) == (10, 20, 30),
          str(mp_a1 and (mp_a1['cutting_mp'], mp_a1['stitching_mp'], mp_a1['assembly_mp'])))
    check('①ART2 取到的 MP 與 ART1 **完全相同**（共用；不是各存一份）',
          mp_a1 and mp_a2 and mp_a1['model_id'] == mp_a2['model_id']
          and (mp_a2['cutting_mp'], mp_a2['stitching_mp'], mp_a2['assembly_mp']) == (10, 20, 30),
          'A1 model=%s A2 model=%s' % (mp_a1 and mp_a1['model_id'], mp_a2 and mp_a2['model_id']))

    # ── ② 同鞋名建兩個不同 Model → MP 不同（不誤合併）──────────────────────────
    print('\n-- (2) 同鞋名(display_name) 兩個不同 Model → MP 不同 ' + '-' * 16)
    m2 = db.create_model('A1TST-M2', display_name='鞋名共用', user='t',   # 同 display_name、異 model_key
                         cutting_mp=15, stitching_mp=25, assembly_mp=35)
    check('②同鞋名第二個 Model 建得起來（鞋名可同名、Model 唯一鍵不同）', m2.get('ok'), str(m2))
    mid2 = m2.get('model_id')
    db.transfer_arts([{'art': A3['art'], 'header_id': A3['header_id']}], to_model_id=mid2, user='t')
    mp_a3 = db.get_model_mp_for_art(A3['art'])
    check('②ART3(掛第二 Model) 取到 MP = 15/25/35，**與第一 Model 不同**（同鞋名不誤合併）',
          mp_a3 and (mp_a3['cutting_mp'], mp_a3['stitching_mp'], mp_a3['assembly_mp']) == (15, 25, 35)
          and mp_a3['model_id'] != mid1,
          str(mp_a3 and (mp_a3['cutting_mp'], mp_a3['stitching_mp'], mp_a3['assembly_mp'])))

    # ── ③ 搬 ART 到另一 Model → 取數跟著變 ────────────────────────────────────
    print('\n-- (3) 搬 ART 到另一 Model → 取數跟著變 ' + '-' * 24)
    before = db.get_model_mp_for_art(A2['art'])   # 現在在 M1 = 10/20/30
    db.transfer_arts([{'art': A2['art'], 'header_id': A2['header_id']}], to_model_id=mid2, user='t')
    after = db.get_model_mp_for_art(A2['art'])     # 搬到 M2 = 15/25/35
    check('③搬移前 ART2 = 10/20/30（M1）',
          before and (before['cutting_mp'], before['stitching_mp'], before['assembly_mp']) == (10, 20, 30))
    check('③搬移後 ART2 取數變成 15/25/35（M2）——取數跟著歸屬走',
          after and after['model_id'] == mid2
          and (after['cutting_mp'], after['stitching_mp'], after['assembly_mp']) == (15, 25, 35),
          str(after and (after['cutting_mp'], after['stitching_mp'], after['assembly_mp'])))

    # ── 紅向 ─────────────────────────────────────────────────────────────────
    print('\n-- 紅向 ' + '-' * 50)
    # R1：未掛 Model 的 ART → None（不假裝有 MP）
    orphan = conn.execute('SELECT art FROM ob_articles WHERE model_id IS NULL AND art IS NOT NULL '
                          'AND art!="" LIMIT 1').fetchone()
    if orphan:
        check('R1 未掛 Model 的 ART 取數回 None（不無中生有 MP）',
              db.get_model_mp_for_art(orphan['art']) is None, 'art=[ART遮罩]')   # 真 ART 不印出(輸出會留檔)
        _o = db.get_model_mp_for_art(orphan['art'])
        red('紅向 R1:未掛 Model 的 ART 取數', 'mp_a1',
            [('mp_a1', _mp3(mp_a1) == (10, 20, 30), _mp3(mp_a1))], [('mp_a1', _mp3(_o) == (10, 20, 30), _mp3(_o))])
    else:
        check('R1 前提：找不到未掛 Model 的 ART（略）', True, '真形狀庫全已掛？')
        v = RF.Verdict('紅向 R1:未掛 Model 的 ART 取數', 'mp_a1', RF.INVALID, '找不到未掛 Model 的 ART,紅向那一輪沒跑到')
        VERDICTS.append(v)
        print('  ' + v.line())
    # R2：負數 MP 拒收
    rneg = db.create_model('A1TST-NEG', display_name='x', user='t', cutting_mp=-5)
    check('R2 負數 MP 拒收（fail-loud，不靜默存）', not rneg.get('ok'), str(rneg.get('error')))
    red('紅向 R2:負數 MP', 'create_ok', [('create_ok', bool(m1.get('ok')), (bool(m1.get('ok')), m1.get('error')))],
        [('create_ok', bool(rneg.get('ok')), (bool(rneg.get('ok')), rneg.get('error')))])
    # R3：未填 MP 段 → None（不靜默填 0）
    m3 = db.create_model('A1TST-M3', display_name='部分填', user='t', cutting_mp=12)  # 只填 cutting
    mid3 = m3.get('model_id')
    row3 = conn.execute('SELECT cutting_mp, stitching_mp, assembly_mp FROM model WHERE id=?', (mid3,)).fetchone()
    check('R3 只填 cutting → stitching/assembly 為 NULL（未填≠0，下游 fail-loud）',
          row3 and row3['cutting_mp'] == 12 and row3['stitching_mp'] is None and row3['assembly_mp'] is None,
          str(dict(row3) if row3 else None))
    _row1 = conn.execute('SELECT cutting_mp, stitching_mp, assembly_mp FROM model WHERE id=?', (mid1,)).fetchone()
    red('紅向 R3:只填 cutting(未填段)', 'stitching',
        [('stitching', _row1 is not None and _row1['stitching_mp'] is not None, _row1 and _row1['stitching_mp'])],
        [('stitching', row3 is not None and row3['stitching_mp'] is not None, row3 and row3['stitching_mp'])])
    # R4：MP 不掛鞋名——改 Model 的 display_name(鞋名) 不影響 MP；set_model_mp 改的是 Model 不是 ART
    db.update_model(mid1, display_name='改了鞋名')
    mp_after_rename = db.get_model_mp_for_art(A1['art'])
    check('R4 改鞋名(display_name) 後 ART1 的 MP 不變（MP 掛 Model 不掛鞋名/ART）',
          mp_after_rename and (mp_after_rename['cutting_mp'], mp_after_rename['stitching_mp'],
                               mp_after_rename['assembly_mp']) == (10, 20, 30),
          str(mp_after_rename and mp_after_rename['cutting_mp']))
    # R4 是「不變」斷言:紅向在檔尾(D 隊修)——用壞版 update_model(改鞋名順手把 MP 清掉)重演一次,證明 R4 判準會翻紅
    pos_r4 = [('mp_a1', _mp3(mp_after_rename) == (10, 20, 30), _mp3(mp_after_rename))]
    # set_model_mp 改 M1 → 該 Model 下 ART1（仍在 M1）跟著變、ART2（已搬走 M2）不變
    _a2_before = _mp3(db.get_model_mp_for_art(A2['art']))
    db.set_model_mp(mid1, cutting_mp=99)
    check('R4b set_model_mp 改 M1 → 仍掛 M1 的 ART1 cutting 變 99',
          db.get_model_mp_for_art(A1['art'])['cutting_mp'] == 99)
    check('R4c 已搬到 M2 的 ART2 不受 M1 改動影響（仍 15/25/35）',
          db.get_model_mp_for_art(A2['art'])['cutting_mp'] == 15)
    _a1_99 = _mp3(db.get_model_mp_for_art(A1['art']))
    _a2_after = _mp3(db.get_model_mp_for_art(A2['art']))
    red('紅向 R4b:改 M1 的 MP → ART1', 'mp_a1',
        [('mp_a1', _mp3(mp_a1) == (10, 20, 30), _mp3(mp_a1))], [('mp_a1', _a1_99 == (10, 20, 30), _a1_99)])
    # R4c 是「不變」斷言:紅向在檔尾(D 隊修)——用壞版 set_model_mp(UPDATE 少了 id 限定,改到所有 Model)重演
    pos_r4c = [('mp_a2', _a2_after == (15, 25, 35), _a2_after)]

    # ── (4) 鞋名層 CRUD（三層 CRUD 之鞋名層：list/rename/delete）────────────────
    print('\n-- (4) 鞋名層 CRUD ' + '-' * 38)
    sn = db.list_shoe_names()
    check('④鞋名層 list 回得出（含 Model 數）',
          sn.get('ok') and any(x['shoe_name'] == '鞋名共用' for x in sn['shoe_names']),
          str([(x['shoe_name'], x['model_count']) for x in sn.get('shoe_names', [])
               if x['shoe_name'] in ('鞋名共用', '改了鞋名')]))
    mp_before = db.get_model_mp_for_art(A3['art'])          # A3 掛 M2（display_name='鞋名共用'）
    rr = db.rename_shoe_name('鞋名共用', '鞋名新名')
    mp_after = db.get_model_mp_for_art(A3['art'])
    check('④rename 鞋名成功且改到 Model', rr.get('ok') and rr.get('models_renamed', 0) >= 1, str(rr))
    check('④rename 後 MP 不變（MP 掛 Model 不掛鞋名）',
          mp_after and mp_before and mp_after['cutting_mp'] == mp_before['cutting_mp'],
          'MP before=%s after=%s' % (mp_before and mp_before['cutting_mp'], mp_after and mp_after['cutting_mp']))
    dd_nonempty = db.delete_shoe_name('鞋名新名')            # 底下有 M2 → 擋
    check('④刪非空鞋名被擋（底下有 Model，先搬/刪）', not dd_nonempty.get('ok'), str(dd_nonempty.get('error')))
    dd_empty = db.delete_shoe_name('根本不存在的鞋名XYZ')     # 空 → ok（無殘留）
    check('④刪空鞋名 ok（無殘留）', dd_empty.get('ok'), str(dd_empty))

    # ── (5) Model 刪除無殘影（有 ART 擋，搬空後可刪，刪後不留懸空）──────────────
    print('\n-- (5) Model 刪除無殘影 ' + '-' * 32)
    del_has_art = db.delete_model(mid2)                      # M2 現有 A2+A3 → 擋
    check('⑤有 ART 歸屬的 Model 刪除被擋（防懸空 model_id）', not del_has_art.get('ok'), str(del_has_art.get('error')))
    for a in (A2, A3):                                       # 全搬走（解除歸屬）
        db.transfer_arts([{'art': a['art'], 'header_id': a['header_id']}], to_model_id=None, user='t')
    del_empty = db.delete_model(mid2)
    check('⑤搬空後 Model 刪得掉', del_empty.get('ok'), str(del_empty))
    still = any(m['id'] == mid2 for m in db.list_models()['models'])
    check('⑤刪後無殘影：list_models 不再有該 Model', not still, 'mid2 still in list=%s' % still)
    check('⑤刪後無殘影：原掛該 Model 的 ART 取數回 None（歸屬已解除、不留懸空）',
          db.get_model_mp_for_art(A3['art']) is None)

    # ── 紅向 R4／R4c(D 隊修):破壞打在產品碼 ─────────────────────────────────
    #   取 database 函式原始碼 → RF.replace_once 改壞(錨點恰好 1 處)→ 在 database 命名空間 exec 出壞版,
    #   只在紅向這一輪呼叫(不掛回模組、不動產品檔);用全新 Model + 同兩個 ART 重演同一個情境、同一條判準。
    print('\n-- 紅向 R4／R4c(壞版產品函式重演) ' + '-' * 24)
    import inspect

    def _broken(fn, old, new):
        src = RF.replace_once(inspect.getsource(fn), old, new)
        ns = dict(db.__dict__)
        exec(compile(src, '<%s 壞版>' % fn.__name__, 'exec'), ns)
        return ns[fn.__name__]

    # R4c 壞版:set_model_mp 的 UPDATE 少了 id 限定 → 改 X 的 MP 也改到 Y
    mech, red_rows = None, []
    try:
        bad_set = _broken(db.set_model_mp, "updated_at=datetime('now') WHERE id=?\" % ','.join(sets), vals)",
                          "updated_at=datetime('now') WHERE id=? OR 1=1\" % ','.join(sets), vals)")
        mx = db.create_model('A1TST-RX', display_name='紅向X', user='t', cutting_mp=10, stitching_mp=20, assembly_mp=30)['model_id']
        my = db.create_model('A1TST-RY', display_name='紅向Y', user='t', cutting_mp=15, stitching_mp=25, assembly_mp=35)['model_id']
        db.transfer_arts([{'art': A1['art'], 'header_id': A1['header_id']}], to_model_id=mx, user='t')
        db.transfer_arts([{'art': A2['art'], 'header_id': A2['header_id']}], to_model_id=my, user='t')
        bad_set(mx, cutting_mp=99)
        _r = _mp3(db.get_model_mp_for_art(A2['art']))
        red_rows = [('mp_a2', _r == (15, 25, 35), _r)]
    except RF.RedInvalid as ex:
        mech = str(ex)
    except Exception as ex:
        red_rows = [('中斷', False, repr(ex))]
    v = RF.judge('紅向 R4c:改 M1 的 MP → 已搬走的 ART2(壞版 set_model_mp 無 id 限定)', 'mp_a2',
                 RF.observations(pos_r4c), red_rows, mech)
    VERDICTS.append(v)
    print('  ' + v.line() + '　(正向 %s／壞版 %s)' % (pos_r4c, red_rows))
    check('紅向 R4c → 框架判有效', v.counted, v.state)

    # R4 壞版:update_model 改鞋名時順手把三段 MP 清成 NULL(MP 跟著鞋名走)
    mech, red_rows = None, []
    try:
        bad_upd = _broken(db.update_model,
                          "\"UPDATE model SET model_key=?, display_name=?, updated_at=datetime('now') WHERE id=?\"",
                          "\"UPDATE model SET model_key=?, display_name=?, cutting_mp=NULL, stitching_mp=NULL, "
                          "assembly_mp=NULL, updated_at=datetime('now') WHERE id=?\"")
        mz = db.create_model('A1TST-RZ', display_name='紅向Z', user='t', cutting_mp=10, stitching_mp=20, assembly_mp=30)['model_id']
        db.transfer_arts([{'art': A1['art'], 'header_id': A1['header_id']}], to_model_id=mz, user='t')
        bad_upd(mz, display_name='紅向Z改名')
        _r = _mp3(db.get_model_mp_for_art(A1['art']))
        red_rows = [('mp_a1', _r == (10, 20, 30), _r)]
    except RF.RedInvalid as ex:
        mech = str(ex)
    except Exception as ex:
        red_rows = [('中斷', False, repr(ex))]
    v = RF.judge('紅向 R4:改鞋名後 ART1 的 MP(壞版 update_model 改名清 MP)', 'mp_a1',
                 RF.observations(pos_r4), red_rows, mech)
    VERDICTS.append(v)
    print('  ' + v.line() + '　(正向 %s／壞版 %s)' % (pos_r4, red_rows))
    check('紅向 R4 → 框架判有效', v.counted, v.state)

    return _summary()


def _summary():
    reds = [n for n, ok in R if not ok]
    print('\n' + '=' * 74)
    for n in reds:
        print('  [RED] ' + n)
    print('%d 綠 / %d 紅' % (len(R) - len(reds), len(reds)))
    print('=' * 74)
    print('紅向框架:' + RF.summary(VERDICTS))
    try:
        os.remove(WORK)
    except OSError:
        pass
    return 0 if not reds else 1


if __name__ == '__main__':
    sys.exit(main())
