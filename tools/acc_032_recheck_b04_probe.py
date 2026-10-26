# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 4 批:要開瀏覽器的那幾段,先在沙盒站量好落檔,判定段(acc_032_recheck_b04.py)再讀。

各件各自一次(經 heavy.py run 4 起;互不相依,被砍只重跑那一件):
  k5     :第 46 條 5-10-5 K5 / K8 —— _c976_check.py 的 k5()(真畫面 + 掃描器自己那支 JS)原樣跑,只把站、帳號改指沙盒。
  states :第 48 條 第七部 12 種狀態 —— 各造一次情境、看畫面。
  saveas :第 49 條 2-3 / 8-2-a ①~④ —— editor 走殼、兩顆鈕、三語、另存三張表翻倍、改新版舊版不動。
  roles  :第 55 條 8-4 —— 四個角色逐角色:看得到什麼(以 8-4-12 為準)/ 按得動什麼 / 該擋的有沒有擋。
  flow   :第 59 條 8-4-8 ①~⑤ + C-985 追記 —— manager 審核入口、整條 送審→駁回→再送→通過→綠字→總表數字→反審核→總表空白→再指派,每步截圖。

沙盒:HEAD 的 git archive 樹複本(9_待刪\\032_recheck\\b04_tree_<HEAD>)+ station.db 線上複本 + 沙盒內自建帳號(lc_*)。
5140 本體、產品樹、DC 的 3_過程 一律不寫(落檔、截圖都在 9_待刪\\032_recheck\\)。
資料前置(只在沙盒複本):5140 複本 96 個 Model 的 model_key 全是 ''(2026-10-25 實得),指派前置條件要它非空 ⇒ 補用到的那幾個。

用法:python tools/acc_032_recheck_b04_probe.py k5|states|saveas|roles|flow
"""
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DC = r'D:\smartpn-datacenter\DC'
TOOLS = os.path.join(DC, '3_過程', '工具')
sys.path.insert(0, TOOLS)
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
ORDER = ['editor', 'manager', 'viewer', 'admin']
EOLR = 120


def head():
    return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()


def tree():
    t = os.path.join(BOX, 'b04_tree_' + head())
    if not os.path.isfile(os.path.join(t, 'flask_backend', 'app.py')):
        tar = os.path.join(BOX, 'b04_tree.tar')
        r = subprocess.run(['git', 'archive', '--format=tar', '-o', tar, 'HEAD'], cwd=ROOT)
        if r.returncode != 0:
            raise SystemExit('git archive 失敗')
        os.makedirs(t, exist_ok=True)
        with tarfile.open(tar) as tf:
            tf.extractall(t)
        os.remove(tar)
    return t


def start(port):
    import lc_acceptance as LA
    root = tree()
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    tempfile.tempdir = BOX
    tmp = tempfile.mkdtemp(prefix='b04_%d_' % port, dir=BOX)
    return LA, LA.Srv(root, port, tmp), root


def save(name, obj):
    p = os.path.join(BOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def q(db, sql, *a):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    try:
        return [dict(x) for x in c.execute(sql, a)]
    finally:
        c.close()


def x(db, sql, *a):
    c = sqlite3.connect(db)
    try:
        c.execute(sql, a)
        c.commit()
    finally:
        c.close()


def cands(db, n=8):
    rows = q(db, "SELECT m.id AS mid, (SELECT MIN(s.id) FROM model_ie_stage s WHERE s.model_id=m.id) AS sid,"
                 " (SELECT MIN(a.header_id) FROM ob_articles a WHERE a.model_id=m.id) AS hid"
                 " FROM model m WHERE EXISTS(SELECT 1 FROM model_ie_stage s WHERE s.model_id=m.id)"
                 " AND EXISTS(SELECT 1 FROM ob_articles a WHERE a.model_id=m.id AND a.header_id IS NOT NULL AND TRIM(COALESCE(a.art,''))<>'')"
                 " AND EXISTS(SELECT 1 FROM model_ie_process p WHERE p.model_id=m.id)"
                 " ORDER BY m.id LIMIT ?", n)
    for r in rows:
        x(db, "UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B04_M%d' % r['mid'], r['mid'])
    return rows


def login(br, srv, LA, role, lang=None):
    ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
    pg = ctx.new_page()
    pg.goto(srv.base + '/login')
    st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                     [LA.USERS[role][0], LA.PW])
    if lang:
        pg.evaluate("(l)=>{try{localStorage.setItem('atlas_lang',l)}catch(e){}}", lang)
    return ctx, pg, st


def api(LA, srv, role):
    return LA.Client(srv, role)


def approve(cm, ce, mid, sid, db, uid_ed):
    cm.call('POST', '/api/model/%d/assign' % mid, {'user_id': uid_ed})
    ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': EOLR})
    rid = q(db, "SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", sid)
    if not rid:
        return None
    rid = rid[0]['id']
    st, j = cm.call('POST', '/api/ie/review/%d/approve' % rid, {})
    if j.get('need_lock_confirm'):
        cm.call('POST', '/api/ie/review/%d/approve' % rid, {'confirm': True, 'confirm_other': True})
    return rid


VIS = """(sel)=>{const e=document.querySelector(sel); if(!e) return {exists:false};
  const cs=getComputedStyle(e); return {exists:true, visible: e.offsetParent!==null && cs.visibility!=='hidden' && cs.display!=='none',
  text:(e.innerText||'').trim(), disabled: !!e.disabled, bg: cs.backgroundColor, color: cs.color};}"""


def vis(pg, sel):
    try:
        return pg.evaluate(VIS, sel)
    except Exception as e:
        return {'exists': None, 'err': str(e)[:120]}


DELAY_JS = """(() => { const of = window.fetch; window.__b04 = {pat: null, ms: 0, method: null};
  window.fetch = function(u, o) { const s = String(u && u.url || u); const m = ((o && o.method) || 'GET').toUpperCase();
    const d = window.__b04; if (d.pat && s.indexOf(d.pat) >= 0 && (!d.method || d.method === m))
      return new Promise(res => setTimeout(() => res(of.apply(this, [u, o])), d.ms));
    return of.apply(this, [u, o]); }; })();"""
# 頁面裡的 fetch 包一層延遲(在瀏覽器那一邊等,不卡住量測那一邊;route 裡 time.sleep 會把 sync playwright 一起卡住)


def has_text(t):
    t = (t or '').strip()
    return bool(t) and not re.fullmatch(r'⟪[^⟫]*⟫', t)


# ───────────────────────── k5(第 46 條 K5 / K8)─────────────────────────
def k5():
    import _c976_check as CK
    import _c953_whitelist as W
    LA, srv, root = start(5951)
    out = {'head': head(), 'tree': root, 'base': srv.base}
    try:
        CK.BASE, CK.USER, CK.PW = srv.base, LA.USERS['manager'][0], LA.PW
        got = CK.k5()
        rows = {r['條']: r for r in CK.ROWS}
        out['實得'] = got
        for k in ('K5', 'K8'):
            r = rows.get(k)
            out[k] = {'ok': bool(r and r['過']), 'got': (r['實得'] if r else '沒有量到') + '(沙盒站 %s,%s 登入;判準與 _c976_check.py 同一支函式)' % (srv.base, CK.USER)}
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:400])
    finally:
        srv.stop()
    save('b04_k5.json', out)
    return 0


# ───────────────────────── states(第 48 條 第七部)─────────────────────────
def states():
    LA, srv, root = start(5952)
    db = srv.db
    out = {'head': head(), 'tree': root, 'base': srv.base}
    shots = os.path.join(BOX, 'b04_states_shots')
    if os.path.isdir(shots):
        shutil.rmtree(shots)
    os.makedirs(shots)
    R = {}
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = api(LA, srv, 'manager'), api(LA, srv, 'editor')
        with sync_playwright() as p:
            br = p.chromium.launch()
            # 無分派(editor):還沒分派任何東西時 editor 開 /ie-list
            ctx, pg, _ = login(br, srv, LA, 'editor')
            pg.goto(srv.base + '/ie-list')
            pg.wait_for_timeout(4000)
            body = pg.evaluate('()=>document.body.innerText')
            pg.screenshot(path=os.path.join(shots, '無分派_editor_ie-list.png'))
            want = '目前沒有分派給你的型體'
            R['無分派(editor)'] = {'ok': want in body, 'got': 'editor(沙盒 0 筆分派)開 /ie-list:頁面含「%s」%s;st.noassign 那一句在 html 裡被引用 %d 處' % (
                want, want in body, sum(io.open(os.path.join(root, f), encoding='utf-8', errors='replace').read().count("'st.noassign'") for f in os.listdir(root) if f.endswith('.html')))}
            ctx.close()
            # 分派 M0、M1;M1 通過(鎖定版);M2 送審後駁回
            M0, M1, M2 = cs[0], cs[1], cs[2]
            cm.call('POST', '/api/model/%d/assign' % M0['mid'], {'user_id': uid_ed})
            approve(cm, ce, M1['mid'], M1['sid'], db, uid_ed)
            cm.call('POST', '/api/model/%d/assign' % M2['mid'], {'user_id': uid_ed})
            ce.call('POST', '/api/model/%d/review/submit' % M2['mid'], {'stage_id': M2['sid'], 'eolr': EOLR})
            rj = q(db, "SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending'", M2['sid'])
            if rj:
                cm.call('POST', '/api/ie/review/%d/reject' % rj[0]['id'], {'reason': 'B04 駁回測試原因'})
            out['資料'] = {'M0': M0, 'M1(通過=鎖定版)': M1, 'M2(駁回)': M2}

            def edit_url(m):
                return srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (m['mid'], EOLR)

            # 載入中:把 /api/model/<id>/ie 延遲 8 秒,看骨架列
            ctx, pg, _ = login(br, srv, LA, 'editor')
            ctx.add_init_script(DELAY_JS + "window.__b04.pat='/ie?eolr=';window.__b04.ms=8000;")
            pg.goto(edit_url(M0), wait_until='commit')
            sk = None
            for _ in range(30):
                pg.wait_for_timeout(200)
                try:
                    sk = pg.evaluate("()=>({skel:document.querySelectorAll('#grid .skel').length, st:!!document.getElementById('st-loading'), txt:(document.getElementById('grid')||{}).innerText||''})")
                except Exception:
                    sk = None
                if sk and sk['st']:
                    break
            pg.screenshot(path=os.path.join(shots, '載入中.png'))
            R['載入中'] = {'ok': bool(sk and sk['st'] and sk['skel'] > 0), 'got': '延遲 /api/model/%d/ie 期間:#st-loading %s、骨架列 .skel %s 條、文字 %r' % (M0['mid'], (sk or {}).get('st'), (sk or {}).get('skel'), ((sk or {}).get('txt') or '')[:30])}
            ctx.close()
            # 分區 0 列 / 存檔中 / 存檔成功 / 存檔失敗 / 必填未填 / 離線 —— M0(editor 分派到、草稿)
            dbz = {r['zone'] for r in q(db, "SELECT DISTINCT zone FROM model_ie_process WHERE model_id=? AND segment='cutting'", M0['mid'])}
            ctx, pg, _ = login(br, srv, LA, 'editor')
            ctx.add_init_script(DELAY_JS)
            pg.goto(edit_url(M0))
            pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
            pg.wait_for_timeout(1500)
            zinfo = pg.evaluate("""()=>{const by={}; document.querySelectorAll('#grid tr[data-zone]').forEach(t=>{const z=t.getAttribute('data-zone');
                 by[z]=by[z]||{all:0,newrow:0}; by[z].all++; if(t.getAttribute('data-newrow')==='1') by[z].newrow++;}); return by;}""")
            empty_z = [z for z, v in zinfo.items() if z not in dbz]
            okz = bool(empty_z) and all(zinfo[z]['all'] == zinfo[z]['newrow'] >= 1 for z in empty_z)
            pg.screenshot(path=os.path.join(shots, '分區0列.png'), full_page=True)
            R['分區 0 列'] = {'ok': okz,
                            'got': 'M%d cutting:庫裡有列的分區 %s;畫面上庫裡 0 列的分區 %d 個 %s(各區 tr 數 / 其中常駐空白新增列 data-newrow 數:%s)' % (
                                M0['mid'], sorted(dbz), len(empty_z), empty_z[:6], {z: zinfo[z] for z in empty_z[:6]})}
            # 存檔中:POST ie_rows 在頁面那一邊延遲 5 秒;改一格再按存檔
            cell = pg.evaluate("""()=>{const i=[...document.querySelectorAll('#grid input')].find(i=>!i.disabled&&!i.readOnly&&i.offsetParent&&i.type!=='checkbox'); if(!i) return null; i.setAttribute('data-b04','1'); return {v:i.value, name:i.name||i.getAttribute('data-f')||''};}""")
            out['存檔改的格'] = cell
            ok_cell = False
            if cell:
                inp = pg.locator('input[data-b04="1"]')
                inp.click()
                inp.fill('7')
                inp.press('Tab')
                ok_cell = True
            pg.evaluate("()=>{window.__b04.pat='/ie_rows'; window.__b04.method='POST'; window.__b04.ms=5000;}")
            pg.locator('#btn-save').click()
            pg.wait_for_timeout(800)
            during = vis(pg, '#btn-save')
            pg.screenshot(path=os.path.join(shots, '存檔中.png'))
            R['存檔中'] = {'ok': ok_cell and during.get('disabled') is True and '儲存中' in (during.get('text') or ''),
                         'got': '改一格(%s)→ 按存檔,POST 延遲期間 #btn-save disabled=%s 字=%r' % (ok_cell, during.get('disabled'), during.get('text'))}
            t_ok = None
            ok_seen = None
            for i in range(40):
                pg.wait_for_timeout(250)
                m = vis(pg, '#msg')
                cls = pg.evaluate("()=>document.getElementById('msg').className")
                if ok_seen is None and m.get('visible') and 'ok' in cls.split():
                    ok_seen = dict(m, cls=cls, t=time.time())
                if ok_seen and not (m.get('visible') and m.get('text')):
                    t_ok = time.time() - ok_seen['t']
                    break
            pg.screenshot(path=os.path.join(shots, '存檔成功.png'))
            R['存檔成功'] = {'ok': bool(ok_seen) and 'rgb(' in (ok_seen or {}).get('bg', '') and t_ok is not None and t_ok <= 3.6,
                         'got': '存檔成功提示:出現 %s、底色 %s、字 %r;出現後 %s 秒消失(看 10 秒)' % (bool(ok_seen), (ok_seen or {}).get('bg'), ((ok_seen or {}).get('text') or '')[:40], ('%.1f' % t_ok) if t_ok is not None else '★沒消失')}
            pg.evaluate("()=>{window.__b04.pat=null;}")
            # 存檔失敗:伺服器內部錯(Flask 沒接住的例外 ⇒ 預設的 HTML 500 頁);看紅條、人看不看得懂、有沒有堆疊 / HTML
            pg.route('**/api/model/*/ie_rows', lambda r: r.fulfill(status=500, content_type='text/html; charset=utf-8',
                     body='<!doctype html>\n<html lang=en>\n<title>500 Internal Server Error</title>\n<h1>Internal Server Error</h1>\n<p>The server encountered an internal error and was unable to complete your request. Either the server is overloaded or there is an error in the application.</p>\n') if r.request.method == 'POST' else r.continue_())
            if cell:
                inp = pg.locator('#grid input:not([disabled])').first
                pg.evaluate("""()=>{const i=[...document.querySelectorAll('#grid input')].find(i=>!i.disabled&&!i.readOnly&&i.offsetParent&&i.type!=='checkbox'); if(i) i.setAttribute('data-b04','2');}""")
                pg.locator('input[data-b04="2"]').fill('8')
                pg.locator('input[data-b04="2"]').press('Tab')
            pg.locator('#btn-save').click()
            pg.wait_for_timeout(2000)
            fm = vis(pg, '#msg')
            fcls = pg.evaluate("()=>document.getElementById('msg').className")
            pg.screenshot(path=os.path.join(shots, '存檔失敗.png'))
            stack = bool(re.search(r'Traceback|File "|line \d+|<html|<h1|<!doctype|Internal Server Error', fm.get('text') or '', re.I))
            R['存檔失敗'] = {'ok': fm.get('visible') and 'err' in fcls.split() and not stack,
                         'got': '後端回 500(Flask 預設 HTML 錯誤頁):#msg 可見 %s、class %r、底色 %s、畫面字 %r;畫面含堆疊字樣 %s' % (fm.get('visible'), fcls, fm.get('bg'), (fm.get('text') or '')[:120], stack)}
            pg.unroute('**/api/model/*/ie_rows')
            # 離線
            ctx.set_offline(True)
            pg.evaluate("()=>window.dispatchEvent(new Event('offline'))")
            pg.wait_for_timeout(1500)
            ob, rb = vis(pg, '#offbar'), vis(pg, '#btn-retry')
            pg.screenshot(path=os.path.join(shots, '離線.png'))
            R['離線'] = {'ok': ob.get('visible') and rb.get('visible') and has_text(rb.get('text')),
                       'got': '瀏覽器離線:#offbar 可見 %s 字 %r;#btn-retry 可見 %s 字 %r' % (ob.get('visible'), (ob.get('text') or '')[:40], rb.get('visible'), rb.get('text'))}
            ctx.set_offline(False)
            # 必填未填:畫面按送審(8-4-2 送審不擋)
            pg.goto(edit_url(M0))
            pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
            pg.wait_for_timeout(1500)
            sbtn = vis(pg, '#btn-submit-review')
            if sbtn.get('visible'):
                pg.locator('#btn-submit-review').click()
                for _ in range(10):
                    pg.wait_for_timeout(500)
                    if pg.locator('#atlas-dlg-ok').count():
                        pg.locator('#atlas-dlg-ok').click()
                        break
            red = 0
            for _ in range(20):             # 紅框 = `.bad`(ie_model_edit.html L248 那一條 CSS);逐 150ms 看 3 秒取最大值
                pg.wait_for_timeout(150)
                red = max(red, pg.evaluate("()=>document.querySelectorAll('#grid .bad').length"))
            bn = vis(pg, '#badnote')
            mm = vis(pg, '#msg')
            pg.screenshot(path=os.path.join(shots, '必填未填.png'), full_page=True)
            txt = (bn.get('text') or '') + ' ' + (mm.get('text') or '')
            named = bool(re.search(r'第 ?\d+ ?道', txt))
            only_generic = ('有欄位未填' in txt) and not named
            R['必填未填'] = {'ok': sbtn.get('visible') and named and red > 0 and not only_generic,
                         'got': '按送審(#btn-submit-review 可見 %s):訊息 %r;指名到哪一道 %s;紅框格 %d;只說「有欄位未填」%s' % (sbtn.get('visible'), txt.strip()[:160], named, red, only_generic)}
            ctx.close()
            # 權限不足:viewer 開 M0
            ctx, pg, _ = login(br, srv, LA, 'viewer')
            pg.goto(edit_url(M0))
            pg.wait_for_timeout(5000)
            ents = {s: vis(pg, s) for s in ('#btn-save', '#btn-save-as', '#btn-submit-review')}
            dis = pg.evaluate("()=>[...document.querySelectorAll('button')].filter(b=>b.offsetParent&&b.disabled).map(b=>b.id||b.innerText.trim()).slice(0,10)")
            pg.screenshot(path=os.path.join(shots, '權限不足_viewer.png'))
            R['權限不足'] = {'ok': all(not v.get('visible') for v in ents.values()) and not dis,
                         'got': 'viewer 開 /ie-edit M%d:存檔 / 另存 / 送審 可見 %s;看得見但 disabled 的鈕 %s' % (M0['mid'], {k: v.get('visible') for k, v in ents.items()}, dis or '無')}
            ctx.close()
            # 鎖定版:editor 開 M1(唯一一版就是通過版)
            ctx, pg, _ = login(br, srv, LA, 'editor')
            pg.goto(edit_url(M1))
            pg.wait_for_timeout(5000)
            lb = vis(pg, '#lockbar')
            gray = pg.evaluate("""()=>{const a=[...document.querySelectorAll('#grid input')].filter(i=>i.offsetParent); return {n:a.length, disabled:a.filter(i=>i.disabled||i.readOnly).length, bgs:[...new Set(a.slice(0,30).map(i=>getComputedStyle(i).backgroundColor))]};}""")
            pg.screenshot(path=os.path.join(shots, '鎖定版.png'))
            want = '本版已鎖定,不可修改'
            lt = lb.get('text') or ''
            R['鎖定版'] = {'ok': lb.get('visible') and (want in lt or want.replace(',', '，') in lt) and gray['n'] > 0 and gray['disabled'] == gray['n'],
                         'got': '開通過版 M%d:#lockbar 可見 %s 底色 %s 字 %r;規格字面【%s】在 %s;輸入格 %d 格、鎖住 %d、底色 %s' % (M1['mid'], lb.get('visible'), lb.get('bg'), lt[:80], want, want in lt or want.replace(',', '，') in lt, gray['n'], gray['disabled'], gray['bgs'][:4])}
            # 已駁回:editor 開 M2
            pg.goto(edit_url(M2))
            pg.wait_for_timeout(5000)
            rb2 = vis(pg, '#rejectbar')
            ed = pg.evaluate("""()=>{const a=[...document.querySelectorAll('#grid input')].filter(i=>i.offsetParent); return {n:a.length, editable:a.filter(i=>!i.disabled&&!i.readOnly).length};}""")
            pg.screenshot(path=os.path.join(shots, '已駁回.png'))
            R['已駁回'] = {'ok': rb2.get('visible') and ('駁回' in (rb2.get('text') or '')) and ed['editable'] > 0,
                         'got': '駁回後開 M%d:#rejectbar 可見 %s 字 %r;輸入格 %d、可編輯 %d' % (M2['mid'], rb2.get('visible'), (rb2.get('text') or '')[:80], ed['n'], ed['editable'])}
            ctx.close()
            # 無 Model:/models 上 manager 新增一個鞋型(還沒建 Model)⇒ 那一組的字面 + 新增鈕;editor 那一頁新增 Model 鈕數
            res = {}
            ctx, pg, _ = login(br, srv, LA, 'manager')
            pg.goto(srv.base + '/models')
            pg.wait_for_timeout(4000)
            shoe = 'B04空鞋型'
            if pg.locator('#nShoe').count():
                pg.locator('#nShoe').fill(shoe)
                pg.locator('#btn-add-shoe').click()
                pg.wait_for_timeout(1500)
            grp = pg.evaluate("""(s)=>{const t=document.body.innerText; const i=t.lastIndexOf(s); return i<0? null : t.slice(i, i+120);}""", shoe)   # 最後一處 = 鞋型那一組(第一處是提示列)
            addm = pg.evaluate("()=>[...document.querySelectorAll('button')].filter(b=>b.offsetParent&&b.innerText.indexOf('新增 Model')>=0).length")
            pg.screenshot(path=os.path.join(shots, '無Model_manager.png'), full_page=True)
            res['manager'] = {'那一組的字': grp, '新增 Model 鈕(看得見)': addm}
            ctx.close()
            ctx, pg, _ = login(br, srv, LA, 'editor')
            pg.goto(srv.base + '/models')
            pg.wait_for_timeout(4000)
            res['editor'] = {'新增鞋型輸入格看得見': vis(pg, '#nShoe').get('visible'),
                             '新增 Model 鈕(看得見)': pg.evaluate("()=>[...document.querySelectorAll('button')].filter(b=>b.offsetParent&&b.innerText.indexOf('新增 Model')>=0).length")}
            pg.screenshot(path=os.path.join(shots, '無Model_editor.png'))
            ctx.close()
            want = '這個鞋型還沒有 Model'
            R['無 Model'] = {'ok': bool(grp and want in grp) and addm >= 1 and res['editor']['新增 Model 鈕(看得見)'] == 0,
                           'got': '/models:%s(要:字面 + 只有 manager 看得到新增鈕)' % res}
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out.update(R)
    save('b04_states.json', out)
    return 0


# ───────────────────────── saveas(第 49 條 2-3 / 8-2-a)─────────────────────────
STAGE_TABLES = None


def stage_tables(db):
    """一個版本 = 三張表(工序 + 合併群組 + 群組人數):找帶 stage_id 的 model_ie_* 表。"""
    ts = [r['name'] for r in q(db, "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'model_ie_%'")]
    return [t for t in ts if 'stage_id' in [c['name'] for c in q(db, 'PRAGMA table_info(%s)' % t)] and t != 'model_ie_stage_approved']


def snap(db, tables, sid):
    out = {}
    for t in tables:
        cols = [c['name'] for c in q(db, 'PRAGMA table_info(%s)' % t) if c['name'] not in ('id',)]
        rows = q(db, 'SELECT %s FROM %s WHERE stage_id=? ORDER BY %s' % (','.join(cols), t, ','.join(cols)), sid)
        out[t] = rows
    # 第三張:model_ie_post_value(掛 row_id → model_ie_process.id)
    out['model_ie_post_value'] = q(db, 'SELECT p.segment, p.zone, p.seq, v.post_op_id, v.std, v.act FROM model_ie_post_value v'
                                       ' JOIN model_ie_process p ON p.id=v.row_id WHERE p.stage_id=? ORDER BY 1,2,3,4', sid)
    return out


def count3(db, mid):
    return {'model_ie_process': q(db, 'SELECT COUNT(*) n FROM model_ie_process WHERE model_id=?', mid)[0]['n'],
            'model_ie_process_group': q(db, 'SELECT COUNT(*) n FROM model_ie_process_group WHERE model_id=?', mid)[0]['n'],
            'model_ie_post_value': q(db, 'SELECT COUNT(*) n FROM model_ie_post_value v JOIN model_ie_process p ON p.id=v.row_id WHERE p.model_id=?', mid)[0]['n']}


def snapdiff(a, b):
    """逐表逐列逐格比;回 {表: [(列號, 欄, 改前, 改後)…]}(最多各 5 筆)。"""
    d = {}
    for t in a:
        if len(a[t]) != len(b.get(t, [])):
            d[t] = ['列數 %d → %d' % (len(a[t]), len(b.get(t, [])))]
            continue
        for i, (r0, r1) in enumerate(zip(a[t], b[t])):
            for k in r0:
                if r0[k] != r1.get(k):
                    d.setdefault(t, []).append((i, k, r0[k], r1.get(k)))
        if t in d:
            d[t] = d[t][:5]
    return d


def saveas():
    LA, srv, root = start(5953)
    db = srv.db
    out = {'head': head(), 'tree': root, 'base': srv.base}
    shots = os.path.join(BOX, 'b04_saveas_shots')
    if os.path.isdir(shots):
        shutil.rmtree(shots)
    os.makedirs(shots)
    R = {}
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = api(LA, srv, 'manager'), api(LA, srv, 'editor')
        # K > 0 要有合併群組:挑第一個那一版就有 model_ie_process_group 列的候選
        M = [c for c in cs if q(db, 'SELECT COUNT(*) n FROM model_ie_process_group WHERE model_id=? AND stage_id=?', c['mid'], c['sid'])[0]['n'] > 0][0]
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})
        tabs = ['model_ie_process', 'model_ie_process_group']       # 工序 / 合併群組(都帶 stage_id);第三張見 post_value(掛 row_id)
        out['三張表'] = tabs
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, _ = login(br, srv, LA, 'editor')
            # ① 走殼:/app#ie → 總表 → 雙擊 Model
            pg.goto(srv.base + '/app#ie')
            pg.wait_for_timeout(4000)
            fr = None
            for f in pg.frames:
                try:
                    if f.locator('tr.mrow[data-model="%d"] td.mk' % M['mid']).count():
                        fr = f
                        break
                except Exception:
                    pass
            path = '殼 /app#ie'
            if fr is None:
                # 總表分頁籤:逐頁籤找
                for f in pg.frames:
                    try:
                        n = f.locator('#gtabs button.gtab').count()
                    except Exception:
                        n = 0
                    for i in range(n):
                        f.locator('#gtabs button.gtab').nth(i).click()
                        f.wait_for_timeout(500)
                        if f.locator('tr.mrow[data-model="%d"] td.mk' % M['mid']).count():
                            fr = f
                            break
                    if fr:
                        break
            if fr is None:
                path = '★殼裡的總表找不到 Model %d 那一列' % M['mid']
            else:
                fr.locator('tr.mrow[data-model="%d"] td.mk' % M['mid']).first.dblclick()
                fr.wait_for_timeout(5000)
            ef = None
            for f in pg.frames:
                if '/ie-edit' in f.url:
                    ef = f
            out['走的路'] = path + (' → 雙擊 → %s' % ef.url if ef else ' → ★沒進到 /ie-edit')
            pg.screenshot(path=os.path.join(shots, '01_editor_殼進編輯頁.png'))
            if ef is None:
                for k in ('①', '②', '③', '④'):
                    R[k] = {'name': k, 'ok': False, 'got': out['走的路']}
                raise RuntimeError('沒進到編輯頁')
            ef.wait_for_selector('#grid tr[data-zone]', timeout=30000)
            opts = ef.evaluate("()=>{const s=document.getElementById('stage-sel'); return s? s.options.length : 0}")
            wd = ef.evaluate(VIS, '#btn-withdraw-review')
            pile = '可編輯' if opts > 0 and not wd.get('visible') else ('送審中' if wd.get('visible') else '沒有版')
            b1, b2 = ef.evaluate(VIS, '#btn-save-as'), ef.evaluate(VIS, '#btn-save')
            ok1 = pile == '可編輯' and b1.get('visible') and b2.get('visible') and has_text(b1.get('text')) and has_text(b2.get('text'))
            R['①'] = {'name': '① 走殼 → 總表 → 雙擊 Model → editor 真畫面:#btn-save-as 與 #btn-save 兩顆 offsetParent ≠ null 且有字(分母 = 可編輯的那一版)',
                      'ok': ok1, 'got': '%s;全母體 1 顆(editor 分派到的 Model %d):版下拉 %d 個選項、撤回鈕可見 %s ⇒ 堆 %s;另存 可見 %s 字 %r;存檔 可見 %s 字 %r' % (
                          out['走的路'], M['mid'], opts, wd.get('visible'), pile, b1.get('visible'), b1.get('text'), b2.get('visible'), b2.get('text'))}
            # ② 三語
            langs = {}
            for lang in ('zh', 'en', 'vi'):
                ok = ef.evaluate("""(l)=>{ if(window.AtlasI18n && AtlasI18n.setLang){ AtlasI18n.setLang(l); return true;} return false; }""", lang)
                ef.wait_for_timeout(800)
                langs[lang] = {'切得到': ok, '另存': ef.evaluate(VIS, '#btn-save-as').get('text'), '存檔': ef.evaluate(VIS, '#btn-save').get('text')}
            ef.evaluate("()=>{ if(window.AtlasI18n && AtlasI18n.setLang) AtlasI18n.setLang('zh'); }")
            ef.wait_for_timeout(500)
            R['②'] = {'name': '② 三語各切一次,兩顆的 innerText 都 ≠ 空(且不是 ⟪鍵⟫ 佔位)', 'ok': all(v['切得到'] and has_text(v['另存']) and has_text(v['存檔']) for v in langs.values()),
                      'got': '%s' % langs}
            # ③ 另存:跳輸入框 → 命名 → 三張表 N/M/K → 2N/2M/2K
            sid0 = q(db, 'SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id', M['mid'])
            cur = ef.evaluate("()=>{const s=document.getElementById('stage-sel'); return s? s.value : null}")
            cnt0 = count3(db, M['mid'])
            src_before = snap(db, tabs, int(cur)) if cur else None
            ef.locator('#btn-save-as').click()
            ef.wait_for_timeout(1200)
            dlg = ef.locator('#atlas-dlg-input').count()
            nm = 'B04另存_%d' % int(time.time())
            if dlg:
                ef.locator('#atlas-dlg-input').fill(nm)
                ef.locator('#atlas-dlg-ok').click()
                ef.wait_for_timeout(4000)
            pg.screenshot(path=os.path.join(shots, '02_另存後.png'))
            new = q(db, 'SELECT id, stage_name FROM model_ie_stage WHERE model_id=? AND stage_name=?', M['mid'], nm)
            cnt1 = count3(db, M['mid'])
            K = {t: (cnt0[t], cnt1[t]) for t in cnt0}
            dbl = all(cnt1[t] == 2 * cnt0[t] for t in cnt0)
            kpos = all(cnt0[t] > 0 for t in cnt0)
            R['③'] = {'name': '③ 按【另存新檔】真的跳出輸入框;命名後三張表 N/M/K → 2N/2M/2K,K > 0;存進去的名字 = 打的字',
                      'ok': bool(dlg) and bool(new) and dbl and kpos,
                      'got': '輸入框出現 %s;新版 %s(名字逐字 = 打的字 %s);Model 路的三張(工序 model_ie_process / 合併群組 model_ie_process_group / 第三張 model_ie_post_value —— Model 路沒有獨立的「群組人數」表,另存複製的是 post 值,見 create_model_ie_stage docstring)列數 改前→改後 %s(Model %d 原本 %d 版:%s)' % (
                          bool(dlg), new, bool(new), K, M['mid'], len(sid0), [s['id'] for s in sid0])}
            # ④ 新版改一格 → 舊版三張表逐格一字不動
            ok4, got4 = False, '沒有新版'
            if new and cur:
                ef.wait_for_selector('#grid tr[data-zone]', timeout=30000)
                ef.wait_for_timeout(1500)
                now_sel = ef.evaluate("()=>{const s=document.getElementById('stage-sel'); return s? s.value : null}")
                ef.evaluate("""()=>{const i=[...document.querySelectorAll('#grid input')].find(i=>!i.disabled&&!i.readOnly&&i.offsetParent&&i.type!=='checkbox'); if(i) i.setAttribute('data-b04','4');}""")
                loc = ef.locator('input[data-b04="4"]')
                if loc.count():
                    old_v = loc.input_value()
                    loc.fill('9' if old_v != '9' else '8')
                    loc.press('Tab')
                    ef.locator('#btn-save').click()
                    ef.wait_for_timeout(4000)
                src_after = snap(db, tabs, int(cur))
                new_after = snap(db, tabs, int(new[0]['id']))
                skip = ('stage_id', 'updated_at', 'row_version', 'created_at', 'updated_by', 'created_by')
                diff_new = sum(1 for t in src_after for a, b in zip(src_after[t], new_after[t]) if {k: v for k, v in a.items() if k not in skip} != {k: v for k, v in b.items() if k not in skip})
                dd = snapdiff(src_before, src_after)
                ok4 = not dd and diff_new > 0
                got4 = '畫面停在新版 %s(新版 id %s);改一格按存檔後:舊版 %s 三張表逐格與改前相同 %s(不同處 %s);新版與舊版不同的列 %d(證明那一格真的存進新版)' % (now_sel, new[0]['id'], cur, not dd, dd or '無', diff_new)
            pg.screenshot(path=os.path.join(shots, '03_新版改一格後.png'))
            R['④'] = {'name': '④ 新版改一格,舊版三張表逐格一字不動', 'ok': ok4, 'got': got4}
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out.update(R)
    save('b04_saveas.json', out)
    return 0


# ───────────────────────── roles(第 55 條 8-4)─────────────────────────
def edit_snapshot(db, mid):
    return q(db, 'SELECT * FROM model_ie_process WHERE model_id=? ORDER BY id', mid)


def roles():
    LA, srv, root = start(5954)
    db = srv.db
    out = {'head': head(), 'tree': root, 'base': srv.base}
    shots = os.path.join(BOX, 'b04_roles_shots')
    if os.path.isdir(shots):
        shutil.rmtree(shots)
    os.makedirs(shots)
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = api(LA, srv, 'manager'), api(LA, srv, 'editor')
        M, M2 = cs[0], cs[1]
        approve(cm, ce, M['mid'], M['sid'], db, uid_ed)                         # M:通過版 A
        st, j = ce.call('POST', '/api/model/%d/ie_stages' % M['mid'], {'stage_name': 'B04草稿', 'source_stage_id': M['sid']})
        B = j.get('stage_id')                                                    # M:草稿 B(2 版)
        cm.call('POST', '/api/model/%d/assign' % M2['mid'], {'user_id': uid_ed})
        n_versions = len(q(db, 'SELECT id FROM model_ie_stage WHERE model_id=?', M['mid']))
        out['資料'] = {'M': M['mid'], '通過版': M['sid'], '草稿': B, '版本數': n_versions, 'M2(送審中,給 manager 按通過)': M2['mid']}
        z0 = q(db, "SELECT zone, seq FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' ORDER BY id LIMIT 1", M['mid'], B)

        M3 = cs[2]
        cm.call('POST', '/api/model/%d/assign' % M3['mid'], {'user_id': uid_ed})

        def fresh_pending(mm):
            ce.call('POST', '/api/model/%d/review/submit' % mm['mid'], {'stage_id': mm['sid'], 'eolr': EOLR})
            r = q(db, "SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", mm['sid'])
            return r[0]['id'] if r else None
        res = {}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ('admin', 'manager', 'editor', 'viewer'):
                rr = {}
                ctx, pg, _ = login(br, srv, LA, role)
                # ── 看得到什麼(8-4-12【一】;viewer 審核記錄那一格 8-4-25 改成看得到)──
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (M['mid'], EOLR))
                pg.wait_for_timeout(5000)
                opts = pg.evaluate("()=>{const s=document.getElementById('stage-sel'); return s? [...s.options].map(o=>o.value) : null}")
                n_inputs = pg.evaluate("()=>[...document.querySelectorAll('#grid input,#grid select')].filter(i=>i.offsetParent&&!i.disabled&&!i.readOnly).length")
                pg.screenshot(path=os.path.join(shots, '%s_ie-edit.png' % role))
                pg.goto(srv.base + '/ie/reviews')
                pg.wait_for_timeout(3500)
                hist = vis(pg, '#tab-hist')
                okbtn = pg.evaluate("()=>[...document.querySelectorAll('.b-ok')].filter(b=>b.offsetParent).length")
                pg.screenshot(path=os.path.join(shots, '%s_reviews.png' % role))
                want_v = 1 if role == 'viewer' else n_versions
                n_opt = len(opts) if opts is not None else 0
                rr['看得到什麼'] = {'ok': n_opt == want_v and bool(hist.get('visible')),
                                'got': '/ie-edit M%d 版本下拉 %s 個選項(要 %d;共 %d 版)%s;/ie/reviews 審核記錄頁籤 #tab-hist 看得見 %s(要:四角色都看得到,8-4-25)' % (
                                    M['mid'], n_opt, want_v, n_versions, '' if opts is not None else '(#stage-sel 不在 DOM)', hist.get('visible'))}
                # ── 按得動什麼(8-4 那張表【可做】那一欄)──
                if role == 'admin':
                    pg.goto(srv.base + '/admin/users')
                    pg.wait_for_timeout(3000)
                    btn = pg.locator('button:has-text("+ 建")')
                    labels = [btn.nth(i).inner_text() for i in range(btn.count())]
                    made = False
                    mb = [i for i, t in enumerate(labels) if 'manager' in t.lower() or '主管' in t or '管理' in t]
                    if mb:
                        btn.nth(mb[0]).click()
                        pg.wait_for_timeout(800)
                        pg.locator('#f-username').fill('b04newmgr')
                        pg.locator('#f-displayname').fill('b04newmgr')
                        pg.locator('#f-password').fill('b04-pass-2026')
                        pg.locator('button:has-text("儲存")').first.click()
                        pg.wait_for_timeout(2000)
                        made = bool(q(db, "SELECT 1 FROM sys_users WHERE username='b04newmgr' AND role='manager'"))
                    pg.screenshot(path=os.path.join(shots, 'admin_建manager.png'))
                    rr['按得動什麼'] = {'ok': made, 'got': '可做【建 manager】:/admin/users 建立鈕 %s;按【建 manager】填好按儲存 ⇒ 庫裡多一列 role=manager %s' % (labels, made)}
                elif role == 'manager':
                    rid = fresh_pending(M2)
                    pg.goto(srv.base + '/ie/reviews')
                    pg.wait_for_timeout(3000)
                    clicked = False
                    b = pg.locator('button.b-ok[onclick="approve(%d)"]' % rid) if rid else None
                    if b is not None and b.count():
                        b.first.click()
                        for _ in range(3):
                            pg.wait_for_timeout(800)
                            if pg.locator('#atlas-dlg-ok').count():
                                pg.locator('#atlas-dlg-ok').click()
                        pg.wait_for_timeout(2500)
                        clicked = True
                    stt = (q(db, 'SELECT status FROM ie_review WHERE id=?', rid) or [{}])[0].get('status') if rid else None
                    pg.goto(srv.base + '/models')
                    pg.wait_for_timeout(3000)
                    addm = pg.evaluate("()=>[...document.querySelectorAll('button')].filter(b=>b.offsetParent&&(b.innerText.indexOf('新增 Model')>=0||b.innerText.indexOf('新增鞋型')>=0||b.innerText.indexOf('掛 ART')>=0)).length")
                    pg.screenshot(path=os.path.join(shots, 'manager_models.png'))
                    rr['按得動什麼'] = {'ok': clicked and stt == 'approved' and addm > 0,
                                    'got': '可做【審核】:/ie/reviews 按【確認通過】(review %s)⇒ 庫裡 status %r;可做【建鞋型/Model、掛 ART】:/models 入口鈕 %d 顆' % (rid, stt, addm)}
                elif role == 'editor':
                    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (M2['mid'], EOLR))
                    pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
                    pg.wait_for_timeout(1500)
                    # 送審中的 M2 先撤回(manager 那一趟已通過;這裡用另一個草稿 Model:M2 已是通過版 ⇒ 改用 M 的草稿 B)
                    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (M['mid'], EOLR))
                    pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
                    pg.wait_for_timeout(1500)
                    before = edit_snapshot(db, M['mid'])
                    pg.evaluate("""()=>{const i=[...document.querySelectorAll('#grid input')].find(i=>!i.disabled&&!i.readOnly&&i.offsetParent&&i.type!=='checkbox'); if(i) i.setAttribute('data-b04','r');}""")
                    loc = pg.locator('input[data-b04="r"]')
                    if loc.count():
                        loc.fill('6' if loc.input_value() != '6' else '5')
                        loc.press('Tab')
                    pg.locator('#btn-save').click()
                    pg.wait_for_timeout(4000)
                    after = edit_snapshot(db, M['mid'])
                    delb = pg.evaluate("()=>[...document.querySelectorAll('#grid .btn-del')].filter(b=>b.offsetParent).length")
                    newr = pg.evaluate("()=>document.querySelectorAll('#grid tr[data-newrow=\"1\"]').length")
                    subm = vis(pg, '#btn-submit-review')
                    pg.screenshot(path=os.path.join(shots, 'editor_edit.png'))
                    rr['按得動什麼'] = {'ok': before != after and delb > 0 and newr > 0 and subm.get('visible'),
                                    'got': '可做【改分派給自己的 Model】:改一格按儲存 ⇒ 庫裡 model_ie_process 有變 %s;【新增/刪除道】:刪除鈕 %d 顆、常駐空白新增列 %d 列;【送審】:送審鈕看得見 %s' % (before != after, delb, newr, subm.get('visible'))}
                else:
                    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (M['mid'], EOLR))
                    pg.wait_for_timeout(5000)
                    rows = pg.evaluate("()=>document.querySelectorAll('#grid tr[data-zone]').length")
                    rr['按得動什麼'] = {'ok': rows > 0 and n_inputs == 0,
                                    'got': '可做【只查】:/ie-edit 畫得出 %d 列;零可改入口(連黃底也不能填):可填的輸入格 %d' % (rows, n_inputs)}
                # ── 該擋的有沒有擋(三層:入口節點 0 / 直打 API 403-405-409 / 回頭查 DB 沒改)──
                blocks = {}
                if role != 'editor':
                    before = edit_snapshot(db, M['mid'])
                    rsp = ctx.request.post(srv.base + '/api/model/%d/ie_rows' % M['mid'], data=json.dumps(
                        {'eolr': EOLR, 'segment': 'cutting', 'stage_id': B, 'rows': [{'zone': z0[0]['zone'], 'seq': z0[0]['seq'], 'note': 'B04'}] if z0 else []}),
                        headers={'Content-Type': 'application/json'})
                    after = edit_snapshot(db, M['mid'])
                    blocks['改 IE 工序'] = {'入口(可填格)': n_inputs, 'API': rsp.status, 'DB 沒改': before == after,
                                         'ok': n_inputs == 0 and rsp.status in (403, 405, 409) and before == after}
                if role != 'manager':
                    rid = fresh_pending(M3)
                    r0 = (q(db, 'SELECT status FROM ie_review WHERE id=?', rid) or [{}])[0].get('status') if rid else None
                    rsp = ctx.request.post(srv.base + '/api/ie/review/%d/approve' % rid, data='{}', headers={'Content-Type': 'application/json'}) if rid else None
                    r1 = (q(db, 'SELECT status FROM ie_review WHERE id=?', rid) or [{}])[0].get('status') if rid else None
                    blocks['審核'] = {'入口(確認通過鈕)': okbtn, 'API': rsp.status if rsp else None, 'DB 沒改': r0 == r1 == 'pending',
                                    'ok': okbtn == 0 and rsp is not None and rsp.status in (403, 405, 409) and r0 == r1 == 'pending'}
                    if rid:     # 送審中的撤回,下一個角色重新送
                        ce.call('POST', '/api/model/%d/review/withdraw' % M3['mid'], {})
                rr['該擋的有沒有擋'] = {'ok': all(v['ok'] for v in blocks.values()) and bool(blocks), 'got': '%s' % blocks}
                res[role] = rr
                ctx.close()
            br.close()
        out.update(res)
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    save('b04_roles.json', out)
    return 0


# ───────────────────────── flow(第 59 條 8-4-8)─────────────────────────
def shell_frame(pg, path='/ie-list'):
    for f in pg.frames:
        if path in f.url:
            return f
    return None


def dlg_ok(pg, fill=None):
    for _ in range(12):
        pg.wait_for_timeout(500)
        if pg.locator('#atlas-dlg-ok').count():
            if fill is not None and pg.locator('#atlas-dlg-input').count():
                pg.locator('#atlas-dlg-input').fill(fill)
            pg.locator('#atlas-dlg-ok').click()
            return True
    return False


def flow():
    LA, srv, root = start(5955)
    db = srv.db
    out = {'head': head(), 'tree': root, 'base': srv.base}
    shots = os.path.join(BOX, 'b04_flow_shots_%s' % time.strftime('%H%M%S'))     # 舊資料夾刪不掉(雲端同步占著)⇒ 每趟另開
    os.makedirs(shots)
    R = {}
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm = api(LA, srv, 'manager')
        # 【IE 總表出現數字】要算得出數字 ⇒ 挑 normal_time 填得最多的那個 Model 與它資料最多的 EOLR
        cs = cands(db, 200)
        M = max(cs, key=lambda c: q(db, 'SELECT COUNT(normal_time) n FROM model_ie_process WHERE model_id=?', c['mid'])[0]['n'])
        FE = EOLR          # 5140 複本 model_ie_process 的 eolr 欄 8,530 列全是 0(2026-10-25 實得)⇒ 畫面照常用 120 開
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})
        out['資料'] = {'M': M, 'EOLR': FE}
        with sync_playwright() as p:
            br = p.chromium.launch()
            # ①②④ manager 走殼
            ctx, pg, _ = login(br, srv, LA, 'manager')
            pg.goto(srv.base + '/app#ie')
            pg.wait_for_timeout(5000)
            fr = shell_frame(pg)
            b = fr.evaluate(VIS, '#btn-review-queue') if fr else {}
            R['①'] = {'name': '① manager 走殼登入 → 那一頁上 #btn-review-queue 看得見且有字', 'ok': bool(b.get('visible')) and has_text(b.get('text')),
                      'got': '殼載的頁 %s;#btn-review-queue 看得見 %s 字 %r' % (fr.url if fr else '★沒有 /ie-list frame', b.get('visible'), b.get('text'))}
            langs = {}
            for lang in ('zh', 'en', 'vi'):
                if fr:
                    fr.evaluate("(l)=>{ if(window.AtlasI18n && AtlasI18n.setLang) AtlasI18n.setLang(l); }", lang)
                    fr.wait_for_timeout(700)
                    langs[lang] = fr.evaluate(VIS, '#btn-review-queue').get('text')
            if fr:
                fr.evaluate("()=>{ if(window.AtlasI18n && AtlasI18n.setLang) AtlasI18n.setLang('zh'); }")
            R['④'] = {'name': '④ 三語各切一次,那顆的 innerText 都 ≠ 空', 'ok': len(langs) == 3 and all(has_text(v) for v in langs.values()), 'got': '%s' % langs}
            pg.screenshot(path=os.path.join(shots, '01_manager_殼.png'))
            ok2, got2 = False, '沒有那顆鈕'
            if fr and b.get('visible'):
                fr.locator('#btn-review-queue').click()
                pg.wait_for_timeout(4000)
                rv = None
                for f in pg.frames:
                    if '/ie/reviews' in f.url:
                        rv = f
                url_now = rv.url if rv else pg.url
                body = (rv or pg).evaluate('()=>document.body.innerText')
                ok2 = rv is not None and bool(body.strip()) and 'undefined' not in body and '401' not in body[:200]
                got2 = '點下去 ⇒ %s;頁面字 %d 字、含 undefined %s、頁籤 %s' % (url_now, len(body), 'undefined' in body, [t for t in ('待審佇列', '審核記錄') if t in body])
            pg.screenshot(path=os.path.join(shots, '02_審核佇列.png'))
            R['②'] = {'name': '② 點下去 → 到得了 /ie/reviews,頁面畫得出來(不是 401 / 空白 / undefined)', 'ok': ok2, 'got': got2}
            ctx.close()
            # ③ 對照組
            seen = {}
            for role in ('editor', 'viewer', 'admin'):
                ctx, pg, _ = login(br, srv, LA, role)
                pg.goto(srv.base + '/app#ie')
                pg.wait_for_timeout(5000)
                f = shell_frame(pg)
                seen[role] = (f.evaluate(VIS, '#btn-review-queue').get('visible') if f else '★沒有 /ie-list frame')
                ctx.close()
            R['③'] = {'name': '③ 對照組:同一顆鈕 editor 與 viewer 看得見 = False(admin 依 8-4-14 也看不到)', 'ok': all(v is False or v is None for v in seen.values()) and all(v != '★沒有 /ie-list frame' for v in seen.values()),
                      'got': '逐個量:%s(None = 節點不在)' % seen}
            # ⑤ 整條
            steps = []

            def shot(name, page):
                pth = os.path.join(shots, '%02d_%s.png' % (len(steps) + 10, name))
                page.screenshot(path=pth, full_page=False)
                return os.path.basename(pth)

            ectx, epg, _ = login(br, srv, LA, 'editor')
            mctx, mpg, _ = login(br, srv, LA, 'manager')
            eurl = srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (M['mid'], FE)

            def editor_submit(tag):
                epg.goto(eurl)
                epg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
                epg.wait_for_timeout(1500)
                v = vis(epg, '#btn-submit-review')
                if v.get('visible'):
                    epg.locator('#btn-submit-review').click()
                    dlg_ok(epg)
                    epg.wait_for_timeout(2500)
                pend = q(db, "SELECT id FROM ie_review WHERE model_stage_id IN (SELECT id FROM model_ie_stage WHERE model_id=?) AND status='pending' ORDER BY id DESC", M['mid'])
                steps.append({'步': tag, 'ok': bool(pend), '實得': 'editor 按送審鈕(看得見 %s)⇒ pending %s' % (v.get('visible'), [x['id'] for x in pend]), '截圖': shot(tag, epg)})
                return pend[0]['id'] if pend else None

            rid = editor_submit('送審')
            # 駁回(原因必填)
            mpg.goto(srv.base + '/ie/reviews')
            mpg.wait_for_timeout(3000)
            okr = False
            if rid and mpg.locator('button.b-no[onclick^="reject(%d"]' % rid).count():
                mpg.locator('button.b-no[onclick^="reject(%d"]' % rid).first.click()
                mpg.wait_for_timeout(800)
                empty_ok = None
                if mpg.locator('#atlas-dlg-ok').count():      # 先空白按確定:要擋
                    mpg.locator('#atlas-dlg-input').fill('')
                    mpg.locator('#atlas-dlg-ok').click()
                    mpg.wait_for_timeout(600)
                    empty_ok = mpg.locator('#atlas-dlg').count() > 0
                dlg_ok(mpg, 'B04 駁回原因:裁斷機第 1 道層數沒填')
                mpg.wait_for_timeout(2500)
                st_ = (q(db, 'SELECT status, reject_reason FROM ie_review WHERE id=?', rid) or [{}])[0]
                okr = st_.get('status') == 'rejected' and bool(st_.get('reject_reason')) and empty_ok is True
                steps.append({'步': '駁回(原因必填)', 'ok': okr, '實得': '空白原因按確定 ⇒ 對話框還在(擋住)%s;填原因 ⇒ 庫裡 %s' % (empty_ok, st_), '截圖': shot('駁回', mpg)})
            else:
                steps.append({'步': '駁回(原因必填)', 'ok': False, '實得': '待審佇列找不到 review %s 的駁回鈕' % rid, '截圖': shot('駁回', mpg)})
            rid2 = editor_submit('再送')
            # 通過
            mpg.goto(srv.base + '/ie/reviews')
            mpg.wait_for_timeout(3000)
            if rid2 and mpg.locator('button.b-ok[onclick="approve(%d)"]' % rid2).count():
                mpg.locator('button.b-ok[onclick="approve(%d)"]' % rid2).first.click()
                dlg_ok(mpg)
                dlg_ok(mpg)
                mpg.wait_for_timeout(2500)
            st2 = (q(db, 'SELECT status FROM ie_review WHERE id=?', rid2) or [{}])[0].get('status') if rid2 else None
            steps.append({'步': '通過', 'ok': st2 == 'approved', '實得': 'review %s 庫裡 status %r' % (rid2, st2), '截圖': shot('通過', mpg)})
            # 綠字:editor 編輯頁版本下拉,通過版那一個選項的字色
            epg.goto(eurl)
            epg.wait_for_timeout(5000)
            g = epg.evaluate("""()=>{const s=document.getElementById('stage-sel'); if(!s) return null; return [...s.options].map(o=>({v:o.value, t:o.text, c:getComputedStyle(o).color, sc:getComputedStyle(s).color}));}""")
            green = bool(g) and any(re.match(r'rgb\(\s*\d{1,2},\s*1[0-9]{2},\s*\d{1,2}\)', o['c']) or re.match(r'rgb\(\s*\d{1,2},\s*1[0-9]{2},\s*\d{1,2}\)', o['sc']) for o in g)
            steps.append({'步': '綠字', 'ok': green, '實得': 'editor /ie-edit 版本下拉選項(值 / 字 / 字色):%s' % g, '截圖': shot('綠字', epg)})
            # IE 總表出現數字
            def list_row():
                mpg.goto(srv.base + '/ie-list')
                mpg.wait_for_timeout(4500)
                fnd = None
                n = mpg.locator('#gtabs button.gtab').count()
                for i in range(max(1, n)):
                    if n:
                        mpg.locator('#gtabs button.gtab').nth(i).click()
                        mpg.wait_for_timeout(500)
                    if mpg.locator('tr.mrow[data-model="%d"]' % M['mid']).count():
                        fnd = mpg.evaluate("""(a)=>{const trs=[...document.querySelectorAll('tr.mrow[data-model="'+a[0]+'"]')]; const tr=trs.find(t=>t.getAttribute('data-eolr')==String(a[1]))||trs[0];
                              const ns=[...tr.querySelectorAll('td.a-n')].map(t=>t.innerText.trim());
                              return {eolr:tr.getAttribute('data-eolr'), nums:ns, digits:ns.filter(x=>/\\d/.test(x)&&x!==String(a[1])).length, text:tr.innerText.replace(/\\s+/g,' ').slice(0,160)};}""", [M['mid'], FE])
                        break
                return fnd
            r1 = list_row()
            steps.append({'步': 'IE 總表出現數字', 'ok': bool(r1) and r1['digits'] > 0, '實得': 'manager /ie-list Model %d 那一列:%s' % (M['mid'], r1), '截圖': shot('總表出現數字', mpg)})
            # 反審核(並量 C-985 9e / 9e2)
            mpg.goto(srv.base + '/ie/reviews')
            mpg.wait_for_timeout(2500)
            if mpg.locator('#tab-hist').count():
                mpg.locator('#tab-hist').click()
                mpg.wait_for_timeout(2000)
            col_sel = "(id)=>{const b=document.getElementById('btn-unapprove-'+id); const tr=b? b.closest('tr') : [...document.querySelectorAll('tr')].find(t=>t.innerHTML.indexOf('unapprove('+id+')')>=0||t.getAttribute('data-id')==String(id)); const s=tr? tr.querySelector('span.st') : null; return {btn: !!b, color: s? getComputedStyle(s).color : null, cls: s? s.className : null, text: s? s.innerText : null};}"
            before9 = mpg.evaluate(col_sel, rid2) if rid2 else {}
            un0 = q(db, "SELECT COUNT(*) n FROM ie_review WHERE status='unapproved'")[0]['n']
            un_ok = False
            if rid2 and mpg.locator('#btn-unapprove-%d' % rid2).count():
                mpg.locator('#btn-unapprove-%d' % rid2).first.click()
                dlg_ok(mpg)
                mpg.wait_for_timeout(3000)
                un_ok = q(db, "SELECT COUNT(*) n FROM ie_review WHERE status='unapproved'")[0]['n'] > un0
            if mpg.locator('#tab-hist').count():
                mpg.locator('#tab-hist').click()
                mpg.wait_for_timeout(1500)
            # 按完之後找【已通過】那一列(rid2 那一列):顏色 / 鈕
            after9 = mpg.evaluate("""(id)=>{const rows=[...document.querySelectorAll('tr')].filter(t=>t.innerHTML.indexOf('st-approved')>=0);
                 const b=document.getElementById('btn-unapprove-'+id);
                 return {btn: !!b, approved_rows: rows.map(t=>{const s=t.querySelector('span.st'); return {cls:s.className, color:getComputedStyle(s).color};})};}""", rid2) if rid2 else {}
            steps.append({'步': '反審核', 'ok': un_ok, '實得': '按反審核鈕 ⇒ 庫裡多一列 unapproved %s' % un_ok, '截圖': shot('反審核', mpg)})
            r2 = list_row()
            steps.append({'步': '總表變空白', 'ok': bool(r2) and r2['digits'] == 0, '實得': 'manager /ie-list Model %d 那一列:%s' % (M['mid'], r2), '截圖': shot('總表變空白', mpg)})
            # 再指派:總表右鍵 → 分派 → 輸入 editor 帳號
            n0 = q(db, 'SELECT COUNT(*) n FROM ie_assignments WHERE user_id=?', uid_ed)[0]['n']
            x(db, 'DELETE FROM ie_assignments WHERE user_id=? AND header_id IN (SELECT header_id FROM ob_articles WHERE model_id=?)', uid_ed, M['mid'])
            mpg.goto(srv.base + '/ie-list')
            mpg.wait_for_timeout(4500)
            n = mpg.locator('#gtabs button.gtab').count()
            for i in range(max(1, n)):
                if n:
                    mpg.locator('#gtabs button.gtab').nth(i).click()
                    mpg.wait_for_timeout(500)
                if mpg.locator('tr.mrow[data-model="%d"]' % M['mid']).count():
                    break
            ra = False
            row = mpg.locator('tr.mrow[data-model="%d"] td.mk' % M['mid'])
            if row.count():
                row.first.click(button='right')
                mpg.wait_for_timeout(800)
                if mpg.locator('#ctx-assign').count():
                    mpg.locator('#ctx-assign').click()
                    dlg_ok(mpg, LA.USERS['editor'][0])
                    mpg.wait_for_timeout(2500)
                    ra = bool(q(db, 'SELECT 1 FROM ie_assignments WHERE user_id=? AND header_id IN (SELECT header_id FROM ob_articles WHERE model_id=?)', uid_ed, M['mid']))
            steps.append({'步': '再指派', 'ok': ra, '實得': '複本先拿掉那一筆分派;總表右鍵 → 分派 → 輸入 editor 帳號 ⇒ 庫裡分派回來 %s' % ra, '截圖': shot('再指派', mpg)})
            R['⑤'] = {'name': '⑤ 整條:送審 → 駁回(原因必填)→ 再送 → 通過 → 綠字 → IE 總表出現數字 → 反審核 → 總表變空白 → 再指派;每一步真畫面截圖',
                      'ok': all(s['ok'] for s in steps) and len(steps) == 9, 'got': ' / '.join('%s:%s(%s)' % (s['步'], '合' if s['ok'] else '★不合', s['實得'][:160]) for s in steps)}
            out['⑤ 逐步'] = steps
            ar = (after9 or {}).get('approved_rows') or []
            R['追記 9e'] = {'name': 'C-985 追記 9e:按反審核前 rgb(27, 94, 32) → 按後 rgb(84, 110, 122),按後還是綠的列數 0',
                          'ok': (before9 or {}).get('color') == 'rgb(27, 94, 32)' and bool(ar) and all(r['color'] == 'rgb(84, 110, 122)' for r in ar),
                          'got': '按前那一列 %s;按後【已通過】那幾列 %s' % (before9, ar)}
            R['追記 9e2'] = {'name': 'C-985 追記 9e2(G-163):反審核鈕按完不在', 'ok': (before9 or {}).get('btn') is True and (after9 or {}).get('btn') is False,
                           'got': '按前鈕在 %s;按後鈕在 %s' % ((before9 or {}).get('btn'), (after9 or {}).get('btn'))}
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out.update(R)
    save('b04_flow.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'k5': k5, 'states': states, 'saveas': saveas, 'roles': roles, 'flow': flow}[sys.argv[1]]())
