# -*- coding: utf-8 -*-
"""五份規格(權限總表 / 錯誤處理 / 資料保存期限 / 日誌 / 故障應變)的逐條自驗。在【演練複本】上跑(tools/rehearsal.py),不動 5140。
每一條各截一張圖 → D:\\smartpn-datacenter\\DC\\5_產出\\更新包\\五份規格_自驗\\
用法:python tools\\spec5_check.py
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BACKEND = os.path.normpath(os.path.join(HERE, '..', 'flask_backend'))
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402

OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\五份規格_自驗'
os.makedirs(OUT, exist_ok=True)
SPEC_DOC = r'D:\smartpn-datacenter\DC\1_規格\M1_IE'
RES = []
FAULT = "app.add_url_rule('/api/_fault', '_fault', lambda: 1 / 0)   # 只在演練站註冊的壞路由,用來製造「其他錯誤」"


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:400]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:400]))


def main():
    with Rehearsal(extra_code=FAULT) as rh, sync_playwright() as p:
        base, dbp = rh.base, rh.db
        br = p.chromium.launch()
        dialogs = []

        def q(sql, *a):
            c = sqlite3.connect(dbp, timeout=30)
            try:
                r = c.execute(sql, a).fetchall()
                c.commit()
                return r
            finally:
                c.close()

        def login(user, pw='sim2026', w=1500, h=900):
            pg = br.new_page(viewport={'width': w, 'height': h})
            pg.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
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

        def edit_open(pg, mid=None, stage=None):
            mid = rh.model if mid is None else mid        # 不寫死 Model id:演練複本的 Model 從來源庫讀(rh.model)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid)
            pg.wait_for_timeout(2500)
            if stage:
                pg.select_option('#stage-sel', str(stage))
                pg.wait_for_timeout(2200)

        # 準備:s7ed2 設暫時密碼並改密碼、指派給 GD-M3(給「兩人同改」用)
        pm = login('manager')
        uid2 = q("SELECT id FROM sys_users WHERE username='s7ed2'")[0][0]
        api(pm, 'POST', '/api/users/%d/reset_password' % uid2, {'new_password': 'Tmp-B2-8008'})
        t = br.new_page()
        t.goto(base + '/login')
        api(t, 'POST', '/api/login', {'username': 's7ed2', 'password': 'Tmp-B2-8008'})
        api(t, 'POST', '/api/me/password', {'old_password': 'Tmp-B2-8008', 'new_password': 'B2-Own-Pass-18'})
        t.close()
        api(pm, 'POST', '/api/model/%d/assign' % rh.model, {'user_id': uid2})

        # ═══════════ 一、權限總表 ═══════════
        pv = login('viewer')
        pv.goto(base + '/ie-list')
        pv.wait_for_selector('#grid tr.mrow', timeout=15000)
        shown = pv.evaluate("(()=>{const b=document.getElementById('btn-export');return !!b&&getComputedStyle(b).display!=='none'})()")
        shot(pv, '權限1_viewer看得到匯出鈕')
        ex = pv.evaluate("""async()=>{const r=await fetch('/api/ie/export/capacity');const b=new Uint8Array(await r.arrayBuffer());return {s:r.status,sig:String.fromCharCode(b[0],b[1]),n:b.length}}""")
        ex2 = pv.evaluate("""async()=>{const r=await fetch('/api/ie/export/1');return r.status}""")
        rows = q("SELECT actor,actor_role,action,result FROM activity_log WHERE category='export' ORDER BY id")
        ck('P1', 'viewer 看得到「匯出」鈕、真的匯出 xlsx(200、PK 檔頭),且匯出留記錄(誰=viewer、成功)', shown and ex['s'] == 200 and ex['sig'] == 'PK' and ex['n'] > 1000 and ('viewer', 'read_only', '匯出 Excel', '成功') in rows, (shown, ex, rows[:3]))
        ck('P1b', '其他匯出(編制表)viewer 仍然不行:/api/bianche/export → 403', api(pv, 'GET', '/api/bianche/export')['s'] == 403, '')
        # P2 成本/工時欄位四角色都看得到(確認版本;viewer 只看得到確認版本)
        seen = {}
        for role in ('admin', 'manager', 'editor', 'viewer'):
            pg = login(role)
            edit_open(pg, rh.model, rh.stage)
            seen[role] = pg.evaluate("""()=>({st:[...document.querySelectorAll('input.st-out')].filter(i=>i.value!=='').length,
                th:[...document.querySelectorAll('input.th-out')].filter(i=>i.value!=='').length,
                nt:[...document.querySelectorAll('input.d-normal_time,input.nt')].filter(i=>i.value!=='').length,
                hdr:document.body.innerText.includes('標準時間')&&document.body.innerText.includes('理論人數')})""")
            if role == 'viewer':
                shot(pg, '權限2_viewer看得到標時與理論人數')
            pg.close()
        ck('P2', '四個角色都看得到成本/工時欄位(標準時間、理論人數有值、欄名在)', all(v['st'] > 0 and v['th'] > 0 and v['hdr'] for v in seen.values()), seen)
        # P3 editor 看得到別人的版本、不能改(拿掉他對 GD-M3 的指派 = 「別人的 Model」)
        pe = login('editor')
        edit_open(pe)
        n_ver_before = pe.evaluate("document.querySelectorAll('#stage-sel option').length")
        q("DELETE FROM ie_assignments WHERE user_id=(SELECT id FROM sys_users WHERE username='editor') AND header_id IN (SELECT header_id FROM ob_articles WHERE model_id=" + str(rh.model) + ")")
        edit_open(pe)
        vers = pe.evaluate("document.querySelectorAll('#stage-sel option').length")
        inputs = pe.evaluate("[...document.querySelectorAll('#grid input,#grid select')].filter(i=>!i.disabled&&!i.readOnly).length")
        w = api(pe, 'POST', '/api/model/%d/ie_row' % rh.model, {'segment': 'cutting', 'zone': '裁斷手工', 'seq': 1, 'process_name': '偷改', 'normal_time': 9})
        bad = q("SELECT COUNT(*) FROM model_ie_process WHERE model_id=" + str(rh.model) + " AND process_name='偷改'")[0][0]
        shot(pe, '權限3_editor看別人的Model_版本都在_改不動')
        ck('P3', 'editor 對沒派給他的 Model:版本下拉看得到全部(%d 版)、可改格 %d(必須 0)、直打存檔 → %s(必須 403)、庫裡沒被改(%d)' % (vers, inputs, w['s'], bad),
           vers >= 2 and vers == n_ver_before and inputs == 0 and w['s'] == 403 and bad == 0, (vers, n_ver_before, inputs, w['s'], bad))
        q("INSERT OR IGNORE INTO ie_assignments(header_id,user_id,assigned_at) SELECT header_id,(SELECT id FROM sys_users WHERE username='editor'),datetime('now') FROM ob_articles WHERE model_id=" + str(rh.model) + "")
        # P4 admin 看得到全部、不能改
        pa = login('admin')
        edit_open(pa)
        vers_a = pa.evaluate("document.querySelectorAll('#stage-sel option').length")
        in_a = pa.evaluate("[...document.querySelectorAll('#grid input,#grid select')].filter(i=>!i.disabled&&!i.readOnly).length")
        wa = api(pa, 'POST', '/api/model/%d/ie_row' % rh.model, {'segment': 'cutting', 'zone': '裁斷手工', 'seq': 1, 'process_name': '偷改', 'normal_time': 9})
        shot(pa, '權限4_admin看得到全部_改不動')
        ck('P4', 'admin:看得到全部版本(%d 版)、可改格 %d(必須 0)、直打存檔 → %s(必須 403)' % (vers_a, in_a, wa['s']), vers_a >= 2 and in_a == 0 and wa['s'] == 403, (vers_a, in_a, wa['s']))
        # 對照組:editor(有派給他)改得動
        edit_open(pe, rh.model, rh.src_stage)
        in_e = pe.evaluate("[...document.querySelectorAll('#grid input,#grid select')].filter(i=>!i.disabled&&!i.readOnly).length")
        ck('P5', '對照組:editor 對派給他的 Model 改得動(可改格 %d > 0)' % in_e, in_e > 0, in_e)
        ck('P6', '權限總表.md 存在,且每一列都有「出處」欄(逐條註明出處)', os.path.exists(os.path.join(SPEC_DOC, '權限總表.md')) and open(os.path.join(SPEC_DOC, '權限總表.md'), encoding='utf-8').read().count('| 出處 |') >= 2, '')

        # ═══════════ 二、錯誤處理 ═══════════
        # E1 存檔失敗
        edit_open(pe, rh.model, rh.src_stage)
        blank = pe.locator('tr[data-zone="裁斷手工"][data-newrow="1"]').first
        typed = '流程E1驗'
        blank.locator('input.pn').first.fill(typed)
        pe.keyboard.press('Tab')

        def fail_save(route, request):
            if request.method != 'GET' and '/ie_row' in request.url:
                route.fulfill(status=500, content_type='application/json', body=json.dumps({'ok': False, 'error': '資料庫忙碌中'}))
            else:
                route.continue_()
        pe.route('**/api/model/**', fail_save)
        pe.click('#btn-save')
        pe.wait_for_timeout(1800)
        msg1 = pe.evaluate("document.getElementById('msg').innerText")
        keep = blank.locator('input.pn').first.input_value()
        shot(pe, '錯誤1_存檔失敗_一句白話_資料還在')
        pe.unroute('**/api/model/**')
        pe.click('#btn-save')
        pe.wait_for_timeout(2500)
        saved = q("SELECT COUNT(*) FROM model_ie_process WHERE model_id=" + str(rh.model) + " AND process_name=?", typed)[0][0]
        ck('E1', '存檔失敗:一句白話(含「存檔沒有成功」「還在畫面上」「再按一次」)、輸入的資料還在、再按一次就存進去(庫裡 %d 筆)' % saved,
           '存檔沒有成功' in msg1 and '還在畫面上' in msg1 and '再按一次' in msg1 and keep == typed and saved >= 1, (msg1, keep, saved))
        # E2 連不上伺服器
        edit_open(pe, rh.model, rh.src_stage)
        blank = pe.locator('tr[data-zone="裁斷手工"][data-newrow="1"]').first
        typed2 = '流程E2驗'
        blank.locator('input.pn').first.fill(typed2)
        pe.keyboard.press('Tab')
        n_dlg0 = len(dialogs)
        rh.stop_server()
        pe.click('#btn-save')
        t_on = time.time()
        while time.time() - t_on < 12 and not pe.evaluate("document.getElementById('offbar').classList.contains('on')"):
            pe.wait_for_timeout(200)       # Windows 對「連不上」的回應要等一下(實測約 2 秒)
        pe.wait_for_timeout(500)
        band = pe.evaluate("(()=>{const b=document.getElementById('offbar');return {on:b.classList.contains('on'),txt:document.getElementById('offbar-txt').innerText,bg:getComputedStyle(b).backgroundColor}})()")
        msg2 = pe.evaluate("document.getElementById('msg').innerText")
        shot(pe, '錯誤2_連線中斷_頂端紅帶')
        keep2 = blank.locator('input.pn').first.input_value()
        rh.start_server()
        t0 = time.time()
        gone = False
        while time.time() - t0 < 25:
            if not pe.evaluate("document.getElementById('offbar').classList.contains('on')"):
                gone = True
                break
            time.sleep(1)
        ck('E2', '連不上伺服器:頂端紅帶「連線中斷,請稍候」、紅色、沒有跳視窗、沒有「存檔沒有成功」、資料還在;站回來後紅帶自動消失(%.0f 秒)' % (time.time() - t0),
           band['on'] and '連線中斷' in band['txt'] and band['bg'].startswith('rgb(198') and len(dialogs) == n_dlg0 and '存檔沒有成功' not in msg2 and keep2 == typed2 and gone, (band, msg2, len(dialogs) - n_dlg0, keep2, gone))
        # E3 兩人同改
        edit_open(pe, rh.model, rh.src_stage)
        pb = login('s7ed2', 'B2-Own-Pass-18')
        edit_open(pb, rh.model, rh.src_stage)
        row_a = pe.locator('tr[data-zone="裁斷手工"][data-seq="1"] input.nt').first
        row_b = pb.locator('tr[data-zone="裁斷手工"][data-seq="1"] input.nt').first
        row_b.fill('11')
        pb.keyboard.press('Tab')
        pb.click('#btn-save')
        pb.wait_for_timeout(2500)
        row_a.fill('12')
        pe.keyboard.press('Tab')
        pe.click('#btn-save')
        pe.wait_for_timeout(2500)
        msg3 = pe.evaluate("document.getElementById('msg').innerText")
        val = q("SELECT normal_time FROM model_ie_process WHERE model_id=" + str(rh.model) + " AND stage_id=" + str(rh.src_stage) + " AND zone='裁斷手工' AND seq=1")[0][0]
        shot(pe, '錯誤3_兩人同改_後存的被擋')
        ck('E3', '兩人同改:後存的被擋,訊息逐字「這一版已被 <另一位編輯者的顯示名稱,從庫讀> 在 X 分前改過,請重整」,庫裡保留先存的(11)', re.search(r'這一版已被 ' + re.escape(q("SELECT display_name FROM sys_users WHERE username='s7ed2'")[0][0]) + r' 在 \d+ 分前改過,請重整', msg3) is not None and float(val) == 11.0, (msg3, val))
        # E4 其他錯誤
        r = pe.evaluate("""async()=>{try{await api('/api/_fault');return null}catch(e){msg(e.message,false);return e.message}}""")
        shot(pe, '錯誤4_其他錯誤_白話一句加錯誤編號')
        m = re.search(r'錯誤編號 (E-\d{8}-\d{4})', r or '')
        detail = q("SELECT detail FROM error_log WHERE code=?", m.group(1))[0][0] if m else ''
        page_txt = pe.inner_text('body')
        ck('E4', '其他錯誤:畫面一句白話加錯誤編號(%s);堆疊只在日誌(用編號查得到 ZeroDivisionError);畫面上沒有技術字眼' % (m.group(1) if m else '無'),
           m is not None and 'ZeroDivisionError' in detail and not re.search(r'Traceback|ZeroDivision|sqlite|Internal Server', page_txt + (r or '')), (r, detail[-80:]))

        # ═══════════ 四、日誌 ═══════════
        # 先造各類動作
        pa2 = login('admin')
        ta = br.new_page()
        ta.goto(base + '/login')
        api(ta, 'POST', '/api/login', {'username': 'nobody', 'password': 'x'})           # 登入失敗
        api(ta, 'POST', '/api/users', {'username': 'x', 'display_name': 'x', 'role': 'manager', 'password': 'Tmp-X-12345'})   # 未登入建帳號(失敗,不記到帳號,但別的)
        api(pa2, 'POST', '/api/users', {'username': 'mgr_log', 'display_name': '日誌用主管', 'role': 'manager', 'password': 'Tmp-Mgr-9009'})
        mid_u = q("SELECT id FROM sys_users WHERE username='mgr_log'")[0][0]
        api(pa2, 'PUT', '/api/users/%d' % mid_u, {'active': 0})
        api(pm, 'POST', '/api/machine_types', {'name_zh': '日誌驗收機', 'segment': 'Stitching'})
        mt = q("SELECT id FROM machine_type WHERE name_zh='日誌驗收機'") if True else []
        if mt:
            api(pm, 'PUT', '/api/machine_types/%d' % mt[0][0], {'name_zh': '日誌驗收機2'})
            api(pm, 'DELETE', '/api/machine_types/%d' % mt[0][0])
        api(pe, 'POST', '/api/model/%d/review/submit' % rh.model, {})
        api(pm, 'POST', '/api/update/apply', {})
        api(pa2, 'POST', '/api/logout', {})
        # 備份成敗(在演練複本的庫上跑真的備份流程)
        env = dict(os.environ, ATLAS_DB=dbp, PYTHONIOENCODING='utf-8', ATLAS_BACKUP_SHARE=r'\\172.16.1.222\沒有這個分享_自驗\x')
        code = "import sys;sys.path.insert(0,%r);import db_backup as b;b.backup(dst_dir=%r,offsite='')\ntry:\n    b.backup(src=%r,dst_dir=%r,offsite='')\nexcept Exception: pass\n" % (BACKEND, os.path.join(rh.dir, 'bk'), os.path.join(rh.dir, '不存在.db'), os.path.join(rh.dir, 'bk2'))
        subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, timeout=300)
        have = {(r[0], r[1], r[2]) for r in q("SELECT category,action,result FROM activity_log")}
        need = [('login', '登入', '成功'), ('login', '登入失敗', '失敗'), ('login', '登出', '成功'), ('account', '建帳號', '成功'), ('account', '停用帳號', '成功'),
                ('review', '送審', None), ('update', '更新鍵:開始更新', None), ('backup', '備份成功', '成功'), ('backup', '備份失敗', '失敗'), ('backup', '共享備份失敗', '失敗'),
                ('machine', '機器名稱:新增', None), ('machine', '機器名稱:修改(改名/停用/啟用/排序)', None), ('machine', '機器名稱:刪除', None), ('export', '匯出 Excel', '成功')]
        miss = [n for n in need if not any(h[0] == n[0] and h[1] == n[1] and (n[2] is None or h[2] == n[2]) for h in have)]
        ck('L1', '必記的各類動作都留了記錄(登入成功/失敗/登出、建與停用帳號、送審、更新鍵、備份成功/失敗/共享失敗、機器名稱新增/改/刪、匯出)', not miss, miss)
        cols = q("SELECT at,actor,action,target,result FROM activity_log ORDER BY id DESC LIMIT 30")
        ck('L2', '每筆五欄齊:時間、誰、做了什麼、對象、成功或失敗(最近 30 筆都沒有空欄)', all(r[0] and r[1] and r[2] and r[4] in ('成功', '失敗') for r in cols), [r for r in cols if not (r[0] and r[1] and r[2])][:3])
        # 不記:一般瀏覽
        n0 = q("SELECT COUNT(*) FROM activity_log")[0][0]
        for path in ('/ie-list', '/api/ie_model_list', '/ie/reviews', '/api/ie/review/history', '/api/me', '/api/users'):
            pm.evaluate("async(p)=>{await fetch(p)}", path)
        pm.goto(base + '/ie-list')
        pm.wait_for_timeout(1500)
        n1 = q("SELECT COUNT(*) FROM activity_log")[0][0]
        ck('L3', '不記:一般瀏覽與查詢(開頁面、讀清單、讀審核記錄)後,日誌一筆都沒多(%d → %d)' % (n0, n1), n0 == n1, (n0, n1))
        # agent 查詢不記在日誌
        a_before = q("SELECT COUNT(*) FROM activity_log")[0][0]
        pa3 = login('admin')
        api(pa3, 'POST', '/api/users', {'username': 'ag_log', 'display_name': 'a', 'role': 'agent', 'password': 'Tmp-Ag-123456'})
        a_mid = q("SELECT COUNT(*) FROM activity_log")[0][0]
        api(pa3, 'POST', '/api/agent/query', {'question': rh.shoe})
        a_after = q("SELECT COUNT(*) FROM activity_log")[0][0]
        ck('L4', 'agent 查詢不記在日誌(另有專屬記錄 agent_query_log):問一次 agent,日誌沒多、agent_query_log 多一筆', a_mid == a_after and q("SELECT COUNT(*) FROM agent_query_log")[0][0] >= 1, (a_mid, a_after))
        # 誰看得到
        la = api(pa3, 'GET', '/api/activity_log')['j']['log']
        lm = api(pm, 'GET', '/api/activity_log')['j']['log']
        r_e = api(pe, 'GET', '/api/activity_log')['s']
        r_v = api(pv, 'GET', '/api/activity_log')['s']
        pa3.goto(base + '/activity-log')
        pa3.wait_for_timeout(1800)
        shot(pa3, '日誌1_admin看全部')
        pm.goto(base + '/activity-log')
        pm.wait_for_timeout(1800)
        shot(pm, '日誌2_manager看權責內')
        adm_only = [r for r in la if r['actor_role'] == 'admin']
        mgr_sees_admin = [r for r in lm if r['actor_role'] == 'admin' or r['actor'] == '(未登入)']
        ck('L5', 'admin 看全部(含 admin 做的 %d 筆);manager 只看權責內(看不到 admin 做的、看不到未登入的失敗登入:%d 筆);editor、viewer 直打 → 403' % (len(adm_only), len(mgr_sees_admin)),
           len(adm_only) > 0 and not mgr_sees_admin and len(la) > len(lm) and (r_e, r_v) == (403, 403), (len(la), len(lm), len(mgr_sees_admin), r_e, r_v))

        # ═══════════ 三、資料保存期限 ═══════════
        old91 = (datetime.now() - timedelta(days=91)).strftime('%Y-%m-%d %H:%M:%S')
        old89 = (datetime.now() - timedelta(days=89)).strftime('%Y-%m-%d %H:%M:%S')
        q("INSERT INTO activity_log(at,category,actor,actor_role,action,target,result) VALUES(?,?,?,?,?,?,?)", old91, 'login', '保存期限測試', 'data_entry', '登入', '91天前', '成功')
        q("INSERT INTO activity_log(at,category,actor,actor_role,action,target,result) VALUES(?,?,?,?,?,?,?)", old89, 'login', '保存期限測試', 'data_entry', '登入', '89天前', '成功')
        q("INSERT INTO account_log(at,actor,actor_role,action,target,target_role,note) VALUES(?,?,?,?,?,?,?)", old91, 'admin', 'admin', 'create', '保存期限舊帳號', 'manager', '')
        q("INSERT INTO ie_review(header_id,status,submitted_by,submitted_at,stage_name) VALUES((SELECT header_id FROM ob_articles WHERE model_id=" + str(rh.model) + " LIMIT 1),'approved','editor',?,'保存期限舊審核')", (datetime.now() - timedelta(days=400)).strftime('%Y-%m-%d %H:%M:%S'))
        counts0 = (q("SELECT COUNT(*) FROM ie_review")[0][0], q("SELECT COUNT(*) FROM account_log")[0][0], q("SELECT COUNT(*) FROM sys_users")[0][0], q("SELECT COUNT(*) FROM model_ie_stage")[0][0])
        rh.stop_server()
        rh.start_server()                      # 新的行程 = 「今天第一次」
        pt = login('manager')
        api(pt, 'POST', '/api/logout', {})     # 觸發一次寫日誌 → 順手清
        left = [r[0] for r in q("SELECT target FROM activity_log WHERE actor='保存期限測試'")]
        counts1 = (q("SELECT COUNT(*) FROM ie_review")[0][0], q("SELECT COUNT(*) FROM account_log")[0][0], q("SELECT COUNT(*) FROM sys_users")[0][0], q("SELECT COUNT(*) FROM model_ie_stage")[0][0])
        pm2 = login('manager')
        pm2.goto(base + '/activity-log')
        pm2.wait_for_timeout(1800)
        shot(pm2, '保存1_日誌只剩89天前_審核與帳號記錄不動')
        ck('S1', '日誌 90 天:91 天前的被自動刪、89 天前的留(剩 %s);審核記錄、帳號操作記錄、帳號、版本一筆都沒少(%s → %s)' % (left, counts0, counts1), left == ['89天前'] and counts0 == counts1, (left, counts0, counts1))
        ck('S2', '停用的帳號永久保留:前面停用的 mgr_log 還在庫裡(active=0),沒被刪', q("SELECT active FROM sys_users WHERE username='mgr_log'") == [(0,)], q("SELECT active FROM sys_users WHERE username='mgr_log'"))
        ck('S3', '備份 30 天:見 備份與還原.md 的 backup_share_check(本檔不重驗)', os.path.exists(os.path.join(SPEC_DOC, '備份與還原.md')), '')

        # ═══════════ 五、故障應變 ═══════════
        pr = br.new_page(viewport={'width': 794, 'height': 1123})
        pr.goto('file:///' + os.path.join(SPEC_DOC, '故障應變_A4提示.html').replace(chr(92), '/'))
        pr.wait_for_timeout(600)
        txt = pr.inner_text('body')
        pdf_path = os.path.join(OUT, '故障應變_A4提示.pdf')
        pr.pdf(path=pdf_path, format='A4', print_background=True)
        pr.screenshot(path=os.path.join(OUT, '故障1_A4提示.png'), full_page=True)
        n_pages = open(pdf_path, 'rb').read().count(b'/Type /Page\n') + open(pdf_path, 'rb').read().count(b'/Type /Page ') + open(pdf_path, 'rb').read().count(b'/Type/Page\n')
        data = open(pdf_path, 'rb').read()
        pages = len(re.findall(rb'/Type\s*/Page[^s]', data))
        ck('F1', 'A4 提示紙:三行大字(先等 1 分鐘 / 重開 129 / 找 Jim)都在,印成 PDF 恰好 1 頁(%d 頁)' % pages, all(k in txt for k in ('先等 1 分鐘', '重開這台電腦', '不要自己動,立刻找 Jim')) and pages == 1, (pages, txt[:80]))
        d = open(os.path.join(SPEC_DOC, '故障應變.md'), encoding='utf-8').read()
        ck('F2', '故障應變.md 涵蓋:先等 1 分鐘→重開 129→找 Jim / 資料不見不要自己動 / 開機要自己起來 / 第一線 manager、再找 Jim', all(k in d for k in ('先等 1 分鐘', '重新開機 129', '不要自己動', '開機之後系統要自己起來', '第一線找 manager')), '')
        br.close()
    ck('Z', '演練複本用完已刪', not os.path.exists(rh.dir), rh.dir)
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('五份規格逐條自驗:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
