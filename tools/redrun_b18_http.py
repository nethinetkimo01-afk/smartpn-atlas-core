# -*- coding: utf-8 -*-
"""第 18 批第 180 條 §9-4(第七幕邊界與異常)HTTP 探針:沙盒站(acc_032_recheck_b04_probe.start)+ 庫複本 + 沙盒帳號。
  7-2 必填未填送審:editor 在分派給他的 Model 加一道填一半的裁斷機列 → 送審 → 擋了沒、訊息指名哪一格、ie_review pending 前後
  7-3 錯誤輸入:同一道 PUT ie_row 的 layers_per_cut 依序填 負數 / 文字 / 全形數字 / 超長字串 → HTTP、訊息、那一道庫裡的值前後
  7-8 另一 session 鎖定後 editor 存檔:manager 審核通過(鎖定)那一版 → editor 對那一版 PUT ie_row → HTTP、那一道庫裡的值前後
用法:python tools\\redrun_b18_http.py [變體 ...](變體 = 樹複本一處替換,見 VARIANTS)
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b04_probe as B4P   # noqa: E402
import redrun_b18_probe as PR             # noqa: E402

HBOX = os.path.join(r'D:\smartpn-station\沙盒', 'redrun', 'b18', 'http')
PORT = 5419
EOLR = 120
def _direct(cond):
    """PUT ie_row 在 cond 成立時繞過驗證 / 鎖定,直接寫進沙盒庫並回 200(破壞:系統把它存進去了)。"""
    return [(PR.APPPY, None,
             "\n\n@app.before_request\ndef _b18_direct():\n"
             "    if request.method == 'PUT' and request.path.endswith('/ie_row'):\n"
             "        d = request.get_json(silent=True) or {}\n"
             "        v = d.get('layers_per_cut')\n"
             "        if %s:\n"
             "            c = db.get_conn()\n"
             "            c.execute('UPDATE model_ie_process SET layers_per_cut=? WHERE model_id=? AND stage_id=? AND segment=? AND zone=? AND seq=? AND eolr=?',"
             " (v, int(request.path.split('/')[3]), d.get('stage_id'), d.get('segment'), d.get('zone'), d.get('seq'), d.get('eolr')))\n"
             "            c.commit()\n            c.close()\n"
             "            return jsonify({'ok': True}), 200\n" % cond)]


VARIANTS = {'base': [],
            'v180_neg': _direct("isinstance(v, (int, float)) and v < 0"),
            'v180_lock': _direct("isinstance(v, (int, float)) and v >= 0 and d.get('stage_id') != None and int(d.get('seq') or 0) == 1"),
            'v180_stack': [(PR.APPPY, None, "\n\n@app.before_request\ndef _b18_stack():\n"
                                            "    if request.method == 'PUT' and request.path.endswith('/ie_row') and (request.get_json(silent=True) or {}).get('layers_per_cut') == 'abc':\n"
                                            "        return jsonify({'ok': False, 'error': 'Traceback (most recent call last):\\n  File \"database.py\", line 1\\nValueError: could not convert string to float'}), 500\n")]}
BADS = [('負數', -3), ('文字', 'abc'), ('全形數字', '１２'), ('超長字串', 'x' * 5000)]


def go(vbox, t):
    B4P.BOX = vbox
    B4P.tree = lambda: t
    LA, srv, root = B4P.start(PORT)
    db, q = srv.db, B4P.q
    out = {'head': B4P.head(), 'tree': root}
    try:
        cs = B4P.cands(db, 3)
        M, M8 = cs[0], cs[1]
        uid = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = B4P.api(LA, srv, 'manager'), B4P.api(LA, srv, 'editor')
        for m in (M, M8):
            cm.call('POST', '/api/model/%d/assign' % m['mid'], {'user_id': uid})
        mx = q(db, "SELECT MAX(seq) m FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' AND zone='裁斷機'", M['mid'], M['sid'])[0]['m'] or 0
        seq = mx + 1
        base = {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': seq, 'stage_id': M['sid']}
        put0 = ce.call('PUT', '/api/model/%d/ie_row' % M['mid'], dict(base, part_name='B18填一半', layers_per_cut=2))
        row = lambda: q(db, "SELECT part_name, layers_per_cut, qty_per_pair, cut_per_hour FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' AND zone='裁斷機' AND seq=?", M['mid'], M['sid'], seq)
        pend = lambda m: q(db, "SELECT COUNT(*) n FROM ie_review WHERE model_stage_id=? AND status='pending'", m['sid'])[0]['n']
        r73 = []
        for k, v in BADS:
            b0 = row()
            st, j = ce.call('PUT', '/api/model/%d/ie_row' % M['mid'], dict(base, layers_per_cut=v))
            r73.append({'輸入': k, 'http': st, 'error': (j or {}).get('error'), 'ok': (j or {}).get('ok'), '前': b0, '後': row()})
        out['7-3'] = {'前置 PUT': put0[0], '各輸入': r73}
        p0 = pend(M)
        st, j = ce.call('POST', '/api/model/%d/review/submit' % M['mid'], {'stage_id': M['sid'], 'eolr': EOLR})
        out['7-2'] = {'送審 http': st, 'ok': (j or {}).get('ok'), 'error': (j or {}).get('error'), 'missing': (j or {}).get('missing'),
                      'incomplete': (j or {}).get('incomplete'), 'pending 前→後': [p0, pend(M)], '那一道': row()}
        rid = B4P.approve(cm, ce, M8['mid'], M8['sid'], db, uid)
        lk = q(db, 'SELECT id, is_approved FROM model_ie_stage WHERE id=?', M8['sid'])
        r8 = q(db, "SELECT seq, part_name, layers_per_cut FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' AND zone='裁斷機' ORDER BY seq LIMIT 1", M8['mid'], M8['sid'])
        res8 = None
        if r8:
            b = {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': r8[0]['seq'], 'stage_id': M8['sid'], 'layers_per_cut': (r8[0]['layers_per_cut'] or 1) + 7}
            st, j = ce.call('PUT', '/api/model/%d/ie_row' % M8['mid'], b)
            res8 = {'http': st, 'error': (j or {}).get('error'), '前': r8[0],
                    '後': q(db, "SELECT seq, part_name, layers_per_cut FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' AND zone='裁斷機' AND seq=?", M8['mid'], M8['sid'], r8[0]['seq'])}
        out['7-8'] = {'審核通過 review_id': rid, '那一版 model_ie_stage': lk, 'editor 對鎖定版存檔': res8}
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:400])
        out['錯 堆疊'] = traceback.format_exc()[-1200:]
    finally:
        srv.stop()
    PR.save(vbox, 'b18_http.json', out)
    return 0 if '錯' not in out else 1


def main():
    vs = sys.argv[1:] or list(VARIANTS)
    s0 = PR.sha(PR.LIVE)
    for v in vs:
        vbox = os.path.join(HBOX, v)
        if os.path.isdir(vbox):
            PR.rmtree(vbox)
        os.makedirs(vbox)
        PR.VARIANTS[v] = VARIANTS[v]
        PR.PBOX = HBOX
        t, made = PR.make_tree(PR.base_tree(), v)
        PR.save(vbox, 'variant.json', {'變體': v, '樹': t, '造上去': made})
        print(v, 'rc', go(vbox, t), flush=True)
    s1 = PR.sha(PR.LIVE)
    print('5140 station.db 開場 %s / 收尾 %s(相同 = 沒動到真庫:%s)' % (s0[:16], s1[:16], s0 == s1))
    return 0 if s0 == s1 else 1


if __name__ == '__main__':
    sys.exit(main())
