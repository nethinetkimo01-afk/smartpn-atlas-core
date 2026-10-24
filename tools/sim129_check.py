# -*- coding: utf-8 -*-
r"""往來 034 第三項第 3 點:sim129 站(埠 5300)走到登入頁、確認更新鈕看得到、角色對 —— 不按(真機那一按由 Jim 按)。類 4 重活,經 heavy.py 起。

做法:在 sim129 測試庫建兩個臨時帳號(manager、admin 各一),密碼每次當場隨機產生、只在記憶體(不寫任何檔案);
      must_change_password 設 0(只在 sim 測試庫);瀏覽器各登入一次看 /ie-list 工具列;驗完兩個臨時帳號刪掉(sys_users 那一列)。
判準(規格 129取包 條 6:只有 manager 看得到、按得動;admin 看不到):
  manager:#btn-update 存在、不是 disabled(有新包 = 綠色可按)、滑過提示讀得到;
  admin:#btn-update 節點數 0。
另記 /api/update/status 的 next / current / field_lock 與截圖。結果 json + 截圖寫到 argv[1]。
"""
import json
import os
import secrets
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
SIM = r'D:\smartpn-station-sim129'
DB = os.path.join(SIM, 'flask_backend', 'data', 'atlas.db')
BASE = 'http://127.0.0.1:5300'
USERS = {'manager': 'simchk_mgr', 'admin': 'simchk_adm'}


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    pw = 'Sim-' + secrets.token_urlsafe(18) + '-7q'
    mk = ("import os,sys\nsys.path.insert(0,r'%s')\nimport database as db\n"
          "for u,r in %r:\n    x=db.create_user(u,u,r,os.environ['SIMCHK_PW'])\n    assert x.get('ok'), x\nprint('MK_OK')\n"
          % (os.path.join(SIM, 'flask_backend'), [(v, k) for k, v in USERS.items()]))
    r = subprocess.run([sys.executable, '-c', mk], env=dict(os.environ, ATLAS_DB=DB, SIMCHK_PW=pw, SKIP_SCHEMA_GUARD='1'),
                       capture_output=True, encoding='utf-8', errors='replace', cwd=os.path.join(SIM, 'flask_backend'))
    if 'MK_OK' not in r.stdout:
        print('[X] 臨時帳號建不起來', r.stdout[-400:], r.stderr[-800:])
        return 1
    c = sqlite3.connect(DB)
    c.execute('UPDATE sys_users SET must_change_password=0 WHERE username IN (?,?)', tuple(USERS.values()))
    c.commit()
    c.close()
    res = {'base': BASE, 'roles': {}}
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            for role, u in USERS.items():
                ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
                pg = ctx.new_page()
                pg.goto(BASE + '/login', wait_until='networkidle')
                login_title = pg.title()
                st = pg.evaluate("""async (a)=>{const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},
                                    body:JSON.stringify({username:a[0],password:a[1]})}); return r.status;}""", [u, pw])
                pg.goto(BASE + '/ie-list', wait_until='networkidle')
                pg.wait_for_timeout(4000)
                m = pg.evaluate("""async ()=>{const b=document.getElementById('btn-update');
                    const s=await (await fetch('/api/update/status')).json();
                    return {nodes: document.querySelectorAll('#btn-update').length, disabled: b? b.disabled : null,
                            cls: b? b.className : null, text: b? b.innerText : null,
                            tip: (typeof _upd!=='undefined')? _upd.tip : null, me: (typeof ME!=='undefined' && ME)? ME.role : null,
                            status: s};}""")
                m['login_page_title'] = login_title
                m['login_status'] = st
                shot = os.path.join(out_dir, 'sim129_%s_ie-list.png' % role)
                pg.screenshot(path=shot)
                if m['nodes']:
                    pg.hover('#updwrap')
                    pg.wait_for_timeout(600)
                    pg.screenshot(path=os.path.join(out_dir, 'sim129_%s_更新鈕滑過.png' % role))
                m['shot'] = os.path.basename(shot)
                res['roles'][role] = m
                print(role, json.dumps({k: m[k] for k in ('login_status', 'me', 'nodes', 'disabled', 'cls', 'tip')}, ensure_ascii=False))
                print('  status', json.dumps(m['status'], ensure_ascii=False)[:600])
                ctx.close()
            b.close()
    finally:
        c = sqlite3.connect(DB)
        n = c.execute('DELETE FROM sys_users WHERE username IN (?,?)', tuple(USERS.values())).rowcount
        c.commit()
        left = c.execute('SELECT COUNT(*) FROM sys_users WHERE username IN (?,?)', tuple(USERS.values())).fetchone()[0]
        c.close()
        res['temp_accounts_deleted'] = n
        res['temp_accounts_left'] = left
        print('臨時帳號刪掉 %d 個,剩 %d 個' % (n, left))
    mg, ad = res['roles'].get('manager', {}), res['roles'].get('admin', {})
    res['verdict'] = {'manager_sees_enabled': bool(mg.get('nodes')) and mg.get('disabled') is False,
                      'admin_sees_none': ad.get('nodes') == 0}
    json.dump(res, open(os.path.join(out_dir, 'sim129_更新鈕檢查.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('判定', res['verdict'])
    return 0 if all(res['verdict'].values()) else 1


if __name__ == '__main__':
    sys.exit(main())
