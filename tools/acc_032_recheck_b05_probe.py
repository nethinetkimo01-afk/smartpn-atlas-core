# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 5 批:要開瀏覽器的那幾段,先在沙盒站量好落檔,判定段(acc_032_recheck_b05.py)再讀。

各件各自一次(經 heavy.py run 4 起;互不相依,被砍只重跑那一件):
  review [--patch BRxx|CRxx] :第 61 / 64 / 65 條(8-4-8-b-2 K3~K5、8-4-8-c-1 ①②④、8-4-8-c-2 M6~M8)+ 紅向第 62 / 66 條的真畫面那幾條
  dbl    :第 67 條 8-4-9(及取代它【誰進得去】那一面的 8-4-23 ①②③)—— 四角色走殼雙擊 model 那一格
  assign :第 68 條 8-4-10-a —— editor 開【沒分派】甲 /【有分派】乙 兩顆編輯頁
  roles12:第 70 條 8-4-12 —— 四角色:版本下拉 / 審核記錄入口 / 審核鈕 / 編輯格 / 帳號入口 / 資料逐格
  viewerq:第 71 條 8-4-14-a V1~V7(每步截圖)
  lock   :第 72 條 8-4-15 L1~L4 / L10
  submit :第 73 條 8-4-16 M1~M4 / M10 + ROLE_READY 之前那一量;第 75 條 8-4-18 P7 / P7b / P9
  delst  :第 74 條 8-4-17 N1~N4 / N11 + ROLE_READY 之前那一量

沙盒:HEAD 的 git archive 樹複本(與 acc_032_recheck_b05_http.py 共用 9_待刪\\032_recheck\\b05_tree_<HEAD>)+ station.db 線上複本 + 沙盒內自建帳號(lc_*)。
5140 本體、產品樹、DC 的 3_過程 一律不寫(落檔、截圖都在 9_待刪\\032_recheck\\)。
資料前置(只在沙盒複本):5140 複本 96 個 Model 的 model_key 全是 ''(2026-10-25 實得),指派前置條件要它非空 ⇒ 補用到的那幾個。

用法:python tools/acc_032_recheck_b05_probe.py review|dbl|assign|roles12|viewerq|lock|submit|delst [--patch CASE]
"""
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
EOLR = 120
ROLES = ('editor', 'manager', 'admin', 'viewer')
import acc_032_recheck_b05_http as H       # noqa: E402  只借 tree / red_tree / head


def start(port, patch=None):
    import lc_acceptance as LA
    root = H.red_tree(patch) if patch else H.tree()
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    tempfile.tempdir = BOX
    tmp = tempfile.mkdtemp(prefix='b05_%d_' % port, dir=BOX)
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


def cands(db, n=10):
    rows = q(db, "SELECT m.id AS mid, (SELECT MIN(s.id) FROM model_ie_stage s WHERE s.model_id=m.id) AS sid,"
                 " (SELECT MIN(a.header_id) FROM ob_articles a WHERE a.model_id=m.id) AS hid"
                 " FROM model m WHERE EXISTS(SELECT 1 FROM model_ie_stage s WHERE s.model_id=m.id)"
                 " AND EXISTS(SELECT 1 FROM ob_articles a WHERE a.model_id=m.id AND a.header_id IS NOT NULL AND TRIM(COALESCE(a.art,''))<>'')"
                 " AND EXISTS(SELECT 1 FROM model_ie_process p WHERE p.model_id=m.id)"
                 " ORDER BY m.id LIMIT ?", n)
    for r in rows:
        x(db, "UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B05_M%d' % r['mid'], r['mid'])
    return rows


def login(br, srv, LA, role, init_js=None):
    ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
    if init_js:
        ctx.add_init_script(init_js)
    pg = ctx.new_page()
    pg.goto(srv.base + '/login')
    st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                     [LA.USERS[role][0], LA.PW])
    return ctx, pg, st


def approve(cm, ce, mid, sid, db, uid_ed):
    cm.call('POST', '/api/model/%d/assign' % mid, {'user_id': uid_ed})
    ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': EOLR})
    rid = q(db, "SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", sid)
    if not rid:
        return None
    rid = rid[0]['id']
    st, j = cm.call('POST', '/api/ie/review/%d/approve' % rid, {})
    if (j or {}).get('need_lock_confirm') or (j or {}).get('need_confirm'):
        cm.call('POST', '/api/ie/review/%d/approve' % rid, {'confirm': True, 'confirm_other': True})
    return rid


NODE = """(sel)=>{const es=[...document.querySelectorAll(sel)]; const e=es[0]; if(!e) return {n:0};
  const r=e.getBoundingClientRect(); const cs=getComputedStyle(e);
  return {n:es.length, w:Math.round(r.width), h:Math.round(r.height), display:cs.display, vis:cs.visibility, text:(e.innerText||e.value||'').trim().slice(0,40), color:cs.color};}"""


def node(fr, sel):
    try:
        return fr.evaluate(NODE, sel)
    except Exception as e:
        return {'n': None, 'err': str(e)[:120]}


def area(nd):
    return bool(nd) and (nd.get('n') or 0) >= 1 and (nd.get('w') or 0) > 0 and (nd.get('h') or 0) > 0 and nd.get('display') != 'none'


TYPABLE = "()=>[...document.querySelectorAll('td input, td textarea')].filter(i=>i.offsetParent&&!i.disabled&&!i.readOnly&&i.type!=='checkbox'&&i.type!=='hidden').length"
DELAY_ME = """(() => { const of = window.fetch; window.fetch = function(u, o) { const s = String(u && u.url || u);
  if (s.indexOf('/api/me') >= 0) return new Promise(res => setTimeout(() => res(of.apply(this, [u, o])), 6000));
  return of.apply(this, [u, o]); }; })();"""


class Shots:
    def __init__(self, tag):
        self.dir = os.path.join(BOX, 'b05_%s_shots_%s' % (tag, time.strftime('%H%M%S')))      # 舊資料夾刪不掉(雲端同步占著)⇒ 每趟另開
        os.makedirs(self.dir)
        self.list = []

    def take(self, pg, name):
        p = os.path.join(self.dir, '%02d_%s.png' % (len(self.list) + 1, name))
        pg.screenshot(path=p)
        self.list.append({'名': name, 'sha256': sha(p)})
        return os.path.basename(p)

    def dup(self):
        seen = {}
        for s in self.list:
            seen.setdefault(s['sha256'], []).append(s['名'])
        return [v for v in seen.values() if len(v) > 1]


def edit_url(srv, mid):
    return srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (mid, EOLR)


def open_edit(pg, srv, mid, wait=5000):
    pg.goto(edit_url(srv, mid))
    try:
        pg.wait_for_selector('#grid tr[data-zone]', timeout=20000)
    except Exception:
        pass
    pg.wait_for_timeout(wait)


def list_row_ctx(pg, srv, mid):
    """/ie-list 找到 Model mid 那一列,右鍵,回傳右鍵選單各項節點。"""
    pg.goto(srv.base + '/ie-list')
    pg.wait_for_timeout(4500)
    n = pg.locator('#gtabs button.gtab').count()
    for i in range(max(1, n)):
        if n:
            pg.locator('#gtabs button.gtab').nth(i).click()
            pg.wait_for_timeout(500)
        if pg.locator('tr.mrow[data-model="%d"]' % mid).count():
            break
    row = pg.locator('tr.mrow[data-model="%d"] td.mk' % mid)
    if not row.count():
        return None
    row.first.click(button='right')
    pg.wait_for_timeout(900)
    return {k: node(pg, '#' + k) for k in ('ctx-review', 'ctx-manage', 'ctx-lock', 'ctx-unlock', 'ctx-newmodel', 'ctx-assign', 'ctx-addart')}


# ───────────────── review(第 61 / 64 / 65 條;紅向 62 / 66 的畫面那幾條)─────────────────
ROWS_JS = """()=>{ const ids = (typeof ROWS_H!=='undefined' && ROWS_H) ? ROWS_H.map(r=>r.id) : null;
  const trs=[...document.querySelectorAll('#panel-hist table.hist tbody tr, table.hist tbody tr')];
  return {ids, n: trs.length, rows: trs.map(tr=>{ const s=tr.querySelector('span.st'); const b=tr.querySelector('button[id^=btn-unapprove-]');
     let rb=null; if(b){ const r=b.getBoundingClientRect(); rb={id:b.id, w:Math.round(r.width), h:Math.round(r.height), display:getComputedStyle(b).display, text:(b.innerText||'').trim()}; }
     return {cls: s? s.className : null, color: s? getComputedStyle(s).color : null, text: s? (s.innerText||'').trim() : null, btn: rb}; })}; }"""


def hist_rows(pg):
    if pg.locator('#tab-hist').count():
        pg.locator('#tab-hist').click()
        pg.wait_for_timeout(2500)
    d = pg.evaluate(ROWS_JS)
    out = {}
    if d['ids'] and len(d['ids']) == d['n']:
        for i, rid in enumerate(d['ids']):
            out[rid] = d['rows'][i]
    return out, d


def review(patch=None):
    tag = patch or 'main'
    LA, srv, root = start({'main': 5961, 'BR01': 5962, 'BR02': 5963, 'BR03': 5964, 'BR04': 5965,
                           'CR01': 5966, 'CR02': 5967, 'CR03': 5968, 'CR04': 5969}[tag], patch)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'patch': patch, 'base': srv.base}
    S = Shots('review_%s' % tag)
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = LA.Client(srv, 'manager'), LA.Client(srv, 'editor')
        A = W = None
        rA = rW = None
        for c in cs:
            r = approve(cm, ce, c['mid'], c['sid'], db, uid_ed)
            if not r:
                continue
            if A is None:
                A, rA = c, r
            elif W is None:
                W, rW = c, r
                break
        st, j = cm.call('POST', '/api/ie/review/%d/unapprove' % rW, {})
        out['W 反審核(API)'] = {'http': st, 'resp': j}
        blind = None
        for c in cs:
            if c['mid'] in (A['mid'], W['mid']):
                continue
            cm.call('POST', '/api/ie/%d/assign' % c['hid'], {'user_id': uid_ed})
            ce.call('POST', '/api/ie/review/submit', {'header_id': c['hid'], 'stage_id': None})
            ph = q(db, "SELECT id FROM ie_review WHERE header_id=? AND status='pending' AND model_stage_id IS NULL", c['hid'])
            if ph:
                blind = ph[0]['id']
                st, j = cm.call('POST', '/api/ie/review/%d/approve' % blind, {})
                if (j or {}).get('need_lock_confirm') or (j or {}).get('need_confirm'):
                    cm.call('POST', '/api/ie/review/%d/approve' % blind, {'confirm': True, 'confirm_other': True})
                break
        out['母體'] = {'A(現在還是通過版)': {'mid': A['mid'], 'rid': rA}, 'W(已經不是)': {'mid': W['mid'], 'rid': rW}, '盲區 rid': blind,
                     '盲區 status': (q(db, 'SELECT status FROM ie_review WHERE id=?', blind) or [{}])[0].get('status') if blind else None}
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, _ = login(br, srv, LA, 'manager')
            pg.goto(srv.base + '/ie/reviews')
            pg.wait_for_timeout(3500)
            before, raw0 = hist_rows(pg)
            S.take(pg, '按前')
            out['按前'] = {'A': before.get(rA), 'W': before.get(rW), '盲區': before.get(blind), '列數': raw0['n'], 'ids 對得上': bool(before)}
            # 已通過、approval_void 為 True 的其他列(W)、盲區列 —— 另把每一列印出來
            out['按前 全部列'] = {str(k): v for k, v in before.items()}
            r0 = q(db, 'SELECT * FROM ie_review ORDER BY id')
            clicked = False
            if pg.locator('#btn-unapprove-%d' % rA).count():
                pg.locator('#btn-unapprove-%d' % rA).first.click()
                for _ in range(10):
                    pg.wait_for_timeout(500)
                    if pg.locator('#atlas-dlg-ok').count():
                        pg.locator('#atlas-dlg-ok').click()
                        pg.wait_for_timeout(600)
                    if not pg.locator('#atlas-dlg').count():
                        break
                pg.wait_for_timeout(3000)
                clicked = True
            r1 = q(db, 'SELECT * FROM ie_review ORDER BY id')
            after, raw1 = hist_rows(pg)
            S.take(pg, '按後')
            m0 = {r['id']: r for r in r0}
            out['按後'] = {'A': after.get(rA), 'W': after.get(rW), '盲區': after.get(blind), '列數': raw1['n'], '按了': clicked}
            out['按後 全部列'] = {str(k): v for k, v in after.items()}
            out['K6 庫'] = {'前列數': len(r0), '後列數': len(r1), '被改的列': [r['id'] for r in r1 if r['id'] in m0 and r != m0[r['id']]],
                           '多出來的列 status': [r['status'] for r in r1 if r['id'] not in m0]}
            ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out['截圖'] = S.list
    save('b05_review_%s.json' % tag, out)
    return 0


# ───────────────── dbl(第 67 條)─────────────────
def dbl():
    LA, srv, root = start(5992)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('dbl')
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        M = cs[0]
        approve(LA.Client(srv, 'manager'), LA.Client(srv, 'editor'), M['mid'], M['sid'], db, uid_ed)   # 有確認版本 ⇒ viewer 量得到格子(8-4-23 C-1240 母體)
        out['母體'] = {'雙擊的 model(有確認版本)': M['mid']}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ROLES:
                ctx, pg, _ = login(br, srv, LA, role)
                pg.goto(srv.base + '/app#ie')
                pg.wait_for_timeout(5000)
                fr = None
                for f in pg.frames:
                    if '/ie-list' in f.url:
                        fr = f
                rr = {'殼載的 frame': fr.url if fr else None}
                if fr:
                    rr['tr.mrow'] = fr.evaluate("()=>[...document.querySelectorAll('tr.mrow')].filter(t=>t.offsetParent).length")
                    n = fr.locator('#gtabs button.gtab').count()
                    for i in range(max(1, n)):
                        if fr.locator('tr.mrow[data-model="%d"]' % M['mid']).count():
                            break
                        if n:
                            fr.locator('#gtabs button.gtab').nth(i).click()
                            fr.wait_for_timeout(500)
                    mk = fr.locator('tr.mrow[data-model="%d"] td.mk' % M['mid'])
                    if mk.count():
                        rr['雙擊的 model'] = M['mid']
                        mk.first.dblclick()
                        pg.wait_for_timeout(5000)
                        urls = [f.url for f in pg.frames]
                        rr['雙擊後各 frame 網址'] = urls
                        ef = None
                        for f in pg.frames:
                            if '/ie-edit' in f.url:
                                ef = f
                        rr['進到 /ie-edit'] = ef is not None
                        if ef:
                            try:
                                ef.wait_for_selector('#grid tr[data-zone]', timeout=15000)
                            except Exception:
                                pass
                            ef.wait_for_timeout(1500)
                            rr['工序列 tr[data-zone][data-seq]'] = ef.evaluate("()=>document.querySelectorAll('tr[data-zone][data-seq]').length")
                            rr['分區抬頭 tr.zone-h'] = ef.evaluate("()=>document.querySelectorAll('tr.zone-h').length")
                        else:
                            rr['訊息區'] = fr.evaluate("()=>{const m=document.getElementById('msg'); return m? (m.innerText||'').trim() : null}")
                rr['截圖'] = S.take(pg, role)
                out[role] = rr
                ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out['截圖'] = S.list
    out['同輪 sha256 相同'] = S.dup()
    save('b05_dbl.json', out)
    return 0


# ───────────────── assign(第 68 條)─────────────────
def assign():
    LA, srv, root = start(5993)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('assign')
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm = LA.Client(srv, 'manager')
        B = cs[1]
        cm.call('POST', '/api/model/%d/assign' % B['mid'], {'user_id': uid_ed})

        def assigned(mid):          # 照產品 user_is_assigned_model() 的走法(8-4-10-a 條 3 ①②)
            return bool(q(db, 'SELECT 1 FROM ie_assignments WHERE user_id=? AND header_id IN (SELECT DISTINCT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL)', uid_ed, mid))

        def pending(mid):
            return bool(q(db, "SELECT 1 FROM ie_review WHERE status='pending' AND (model_stage_id IN (SELECT id FROM model_ie_stage WHERE model_id=?) OR header_id IN (SELECT header_id FROM ob_articles WHERE model_id=?))", mid, mid))
        Aa = next((c for c in cs if not assigned(c['mid']) and not pending(c['mid'])), None)
        Bb = B if assigned(B['mid']) and not pending(B['mid']) else None
        out['母體'] = {'甲(沒分派)': Aa and Aa['mid'], '乙(有分派)': Bb and Bb['mid']}
        import io as _io
        i18n = _io.open(os.path.join(root, 'atlas_i18n.js'), encoding='utf-8').read()
        zh = {k: re.search(r"'%s'\s*:\s*\{\s*zh:\s*'([^']*)'" % re.escape(k), i18n).group(1) for k in ('btn.save', 'btn.saveas')}
        out['E 鈕的字(atlas_i18n.js 現撈)'] = zh
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, _ = login(br, srv, LA, 'editor')
            for tagm, M in (('甲', Aa), ('乙', Bb)):
                if not M:
                    continue
                open_edit(pg, srv, M['mid'])
                ebtn = pg.evaluate("(t)=>[...document.querySelectorAll('button')].filter(b=>{const r=b.getBoundingClientRect(); return r.width>0&&r.height>0&&getComputedStyle(b).display!=='none'&&t.includes((b.innerText||'').trim());}).length", list(zh.values()))
                bar = node(pg, '#assignbar')
                out[tagm] = {'model': M['mid'], 'E 鈕': ebtn, '可打字資料格': pg.evaluate(TYPABLE),
                             '未分派橫幅': 1 if area(bar) and bar.get('text') else 0, '橫幅': bar, '截圖': S.take(pg, tagm)}
            ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out['截圖'] = S.list
    save('b05_assign.json', out)
    return 0


# ───────────────── roles12(第 70 條)─────────────────
def roles12():
    LA, srv, root = start(5994)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('roles12')
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = LA.Client(srv, 'manager'), LA.Client(srv, 'editor')
        M = cs[0]
        approve(cm, ce, M['mid'], M['sid'], db, uid_ed)                 # 通過版(確認版本)
        st, j = ce.call('POST', '/api/model/%d/ie_stages' % M['mid'], {'stage_name': 'B05草稿', 'source_stage_id': M['sid']})
        nver = len(q(db, 'SELECT id FROM model_ie_stage WHERE model_id=?', M['mid']))
        M2 = cs[1]
        cm.call('POST', '/api/model/%d/assign' % M2['mid'], {'user_id': uid_ed})
        ce.call('POST', '/api/model/%d/review/submit' % M2['mid'], {'stage_id': M2['sid'], 'eolr': EOLR})   # 送審中 ⇒ 待審佇列有一列
        out['母體'] = {'M': M['mid'], '版本數': nver, '確認版本': M['sid'], '送審中': M2['mid']}
        grids = {}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ROLES:
                rr = {}
                ctx, pg, _ = login(br, srv, LA, role)
                open_edit(pg, srv, M['mid'])
                rr['版本下拉'] = pg.evaluate("()=>{const s=document.getElementById('stage-sel'); return s? [...s.options].map(o=>o.value) : null}")
                rr['可填格'] = pg.evaluate(TYPABLE)
                rr['存檔 / 另存 / 送審 鈕節點'] = {k: node(pg, '#' + k)['n'] for k in ('btn-save', 'btn-save-as', 'btn-submit-review')}
                grids[role] = pg.evaluate("()=>[...document.querySelectorAll('#grid tr[data-zone]')].map(tr=>[...tr.querySelectorAll('td')].map(td=>{const i=td.querySelector('input,select,textarea'); if(i) return (i.value||'').trim(); const c=td.cloneNode(true); c.querySelectorAll('button').forEach(b=>b.remove()); return (c.textContent||'').replace(/\\s+/g,' ').trim();}))")   # 動作鈕(插 / ×)不是資料,去掉再取字
                rr['grid 列數'] = len(grids[role])
                rr['截圖 編輯頁'] = S.take(pg, '%s_ie-edit' % role)
                pg.goto(srv.base + '/ie-list')
                pg.wait_for_timeout(4000)
                rr['列表頁 審核記錄入口 #btn-review-hist'] = node(pg, '#btn-review-hist')
                rr['列表頁 審核佇列 #btn-review-queue'] = node(pg, '#btn-review-queue')
                rr['列表頁 帳號入口 #btn-account-admin'] = node(pg, '#btn-account-admin')
                rr['截圖 列表頁'] = S.take(pg, '%s_ie-list' % role)
                pg.goto(srv.base + '/ie/reviews')
                pg.wait_for_timeout(3500)
                rr['審核頁 #tab-hist'] = node(pg, '#tab-hist')
                rr['審核頁 確認通過鈕 .b-ok'] = pg.evaluate("()=>document.querySelectorAll('.b-ok').length")
                rr['審核頁 駁回鈕 .b-no(不含反審核)'] = pg.evaluate("()=>[...document.querySelectorAll('.b-no')].filter(b=>!(b.id||'').startsWith('btn-unapprove-')).length")
                rr['截圖 審核頁'] = S.take(pg, '%s_reviews' % role)
                out[role] = rr
                ctx.close()
            br.close()
        out['資料逐格:editor = manager'] = grids.get('editor') == grids.get('manager')
        out['資料逐格:editor = admin'] = grids.get('editor') == grids.get('admin')
        out['資料逐格:列數'] = {k: len(v) for k, v in grids.items()}
        dif = {}
        for other in ('manager', 'admin'):
            dd = []
            for i, (ra, rb) in enumerate(zip(grids.get('editor') or [], grids.get(other) or [])):
                if ra != rb:
                    for j in range(max(len(ra), len(rb))):
                        a_ = ra[j] if j < len(ra) else '<無>'
                        b_ = rb[j] if j < len(rb) else '<無>'
                        if a_ != b_:
                            dd.append({'列': i, '格': j, 'editor': a_[:30], other: b_[:30]})
            dif[other] = {'不同格數': len(dd), '前 12 格': dd[:12]}
        out['資料差異'] = dif
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out['截圖'] = S.list
    out['同輪 sha256 相同'] = S.dup()
    save('b05_roles12.json', out)
    return 0


# ───────────────── viewerq(第 71 條)─────────────────
def viewerq():
    LA, srv, root = start(5995)
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('viewerq')
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ('viewer', 'manager', 'editor', 'admin'):
                ctx, pg, _ = login(br, srv, LA, role)
                pg.goto(srv.base + '/ie/reviews')
                pg.wait_for_timeout(3500)
                body = pg.evaluate('()=>document.body.innerText')
                out[role] = {'#tab-queue': node(pg, '#tab-queue'), '#panel-queue': node(pg, '#panel-queue'),
                             '【你沒有權限】命中(看得見的字)': body.count('你沒有權限'),
                             '#denied': node(pg, '#denied'),
                             'button[id^=btn-unapprove-]': pg.evaluate("()=>document.querySelectorAll('button[id^=btn-unapprove-]').length"),
                             '#main': node(pg, '#main'), '截圖': S.take(pg, role)}
                ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out['截圖'] = S.list
    out['同輪 sha256 相同'] = S.dup()
    save('b05_viewerq.json', out)
    return 0


# ───────────────── lock(第 72 條)─────────────────
def lock():
    LA, srv, root = start(5996)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('lock')
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        M = cs[0]
        out['母體'] = {'M': M['mid']}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ('admin', 'manager', 'editor', 'viewer'):
                ctx, pg, _ = login(br, srv, LA, role)
                open_edit(pg, srv, M['mid'])
                r = {'#btn-approve-stage': node(pg, '#btn-approve-stage'), '#btn-unlock-stage': node(pg, '#btn-unlock-stage'),
                     '截圖 編輯頁': S.take(pg, '%s_ie-edit' % role)}
                r['右鍵'] = list_row_ctx(pg, srv, M['mid'])
                r['截圖 右鍵'] = S.take(pg, '%s_ctx' % role)
                out[role] = r
                ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out['截圖'] = S.list
    out['同輪 sha256 相同'] = S.dup()
    save('b05_lock.json', out)
    return 0


# ───────────────── submit(第 73 / 75 條)─────────────────
def submit():
    LA, srv, root = start(5997)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('submit')
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm = LA.Client(srv, 'manager')
        M = cs[0]
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})     # editor 有分派(否則 A-1 未指派會拿掉送審鈕)
        out['母體'] = {'M': M['mid'], '分派給 editor': True}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ROLES:
                ctx, pg, _ = login(br, srv, LA, role)
                open_edit(pg, srv, M['mid'])
                r = {'#btn-submit-review': node(pg, '#btn-submit-review'), '#btn-withdraw-review': node(pg, '#btn-withdraw-review'),
                     '#stage-sel': node(pg, '#stage-sel'), '截圖 編輯頁': S.take(pg, '%s_ie-edit' % role)}
                if True:
                    r['右鍵'] = list_row_ctx(pg, srv, M['mid'])
                    r['截圖 右鍵'] = S.take(pg, '%s_ctx' % role)
                out[role] = r
                ctx.close()
            # ROLE_READY 之前:/api/me 延 6 秒,頁面一開就量 editor 那兩顆
            ctx, pg, _ = login(br, srv, LA, 'editor', init_js=DELAY_ME)
            pg.goto(edit_url(srv, M['mid']))
            pg.wait_for_timeout(2500)
            pre = {'#btn-submit-review': node(pg, '#btn-submit-review'), '#btn-withdraw-review': node(pg, '#btn-withdraw-review'),
                   'ROLE_READY': pg.evaluate("()=>{try{return ROLE_READY}catch(e){return 'n/a'}}")}
            pg.wait_for_timeout(7000)
            post = {'#btn-submit-review': node(pg, '#btn-submit-review'), '#btn-withdraw-review': node(pg, '#btn-withdraw-review'),
                    'ROLE_READY': pg.evaluate("()=>{try{return ROLE_READY}catch(e){return 'n/a'}}")}
            out['editor /api/me 回來之前'] = pre
            out['editor /api/me 回來之後'] = post
            ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out['截圖'] = S.list
    out['同輪 sha256 相同'] = S.dup()
    save('b05_submit.json', out)
    return 0


# ───────────────── delst(第 74 條)─────────────────
def delst():
    LA, srv, root = start(5998)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('delst')
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = LA.Client(srv, 'manager'), LA.Client(srv, 'editor')
        M = cs[0]
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})
        st, j = ce.call('POST', '/api/model/%d/ie_stages' % M['mid'], {'stage_name': 'B05未通過', 'source_stage_id': M['sid']})
        out['母體'] = {'M': M['mid'], '另存出的未通過版': (j or {}).get('stage_id'), '版本數': len(q(db, 'SELECT id FROM model_ie_stage WHERE model_id=?', M['mid']))}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ROLES:
                ctx, pg, _ = login(br, srv, LA, role)
                open_edit(pg, srv, M['mid'])
                out[role] = {'#btn-del-stage': node(pg, '#btn-del-stage'), '#stage-sel 選項': pg.evaluate("()=>{const s=document.getElementById('stage-sel'); return s? s.options.length : null}"),
                             '截圖': S.take(pg, role)}
                ctx.close()
            for role in ('editor', 'viewer'):
                ctx, pg, _ = login(br, srv, LA, role, init_js=DELAY_ME)
                pg.goto(edit_url(srv, M['mid']))
                pg.wait_for_timeout(2500)
                pre = {'#btn-del-stage': node(pg, '#btn-del-stage'), 'ROLE_READY': pg.evaluate("()=>{try{return ROLE_READY}catch(e){return 'n/a'}}")}
                pg.wait_for_timeout(7000)
                post = {'#btn-del-stage': node(pg, '#btn-del-stage'), 'ROLE_READY': pg.evaluate("()=>{try{return ROLE_READY}catch(e){return 'n/a'}}")}
                out['%s /api/me 回來之前' % role] = pre
                out['%s /api/me 回來之後' % role] = post
                ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    finally:
        srv.stop()
    out['截圖'] = S.list
    out['同輪 sha256 相同'] = S.dup()
    save('b05_delst.json', out)
    return 0


if __name__ == '__main__':
    cmd = sys.argv[1]
    patch = sys.argv[sys.argv.index('--patch') + 1] if '--patch' in sys.argv else None
    fn = {'review': review, 'dbl': dbl, 'assign': assign, 'roles12': roles12, 'viewerq': viewerq,
          'lock': lock, 'submit': submit, 'delst': delst}[cmd]
    sys.exit(fn(patch) if cmd == 'review' else fn())
