# -*- coding: utf-8 -*-
"""往來 038 第二項驗收:`POST / DELETE /api/model/<id>/lock` 停用回 410;manager 走審核核准,鎖定版照樣產生得出來(兩道都要)。

沙盒 = station.db 線上複本 + 另一埠(lc_acceptance.Srv,沙盒內自建角色帳號);5140 本體不動。前提只在複本造:
  把 lc_editor 指派到一個「有版本的 Model」的 header(ie_assignments 一列)。
  K1 直打:manager POST → 410、DELETE → 410;兩次前後該 Model 的鎖定狀態(GET)與 model_ie_stage_approved 筆數不變。
  K2 GET 照舊 200(畫面靠它判唯讀)。
  K3 正規路:editor 送審 → manager 核准(若回 need_lock_confirm 就帶 confirm 再核一次)→ GET 鎖定 = True、model_ie_stage_approved +1。
紅向(程式複本,原始碼不動):RK-1 把 410 那一段拿掉 ⇒ K1 必須翻紅(POST 又鎖得上)。
用法:python tools/acc_038_lock410.py --out <結果.json>
"""
import argparse
import json
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
BOX = r'D:\smartpn-datacenter\DC\9_待刪\acc038_box'
RES = []


def rec(fid, ok, got, phase):
    RES.append({'id': fid, 'ok': bool(ok), 'got': got, 'phase': phase})
    print('%s %s %s' % ('✓' if ok else '✗', fid, str(got)[:400]), flush=True)
    return bool(ok)


def prep(db):
    """挑一個有版本、有 ART header 的 Model,把 lc_editor 指派到它的 header。回 (model_id, eolr, stage_id)。"""
    c = sqlite3.connect(db)
    row = c.execute("SELECT s.model_id, s.id FROM model_ie_stage s JOIN ob_articles a ON a.model_id=s.model_id "
                    "WHERE TRIM(COALESCE(a.art,''))<>'' GROUP BY s.model_id ORDER BY s.model_id LIMIT 1").fetchone()
    mid, sid = row
    hid = c.execute('SELECT header_id FROM ob_articles WHERE model_id=? ORDER BY id LIMIT 1', (mid,)).fetchone()[0]
    eolr = c.execute('SELECT eolr FROM ob_header WHERE id=?', (hid,)).fetchone()
    eolr = (eolr[0] if eolr and eolr[0] else 120)
    eolr = 120 if eolr >= 120 else 60
    uid = c.execute("SELECT id FROM sys_users WHERE username='lc_editor'").fetchone()[0]
    c.execute('INSERT INTO ie_assignments (header_id, user_id, assigned_at) VALUES (?,?,datetime("now"))', (hid, uid))
    c.commit()
    c.close()
    return mid, eolr, sid


def napproved(db, mid):
    c = sqlite3.connect(db)
    n = c.execute('SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', (mid,)).fetchone()[0]
    c.close()
    return n


def run(root, port, phase):
    import lc_acceptance as LA
    tmp = tempfile.mkdtemp(prefix='a38_', dir=BOX)
    srv = LA.Srv(root, port, tmp)
    out = {}
    try:
        mid, eolr, sid = prep(srv.db)
        mg, ed = LA.Client(srv, 'manager'), LA.Client(srv, 'editor')
        st0, g0 = mg.call('GET', '/api/model/%d/lock' % mid)
        n0 = napproved(srv.db, mid)
        sp, jp = mg.call('POST', '/api/model/%d/lock' % mid, {'eolr': eolr, 'stage_id': sid})
        sd, jd = mg.call('DELETE', '/api/model/%d/lock' % mid, {'eolr': eolr})
        st1, g1 = mg.call('GET', '/api/model/%d/lock' % mid)
        n1 = napproved(srv.db, mid)
        out['K1'] = rec('K1 直打 POST / DELETE 回 410、庫與鎖定狀態不變', sp == 410 and sd == 410 and n0 == n1 and
                        (g0 or {}).get('locked') == (g1 or {}).get('locked'),
                        'POST %s %s / DELETE %s / 核准表 %d→%d / locked %s→%s' % (sp, jp, sd, n0, n1, (g0 or {}).get('locked'), (g1 or {}).get('locked')), phase)
        out['K2'] = rec('K2 GET 照舊 200', st0 == 200 and st1 == 200, '%s / %s' % (st0, st1), phase)
        ss, js = ed.call('POST', '/api/model/%d/review/submit' % mid, {'eolr': eolr, 'stage_id': sid})
        c = sqlite3.connect(srv.db)
        rid = c.execute("SELECT MAX(id) FROM ie_review WHERE status='pending'").fetchone()[0]
        c.close()
        sa, ja = mg.call('POST', '/api/ie/review/%s/approve' % rid, {})
        if isinstance(ja, dict) and ja.get('need_lock_confirm'):
            sa, ja = mg.call('POST', '/api/ie/review/%s/approve' % rid, {'confirm': True})
        st2, g2 = mg.call('GET', '/api/model/%d/lock' % mid)
        n2 = napproved(srv.db, mid)
        out['K3'] = rec('K3 審核核准仍產生鎖定版', ss == 200 and rid and sa == 200 and (ja or {}).get('ok') and n2 == n1 + 1 and (g2 or {}).get('locked') is True,
                        '送審 %s %s / review %s / 核准 %s %s / 核准表 %d→%d / locked %s' % (ss, str(js)[:120], rid, sa, str(ja)[:160], n1, n2, (g2 or {}).get('locked')), phase)
    finally:
        srv.stop()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(BOX, exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    import c9_acceptance as C9
    base = run(ROOT, 5881, '正向')
    tmp = tempfile.mkdtemp(prefix='a38r_', dir=BOX)
    start = "    return jsonify({'ok': False, 'code': 'GONE',\n"
    src = open(os.path.join(ROOT, 'flask_backend', 'app.py'), encoding='utf-8').read()
    i = src.index(start)
    j = src.index("}), 410\n", i) + len("}), 410\n")
    red_root = C9.code_copy(tmp, 'RK1', [('flask_backend/app.py', src[i:j], '')])
    red = run(red_root, 5882, '紅向 RK-1')
    flipped = base.get('K1') and not red.get('K1')
    rec('RK-1 拿掉 410 ⇒ K1 翻紅', flipped, 'K1 正向 %s / 紅向 %s;紅向其他 %s' % (base.get('K1'), red.get('K1'), {k: v for k, v in red.items() if k != 'K1'}), '紅向')
    pos = [x for x in RES if x['phase'] in ('正向', '紅向')]
    res = {'pass': sum(x['ok'] for x in pos), 'total': len(pos), 'results': RES}
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('正向 + 紅向 %d / %d 過' % (res['pass'], res['total']))
    return 0 if res['pass'] == res['total'] else 1


if __name__ == '__main__':
    sys.exit(main())
