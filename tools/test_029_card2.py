# -*- coding: utf-8 -*-
"""往來 029 第二項 · 編制表流程卡 2 判準(`get_bianzhi_flow_state`)驗收 + 紅向。

沙盒:station.db 線上複本(sqlite backup API)放 DC\\9_待刪\\029_card2\\;只改複本。
  5140 實得核准鎖定的 ART = 0、ds04_orders = 0 ⇒ 兩種月份狀態都在複本裡自己造:
  把兩個有 ART 的 header 各一個 ie_stage 設 is_approved=1、清空 ds04_orders 與 lean_eolr_settings,再插訂單。
RE-1 訂單的 ART 全有核准鎖定版、lean_eolr_settings 一列都沒有 ⇒ 卡 2 = locked(舊判準會紅)
RE-2 再加一筆 ART 沒有核准鎖定版的訂單 ⇒ 卡 2 ≠ locked,且卡 3 到不了(照 bianche.html reachableMax 同一判法:
     第一個 status 不在 locked / error / ready 的卡之後都被擋,畫面顯示「需先完成第 2 步…」)
RE-0 沒有任何訂單 ⇒ 卡 2 ≠ locked(不靠空集合變綠)
紅向 RC2-1:程式複本把卡 2 換回舊判準(數 LEAN × EOLR)⇒ RE-1 必翻紅
用法:python tools/test_029_card2.py
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOX = r'D:\smartpn-datacenter\DC\9_待刪\029_card2'
STATION = r'D:\smartpn-station\station.db'
NEW = "        s2 = st(bool(sched_arts) and not missing_ie, bool(sched_arts) and 0 < n_sched_ok < len(sched_arts))"
OLD = "        s2 = st(n_eolr >= n_leans and n_leans > 0, 0 < n_eolr < n_leans)"

PROBE = r'''
import json, sys
sys.path.insert(0, %(fb)r)
import database as db
r = db.get_bianzhi_flow_state('2026-06')
print('JSON' + json.dumps(r, ensure_ascii=False))
'''


def make_db(path, scenario):
    if os.path.exists(path):
        os.remove(path)
    src = sqlite3.connect(STATION)
    dst = sqlite3.connect(path)
    src.backup(dst)
    src.close()
    c = dst
    hs = c.execute('SELECT oa.header_id, MIN(oa.art) FROM ob_articles oa JOIN ie_stage s ON s.header_id=oa.header_id '
                   "WHERE oa.art IS NOT NULL AND oa.art<>'' GROUP BY oa.header_id ORDER BY oa.header_id LIMIT 2").fetchall()
    assert len(hs) == 2, hs
    arts = []
    for hid, art in hs:
        sid = c.execute('SELECT MIN(id) FROM ie_stage WHERE header_id=?', (hid,)).fetchone()[0]
        c.execute('UPDATE ie_stage SET is_approved=1 WHERE id=?', (sid,))
        arts.append(art)
    c.execute('DELETE FROM ds04_orders')
    c.execute('DELETE FROM lean_eolr_settings')
    if scenario in ('RE-1', 'RE-2'):
        for i, a in enumerate(arts):
            c.execute("INSERT INTO ds04_orders (dept, lean, model_name, art, order_no, qty, is_deleted, created_at) VALUES ('X', ?, 'M', ?, ?, 10, 0, '2026-10-24')",
                      ('LEAN-%d' % (i + 1), a, 'O-029-%d' % i))
    if scenario == 'RE-2':
        c.execute("INSERT INTO ds04_orders (dept, lean, model_name, art, order_no, qty, is_deleted, created_at) "
                  "VALUES ('X', 'LEAN-3', 'M', 'ZZ029-NOLOCK', 'O-029-9', 10, 0, '2026-10-24')")
    c.commit()
    pre = {'locked_arts': [r[0] for r in c.execute(
               'SELECT DISTINCT oa.art FROM ob_articles oa JOIN ie_stage s ON s.header_id=oa.header_id AND COALESCE(s.is_approved,0)=1')],
           'orders': c.execute('SELECT COUNT(*) FROM ds04_orders').fetchone()[0],
           'lean_eolr_settings': c.execute('SELECT COUNT(*) FROM lean_eolr_settings').fetchone()[0], 'arts': arts}
    c.close()
    return pre


def probe(fb, dbp):
    r = subprocess.run([sys.executable, '-c', PROBE % {'fb': fb}], capture_output=True, encoding='utf-8', errors='replace',
                       env=dict(os.environ, ATLAS_DB=dbp, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8'), cwd=fb)
    line = [ln for ln in r.stdout.splitlines() if ln.startswith('JSON')]
    assert line, (r.stdout[-800:], r.stderr[-1500:])
    return json.loads(line[-1][4:])


def reach(steps):
    """bianche.html reachableMax 同一判法。"""
    for s in steps:
        if s['status'] not in ('locked', 'error', 'ready'):
            return s['id']
    return len(steps)


def run(fb):
    res = []
    for sc in ('RE-0', 'RE-1', 'RE-2'):
        dbp = os.path.join(BOX, 'sbx_%s.db' % sc)
        pre = make_db(dbp, sc)
        r = probe(fb, dbp)
        st = {s['id']: s for s in r['steps']}
        s2 = st[2]
        if sc == 'RE-0':
            ok = pre['orders'] == 0 and s2['status'] != 'locked'
        elif sc == 'RE-1':
            ok = (pre['lean_eolr_settings'] == 0 and set(pre['arts']) <= set(pre['locked_arts']) and pre['orders'] == 2
                  and s2['status'] == 'locked')
        else:
            ok = (pre['orders'] == 3 and 'ZZ029-NOLOCK' not in pre['locked_arts'] and s2['status'] != 'locked'
                  and reach(r['steps']) <= 2)
        res.append((sc, ok, '前提 %s;卡2 %s「%s」;卡3 可到 = %s' % (
            {k: (v if k != 'locked_arts' else len(v)) for k, v in pre.items()}, s2['status'], s2['detail'], reach(r['steps']) >= 3)))
    return res


def main():
    os.makedirs(BOX, exist_ok=True)
    fb = os.path.join(ROOT, 'flask_backend')
    src = open(os.path.join(fb, 'database.py'), encoding='utf-8').read()
    assert src.count(NEW) == 1, '新判準那一行找不到'
    base = run(fb)
    for fid, ok, got in base:
        print(('✓' if ok else '✗'), fid, got)
    red_root = os.path.join(BOX, 'code_RC2-1')
    shutil.rmtree(red_root, ignore_errors=True)
    shutil.copytree(fb, red_root, ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backup_target.json'))
    os.makedirs(os.path.join(red_root, 'data'), exist_ok=True)
    open(os.path.join(red_root, 'database.py'), 'w', encoding='utf-8').write(src.replace(NEW, OLD))
    red = dict((f, ok) for f, ok, _ in run(red_root))
    flipped = [f for f in ('RE-0', 'RE-1', 'RE-2') if not red[f]]
    rok = flipped == ['RE-1']
    print('%s 紅向 RC2-1 換回舊判準(數 LEAN × EOLR)⇒ 應翻紅 [RE-1];實際翻紅 %s' % ('✓' if rok else '✗', flipped))
    shutil.rmtree(red_root, ignore_errors=True)
    for f in os.listdir(BOX):
        if f.startswith('sbx_'):
            os.remove(os.path.join(BOX, f))
    return 0 if all(ok for _, ok, _ in base) and rok else 1


if __name__ == '__main__':
    sys.exit(main())
