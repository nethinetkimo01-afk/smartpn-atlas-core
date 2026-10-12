# -*- coding: utf-8 -*-
"""agent 角色六步自驗(規格書修正單_20261006_agent角色 條 1~7)。在【演練複本】上跑(tools/rehearsal.py),不動 5140。
 ① agent 登入:所有頁面進得去(與 viewer 逐頁同一個結果)
 ② 全部改不動:沒有任何送審/核准/儲存/新增鈕,可輸入格 0
 ③ 不開任何寫入接口:全部 POST/PUT/DELETE 路由逐條打,沒有任何一條成功
 ④ 「來源」欄:審核記錄顯示來源;人寫帳號名、agent 寫 agent(資料與審核記錄兩邊)
 ⑤ agent 查詢記錄:admin 問一次 → 記一筆(何時/誰觸發/問什麼/讀了哪些資料/回答摘要);admin、manager 看得到,其他角色 403
 ⑥ 只有 admin 能建、能用 agent:manager 建 agent → 403;manager 用 agent 查詢 → 403
截圖:D:\\smartpn-datacenter\\DC\\5_產出\\更新包\\agent角色_自驗\\
"""
import json
import os
import re
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BACKEND = os.path.normpath(os.path.join(HERE, '..', 'flask_backend'))
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402

OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\agent角色_自驗'
os.makedirs(OUT, exist_ok=True)
RES = []
AG_PW, AG_NEW = 'Tmp-Agt-6006', 'Agt-Own-Pass-99'


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:400]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:400]))


def main():
    with Rehearsal() as rh, sync_playwright() as p:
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

        def login(user, pw='sim2026'):
            pg = br.new_page(viewport={'width': 1500, 'height': 900})
            pg.on('dialog', lambda d: d.accept())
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

        def shot(pg, n):
            pg.screenshot(path=os.path.join(OUT, n + '.png'), full_page=True)
        pa = login('admin')
        # 準備:admin 建 agent(⑥ 的正面),agent 首次登入改密碼
        r = api(pa, 'POST', '/api/users', {'username': 'agent_a', 'display_name': '查詢用agent', 'role': 'agent', 'password': AG_PW})
        ck('s6a', 'admin 建 agent 成功', r['s'] == 200, r)
        tmp = login('agent_a', AG_PW)
        api(tmp, 'POST', '/api/me/password', {'old_password': AG_PW, 'new_password': AG_NEW})
        tmp.close()
        pg = login('agent_a', AG_NEW)
        pv = login('viewer')
        # ① 所有頁面
        code = ("import os,re,json,sys\nsys.path.insert(0,%r)\nimport app as A\n"
                "out=[]\nfor r in A.app.url_map.iter_rules():\n"
                "    if r.endpoint=='static' or r.arguments or 'GET' not in r.methods or r.rule.startswith('/api/') or r.rule.startswith('/download'): continue\n"
                "    out.append(r.rule)\nprint('@@'+json.dumps(sorted(out)))\n") % BACKEND
        pr = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace',
                            env=dict(os.environ, ATLAS_DB=dbp, PYTHONIOENCODING='utf-8'), timeout=120)
        pages = json.loads([l for l in pr.stdout.splitlines() if l.startswith('@@')][0][2:])
        extra = ['/ie-edit?model_id=%d&eolr=60&segment=cutting' % rh.model]
        res = {}
        for path in pages + extra:
            if path in ('/api/login',):
                continue
            a = pg.evaluate("async(p)=>{const r=await fetch(p,{redirect:'manual'});return r.status}", path)
            v = pv.evaluate("async(p)=>{const r=await fetch(p,{redirect:'manual'});return r.status}", path)
            res[path] = (a, v)
        diff = {k: v for k, v in res.items() if v[0] != v[1]}
        n200 = sum(1 for v in res.values() if v[0] == 200)
        ck('s1a', 'agent 對全部 %d 個頁面入口的結果與 viewer 逐頁相同(%d 個進得去)' % (len(res), n200), not diff and n200 >= 10, diff)
        for path, nm in (('/ie-list', '1_agent_IE總表'), ('/ie-edit?model_id=%d&eolr=60&segment=cutting' % rh.model, '2_agent_編輯頁'), ('/ie/reviews#hist', '3_agent_審核記錄')):
            pg.goto(base + path)
            pg.wait_for_timeout(2500)
            shot(pg, nm)
        # ② 全部改不動(編輯頁、列表頁、審核頁、EOLR 設定頁)
        pg.goto(base + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % rh.model)
        pg.wait_for_timeout(3000)
        e = pg.evaluate("""()=>({inputs:[...document.querySelectorAll('#grid input,#grid select')].filter(i=>!i.disabled&&!i.readOnly).length,
            btns:document.querySelectorAll('#btn-save,#btn-save-as,#btn-submit-review').length,
            tools:[...document.querySelectorAll('#grid .btn-ins,#grid .btn-del,#grid .btn-merge-row,#grid .btn-import,#grid .btn-addpost')].filter(e=>e.offsetParent).length})""")
        ck('s2a', 'agent 編輯頁:可輸入格 0、儲存/另存/送審鈕節點 0、插刪合匯入加組鈕 0', e == {'inputs': 0, 'btns': 0, 'tools': 0}, e)
        pg.goto(base + '/ie-list')
        pg.wait_for_selector('#grid tr.mrow', timeout=15000)
        l = pg.evaluate("({newshoe:!!(document.getElementById('btn-new-shoe')&&document.getElementById('btn-new-shoe').offsetParent)})")
        pg.locator('td.mk').first.click(button='right')
        ctx = pg.evaluate("(document.getElementById('ctx')||{}).innerText||''")
        shot(pg, '4_agent_列表按右鍵_只有查看')
        ck('s2b', 'agent 列表頁:沒有新增鞋型鈕;右鍵只有「查看(唯讀帳號沒有可改的動作)」', l['newshoe'] is False and '唯讀帳號沒有可改的動作' in ctx and not re.search('新增|分派|移轉|刪除|送審', ctx), (l, ctx[:60]))
        pg.goto(base + '/ie/reviews#hist')
        pg.wait_for_timeout(2500)
        rv = pg.evaluate("document.querySelectorAll('.b-ok,.b-no,#btn-unapprove-1,button[id^=btn-approve],button[id^=btn-reject]').length")
        ck('s2c', 'agent 審核頁:沒有核准/駁回/反審核鈕', rv == 0, rv)
        # ③ 全部寫入路由逐條打
        code = ("import os,re,json,sys\nsys.path.insert(0,%r)\nimport app as A\n"
                "out=[]\nfor r in A.app.url_map.iter_rules():\n"
                "    if r.endpoint=='static': continue\n"
                "    for m in sorted(r.methods & {'POST','PUT','DELETE'}):\n"
                "        out.append([m, re.sub(r'<[^>]+>','1',r.rule)])\nprint('@@'+json.dumps(out))\n") % BACKEND
        pr = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace',
                            env=dict(os.environ, ATLAS_DB=dbp, PYTHONIOENCODING='utf-8'), timeout=120)
        writes = json.loads([l for l in pr.stdout.splitlines() if l.startswith('@@')][0][2:])
        ok_writes, codes = [], {}
        skip = {'/api/login', '/api/logout', '/api/me/password'}
        for m, path in writes:
            if path in skip:
                continue
            try:
                s = pg.evaluate("async([m,p])=>{const r=await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:'{}'});return r.status}", [m, path])
            except Exception as ex:
                s = 'ERR'
            codes[s] = codes.get(s, 0) + 1
            if isinstance(s, int) and 200 <= s < 300:
                ok_writes.append((m, path, s))
        ck('s3a', 'agent 打全部 %d 個寫入路由(POST/PUT/DELETE),沒有任何一條回成功(2xx);回應分布 %s' % (len(writes) - len(skip), codes), not ok_writes, ok_writes[:10])
        # ④ 來源欄
        mid = rh.model
        hdr = rw("SELECT header_id FROM ob_articles WHERE model_id=? LIMIT 1", mid)[0][0]
        rw("INSERT INTO ie_review(header_id,stage_id,submitted_by,submitted_at,status,reviewer,reviewed_by,reviewed_at,stage_name) VALUES(?,?,?,datetime('now'),?,?,?,datetime('now'),?)",
           hdr, None, 'editor', 'approved', 'manager', 'manager', '驗收用-人做的')
        rw("INSERT INTO ie_review(header_id,stage_id,submitted_by,submitted_at,status,stage_name) VALUES(?,?,?,datetime('now'),?,?)",
           hdr, None, 'agent_a', 'pending', '驗收用-agent做的')
        src = dict(rw("SELECT stage_name, source FROM ie_review"))
        ck('s4a', '審核記錄「來源」:人做的寫帳號名(manager)、agent 做的寫 agent', src.get('驗收用-人做的') == 'manager' and src.get('驗收用-agent做的') == 'agent', src)
        rid = rw("SELECT id FROM model_ie_process WHERE model_id=? LIMIT 1", mid)[0][0]
        rw("UPDATE model_ie_process SET updated_by='editor' WHERE id=?", rid)
        s1 = rw("SELECT source FROM model_ie_process WHERE id=?", rid)[0][0]
        rw("UPDATE model_ie_process SET updated_by='agent_a' WHERE id=?", rid)
        s2 = rw("SELECT source FROM model_ie_process WHERE id=?", rid)[0][0]
        ck('s4b', '每筆資料的「來源」:editor 寫 editor、agent 寫 agent', (s1, s2) == ('editor', 'agent'), (s1, s2))
        pm = login('manager')
        pm.goto(base + '/ie/reviews#hist')
        pm.wait_for_timeout(2500)
        heads = pm.evaluate("[...document.querySelectorAll('table.hist th')].map(t=>t.innerText.trim())")
        cells = pm.evaluate("[...document.querySelectorAll('table.hist tbody tr')].map(r=>r.innerText.replace(/\\s+/g,' ').trim())")
        shot(pm, '5_manager_審核記錄_來源欄')
        pg.goto(base + '/ie/reviews#hist')
        pg.wait_for_timeout(2500)
        shot(pg, '6_agent_審核記錄_來源欄')
        ck('s4c', '審核記錄畫面有「來源」欄,且 agent 那一筆顯示 agent', '來源' in heads and any('agent' in c for c in cells), (heads, cells[:2]))
        # ⑤ 查詢記錄
        n0 = rw("SELECT COUNT(*) FROM agent_query_log")[0][0]
        pa.goto(base + '/agent-log')
        pa.wait_for_selector('#ask-card', state='visible', timeout=8000)
        pa.fill('#q', rh.shoe + ' 的人力是多少?')      # 鞋名從演練複本讀(rh.shoe),不寫死
        pa.click('#ask')
        pa.wait_for_timeout(2000)
        shot(pa, '7_admin_問agent與查詢記錄')
        row = rw("SELECT triggered_by,question,data_read,answer_summary,at FROM agent_query_log ORDER BY id DESC LIMIT 1")[0]
        n1 = rw("SELECT COUNT(*) FROM agent_query_log")[0][0]
        ck('s5a', 'admin 問一次 → 記一筆(誰觸發=admin、問什麼、讀了哪些資料、回答摘要、時間都有)', n1 == n0 + 1 and row[0] == 'admin' and rh.shoe in row[1] and row[2] and row[3] and row[4], row)
        ck('s5b', '記錄頁 admin 看得到那一筆', pa.evaluate("document.getElementById('body').innerText.includes(" + json.dumps(rh.shoe, ensure_ascii=False) + ")"), '')
        pm.goto(base + '/agent-log')
        pm.wait_for_timeout(1500)
        shot(pm, '8_manager_看得到查詢記錄')
        ck('s5c', 'manager 也看得到記錄頁與那一筆,但沒有「問 agent」的框', pm.evaluate("document.getElementById('body').innerText.includes(" + json.dumps(rh.shoe, ensure_ascii=False) + ")") and pm.evaluate("document.getElementById('ask-card').style.display")=='none', '')
        pe = login('editor')
        codes = {n: (api(x, 'GET', '/api/agent/query_log')['s'], x.goto(base + '/agent-log').status) for n, x in (('editor', pe), ('viewer', pv), ('agent', pg))}
        ck('s5d', 'editor / viewer / agent 看記錄:API 與頁面都 403', all(v == (403, 403) for v in codes.values()), codes)
        # ⑥ 只有 admin 建、用
        r1 = api(pm, 'POST', '/api/users', {'username': 'agent_b', 'display_name': 'x', 'role': 'agent', 'password': 'Tmp-Agt-7007'})
        r2 = api(pm, 'POST', '/api/agent/query', {'question': 'x'})
        r3 = api(pg, 'POST', '/api/agent/query', {'question': 'x'})
        n2 = rw("SELECT COUNT(*) FROM agent_query_log")[0][0]
        pm.goto(base + '/admin/users')
        pm.wait_for_selector('#add-btns button', timeout=8000)
        mb = pm.evaluate("[...document.querySelectorAll('#add-btns button')].map(b=>b.innerText)")
        shot(pm, '9_manager_帳號管理_沒有建agent入口')
        ck('s6a2', 'manager 建 agent → 403;manager 用 agent 查詢 → 403;agent 自己用 → 403;都沒留下查詢記錄', (r1['s'], r2['s'], r3['s']) == (403, 403, 403) and n2 == n1, (r1['s'], r2['s'], r3['s'], n1, n2))
        ck('s6b', 'manager 帳號管理畫面沒有「建agent」鈕', not any('agent' in x for x in mb), mb)
        br.close()
    ck('z', '演練複本用完已刪', not os.path.exists(rh.dir), rh.dir)
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('agent 角色自驗:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
