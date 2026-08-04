# -*- coding: utf-8 -*-
r"""Q-A 第 6 項 開工前探針：把三條「未修項」的**現況**用命令輸出釘死（只讀不改）。

反臆測律：交接單說有病，我不憑帳面接受；說沒病，我也不憑掃描宣告。
本檔只做「現況取樣」，不修任何東西。

  ①  unassign 端點是否真的可達（交接單說「不可達」）
  ②  editor 能不能存進「沒有分派給自己」的 Model（交接單說能 ＝ 權限破洞）
  ③  list_ie_models 的段【理論人數】與 get_model_ie_sheet 的 seg_theory 是否對得起來
"""
import io
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'qa6probe_%d.db' % os.getpid())
EOLR = 60

# 裁斷機第 1 道：本體走刀數公式 3600÷cph÷lay×qty÷il = 3600÷300÷4×12÷1 = 36 秒
D1 = dict(interlock_cut=1, layers_per_cut=4, qty_per_pair=12, cut_per_hour=300,
          post_marking_std=120.0, post_heat_std=60.0)
EXP_IE_SEC = 36.0 + 120.0 + 60.0            # 216 秒（F-047：post 欄群必進小計）
EXP_THEORY = EXP_IE_SEC / (3600.0 / EOLR)   # 3.6 人


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def wait_health(base, t=30):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def call(base, path, method='GET', body=None, cookie=None):
    """回 (status, body_text)；4xx/5xx 不丟例外，因為狀態碼本身就是證據。"""
    h = {'Content-Type': 'application/json'}
    if cookie:
        h['Cookie'] = cookie
    data = _j.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(base + path, method=method, headers=h, data=data)
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, f.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')


def login(base, u, p):
    rq = urllib.request.Request(base + '/api/login', method='POST',
                                headers={'Content-Type': 'application/json'},
                                data=_j.dumps({'username': u, 'password': p}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK)
    import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', 'probe2026')
    db.create_user('ed1', '甲編輯', 'data_entry', 'probe2026')
    db.create_user('ed2', '乙編輯', 'data_entry', 'probe2026')
    cc = sqlite3.connect(WORK)
    ids = {r[0]: r[1] for r in cc.execute('SELECT username,id FROM sys_users')}
    cc.close()
    # MINE：分派給 ed1；OTHER：誰都不分派
    mine = db.create_model('QA6-MINE', 'QA6-SHOE-A', 'mgr')['model_id']
    db.add_art_to_model(mine, 'QA6-ART-MINE', eolr=EOLR, user='mgr')
    other = db.create_model('QA6-OTHER', 'QA6-SHOE-B', 'mgr')['model_id']
    db.add_art_to_model(other, 'QA6-ART-OTHER', eolr=EOLR, user='mgr')
    db.assign_model_to_user(mine, ids['ed1'], user='mgr')
    return db, mine, other, ids


def main():
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    db, MINE, OTHER, IDS = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('Q-A 第 6 項 開工前探針（只讀不改）　port %d　MINE=%d OTHER=%d' % (port, MINE, OTHER))
    print('=' * 96)
    try:
        print('[前置] 隔離 serve.py 起得來：%s' % wait_health(base))
        mgr = login(base, 'mgr', 'probe2026')
        ed1 = login(base, 'ed1', 'probe2026')

        # ───────── ① unassign 端點可達性 ─────────
        print('\n── ① unassign 端點（交接單記「反斜線 → 不可達」）──')
        hid = db.get_assigned_header_ids(IDS['ed1'])[0]
        st, bd = call(base, '/api/ie/%d/unassign' % hid, 'POST',
                      {'user_id': IDS['ed1']}, mgr)
        print('  POST /api/ie/%d/unassign  → HTTP %s  %s' % (hid, st, bd.strip()[:120]))
        left = db.get_assigned_header_ids(IDS['ed1'])
        print('  解除後 ed1 的分派 header：%r（原本 [%d]）' % (left, hid))
        st404, _ = call(base, '/api/ie/%d/unassign_NOPE' % hid, 'POST', {}, mgr)
        print('  對照組 不存在的路徑 → HTTP %s（證明 404 這台真的會回 404）' % st404)
        # 還原分派，後面 ② 要用
        db.set_ie_assignment(hid, IDS['ed1'])

        # ───────── ② editor 對「未分派給自己」的 Model 能不能寫 ─────────
        print('\n── ② editor 存「沒分派給我」的 Model（F-032：只能編輯派給自己的）──')
        for tag, mid in (('MINE（有分派給 ed1）', MINE), ('OTHER（沒分派給任何人）', OTHER)):
            st, bd = call(base, '/api/model/%d/ie_row' % mid, 'PUT',
                          dict(eolr=EOLR, segment='cutting', zone='裁斷機', seq=1,
                               part_name='探針', **D1), ed1)
            cc = sqlite3.connect(WORK)
            row = cc.execute('SELECT part_name,post_marking_std FROM model_ie_process '
                             'WHERE model_id=? AND eolr=? AND zone=? AND seq=1',
                             (mid, EOLR, '裁斷機')).fetchone()
            cc.close()
            print('  ed1 PUT ie_row → %s : HTTP %s ; DB 實得 %r' % (tag, st, row))

        # ───────── ③ 兩條路徑的理論人數對不對得起來 ─────────
        print('\n── ③ list_ie_models 段【理論人數】 vs get_model_ie_sheet seg_theory ──')
        sheet = db.get_model_ie_sheet(MINE, EOLR, 'cutting')
        print('  get_model_ie_sheet : seg_theory=%r  seg_ie_sec=%r'
              % (sheet.get('seg_theory'), sheet.get('seg_ie_sec')))
        print('  期望（F-047 口徑）  : seg_theory=%r  seg_ie_sec=%r' % (EXP_THEORY, EXP_IE_SEC))
        lst = db.list_ie_models()
        blk = [b for b in lst['models'] if b['model_id'] == MINE][0]
        r60 = [r for r in blk['rows'] if r['eolr'] == EOLR][0]
        print('  list_ie_models     : theory[cutting]=%r  actual[cutting]=%r  顯示格=%r'
              % (r60['theory'].get('cutting'), r60['actual'].get('cutting'), r60.get('cutting')))
        a, b = sheet.get('seg_theory'), r60['theory'].get('cutting')
        print('  ★兩條路徑一致？ %s（sheet=%r / list=%r）'
              % ('是' if (a is not None and b is not None and abs(a - b) < 1e-9) else '**否**', a, b))
        # 把 SELECT 撈了哪些欄印出來，證明 post_*_std 根本沒進來
        cc = sqlite3.connect(WORK)
        cols = [r[1] for r in cc.execute('PRAGMA table_info(model_ie_process)')]
        cc.close()
        print('  model_ie_process 裡的 post 標時欄：%s'
              % [c for c in cols if c.endswith('_std')])
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())
