# -*- coding: utf-8 -*-
"""往來 045 第一項:field_lock 分支拿掉(規格 2-05 129取包 條 6:只有 manager 看得到、按得動;editor、viewer、admin 看不到,直打 API 回 403)。

正向(在沙盒複本上跑,沙盒建在 DC\\9_待刪\\,跑完刪掉;不碰 5140 / 129 / port 5000):
  F1  manager 直打 POST /api/update/apply ⇒ 不是 403(update_key.apply 換成假的,不真的更新)
  F2  admin / data_entry(editor)/ read_only(viewer)/ agent 直打 POST /api/update/apply ⇒ 一律 403
  F3  GET /api/update/status:manager 200、其餘 403
  F4  設定檔寫 field_lock=true(舊安裝包出廠值)⇒ 讀到也忽略:manager 仍不是 403、admin 仍 403、settings() 沒有 field_lock 鍵
  F5  前端 ie_list.html initUpdateKey 第一行只讓 manager 建節點 ⇒ admin 節點 0(靜態讀原文)
  F6  合起來「有沒有任何角色按得到」:後端 apply 不 403 且前端會建節點的角色 = [manager]
  F7  build_install_pack.copy_app 出廠不再寫 field_lock(真跑那一段:沙盒 update_settings.json 帶 true 進去 ⇒ 出來沒有這個鍵)

紅向(tools/redframe.py,破壞下在沙盒複本的產品碼上,同一支判準重跑):
  RF-7  _require_updater 把 field_lock 分支加回來並設 true ⇒ F1 / F6 必須翻紅(「沒人能按」要被驗出來)
  RF-8  manager 被擋(role 判準改錯)⇒ F1 必須翻紅
  RF-9  admin 被放行 ⇒ F2 必須翻紅
密碼:臨時帳號的密碼當場用 secrets 產生、只在記憶體,不寫任何檔(往來 043 第四項)。
"""
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import redframe as RF  # noqa: E402

SANDBOX_ROOT = r'D:\smartpn-datacenter\DC\9_待刪'
ROLES = ['manager', 'admin', 'data_entry', 'read_only', 'agent']

CHILD = r'''
import os, sys, json, sqlite3, secrets
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.environ['T045_FB'])
os.environ['SKIP_SCHEMA_GUARD'] = '1'
import database as db
import update_key, update_common
from app import app
update_key.apply = lambda *a, **k: {'ok': True, 'stub': 'T045'}
db.init_db()
app.secret_key = app.secret_key or 't045'
out = {}
for role in json.loads(os.environ['T045_ROLES']):
    u = 't045_' + role
    db.create_user(u, u, role, secrets.token_urlsafe(16) + '-Aa1')
    uid = sqlite3.connect(db.DB_PATH).execute('SELECT id FROM sys_users WHERE username=?', (u,)).fetchone()[0]
    cl = app.test_client()
    with cl.session_transaction() as s:
        s['user_id'] = uid
    ra = cl.post('/api/update/apply', json={})
    rs = cl.get('/api/update/status')
    out[role] = {'apply': ra.status_code, 'status': rs.status_code}
out['_settings_has_field_lock'] = 'field_lock' in update_common.settings()
print('T045=' + json.dumps(out))
'''


def mk_sandbox(tag):
    d = os.path.join(SANDBOX_ROOT, '045_fl_%s_%s' % (time.strftime('%Y%m%dT%H%M%S'), tag))
    fb = os.path.join(d, 'flask_backend')
    os.makedirs(os.path.join(fb, 'data'))
    src = os.path.join(HERE, 'flask_backend')
    for n in os.listdir(src):
        p = os.path.join(src, n)
        if os.path.isfile(p) and n.endswith(('.py', '.sql', '.json')):
            shutil.copy2(p, os.path.join(fb, n))
    return d, fb


def run_child(fb, field_lock_true=False):
    if field_lock_true:
        sp = os.path.join(fb, 'update_settings.json')
        cfg = json.load(open(sp, encoding='utf-8-sig'))
        cfg['field_lock'] = True
        json.dump(cfg, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", T045_FB=fb, T045_ROLES=json.dumps(ROLES), ATLAS_DB=os.path.join(fb, 'data', 't045.db'))
    r = subprocess.run([sys.executable, "-c", CHILD], cwd=HERE, env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=300)
    for ln in r.stdout.splitlines():
        if ln.startswith('T045='):
            return json.loads(ln[5:])
    raise RuntimeError('子行程沒有結果:' + r.stdout[-600:] + r.stderr[-1500:])


def front_roles_with_node():
    """ie_list.html initUpdateKey 第一行 ⇒ 會建 #btn-update 節點的角色。"""
    t = open(os.path.join(HERE, 'ie_list.html'), encoding='utf-8').read()
    m = re.search(r"async function initUpdateKey\(\)\{\s*\n\s*(if\(!ME \|\| ME\.role!=='(\w+)'\) return;)", t)
    if not m:
        return None
    return [m.group(2)]


def judge(res, front):
    """res = 子行程結果 ⇒ [(fid, ok, got)]"""
    rows = []
    mgr = res['manager']
    others = {r: res[r] for r in ROLES if r != 'manager'}
    rows.append(('F1', mgr['apply'] != 403 and mgr['apply'] == 200, mgr['apply']))
    rows.append(('F2', all(v['apply'] == 403 for v in others.values()), {r: v['apply'] for r, v in others.items()}))
    rows.append(('F3', mgr['status'] == 200 and all(v['status'] == 403 for v in others.values()),
                 {r: res[r]['status'] for r in ROLES}))
    rows.append(('F5', front == ['manager'], front))
    can = [r for r in ROLES if res[r]['apply'] != 403 and front and r in front]
    rows.append(('F6', can == ['manager'], can))
    return rows


def f7_pack():
    """真跑 build_install_pack.copy_app 裡處理 update_settings.json 那一段(抽原文那幾行執行,不跑整支出包)。"""
    t = open(os.path.join(HERE, 'tools', 'build_install_pack.py'), encoding='utf-8').read()
    m = re.search(r"\n(    _us = os\.path\.join\(dst, 'flask_backend', 'update_settings\.json'\)\n(?:        .*\n|    if .*\n)+)", t)
    if not m:
        return False, '找不到那一段'
    code = '\n'.join(l[4:] for l in m.group(1).splitlines())
    d = os.path.join(SANDBOX_ROOT, '045_fl_%s_pack' % time.strftime('%Y%m%dT%H%M%S'))
    os.makedirs(os.path.join(d, 'flask_backend'))
    sp = os.path.join(d, 'flask_backend', 'update_settings.json')
    json.dump({'total_s': 900, 'field_lock': True}, open(sp, 'w', encoding='utf-8'))
    try:
        exec(code, {'os': os, 'json': json, 'dst': d})
        after = json.load(open(sp, encoding='utf-8-sig'))
        return ('field_lock' not in after and after.get('total_s') == 900), after
    finally:
        shutil.rmtree(d, ignore_errors=True)


_ANCHOR = ("    if not u or u['role'] != 'manager':\n"
           "        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'}), 403")
_TAIL = "\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'}), 403"
REDS = [
    ('RF-7', 'F6', _ANCHOR,
     "    _lock = True  # RF-7:field_lock 分支加回來並設 true\n    if not u or u['role'] not in (('admin',) if _lock else ('manager',)):" + _TAIL),
    ('RF-8', 'F1', _ANCHOR, "    if not u or u['role'] != 'manager_x':" + _TAIL),
    ('RF-9', 'F2', _ANCHOR, "    if not u or u['role'] not in ('manager', 'admin'):" + _TAIL),
]


def main():
    made = []
    ok_all = True
    try:
        front = front_roles_with_node()
        d, fb = mk_sandbox('pos'); made.append(d)
        pos = run_child(fb)
        rows = judge(pos, front)
        d4, fb4 = mk_sandbox('lock'); made.append(d4)
        lk = run_child(fb4, field_lock_true=True)
        rows.append(('F4', lk['manager']['apply'] == 200 and lk['admin']['apply'] == 403 and lk['_settings_has_field_lock'] is False
                     and pos['_settings_has_field_lock'] is False,
                     {'manager': lk['manager']['apply'], 'admin': lk['admin']['apply'], 'settings 有鍵': lk['_settings_has_field_lock']}))
        f7ok, f7got = f7_pack()
        rows.append(('F7', f7ok, f7got))
        print('== 正向 ==')
        for fid, ok, got in rows:
            print('[%s] %s  %s' % ('PASS' if ok else 'FAIL', fid, json.dumps(got, ensure_ascii=False)))
            ok_all &= ok
        base = RF.observations(rows)
        verdicts = []
        print('== 紅向 ==')
        for name, target, old, new in REDS:
            dr, fbr = mk_sandbox(name); made.append(dr)
            ap = os.path.join(fbr, 'app.py')
            mech = None
            try:
                t = open(ap, encoding='utf-8').read()
                open(ap, 'w', encoding='utf-8').write(RF.replace_once(t, old, new))
                rr = judge(run_child(fbr), front)
            except RF.RedInvalid as e:
                mech, rr = str(e), []
            v = RF.judge(name, target, base, rr, mech_error=mech)
            verdicts.append(v)
            print(v.line())
            print('     觀測:', json.dumps({fid: [ok, got] for fid, ok, got in rr if fid in (target, 'F1', 'F5')}, ensure_ascii=False))
        s = RF.summary(verdicts)
        print('紅向彙總:', s)
        red_ok = all(v.state == RF.VALID for v in verdicts)
        print('結果:正向 %d/%d,紅向有效 %d/%d' % (sum(1 for r in rows if r[1]), len(rows),
                                                 sum(1 for v in verdicts if v.state == RF.VALID), len(verdicts)))
        return 0 if (ok_all and red_ok) else 1
    finally:
        # Drive 同步程式會短暫抓住剛建的空資料夾(實得:當下 PermissionError 13,約一分鐘後刪得掉)⇒ 最多重試 120 秒
        for _ in range(60):
            for d in made:
                shutil.rmtree(d, ignore_errors=True)
            if not any(os.path.exists(d) for d in made):
                break
            time.sleep(2)
        left = [n for n in os.listdir(SANDBOX_ROOT) if n.startswith('045_fl_')]
        print('沙盒收尾:殘留 %d 個' % len(left))


if __name__ == '__main__':
    sys.exit(main())
