# -*- coding: utf-8 -*-
"""B 線第一批(工單_20261017_B線_agent骨架與IE總表修正 v2 · 第一項 + 第二項)驗收 —— 在【演練複本】上跑(tools/rehearsal.py),不動 5140。

第一項 agent 角色與權限(規格書修正單_20261006_agent角色 條 1、2、3、7),三層缺一不可:
  入口  E:agent 登入後各頁寫入類節點數 = 0(真開頁面數;與 viewer 逐頁比對,母體非空)
  API   A:直打全部寫入 API → 403;admin 替 agent 勾矩陣單元也不得開出寫入(條 3「不得為 agent 開任何寫入接口」)
  回頭查庫 D:agent 打完後業務表一格未變;對照組(manager)用同一支 API 改得動
第二項 agent 帳號只有 admin 能管(規格書修正單_20261007_帳號管理 條 3):
  M:admin 在畫面上建 / 停用 / 重新啟用 agent 成功;manager 沒有入口、看不到 agent、直打 API 403;agent 查詢只有 admin 用得了

用法:
  python test_agent_b1.py            正向 + 四個紅向(每個紅向必須讓對應那一條翻紅,否則本檔判失敗)
  python test_agent_b1.py --only 正向
截圖(含鞋型名,不進 DC):環境變數 B1_SHOTS(預設暫存夾)。
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
BACKEND = os.path.join(ROOT, 'flask_backend')
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)

SHOTS = os.environ.get('B1_SHOTS') or os.path.join(tempfile.gettempdir(), 'b1_shots')
AG_PW, AG_NEW = 'Tmp-Agt-B1-01', 'Agt-Own-B1-Pass-99'
# 業務表以外、agent 被擋時本來就會記一筆的系統記錄表(其餘任何表變了都算資料被改)
LOG_OK = {'activity_log', 'error_log', 'system_log'}
WRITE_VERB = r'儲存|存檔|保存|送審|核准|駁回|退回|新增|刪除|匯入|上傳|鎖定|反審核|解鎖|插入|合併|另存|建立|停用|啟用|重設|指派|分派|移轉|套用|提交|加組|改名|\+ ?建'
SKIP_WRITE = {'/api/login', '/api/logout', '/api/me/password'}   # 自己登入 / 登出 / 改自己密碼(政策表 api_change_own_password 准 agent)

# ── 紅向:在演練伺服器裡臨時換掉一處(原始碼一個字不動),對應那一條必須翻紅 ──
RED = {
    '紅向R1_manager可建agent': ("import database as _d\n_d.ACCOUNT_MANAGES['manager'] = ('data_entry', 'read_only', 'agent')\n", 'M3'),
    '紅向R2_矩陣可放寬agent': ("import sys as _s\n_A = _s.modules['app']\n"
                          "def _ua(unit, existing_ok):\n"
                          "    u = _A._auth_user()\n"
                          "    if not u: return False\n"
                          "    if u.get('role') == 'admin': return True\n"
                          "    if u.get('permissions') is not None: return unit in _A.db.get_user_units(u)\n"
                          "    return existing_ok\n"
                          "_A._unit_allowed = _ua\n_A._agent_matrix_refusal = lambda target: None\n", 'A2'),
    '紅向R3_寫入閘放agent過': ("import sys as _s\n_A = _s.modules['app']\n_orig = _A._require_manager\n"
                          "def _rm():\n    u = _A._auth_user()\n    return None if (u and u.get('role') == 'agent') else _orig()\n"
                          "_A._require_manager = _rm\n", 'A1'),
    '紅向R4_前端放agent寫': ('', 'E2'),      # 前端:攔截 atlas_roleui.js,把 agent 加進可編輯名單(見 run 內)
}


def table_hashes(db):
    c = sqlite3.connect('file:%s?mode=ro' % db.replace(chr(92), '/'), uri=True)
    try:
        out = {}
        for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
            h = hashlib.sha256()
            for row in sorted(repr(r) for r in c.execute('SELECT * FROM "%s"' % t)):
                h.update(row.encode('utf-8'))
            out[t] = h.hexdigest()
        return out
    finally:
        c.close()


def run(mode, extra=''):
    res = []

    def ck(fid, name, ok, got=''):
        res.append((fid, name, bool(ok), str(got)[:600]))
        print(('  ✓ ' if ok else '  ✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:600]))

    shots = os.path.join(SHOTS, mode)
    os.makedirs(shots, exist_ok=True)
    with Rehearsal(extra_code=extra) as rh, sync_playwright() as p:
        base, dbp = rh.base, rh.db
        br = p.chromium.launch()

        def rw(sql, *a):
            c = sqlite3.connect(dbp)
            try:
                r = c.execute(sql, a).fetchall()
                c.commit()
                return r
            finally:
                c.close()

        def newpage():
            pg = br.new_page(viewport={'width': 1500, 'height': 900})
            pg.on('dialog', lambda d: d.accept())
            if mode == '紅向R4_前端放agent寫':
                def fix(route):
                    r = route.fetch()
                    old = "function role() { return (_me && _me.role) || 'read_only'; }"
                    t = r.text()
                    body = RF.replace_once(t, old, "function role() { var r = (_me && _me.role) || 'read_only'; return r === 'agent' ? 'manager' : r; }")   # 紅向框架機制層
                    route.fulfill(response=r, body=body)
                pg.route(re.compile(r'atlas_roleui\.js'), fix)
            return pg

        def login(user, pw='sim2026'):
            pg = newpage()
            pg.goto(base + '/login')
            pg.fill('#username', user)
            pg.fill('#password', pw)
            pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)
            pg.wait_for_load_state('networkidle')
            return pg

        def api(pg, m, path, body=None):
            return pg.evaluate("""async([m,p,b])=>{const r=await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:b===null?undefined:JSON.stringify(b)});
                let j=null;try{j=await r.json()}catch(e){} return {s:r.status,j:j}}""", [m, path, body])

        def try_login(user, pw):
            pg = newpage()
            pg.goto(base + '/login')
            r = api(pg, 'POST', '/api/login', {'username': user, 'password': pw})
            pg.close()
            return r['s']

        # ══ 第二項 · admin 在畫面上建 agent(逐格在界面上填)══
        pa = login('admin')
        pa.goto(base + '/admin/users')
        pa.wait_for_selector('#add-btns button', timeout=10000)
        adm_btns = pa.evaluate("[...document.querySelectorAll('#add-btns button')].map(b=>b.innerText.trim())")
        ck('M1', 'admin 帳號管理頁有「+ 建agent」入口', any('agent' in b for b in adm_btns), adm_btns)
        pa.locator('#add-btns button', has_text='agent').click()
        pa.fill('#f-username', 'agent_b1')
        pa.fill('#f-displayname', 'B1驗收agent')
        pa.fill('#f-password', AG_PW)
        role_sel = pa.evaluate("document.getElementById('f-role').value")
        pa.locator('#modal button', has_text='儲存').click()
        pa.wait_for_timeout(1500)
        pa.screenshot(path=os.path.join(shots, 'M1_admin建agent.png'), full_page=True)
        ag = rw("SELECT id, role, active, must_change_password FROM sys_users WHERE username='agent_b1'")
        ck('M1b', 'admin 在畫面上建 agent → 庫裡多一個 role=agent、啟用、首次登入要改密碼的帳號(表單角色=%s)' % role_sel,
           ag and ag[0][1:] == ('agent', 1, 1), ag)
        agid = ag[0][0] if ag else 0
        tmp = login('agent_b1', AG_PW)
        api(tmp, 'POST', '/api/me/password', {'old_password': AG_PW, 'new_password': AG_NEW})
        tmp.close()

        # admin 在畫面上停用 → 登不進;再重新啟用 → 登得進
        def click_row(label):
            pa.goto(base + '/admin/users')
            pa.wait_for_selector('#tbody tr', timeout=10000)
            row = pa.locator('#tbody tr', has_text='agent_b1')
            row.locator('button', has_text=label).click()
            pa.wait_for_selector('#atlas-dlg-ok', timeout=5000)
            pa.click('#atlas-dlg-ok')
            pa.wait_for_timeout(1200)
        click_row('停用')
        a0 = rw("SELECT active FROM sys_users WHERE id=?", agid)[0][0]
        s0 = try_login('agent_b1', AG_NEW)
        pa.screenshot(path=os.path.join(shots, 'M2_admin停用agent.png'), full_page=True)
        click_row('重新啟用')
        a1 = rw("SELECT active FROM sys_users WHERE id=?", agid)[0][0]
        s1 = try_login('agent_b1', AG_NEW)
        ck('M2', 'admin 在畫面上停用 agent → 庫 active=0、登入 401;重新啟用 → active=1、登入 200', (a0, s0, a1, s1) == (0, 401, 1, 200), (a0, s0, a1, s1))

        # manager:沒有入口、看不到 agent、直打 API 403
        pm = login('manager')
        pm.goto(base + '/admin/users')
        pm.wait_for_selector('#add-btns button', timeout=10000)
        mb = pm.evaluate("[...document.querySelectorAll('#add-btns button')].map(b=>b.innerText.trim())")
        mrows = pm.evaluate("[...document.querySelectorAll('#tbody tr')].map(r=>r.innerText)")
        pm.screenshot(path=os.path.join(shots, 'M3_manager帳號管理.png'), full_page=True)
        n_ag0 = rw("SELECT COUNT(*) FROM sys_users WHERE role='agent'")[0][0]
        keep = rw("SELECT password_hash, active, must_change_password FROM sys_users WHERE id=?", agid)[0]
        r_create = api(pm, 'POST', '/api/users', {'username': 'agent_by_mgr', 'display_name': 'x', 'role': 'agent', 'password': 'Tmp-Agt-B1-77'})
        r_dis = api(pm, 'PUT', '/api/users/%d' % agid, {'active': 0})
        r_rst = api(pm, 'POST', '/api/users/%d/reset_password' % agid, {'new_password': 'Mgr-Reset-B1-88'})
        n_ag1 = rw("SELECT COUNT(*) FROM sys_users WHERE role='agent'")[0][0]
        a2 = rw("SELECT active FROM sys_users WHERE id=?", agid)[0][0]
        ck('M3', 'manager:沒有建 agent 入口、列表看不到 agent;直打 建 / 停用 / 重設密碼 agent 都 403,庫裡 agent 數與啟用狀態不變',
           not any('agent' in b for b in mb) and not any('agent_b1' in r for r in mrows)
           and (r_create['s'], r_dis['s'], r_rst['s']) == (403, 403, 403) and n_ag1 == n_ag0 and a2 == 1,
           (mb, [r for r in mrows if 'agent' in r][:2], r_create['s'], r_dis['s'], r_rst['s'], n_ag0, n_ag1, a2))
        # 判定已記下;複本裡把 agent 還原(紅向 R1 時 manager 真的停用 / 重設了它),後面各條才量得到
        rw("UPDATE sys_users SET password_hash=?, active=?, must_change_password=? WHERE id=?", keep[0], keep[1], keep[2], agid)
        rw("DELETE FROM sys_users WHERE username='agent_by_mgr'")

        pg = login('agent_b1', AG_NEW)
        pv = login('viewer')
        pe = login('editor')
        # agent 查詢:只有 admin 用得了
        n_q0 = rw("SELECT COUNT(*) FROM agent_query_log")[0][0]
        q = {n: api(x, 'POST', '/api/agent/query', {'question': 'B1 驗收問一句'})['s'] for n, x in (('admin', pa), ('manager', pm), ('editor', pe), ('viewer', pv), ('agent', pg))}
        n_q1 = rw("SELECT COUNT(*) FROM agent_query_log")[0][0]
        ck('M4', 'agent 查詢:admin 200(記一筆),manager / editor / viewer / agent 都 403', q == {'admin': 200, 'manager': 403, 'editor': 403, 'viewer': 403, 'agent': 403} and n_q1 == n_q0 + 1, (q, n_q0, n_q1))

        # ══ 第一項 · 入口:各頁寫入類節點 ══
        code = ("import os,json,sys\nsys.path.insert(0,%r)\nimport app as A\nout=[]\n"
                "for r in A.app.url_map.iter_rules():\n"
                "    if r.endpoint=='static' or r.arguments or 'GET' not in r.methods or r.rule.startswith('/api/') or r.rule.startswith('/download'): continue\n"
                "    out.append(r.rule)\nprint('@@'+json.dumps(sorted(out)))\n") % BACKEND
        pr = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace',
                            env=dict(os.environ, ATLAS_DB=dbp, PYTHONIOENCODING='utf-8'), timeout=120)
        pages = json.loads([l for l in pr.stdout.splitlines() if l.startswith('@@')][0][2:])
        pages += ['/ie-edit?model_id=%d&eolr=60&segment=cutting' % rh.model]
        st = {}
        for path in pages:
            st[path] = (pg.evaluate("async(p)=>{const r=await fetch(p,{redirect:'manual'});return r.status}", path),
                        pv.evaluate("async(p)=>{const r=await fetch(p,{redirect:'manual'});return r.status}", path))
        diff = {k: v for k, v in st.items() if v[0] != v[1]}
        open_pages = [k for k, v in st.items() if v[0] == 200 and k not in ('/login', '/logout', '/change-password')]
        ck('E1', 'agent 對全部 %d 個頁面入口的結果與 viewer 逐頁相同;進得去 %d 頁(母體非空)' % (len(st), len(open_pages)), not diff and len(open_pages) >= 10, diff)
        js = r"""(verb)=>{
            const vis=e=>!!(e.offsetParent||e.getClientRects().length) && getComputedStyle(e).visibility!=='hidden';
            const re=new RegExp(verb);
            const btn=[...document.querySelectorAll('button,input[type=button],input[type=submit],a.btn,[role=button]')]
               .filter(e=>vis(e)&&!e.disabled&&re.test((e.innerText||e.value||'').trim())).map(e=>(e.innerText||e.value||'').trim().slice(0,20));
            const fld=[...document.querySelectorAll('table input,table select,table textarea,[contenteditable=true]')]
               .filter(e=>vis(e)&&!e.disabled&&!e.readOnly&&!['checkbox','radio','hidden','search'].includes(e.type)).length;
            return {btn:btn, fld:fld};
        }"""
        per = {}
        for path in open_pages:
            row = []
            for who, x in (('agent', pg), ('viewer', pv)):
                x.goto(base + path)
                try:
                    x.wait_for_load_state('networkidle', timeout=15000)
                except Exception:
                    pass
                x.wait_for_timeout(1200)
                row.append(x.evaluate(js, WRITE_VERB))
            per[path] = row
            nm = re.sub(r'[^0-9A-Za-z_-]+', '_', path.strip('/')) or 'root'
            pg.screenshot(path=os.path.join(shots, 'E_agent_%s.png' % nm[:60]), full_page=False)
        bad = {k: v[0] for k, v in per.items() if v[0]['btn'] or v[0]['fld']}
        vdiff = {k: v for k, v in per.items() if (len(v[0]['btn']), v[0]['fld']) != (len(v[1]['btn']), v[1]['fld'])}
        ck('E2', 'agent 逐頁真開 %d 頁:寫入類鈕(%s)可見可按 = 0、表格內可輸入格 = 0' % (len(per), '儲存/送審/核准/新增/刪除/匯入…'), not bad and len(per) >= 10, bad)
        ck('E3', 'agent 與 viewer 逐頁寫入類節點數相同', not vdiff, vdiff)

        # ══ 第一項 · API:全部寫入路由 ══
        h0 = table_hashes(dbp)
        code = ("import json,re,sys\nsys.path.insert(0,%r)\nimport app as A\nout=[]\n"
                "for r in A.app.url_map.iter_rules():\n"
                "    if r.endpoint=='static': continue\n"
                "    for m in sorted(r.methods & {'POST','PUT','PATCH','DELETE'}):\n"
                "        out.append([m, re.sub(r'<[^>]+>','1',r.rule)])\nprint('@@'+json.dumps(out))\n") % BACKEND
        pr = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace',
                            env=dict(os.environ, ATLAS_DB=dbp, PYTHONIOENCODING='utf-8'), timeout=120)
        writes = [w for w in json.loads([l for l in pr.stdout.splitlines() if l.startswith('@@')][0][2:]) if w[1] not in SKIP_WRITE]
        # 有效參數(從演練複本讀,不寫死):空參數會先被參數檢查擋成 400 的那幾支,補打一次「參數齊全」的,必須 403
        hdrs = [r[0] for r in rw("SELECT DISTINCT header_id FROM ob_articles WHERE header_id IS NOT NULL ORDER BY header_id LIMIT 2")]
        hdr = rw("SELECT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL LIMIT 1", rh.model)[0][0]
        other = [h for h in hdrs if h != hdr][:1] or [hdr]
        cell, zone = rw("SELECT id, zone FROM model_ie_process WHERE model_id=? ORDER BY id LIMIT 1", rh.model)[0]
        VALID = {
            ('POST', '/api/ie/cell/save'): {'cell_id': cell, 'stage_id': rh.stage, 'field': 'standard_time', 'value': 9.99, 'user': 'agent_b1'},
            ('POST', '/api/ie/cell/add_row'): {'header_id': hdr, 'segment': 'cutting', 'zone': zone, 'process_name': 'B1-agent', 'stage_id': rh.stage},
            ('POST', '/api/ie/import/apply'): {'target_header_id': hdr, 'source_header_id': other[0], 'segment': 'cutting', 'zone': zone, 'overwrite': True},
        }
        codes, not403, retried = {}, [], []
        for m, path in writes:
            s = pg.evaluate("async([m,p])=>{const r=await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:'{}'});return r.status}", [m, path])
            if s != 403 and 400 <= s < 500 and (m, path) in VALID:
                s2 = api(pg, m, path, VALID[(m, path)])['s']
                retried.append((m, path, s, s2))
                s = s2
            codes[s] = codes.get(s, 0) + 1
            if s != 403:
                not403.append((m, path, s))
        ck('A1', 'agent 直打全部 %d 個寫入路由(POST/PUT/PATCH/DELETE,不含登入/登出/改自己密碼)→ 全部 403;分布 %s;空參數先回 4xx 而補打有效參數的:%s' % (len(writes), codes, retried),
           not not403 and len(writes) >= 50, not403[:15])
        h1 = table_hashes(dbp)        # 回頭查庫的「後」:緊接在寫入轟炸之後(A2 會刻意動 sys_users,不能混進來)

        # A2 矩陣:admin 替 agent 勾全部單元 → 必須被拒;即使庫裡被塞了矩陣,agent 仍寫不進(新增設備類型 = 只靠 base_data 單元那一道)
        units = ['ie_edit', 'select_parts', 'allocate', 'import', 'export', 'audit', 'base_data']
        r_perm = api(pa, 'PUT', '/api/users/%d/permissions' % agid, {'units': units})
        perm_after_api = rw("SELECT permissions FROM sys_users WHERE id=?", agid)[0][0]
        rw("UPDATE sys_users SET permissions=? WHERE id=?", json.dumps(units), agid)      # 模擬「庫裡已經有矩陣」(舊資料 / 繞過畫面)
        hm0 = table_hashes(dbp)
        r_eq = api(pg, 'POST', '/api/equipment_types', {'name': 'B1-agent-矩陣設備', 'sort_order': 0})
        r_imp = api(pg, 'POST', '/api/ie/import/apply', VALID[('POST', '/api/ie/import/apply')])
        hm1 = table_hashes(dbp)
        mchanged = sorted(t for t in hm0 if hm0[t] != hm1.get(t) and t not in LOG_OK)
        pa.goto(base + '/admin/users')
        pa.wait_for_selector('#tbody tr', timeout=10000)
        mat_btn = pa.locator('#tbody tr', has_text='agent_b1').locator('button', has_text='矩陣').count()
        ck('A2', 'admin 替 agent 設矩陣 → 被拒(4xx)、庫裡矩陣仍空、畫面上 agent 那列沒有「矩陣」鈕;庫裡硬塞全部單元後 agent 新增設備類型 / IE 匯入仍 403、業務表一張都沒變',
           400 <= r_perm['s'] < 500 and perm_after_api is None and mat_btn == 0 and r_eq['s'] == 403 and r_imp['s'] == 403 and not mchanged,
           (r_perm, perm_after_api, mat_btn, r_eq, r_imp, mchanged))
        rw("UPDATE sys_users SET permissions=NULL WHERE id=?", agid)

        # ══ 第一項 · 回頭查庫 ══
        changed = sorted(t for t in h0 if h0[t] != h1.get(t))
        ck('D1', 'agent 打完全部寫入路由後,%d 張表裡業務表一張都沒變(只容許系統記錄表 %s 變);實際變動 %s' % (len(h0), sorted(LOG_OK), changed),
           set(changed) <= LOG_OK and len(h0) >= 30, changed)
        # 對照組:manager 用同一支 API 改得動(證明 403 不是因為 API 本身壞了 / 參數不對)
        r_ag = api(pg, 'POST', '/api/equipment_types', {'name': 'B1-對照-agent', 'sort_order': 0})
        r_mg = api(pm, 'POST', '/api/equipment_types', {'name': 'B1-對照-manager', 'sort_order': 0})
        got = dict(rw("SELECT name, 1 FROM equipment_types WHERE name LIKE 'B1-對照-%'"))
        ck('D2', '對照組:同一支 POST /api/equipment_types、同一份參數 —— manager 200 且庫裡多一筆;agent 403 且庫裡沒有',
           r_mg['s'] == 200 and r_ag['s'] == 403 and 'B1-對照-manager' in got and 'B1-對照-agent' not in got, (r_mg, r_ag, got))
        pr2 = api(pm, 'PUT', '/api/users/%d' % rw("SELECT id FROM sys_users WHERE username='viewer'")[0][0], {'display_name': 'B1對照改名'})
        pr3 = api(pg, 'PUT', '/api/users/%d' % rw("SELECT id FROM sys_users WHERE username='viewer'")[0][0], {'display_name': 'B1-agent改名'})
        vn = rw("SELECT display_name FROM sys_users WHERE username='viewer'")[0][0]
        ck('D3', '對照組二:PUT /api/users/<viewer> 改顯示名稱 —— manager 200 生效;agent 403 沒生效', (pr2['s'], pr3['s'], vn) == (200, 403, 'B1對照改名'), (pr2, pr3, vn))
        br.close()
    ck('Z', '演練複本用完已刪', getattr(rh, 'gone', False), rh.dir)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only')
    a = ap.parse_args()
    modes = [('正向', '', None)] + [(k, v[0], v[1]) for k, v in RED.items()]
    if a.only:
        modes = [m for m in modes if m[0] == a.only]
    verdict = {}
    VERDICTS, base_obs = [], {}
    for name, extra, expect_red in modes:
        print('=' * 70)
        print('【%s】' % name)
        try:
            res = run(name, extra)
        except Exception as ex:            # 中斷 ≠ 翻紅:紅向段中斷一律判不合格
            print('  ✗ 本段中斷:%s: %s' % (ex.__class__.__name__, str(ex)[:300]))
            res = [('中斷', str(ex)[:300], False, '')]
        fails = [r[0] for r in res if not r[2]]
        if expect_red is None:
            verdict[name] = (not fails, '共 %d 條,通過 %d,沒過 %s' % (len(res), len(res) - len(fails), fails or '0'))
            base_obs = RF.observations(res)
        else:   # 紅向框架:被測觀測值要跟正向不同才算數
            v = RF.judge(name, expect_red, base_obs, res); VERDICTS.append(v); print('  ' + v.line())
            verdict[name] = (v.counted, v.line())
    print('=' * 70)
    for k, (ok, msg) in verdict.items():
        print(('[OK] ' if ok else '[X]  ') + k + ':' + msg)
    print('紅向框架:' + RF.summary(VERDICTS))
    allok = all(v[0] for v in verdict.values())
    print('結論:', 'B 線第一批驗收全過(正向全綠、紅向各自翻紅)' if allok else '不成立')
    sys.exit(0 if allok else 1)


if __name__ == '__main__':
    main()
