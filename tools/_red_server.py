# -*- coding: utf-8 -*-
"""_red_server.py —— 紅向用的『被弄壞的』服務(只給 tools/verify_model_fill.py 用,測試用,不進任何安裝包路徑):
  mode=nosave   Model 管理改鍵回 ok 但不真的存(證明『改鍵後 Model 欄變值/指派變可用』那幾條會紅)
  mode=noassignedguard  拿掉『已指派的 header 不得因移走 ART 而失去 ART/Model』檢查(證明 test_assigned_art_guard 的 422/畫面那幾條會紅)
  mode=noguard  拿掉 Model 編號撞名檢查 + 拿掉指派前置條件(證明『撞名要擋/沒有 ART 不可指派』那幾條會紅)
用法: python _red_server.py <mode>   (環境變數 ATLAS_DB / ATLAS_PORT 由呼叫端給)"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FB = os.path.normpath(os.path.join(HERE, '..', 'flask_backend'))
os.chdir(FB)
sys.path.insert(0, FB)
import database as db  # noqa: E402

mode = sys.argv[1] if len(sys.argv) > 1 else ''
# 紅向框架(第十六項第 1 件)機制層:先記下原物件,換完逐一斷言真的換掉了;沒換掉 → 不起服務(exit 97),呼叫端紅向判無效
_ORIG = {n: getattr(db, n, None) for n in ('update_model', 'assign_block_for_header', 'assign_block_for_model', 'list_ie_models',
                                            '_assignees_of_header', '_dissolve_group')}
if mode == 'nosave':
    db.update_model = lambda model_id, model_key=None, display_name=None, user='': {'ok': True, 'model_id': model_id, 'model_key': model_key}
elif mode == 'noguard':
    db.assign_block_for_header = lambda *a, **k: None
    db.assign_block_for_model = lambda *a, **k: None

    def _um(model_id, model_key=None, display_name=None, user=''):
        c = db.get_conn()
        try:
            c.execute('UPDATE model SET model_key=? WHERE id=?', (model_key, model_id))
            c.commit()
            return {'ok': True, 'model_id': model_id, 'model_key': model_key}
        finally:
            c.close()
    db.update_model = _um
    _orig_lm = db.list_ie_models

    def _lm(*a, **k):                       # 畫面層的『不可用』也拿掉(列表資料不帶 assign_block)
        r = _orig_lm(*a, **k)
        for b in r.get('models', []):
            b['assign_block'] = None
        for u in r.get('unassigned', []):
            u['assign_block'] = None
        return r
    db.list_ie_models = _lm
elif mode == 'noassignedguard':
    db._assignees_of_header = lambda *a, **k: []
elif mode == 'baddissolve':        # 工單 20261013 紅向③:壞的拆群——解除合併時順手把成員各道的實際人數清掉(原值丟了)
    _od = db._dissolve_group

    def _bad(conn, gid):
        g = conn.execute('SELECT model_id, stage_id, segment, zone, seqs FROM model_ie_process_group WHERE id=?', (gid,)).fetchone()
        for sq in db._parse_group_seqs(g[4]):
            conn.execute('DELETE FROM model_ie_row_actual WHERE row_id IN (SELECT id FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=? AND seq=?)', (g[0], g[1], g[2], g[3], sq))
        return _od(conn, gid)
    db._dissolve_group = _bad
elif mode == 'nosubmitguard':        # A-1 紅向:拿掉『已指派』檢查(model 路與 header 路)
    import app as _app
    _app._require_model_assigned = lambda *a, **k: None
    _app._require_header_assigned = lambda *a, **k: None
else:
    raise SystemExit('mode 必須是 nosave、noguard、noassignedguard、nosubmitguard 或 baddissolve')
_NEED = {'nosave': ['update_model'], 'noguard': ['assign_block_for_header', 'assign_block_for_model', 'update_model', 'list_ie_models'],
         'noassignedguard': ['_assignees_of_header'], 'baddissolve': ['_dissolve_group']}.get(mode, [])
_bad = [n for n in _NEED if getattr(db, n, None) is _ORIG[n]]
if mode == 'nosubmitguard':
    _bad += [n for n in ('_require_model_assigned', '_require_header_assigned') if getattr(_app, n).__name__ != '<lambda>']
if _bad:
    sys.stderr.write('RedInvalid:破壞沒下成功,沒被換掉:%s\n' % _bad)
    raise SystemExit(97)
runpy.run_path(os.path.join(FB, 'serve.py'), run_name='__main__')
