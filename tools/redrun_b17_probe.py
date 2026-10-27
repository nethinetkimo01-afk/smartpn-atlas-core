# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 17 批:要開瀏覽器的四條(經 heavy.py run 4 起;一個變體一趟,已跑完同 HEAD 的變體不重跑)。

  submit :第 161 條 §8-4-2 送審完全不擋 —— editor 真畫面按【送審】:同一趟量 缺格數 / 送得出去 / 畫面看得到缺哪幾格。
           資料前置(每個變體同一份,只在沙盒庫):挑一顆 Model 分派給沙盒 editor,在它每一版的 cutting 段加四道
           (名稱空白但有填 / 水蜘蛛沒填人數 / 填一半 / 整列全空),讓四道作廢的擋門各有東西可擋。
  pages  :第 163 條 §8-4-6 —— 四個角色各登一次、逐頁截圖(頁 = app.py 裡回 .html 的每一條 GET 路由),
           每頁記看得見的【編輯】類鈕與【鎖定】類鈕。
  review :第 168 條 §8-4-8 —— 四個角色 /ie-list 審核入口節點數;manager 點下去到不到 /ie/reviews;
           editor / admin / viewer 直打審核 API(通過)+ 回頭查庫那一列沒改。
  roles12:第 170 條 §8-4-12 —— 量表 = acc_032_recheck_b05_probe.roles12() 原樣(判定 = acc_032_recheck_b05.seg10 原樣),
           只把樹換成變體複本、落檔夾換成 沙盒\\redrun\\b17\\probe\\roles12_<變體>。
每個變體 = HEAD 的 git archive 樹複本另拷一份,逐對替換(每一對恰好 1 處,不然停)或在檔尾追加。
站、庫、帳號:acc_032_recheck_b04_probe.start 那一套(沙盒站 + station.db 線上複本 + lc_* 沙盒帳號)。
用法:python tools\\redrun_b17_probe.py <組> [變體 ...]
"""
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b04_probe as B4P   # noqa: E402
import acc_032_recheck_b05_probe as B5P   # noqa: E402

PBOX = os.path.join(r'D:\smartpn-station\沙盒', 'redrun', 'b17', 'probe')
LIVE = r'D:\smartpn-station\station.db'
EOLR = 120
DBPY = 'flask_backend/database.py'
APPPY = 'flask_backend/app.py'
SUBMIT_AT = "        miss, warn = model_review_precheck(model_id, conn)\n"

# ── 161:四道作廢的擋門(8-4-2 條文逐字:名稱空白→擋 / 水蜘蛛沒填人數→擋 / 填一半→擋 / 整列全空本來就不擋)──
# 每一道各一段碼,插在 submit_model_review() 必填檢查那一行之前(③ 填一半那一道 = 把 C-450 拿掉的那個 return 加回去,插在那一行之後)。
G_PRE = ("        _b17s = _model_active_stage(conn, model_id, stage_id)\n"
         "        _b17 = [dict(_r) for _r in conn.execute('SELECT * FROM model_ie_process WHERE model_id=? AND stage_id=?', (model_id, _b17s))]\n"
         "        _b17b = lambda v: v is None or str(v).strip() == ''\n"
         "        _b17e = lambda r: all(_b17b(r.get(k)) for k in ('process_name', 'part_name', 'layers_per_cut', 'qty_per_pair', 'cut_per_hour', 'interlock_cut', 'standard_time', 'normal_time', 'actual_operators', 'manual_time', 'machine_time'))\n")
G1 = ("        if any(r['zone'] != WATER_SPIDER and not _b17e(r) and _b17b(r.get('process_name')) and _b17b(r.get('part_name')) for r in _b17):\n"
      "            return {'ok': False, 'error': 'B17擋門①:名稱空白,先填名稱再送審'}\n")
G2 = ("        if any(r['zone'] == WATER_SPIDER and _b17b(r.get('actual_operators')) for r in _b17):\n"
      "            return {'ok': False, 'error': 'B17擋門②:水蜘蛛沒填人數,先填再送審'}\n")
G3 = ("        if miss:\n"
      "            return {'ok': False, 'error': 'B17擋門③:填一半,先填完再送審', 'missing': miss}\n")
G4 = ("        if any(_b17e(r) for r in _b17):\n"
      "            return {'ok': False, 'error': 'B17擋門④:整列全空,先刪掉或填完再送審'}\n")


def gate(*gs):
    pre = ''.join(g for g in gs if g is not G3)
    post = G3 if G3 in gs else ''
    return [(DBPY, SUBMIT_AT, (G_PRE + pre if pre else '') + SUBMIT_AT + post)]


HIDE_ALL = ("\n\n@app.after_request\n"
            "def _b17_hide_all(resp):\n"
            "    try:\n"
            "        if resp.mimetype == 'text/html':\n"
            "            resp.direct_passthrough = False\n"
            "            resp.set_data(resp.get_data().replace(b'</head>', b'<style>button,.btn,input[type=button],input[type=submit]{display:none!important}</style></head>', 1))\n"
            "    except Exception:\n"
            "        pass\n"
            "    return resp\n")

REVQ_LINE = "  if(rq){ if(IS_AUDITOR()) rq.style.display=''; else rq.remove(); }"
APPROVE_GUARD = ("    err = _require_auditor()\n    if err: return err\n    u = _auth_user()\n"
                 "    # ★★C-1298(規格 **51-3**):★【是】那一趟帶 `{\"confirm\": true}` 進來。")

VARIANTS = {
    'submit': {
        'base': [],
        'g1': gate(G1), 'g2': gate(G2), 'g3': gate(G3), 'g4': gate(G4),
        'all4': gate(G1, G2, G3, G4),
        # 送得出去但畫面不講(成功回應帶回的缺格不顯示、不圈)
        'nosay': [('ie_model_edit.html', "    if(r && r.incomplete){", "    if(false){")],
        # 同一趟缺格 = 0(必填檢查回空)
        'nomiss': [(DBPY, SUBMIT_AT, "        miss, warn = [], []\n")],
    },
    'pages': {
        'base': [],
        # 任一角色任一頁同時出現【編輯】與【鎖定】兩顆(列表頁頁首加兩顆看得見的鈕)
        'both': [('ie_list.html', "          onclick=\"location.href='/ie/reviews'\"></button>\n",
                  "          onclick=\"location.href='/ie/reviews'\"></button>\n  <button class=\"btn\" id=\"b17-edit\">編輯</button><button class=\"btn\" id=\"b17-lock\">鎖定</button>\n")],
        # 對照組:四個角色全部什麼都按不到(每一頁 HTML 回應注入一段樣式把所有鈕藏起來)
        'none': [(APPPY, None, HIDE_ALL)],
    },
    'review': {
        'base': [],
        # ① 拿掉 manager 那一頁的審核入口(現行能看到那一顆的只有 manager ⇒ 一併是對照組【四個角色全部看不到】)
        'nomgr': [('ie_list.html', REVQ_LINE, "  if(rq){ rq.remove(); }")],
        # ① 點得到但點下去到不了審核佇列
        'deadlink': [('ie_list.html', "          onclick=\"location.href='/ie/reviews'\"></button>\n", "          onclick=\"void 0\"></button>\n")],
        # ② editor / admin / viewer 也看得到審核鈕
        'edsee': [('ie_list.html', REVQ_LINE, "  if(rq){ rq.style.display=''; }")],
        # ③ 被擋的角色直打審核 API 也回 200(拿掉後端那一道)
        'apiok': [(APPPY, APPROVE_GUARD, APPROVE_GUARD.replace("    err = _require_auditor()\n    if err: return err\n", "    err = None\n"))],
    },
    'roles12': {
        'base': [],
        # ② viewer 版本下拉列出全部版本(唯讀帳號不再只回鎖定版)
        'vall': [(APPPY, "    return bool(u and u.get('role') in ('read_only', 'agent'))      # agent 權限等同 viewer", "    return False")],
        # ③ manager 編輯格可填
        'mgrfill': [('ie_model_edit.html', "    READONLY = !me.user || !['data_entry'].includes(me.user.role);",
                     "    READONLY = !me.user || !['data_entry','manager'].includes(me.user.role);")],
        # ⑤ 除 viewer 外三個角色看到的資料改一格不同(manager 畫面上第一格改字)
        'mgrdiff': [('ie_model_edit.html', "    IS_MANAGER = !!me.user && me.user.role==='manager';   // ★C-627 裁定 #1",
                     "    IS_MANAGER = !!me.user && me.user.role==='manager';   // ★C-627 裁定 #1\n"
                     "    if(IS_MANAGER){ let _b17n=0; const _b17t=setInterval(()=>{ const c=document.querySelector('#grid tr[data-zone] td input, #grid tr[data-zone] td');"
                     " if(c){ if(c.tagName==='INPUT') c.value='B17改'; else c.textContent='B17改'; clearInterval(_b17t); } if(++_b17n>40) clearInterval(_b17t); }, 100); }")],
        # ⑦ 對照組:四個角色全部被擋(editor 編輯格也不可填 + 審核頁確認通過鈕不出)
        'none': [('ie_model_edit.html', "    READONLY = !me.user || !['data_entry'].includes(me.user.role);", "    READONLY = true;"),
                 ('review_queue.html', "        <button class=\"b-ok\" onclick=\"approve(${r.id})\">確認通過</button>", "")],
    },
}


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def rmtree(p):
    def onerr(f, path, _):
        os.chmod(path, 0o666)
        f(path)
    shutil.rmtree(p, onerror=onerr)


def head():
    return B4P.head()


ORIG_TREE = B4P.tree          # 各組會把 B4P.tree 換成變體樹;HEAD 樹一律從原本那一支拿


def base_tree():
    B4P.BOX = os.path.join(PBOX, 'basetree')
    os.makedirs(B4P.BOX, exist_ok=True)
    return ORIG_TREE()


def make_tree(base, grp, var):
    pairs = VARIANTS[grp][var]
    if not pairs:
        return base, '原樣(HEAD 樹)', True
    t = os.path.join(PBOX, 'tree_%s_%s' % (grp, var))
    if os.path.isdir(t):
        rmtree(t)
    shutil.copytree(base, t)
    made = []
    for rel, a, b in pairs:
        p = os.path.join(t, rel)
        src = io.open(p, encoding='utf-8', newline='').read()
        if a is None:                              # 檔尾追加
            new = src + b
        else:
            if '\r\n' in src:
                a, b = a.replace('\n', '\r\n'), b.replace('\n', '\r\n')
            n = src.count(a)
            if n != 1:
                raise AssertionError('破壞造不上去:%s 裡原句命中 %d 處(要 1):%s' % (rel, n, a[:80]))
            new = src.replace(a, b)
        io.open(p, 'w', encoding='utf-8', newline='').write(new)
        assert sha(p) != sha(os.path.join(base, rel)), rel
        made.append('%s:%s' % (rel, ('檔尾追加「%s」' % b.strip()[:90]) if a is None else '「%s」→「%s」' % (a.strip()[:80], b.strip()[:80])))
    return t, ';'.join(made), True


def save(vbox, name, obj):
    p = os.path.join(vbox, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


# ───────────── 161 submit ─────────────
def g_submit(vbox, t, port):
    B4P.BOX = vbox
    B4P.tree = lambda: t
    LA, srv, root = B4P.start(port)
    db = srv.db
    q, x = B4P.q, B4P.x
    out = {'head': head(), 'tree': root}
    try:
        from playwright.sync_api import sync_playwright
        cs = B4P.cands(db, 8)
        M = cs[int(os.environ.get('B17_SUBMIT_PICK', '0'))]
        mid = M['mid']
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm = B4P.api(LA, srv, 'manager')
        st_a, j_a = cm.call('POST', '/api/model/%d/assign' % mid, {'user_id': uid_ed})
        sids = [r['id'] for r in q(db, 'SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id', mid)]
        sid = M['sid']
        mx = q(db, "SELECT MAX(seq) m FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' AND zone='裁斷機'", mid, sid)[0]['m'] or 0
        # 四道一律走 editor 自己的寫入口(PUT ie_row = upsert;POST ie_row = 插一道空白道)—— 第一趟用 SQL 直接插,畫面整段存檔撞樂觀鎖 409(診斷趟 _d_rows)
        ce = B4P.api(LA, srv, 'editor')
        put = [('裁斷機', mx + 1, {'part_name': '', 'layers_per_cut': 2, 'qty_per_pair': 2, 'cut_per_hour': 100, 'interlock_cut': 1}),   # 名稱空白(其餘有填)
               ('水蜘蛛', 1, {'part_name': 'B17水蜘蛛'}),                                                                             # 水蜘蛛沒填人數
               ('裁斷機', mx + 2, {'part_name': 'B17填一半', 'layers_per_cut': 2})]                                                    # 填一半
        made_rows = []
        for z, s, v in put:
            b = dict(v, eolr=EOLR, segment='cutting', zone=z, seq=s, stage_id=sid)
            made_rows.append(['PUT', z, s] + list(ce.call('PUT', '/api/model/%d/ie_row' % mid, b)[:1]))
        made_rows.append(['POST 插空白道', '裁斷機', mx + 2] + list(ce.call('POST', '/api/model/%d/ie_row' % mid,
                                                                           {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'after_seq': mx + 2, 'stage_id': sid})[:1]))
        rows = [(r[1], r[2], None) for r in made_rows]
        hids = [r['header_id'] for r in q(db, 'SELECT DISTINCT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL', mid)]

        def pend():
            return q(db, "SELECT COUNT(*) n FROM ie_review WHERE status='pending' AND header_id IN (%s)" % ','.join(str(h) for h in hids))[0]['n'] if hids else 0
        out['資料前置'] = {'Model': mid, '分派': [st_a, j_a.get('ok')], '版本': sids, '加的四道(editor API,HTTP)': made_rows, 'header': hids,
                         '庫裡那四道': q(db, "SELECT zone, seq, part_name, layers_per_cut, qty_per_pair, cut_per_hour, interlock_cut, actual_operators FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' AND (zone='水蜘蛛' OR seq>?)", mid, sid, mx)}
        p0 = pend()
        shots = os.path.join(vbox, 'shots')
        os.makedirs(shots, exist_ok=True)
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, st = B4P.login(br, srv, LA, 'editor')
            bad_resp = []

            def on_resp(r):
                try:
                    if r.status >= 400 and '/api/' in r.url:
                        bad_resp.append({'url': r.url.replace(srv.base, ''), 'method': r.request.method, 'http': r.status,
                                         'body': (r.request.post_data or '')[:300], 'resp': r.text()[:300]})
                except Exception:
                    pass
            pg.on('response', on_resp)
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (mid, EOLR))
            pg.wait_for_timeout(6000)
            out['載入後 gridDirty()'] = pg.evaluate("()=>{try{return gridDirty()}catch(e){return 'err '+e}}")
            out['回應 ≥400(載入期間)'] = list(bad_resp)
            btn = B4P.vis(pg, '#btn-submit-review')
            out['送審鈕'] = btn
            resp = None
            if btn.get('visible'):
                try:
                    with pg.expect_response(lambda r: '/review/submit' in r.url, timeout=30000) as ri:
                        pg.click('#btn-submit-review')
                        B4P.dlg_ok(pg)
                    rr = ri.value
                    try:
                        resp = {'http': rr.status, 'json': rr.json()}
                    except Exception:
                        resp = {'http': rr.status, 'json': None}
                except Exception as e:
                    resp = {'http': None, 'err': '%s: %s' % (type(e).__name__, str(e)[:200])}
                pg.wait_for_timeout(3000)
            out['回應'] = resp
            out['回應 ≥400(整趟)'] = list(bad_resp)
            out['#msg'] = B4P.vis(pg, '#msg')
            out['#badnote'] = B4P.vis(pg, '#badnote')
            out['圈出的格(.bad)'] = pg.evaluate("()=>[...document.querySelectorAll('.bad')].filter(e=>e.offsetParent).map(e=>{const tr=e.closest('tr'); return tr? [tr.dataset.zone, tr.dataset.seq] : null})")
            sp = os.path.join(shots, 'editor_submit.png')
            pg.screenshot(path=sp, full_page=True)
            out['截圖'] = sp
            br.close()
        out['pending 前→後'] = [p0, pend()]
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    save(vbox, 'b17_submit.json', out)
    return 0 if '錯' not in out else 1


# ───────────── 163 pages ─────────────
ROUTE_RE = re.compile(r"^@app\.route\((['\"])(?P<path>[^'\"]+)\1(?P<rest>[^\n]*)\)\s*\n(?:@[^\n]*\n)*def (?P<fn>\w+)\(", re.M)


def html_pages(app_src):
    """app.py 裡【回 .html 的 GET 路由】全部列出來(函式本體到下一個頂層 def / @ 為止含 send_from_directory(.., '*.html'))。"""
    out = []
    for m in ROUTE_RE.finditer(app_src):
        rest = m.group('rest')
        if 'methods' in rest and 'GET' not in rest:
            continue
        body = app_src[m.end():]
        nx = re.search(r'(?m)^(?:def |@)', body)
        body = body[:nx.start()] if nx else body
        h = re.findall(r"send_from_directory\(\s*'\.\.'\s*,\s*'([^']+\.html)'", body)
        if h:
            out.append((m.group('path'), m.group('fn'), h[0]))
        elif "mimetype='text/html'" in body:        # 直接回一段 HTML 的頁(例 /eolr-settings 那一頁說明)
            out.append((m.group('path'), m.group('fn'), '(行內 HTML)'))
    return out


EDIT_JS = """()=>{const vis=e=>{const cs=getComputedStyle(e); return e.offsetParent!==null && cs.visibility!=='hidden' && cs.display!=='none';};
  const all=[...document.querySelectorAll('button,a,input[type=button],input[type=submit]')].filter(vis);
  const t=e=>((e.innerText||e.value||'').trim());
  const ed=all.filter(e=>['btn-save','btn-save-as','btn-submit-review'].includes(e.id) || /編輯/.test(t(e))).map(e=>(e.id?'#'+e.id+' ':'')+t(e).slice(0,30));
  const lk=all.filter(e=>['btn-lock','btn-unlock'].includes(e.id) || /鎖定|解鎖/.test(t(e))).map(e=>(e.id?'#'+e.id+' ':'')+t(e).slice(0,30));
  return {edit: ed, lock: lk, n_buttons: all.length};}"""


def g_pages(vbox, t, port):
    B4P.BOX = vbox
    B4P.tree = lambda: t
    LA, srv, root = B4P.start(port)
    db = srv.db
    q = B4P.q
    out = {'head': head(), 'tree': root}
    try:
        from playwright.sync_api import sync_playwright
        pages = html_pages(io.open(os.path.join(root, 'flask_backend', 'app.py'), encoding='utf-8').read())
        M = B4P.cands(db, 1)[0]
        hid = M['hid']
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm = B4P.api(LA, srv, 'manager')
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})

        def fill(path):
            path = re.sub(r'<(?:int:)?[^>]*header[^>]*>', str(hid), path)
            path = re.sub(r'<(?:int:)?[^>]*>', str(M['mid']), path)
            return path
        urls = []
        for path, fn, h in pages:
            u = fill(path)
            if path == '/ie-edit' or fn.endswith('ie_model_edit_page') or h == 'ie_model_edit.html':
                u = '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (M['mid'], EOLR)
            urls.append((path, fn, h, u))
        out['頁母體'] = [list(x) for x in urls]
        shots = os.path.join(vbox, 'shots')
        os.makedirs(shots, exist_ok=True)
        res = {}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ('editor', 'manager', 'admin', 'viewer'):
                ctx, pg, st = B4P.login(br, srv, LA, role)
                rr = {'登入': st, '頁': []}
                for i, (path, fn, h, u) in enumerate(urls):
                    try:
                        pg.goto(srv.base + u, timeout=30000)
                        pg.wait_for_timeout(2500)
                        d = pg.evaluate(EDIT_JS)
                        sp = os.path.join(shots, '%s_%02d_%s.png' % (role, i, fn))
                        pg.screenshot(path=sp)
                        rr['頁'].append({'路由': path, 'url': u, '最後網址': pg.url.replace(srv.base, ''), '編輯': d['edit'], '鎖定': d['lock'],
                                        '看得見的鈕': d['n_buttons'], '截圖': os.path.basename(sp), 'sha256': sha(sp)})
                    except Exception as e:
                        rr['頁'].append({'路由': path, 'url': u, '錯': '%s: %s' % (type(e).__name__, str(e)[:160])})
                res[role] = rr
                ctx.close()
            br.close()
        out['角色'] = res
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    save(vbox, 'b17_pages.json', out)
    return 0 if '錯' not in out else 1


# ───────────── 168 review ─────────────
def g_review(vbox, t, port):
    B4P.BOX = vbox
    B4P.tree = lambda: t
    LA, srv, root = B4P.start(port)
    db = srv.db
    q = B4P.q
    out = {'head': head(), 'tree': root}
    try:
        from playwright.sync_api import sync_playwright
        cs = B4P.cands(db, 2)
        M = cs[0]
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = B4P.api(LA, srv, 'manager'), B4P.api(LA, srv, 'editor')
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})
        ce.call('POST', '/api/model/%d/review/submit' % M['mid'], {'stage_id': M['sid'], 'eolr': EOLR})
        pr = q(db, "SELECT id, status FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", M['sid'])
        rid = pr[0]['id'] if pr else None
        out['母體'] = {'Model': M['mid'], '送審中 review id': rid}
        shots = os.path.join(vbox, 'shots')
        os.makedirs(shots, exist_ok=True)
        res = {}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ('manager', 'editor', 'admin', 'viewer'):
                ctx, pg, st = B4P.login(br, srv, LA, role)
                rr = {'登入': st}
                pg.goto(srv.base + '/ie-list')
                pg.wait_for_timeout(4000)
                rr['#btn-review-queue'] = B4P.vis(pg, '#btn-review-queue')
                rr['入口節點數'] = pg.evaluate("()=>document.querySelectorAll('#btn-review-queue').length")
                rr['截圖 列表頁'] = os.path.join(shots, '%s_ie-list.png' % role)
                pg.screenshot(path=rr['截圖 列表頁'])
                if rr['#btn-review-queue'].get('visible'):
                    pg.click('#btn-review-queue')
                    pg.wait_for_timeout(3500)
                    rr['點下去之後網址'] = pg.url.replace(srv.base, '')
                    rr['點下去之後 確認通過鈕 .b-ok'] = pg.evaluate("()=>[...document.querySelectorAll('.b-ok')].filter(b=>b.offsetParent).length")
                    rr['截圖 點下去之後'] = os.path.join(shots, '%s_after_click.png' % role)
                    pg.screenshot(path=rr['截圖 點下去之後'])
                res[role] = rr
                ctx.close()
            br.close()
        api = {}
        for role in ('editor', 'admin', 'viewer'):
            before = q(db, 'SELECT status, reviewed_by FROM ie_review WHERE id=?', rid) if rid else None
            st, j = B4P.api(LA, srv, role).call('POST', '/api/ie/review/%d/approve' % rid, {}) if rid else (None, {})
            after = q(db, 'SELECT status, reviewed_by FROM ie_review WHERE id=?', rid) if rid else None
            api[role] = {'http': st, 'error': (j or {}).get('error'), '那一列 前': before, '那一列 後': after}
        out['角色'] = res
        out['直打審核 API(通過)'] = api
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    save(vbox, 'b17_review.json', out)
    return 0 if '錯' not in out else 1


# ───────────── 170 roles12(acc_032_recheck_b05_probe.roles12 原樣)─────────────
def g_roles12(vbox, t, port):
    import lc_acceptance as LA
    import tempfile

    def start(_port, patch=None):
        os.environ['TEMP'] = os.environ['TMP'] = vbox
        tempfile.tempdir = vbox
        tmp = tempfile.mkdtemp(prefix='b17_%d_' % port, dir=vbox)
        return LA, LA.Srv(t, port, tmp), t
    B5P.BOX = vbox
    B5P.start = start
    return B5P.roles12()


GROUPS = {'submit': (g_submit, 5971), 'pages': (g_pages, 5972), 'review': (g_review, 5973), 'roles12': (g_roles12, 5974)}


def run(grp, var):
    vbox = os.path.join(PBOX, '%s_%s%s' % (grp, var, os.environ.get('B17_DIAG', '')))   # B17_DIAG = 診斷趟(另開落檔夾,不當判定用)
    mk = os.path.join(vbox, '_done.json')
    h = head()
    if os.path.exists(mk):
        d = json.load(io.open(mk, encoding='utf-8'))
        if d.get('head') == h and d.get('rc') == 0:
            print('%s/%s 已跑過(同 HEAD %s),不重跑' % (grp, var, h), flush=True)
            return 0
    if os.path.isdir(vbox):
        rmtree(vbox)
    os.makedirs(vbox)
    base = base_tree()
    t, made, ok = make_tree(base, grp, var)
    save(vbox, 'variant.json', {'組': grp, '變體': var, '樹': t, '造上去': made, '造上去了': ok})
    fn, port = GROUPS[grp]
    t0 = time.time()
    rc = fn(vbox, t, port)
    save(vbox, '_done.json', {'head': h, 'rc': rc, '秒': round(time.time() - t0, 1), 'at': datetime.datetime.now().isoformat(timespec='seconds')})
    return rc


def main():
    grp = sys.argv[1]
    vs = sys.argv[2:] or list(VARIANTS[grp])
    s0 = sha(LIVE)
    n = len(vs)
    rcs = {}
    for i, v in enumerate(vs, 1):
        print('第 %d 段 / 共 %d 段:%s/%s' % (i, n, grp, v), flush=True)
        rcs[v] = run(grp, v)
    s1 = sha(LIVE)
    print('各變體 rc %s;5140 station.db 開場 %s / 收尾 %s(相同 = 沒動到真庫:%s)' % (rcs, s0[:16], s1[:16], s0 == s1), flush=True)
    return 0 if s0 == s1 else 1


if __name__ == '__main__':
    sys.exit(main())
