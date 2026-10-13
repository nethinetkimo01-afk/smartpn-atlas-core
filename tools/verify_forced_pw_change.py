# -*- coding: utf-8 -*-
"""verify_forced_pw_change.py — 129 上線:遷移帳號「帳號=密碼、首次登入強制改密碼」真瀏覽器補驗(Jim 2026-10-13 07:45)

★做法(全在隔離複本,不碰 5140、不碰 129):
  複製『待搬庫』快照(就是要搬上 129 的那一份庫)→ 臨時埠起服務 → 依 Jim 的決定刪掉 tongcai/dianno/dacu
  → 剩下的帳號(庫裡讀,不寫死名單)逐個用真瀏覽器走:
    1 用「帳號=密碼」登入 → 一定被帶到改密碼頁
    2 強制期間:直接開 /app 被帶回改密碼頁;打資料 API 回 403 並指名要先改密碼
    3 改密碼頁:空的目前密碼/兩次不同/太短/等於帳號/新舊相同 ⇒ 都擋(庫裡 must_change 仍 1、舊密碼仍能登入)
    4 改成合格新密碼 ⇒ 進系統;庫裡 must_change=0;舊密碼(=帳號)登不進(401);新密碼登得進且不再被帶去改密碼頁
  對照組:改完密碼的同一帳號再登入,不應被帶去改密碼頁(證明「被帶去」不是頁面一律轉址)。
  帳號清單、角色從庫讀;角色另與 規格書修正單_20261009 條四 的對應比對。
用法:python tools/verify_forced_pw_change.py [快照路徑]   (結束碼 0 = 全過)
"""
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BACKEND = os.path.join(REPO, 'flask_backend')
DEFAULT_SNAP = r'D:\smartpn-datacenter\DC\5_產出\更新包\SmartPN_Install_129\待搬庫_20261012_Model空\5140庫快照_Model欄匯空值_20261012.db'
DROP = ('tongcai', 'dianno', 'dacu')              # Jim 2026-10-13 07:45:只刪這三個
# 規格書修正單_20261009_舊系統遷移範圍與帳號 條四:舊角色 → 新系統角色(庫裡 viewer = read_only、editor = data_entry)
ROLE_SPEC = {'admin': ['jim'], 'manager': ['ie5'],
             'data_entry': ['editor01', 'ie2', 'ie4', 'ie7', 'ie8', 'ie9', 'ie10', 'ie13'],
             'read_only': ['cam.le', 'me/david.quan']}

passed = failed = 0


def ck(name, ok, detail=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
    print('  [%s] %s%s' % ('綠' if ok else '紅', name, '' if ok else '  <- ' + str(detail)[:200]))


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main():
    snap = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SNAP
    tmp = tempfile.mkdtemp(prefix='fpc_')
    db = os.path.join(tmp, 'x.db')
    s = sqlite3.connect('file:' + snap.replace('\\', '/') + '?mode=ro', uri=True)
    t = sqlite3.connect(db)
    s.backup(t)
    t.commit()
    s.close()
    # 依 Jim 的決定:只刪三個(在複本上做)
    for u in DROP:
        t.execute('DELETE FROM sys_users WHERE username=?', (u,))
    if os.environ.get('VFPC_RED') == '1':      # 紅向自證:把強制旗標拿掉 ⇒ 第 1、2、3 類斷言必須變紅(結束碼 1)
        t.execute('UPDATE sys_users SET must_change_password=0')
    t.commit()
    users = t.execute('SELECT id,username,role,must_change_password,active,locked FROM sys_users ORDER BY id').fetchall()
    t.close()
    print('快照:%s\n複本刪 %s 後帳號 %d 個' % (snap, '/'.join(DROP), len(users)))
    ck('刪三個之後剩 12 個遷移帳號', len(users) == 12, len(users))
    ck('12 個全部是「首次登入須改密碼」旗標(must_change=1)、啟用、未鎖', all(u[3] == 1 and u[4] == 1 and u[5] == 0 for u in users), users)
    # 角色對應核對(庫 vs 規格)
    got = {}
    for _id, un, role, *_ in users:
        got.setdefault(role, []).append(un.split('(')[0])
    ck('角色對應與規格書修正單條四完全相同(角色 → 帳號集合)', {k: sorted(v) for k, v in got.items()} == {k: sorted(v) for k, v in ROLE_SPEC.items()}, got)

    port = free_port()
    env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=BACKEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = 'http://127.0.0.1:%d' % port
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(base + '/api/health', timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        from playwright.sync_api import sync_playwright

        def q(sql, *a):
            c = sqlite3.connect(db)
            try:
                return c.execute(sql, a).fetchall()
            finally:
                c.close()

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            for i, (uid, un, role, *_r) in enumerate(users):
                new_pw = 'Newpw-2026-%02d' % (i + 1)
                tag = '%s(%s)' % (un.split('(')[0], role)
                ctx = br.new_context(viewport={'width': 1280, 'height': 800})
                pg = ctx.new_page()
                pg.goto(base + '/login')
                pg.fill('#username', un)
                pg.fill('#password', un)             # 帳號 = 密碼
                pg.click('#btnLogin')
                try:
                    pg.wait_for_url('**/change-password', timeout=8000)
                except Exception:
                    pass
                ck('%s 1 用「帳號=密碼」登入 → 被帶到改密碼頁' % tag, pg.url.endswith('/change-password'), pg.url)
                pg.goto(base + '/app')
                pg.wait_for_load_state('load')
                ck('%s 2a 強制期間直接開 /app → 被帶回改密碼頁' % tag, pg.url.endswith('/change-password'), pg.url)
                r = pg.evaluate("fetch('/api/ie_model_list').then(async r=>({s:r.status,j:await r.json()}))")
                ck('%s 2b 強制期間打資料 API → 403 並指名要先改密碼' % tag, r['s'] == 403 and r['j'].get('must_change_password') is True, r)
                bad = [('', 'Newpw-2026-xx', 'Newpw-2026-xx', '目前密碼空白'),
                       (un, 'Newpw-2026-xx', 'Newpw-2026-yy', '兩次新密碼不同'),
                       (un, 'abc123', 'abc123', '太短'),
                       (un, un, un, '新舊相同')]
                if len(un) >= 8:
                    bad.append((un, un, un, '等於帳號'))      # 帳號 ≥8 字才測得到『等於帳號』這條;短帳號被『太短』先擋(已在上面測)
                nbad = 0
                for old, a, b, why in bad:
                    pg.fill('#old', old)
                    pg.fill('#new1', a)
                    pg.fill('#new2', b)
                    pg.click('#btn')
                    pg.wait_for_timeout(500)
                    msg = pg.inner_text('#msg')
                    still = q('SELECT must_change_password FROM sys_users WHERE id=?', uid)[0][0] == 1
                    if msg.strip() and 'err' in (pg.get_attribute('#msg', 'class') or '') and still and pg.url.endswith('/change-password'):
                        nbad += 1
                    else:
                        print('    未擋住:%s msg=%r url=%s' % (why, msg, pg.url))
                ck('%s 3 不合格輸入(空目前密碼/兩次不同/太短/新舊相同%s)全被擋(庫裡 must_change 仍 1、仍停在改密碼頁)' % (tag, '/等於帳號' if len(un) >= 8 else ''), nbad == len(bad), '%d/%d' % (nbad, len(bad)))
                ok_old = pg.evaluate("fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:%r,password:%r})}).then(r=>r.status)" % (un, un))
                ck('%s 3b 擋掉之後舊密碼(=帳號)仍能登入(沒有被誤改)' % tag, ok_old == 200, ok_old)
                pg.fill('#old', un)
                pg.fill('#new1', new_pw)
                pg.fill('#new2', new_pw)
                pg.click('#btn')
                try:
                    pg.wait_for_url('**/app**', timeout=8000)
                except Exception:
                    pass
                ck('%s 4a 改成合格新密碼 → 進系統(/app)' % tag, '/app' in pg.url and 'change-password' not in pg.url, pg.url)
                ck('%s 4b 庫裡 must_change=0' % tag, q('SELECT must_change_password FROM sys_users WHERE id=?', uid)[0][0] == 0)
                r2 = pg.evaluate("fetch('/api/ie_model_list').then(r=>r.status)")
                ck('%s 4c 改完後資料 API 可用(200)' % tag, r2 == 200, r2)
                ctx.close()
                # 舊密碼與新密碼(新 context = 乾淨登入)
                ctx2 = br.new_context()
                pg2 = ctx2.new_page()
                pg2.goto(base + '/login')
                st_old = pg2.evaluate("fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:%r,password:%r})}).then(r=>r.status)" % (un, un))
                ck('%s 4d 舊密碼(=帳號)改完後登不進(401)' % tag, st_old == 401, st_old)
                pg2.fill('#username', un)
                pg2.fill('#password', new_pw)
                pg2.click('#btnLogin')
                try:
                    pg2.wait_for_url('**/app**', timeout=8000)
                except Exception:
                    pass
                ck('%s 對照組:新密碼登入不再被帶去改密碼頁' % tag, '/app' in pg2.url and 'change-password' not in pg2.url, pg2.url)
                ctx2.close()
            br.close()
        # 刪三個不影響:三帳號在複本確實不在
        ck('tongcai/dianno/dacu 不在複本裡', q('SELECT count(*) FROM sys_users WHERE username IN (?,?,?)', *DROP)[0][0] == 0)
    finally:
        try:
            p.terminate()
            p.wait(timeout=10)
        except Exception:
            p.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    print('\n合計 綠 %d 紅 %d' % (passed, failed))
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
