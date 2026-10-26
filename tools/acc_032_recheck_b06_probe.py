# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 6 批:要開瀏覽器的那幾段,先在沙盒站量好落檔,判定段(acc_032_recheck_b06.py)再讀。

各件各自一次(經 heavy.py run 4 起;互不相依,被砍只重跑那一件):
  edit  :第 76 條 8-4-19 Q8 / Q9、第 77 條 8-4-20 S1~S5 / S9 —— 四角色開 /ie-edit:刪版 / 另存 / 存檔 / 版本下拉 / 送審 五顆
  cell  :第 78 條 8-4-21 T1~T6 / T10 / T13、第 80 條 8-4-22 U1~U6 / U11 —— 四角色 × HA(未鎖)/ HB(已鎖)開舊頁 /ie/<h>/detail
  walk  :第 78 條 8-4-21【驗收】②③ —— 先造 1 列 pending,manager 走 /ie-list →【審核佇列】→ /ie/reviews →【查看】
  enter [--patch RO]:第 81 條 8-4-23 ①~⑥(RO = C-1240 追記那一案:把 READONLY 那一行拿掉 ⇒ ⑤ 必翻紅)
  bound :第 79 條 9-4 7-1 / 7-6 / 7-7 —— 生產目標欄、切越文、連點兩次存檔
  badge :第 85 條 11-d ③ —— 列表頁「待確認」淡色徽章(站複本原樣 / 沙盒 backfill 之後)

沙盒:HEAD 的 git archive 樹複本(與 acc_032_recheck_b06_http.py 共用 9_待刪\\032_recheck\\b06_tree_<HEAD>)+ station.db 線上複本 + 沙盒內自建帳號(lc_*)。
5140 本體、產品樹、DC 的 3_過程 一律不寫(落檔、截圖都在 9_待刪\\032_recheck\\)。
資料前置(只在沙盒複本):Model 的 model_key 全是 ''(同第 4 / 5 批)⇒ 補用到的那幾個,否則分派不了。

用法:python tools/acc_032_recheck_b06_probe.py edit|cell|walk|enter|bound|badge [--patch RO]
"""
import hashlib
import io
import json
import os
import re
import shutil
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
import acc_032_recheck_b06_http as H       # noqa: E402  只借 tree / head
RO_A = "    READONLY = !me.user || !['data_entry'].includes(me.user.role);"
RO_B = "    READONLY = false;"


def ro_tree():
    base = H.tree()
    n = 1
    while os.path.exists(os.path.join(BOX, 'b06_red_RO_%d' % n)):
        n += 1
    t = os.path.join(BOX, 'b06_red_RO_%d' % n)
    shutil.copytree(base, t)
    p = os.path.join(t, 'ie_model_edit.html')
    src = io.open(p, encoding='utf-8', newline='').read()
    assert src.count(RO_A) == 1, 'RO:原句命中 %d 處' % src.count(RO_A)
    io.open(p, 'w', encoding='utf-8', newline='').write(src.replace(RO_A, RO_B))
    assert sha(p) != sha(os.path.join(base, 'ie_model_edit.html'))
    return t


def start(port, patch=None):
    import lc_acceptance as LA
    root = ro_tree() if patch == 'RO' else H.tree()
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    tempfile.tempdir = BOX
    tmp = tempfile.mkdtemp(prefix='b06_%d_' % port, dir=BOX)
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
                 " AND EXISTS(SELECT 1 FROM model_ie_process p WHERE p.model_id=m.id AND p.segment='stitching' AND p.normal_time IS NOT NULL)"
                 " ORDER BY m.id LIMIT ?", n)
    for r in rows:
        x(db, "UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B06_M%d' % r['mid'], r['mid'])
    return rows


def headers(db, n=3):
    rows = q(db, "SELECT s.header_id AS hid, MIN(s.id) AS sid, (SELECT MIN(a.model_id) FROM ob_articles a WHERE a.header_id=s.header_id"
                 " AND a.model_id IS NOT NULL AND TRIM(COALESCE(a.art,''))<>'') AS mid FROM ie_stage s GROUP BY s.header_id"
                 " HAVING mid IS NOT NULL ORDER BY s.header_id LIMIT ?", n)
    for r in rows:
        x(db, "UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B06_M%d' % r['mid'], r['mid'])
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
  return {n:es.length, w:Math.round(r.width), h:Math.round(r.height), display:cs.display, vis:cs.visibility, disabled: !!e.disabled,
          text:(e.innerText||e.value||'').trim().slice(0,40)};}"""


def node(fr, sel):
    try:
        return fr.evaluate(NODE, sel)
    except Exception as e:
        return {'n': None, 'err': str(e)[:120]}


class Shots:
    def __init__(self, tag):
        self.dir = os.path.join(BOX, 'b06_%s_shots_%s' % (tag, time.strftime('%H%M%S')))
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
    return srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=stitching' % (mid, EOLR)


def open_edit(pg, srv, mid, wait=5000):
    pg.goto(edit_url(srv, mid))
    try:
        pg.wait_for_selector('#grid tr[data-zone]', timeout=20000)
    except Exception:
        pass
    pg.wait_for_timeout(wait)


def finish(out, S, name, srv):
    srv.stop()
    out['截圖'] = S.list
    out['同輪 sha256 相同'] = S.dup()
    save(name, out)
    return 0


# ───────────────── edit(第 76 條 Q8 / Q9、第 77 條 S1~S5 / S9)─────────────────
def edit():
    LA, srv, root = start(5961)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('edit')
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = LA.Client(srv, 'manager'), LA.Client(srv, 'editor')
        M = cs[0]
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})
        rid = approve(cm, ce, M['mid'], M['sid'], db, uid_ed)        # 有確認版本 ⇒ viewer 看得到格子(頁不空)
        st, j = ce.call('POST', '/api/model/%d/ie_stages' % M['mid'], {'stage_name': 'B06草稿', 'source_stage_id': M['sid']})
        out['母體'] = {'M': M['mid'], '通過的 review': rid, '另存出的草稿': (j or {}).get('stage_id'),
                     '版本數': len(q(db, 'SELECT id FROM model_ie_stage WHERE model_id=?', M['mid']))}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ROLES:
                ctx, pg, _ = login(br, srv, LA, role)
                open_edit(pg, srv, M['mid'])
                out[role] = {k: node(pg, k) for k in ('#btn-del-stage', '#btn-save-as', '#btn-save', '#stage-sel', '#btn-submit-review')}
                out[role]['工序列'] = pg.evaluate("()=>document.querySelectorAll('tr[data-zone][data-seq]').length")
                out[role]['截圖'] = S.take(pg, role)
                ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    return finish(out, S, 'b06_edit.json', srv)


# ───────────────── cell(第 78 條 T、第 80 條 U)─────────────────
CELL_IDS = ('#btn-approve-stage', '#btn-unlock-stage', '#btn-delete-stage', '#btn-lock-hist', '#stageSelect')


def cell():
    LA, srv, root = start(5962)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('cell')
    try:
        from playwright.sync_api import sync_playwright
        hs = headers(db, 2)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm = LA.Client(srv, 'manager')
        for h in hs:
            cm.call('POST', '/api/ie/%d/assign' % h['hid'], {'user_id': uid_ed})
        HA, HB = hs[0], hs[1]
        lk = cm.call('POST', '/api/ie/stages/%d/%d/approve' % (HB['hid'], HB['sid']), {})
        out['母體'] = {'HA(未鎖)': HA, 'HB(已鎖)': HB, '鎖 HB': lk[0],
                     'ie_stage 每個 header 版本數': {h['hid']: q(db, 'SELECT COUNT(*) n FROM ie_stage WHERE header_id=?', h['hid'])[0]['n'] for h in hs},
                     'HB is_approved': q(db, 'SELECT is_approved FROM ie_stage WHERE id=?', HB['sid'])[0]['is_approved']}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ROLES:
                for nm, h in (('HA', HA), ('HB', HB)):
                    ctx, pg, _ = login(br, srv, LA, role)
                    pg.goto(srv.base + '/ie/%d/detail' % h['hid'])
                    pg.wait_for_timeout(6000)
                    r = {k: node(pg, k) for k in CELL_IDS}
                    r['stageSelect 選項'] = pg.evaluate("()=>{const s=document.getElementById('stageSelect'); return s? s.options.length : null}")
                    r['截圖'] = S.take(pg, '%s_%s' % (nm, role))
                    try:
                        pg.evaluate("()=>{ if(typeof refreshLockUI==='function') return refreshLockUI(); }")
                        pg.wait_for_timeout(2500)
                        r['refreshLockUI() 再跑一次之後'] = {k: node(pg, k) for k in CELL_IDS[:3]}
                    except Exception as e:
                        r['refreshLockUI() 再跑一次之後'] = {'錯': str(e)[:200]}
                    out['%s|%s' % (role, nm)] = r
                    ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    return finish(out, S, 'b06_cell.json', srv)


WATCH = """(() => { window.__rm = []; const ob = new MutationObserver(ms => { for (const m of ms) for (const n of m.removedNodes) {
  if (n.nodeType === 1 && (n.id === 'btn-approve-stage' || (n.querySelector && n.querySelector('#btn-approve-stage'))))
    window.__rm.push({t: Math.round(performance.now()), id: n.id || n.tagName, stack: (new Error()).stack.slice(0, 600)}); } });
  document.addEventListener('DOMContentLoaded', () => ob.observe(document.documentElement, {childList: true, subtree: true})); })();"""


def celldbg():
    """cell 那一件 manager 兩顆量到 0 的根因:MutationObserver 記誰在什麼時候把它拿掉(只量,不改)。"""
    LA, srv, root = start(5968)
    db = srv.db
    out = {'head': H.head(), 'tree': root}
    S = Shots('celldbg')
    try:
        from playwright.sync_api import sync_playwright
        hs = headers(db, 1)
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, _ = login(br, srv, LA, 'manager', init_js=WATCH)
            logs = []
            pg.on('console', lambda m: logs.append(m.text[:300]))
            pg.goto(srv.base + '/ie/%d/detail' % hs[0]['hid'])
            tl = []
            for i in range(12):
                pg.wait_for_timeout(500)
                tl.append((i * 500 + 500, node(pg, '#btn-approve-stage').get('n')))
            out['時間線 (ms, 節點數)'] = tl
            out['拿掉的紀錄'] = pg.evaluate('()=>window.__rm')
            out['/api/me'] = pg.evaluate("async()=>{const r=await fetch('/api/me'); return await r.json();}")
            out['CELL_USER'] = pg.evaluate("()=>{try{return CELL_USER}catch(e){return 'n/a'}}")
            out['console'] = logs[:20]
            out['截圖'] = S.take(pg, 'manager')
            ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    return finish(out, S, 'b06_celldbg.json', srv)


# ───────────────── walk(第 78 條【驗收】②③)─────────────────
def walk():
    LA, srv, root = start(5963)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('walk')
    try:
        from playwright.sync_api import sync_playwright
        hs = headers(db, 1)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = LA.Client(srv, 'manager'), LA.Client(srv, 'editor')
        h = hs[0]
        cm.call('POST', '/api/ie/%d/assign' % h['hid'], {'user_id': uid_ed})
        pend0 = q(db, "SELECT COUNT(*) n FROM ie_review WHERE status='pending'")[0]['n']
        st, j = ce.call('POST', '/api/ie/review/submit', {'header_id': h['hid'], 'stage_id': h['sid']})
        pend1 = q(db, "SELECT COUNT(*) n FROM ie_review WHERE status='pending'")[0]['n']
        out['造 pending'] = {'header': h, 'http': st, 'resp': j, 'pending 前 / 後': [pend0, pend1]}
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, _ = login(br, srv, LA, 'manager')
            pg.goto(srv.base + '/ie-list')
            pg.wait_for_timeout(5000)
            steps = [{'頁': pg.url, '截圖': S.take(pg, '1_ie-list'), '#btn-review-queue': node(pg, '#btn-review-queue')}]
            if (steps[0]['#btn-review-queue'].get('n') or 0) and steps[0]['#btn-review-queue'].get('w'):
                pg.click('#btn-review-queue')
                pg.wait_for_timeout(5000)
                views = pg.locator('button.b-view')
                steps.append({'頁': pg.url, '截圖': S.take(pg, '2_reviews'), '【查看】節點數': views.count(),
                              '【查看】第一顆': node(pg, 'button.b-view')})
                if views.count():
                    with ctx.expect_page(timeout=15000) as np_:
                        views.first.click()
                    p2 = np_.value
                    p2.wait_for_timeout(6000)
                    steps.append({'頁': p2.url, '截圖': S.take(p2, '3_detail'),
                                  '頁上看得到的字(前 120)': p2.evaluate("()=>(document.body.innerText||'').trim().slice(0,120)")})
            out['走'] = steps
            ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    return finish(out, S, 'b06_walk.json', srv)


# ───────────────── enter(第 81 條 8-4-23 ①~⑥)─────────────────
TYPABLE = "()=>[...document.querySelectorAll('input:not([readonly]):not([disabled])')].filter(i=>i.offsetParent&&i.type!=='checkbox'&&i.type!=='hidden'&&!i.closest('#topbar,header,.lang,.langbar')).length"
CELLS = "()=>document.querySelectorAll('#grid td input, #grid td textarea').length"


def enter(patch=None):
    LA, srv, root = start(5964 if not patch else 5965, patch)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base, 'patch': patch}
    S = Shots('enter' + ('_' + patch if patch else ''))
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = LA.Client(srv, 'manager'), LA.Client(srv, 'editor')
        M = cs[0]
        approve(cm, ce, M['mid'], M['sid'], db, uid_ed)                     # 有確認版本 ⇒ viewer 量得到格子(C-1240 母體)
        st, j = ce.call('POST', '/api/model/%d/ie_stages' % M['mid'], {'stage_name': 'B06草稿', 'source_stage_id': M['sid']})
        draft = (j or {}).get('stage_id')
        out['母體'] = {'M': M['mid'], '確認版': M['sid'], 'editor 另存的草稿': draft}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ROLES:
                ctx, pg, _ = login(br, srv, LA, role)
                rr = {}
                pg.goto(srv.base + '/app#ie')
                pg.wait_for_timeout(5000)
                fr = next((f for f in pg.frames if '/ie-list' in f.url), None)
                rr['殼載的 frame'] = fr.url if fr else None
                if fr:
                    rr['③ tr.mrow(看得見)'] = fr.evaluate("()=>[...document.querySelectorAll('tr.mrow')].filter(t=>t.offsetParent).length")
                    n = fr.locator('#gtabs button.gtab').count()
                    for i in range(max(1, n)):
                        if fr.locator('tr.mrow[data-model="%d"]' % M['mid']).count():
                            break
                        if n:
                            fr.locator('#gtabs button.gtab').nth(i).click()
                            fr.wait_for_timeout(500)
                    mk = fr.locator('tr.mrow[data-model="%d"] td.mk' % M['mid'])
                    if mk.count():
                        mk.first.dblclick()
                        pg.wait_for_timeout(5000)
                        ef = next((f for f in pg.frames if '/ie-edit' in f.url), None)
                        rr['① 進到 /ie-edit'] = ef is not None
                        rr['① 網址'] = ef.url if ef else [f.url for f in pg.frames]
                        if ef:
                            try:
                                ef.wait_for_selector('#grid tr[data-zone]', timeout=15000)
                            except Exception:
                                pass
                            ef.wait_for_timeout(2000)
                            rr['② 工序列'] = ef.evaluate("()=>document.querySelectorAll('tr[data-zone][data-seq]').length")
                            rr['② 分區抬頭 tr.zone-h'] = ef.evaluate("()=>document.querySelectorAll('tr.zone-h').length")
                            rr['⑤㈠ 可填格'] = ef.evaluate(TYPABLE)
                            rr['格子總數'] = ef.evaluate(CELLS)
                            rr['⑤㈡ 三顆鈕'] = {k: node(ef, k) for k in ('#btn-save', '#btn-save-as', '#btn-submit-review')}
                            rr['C-927 #btn-withdraw-review(不進分母)'] = node(ef, '#btn-withdraw-review')
                rr['⑥ 截圖'] = S.take(pg, role)
                out[role] = rr
                ctx.close()
            # ④ editor 改得動:草稿那一版 任一格填值 → 存檔 → 重整 ⇒ 值還在
            ctx, pg, _ = login(br, srv, LA, 'editor')
            pg.goto(edit_url(srv, M['mid']) + ('&stage_id=%d' % draft if draft else ''))
            try:
                pg.wait_for_selector('#grid tr[data-zone]', timeout=20000)
            except Exception:
                pass
            pg.wait_for_timeout(4000)
            loc = pg.locator("#grid tr[data-zone][data-seq] input.nt:not([readonly]):not([disabled])")
            r4 = {'可填 normal_time 格': loc.count()}
            if loc.count():
                tr = loc.first.locator('xpath=ancestor::tr[1]')
                z, s_ = tr.get_attribute('data-zone'), tr.get_attribute('data-seq')
                old = loc.first.input_value()
                newv = str(round(float(old or 0) + 1.25, 2))
                loc.first.fill(newv)
                loc.first.dispatch_event('change')
                pg.wait_for_timeout(500)
                pg.click('#btn-save')
                pg.wait_for_timeout(4000)
                pg.reload()
                try:
                    pg.wait_for_selector('#grid tr[data-zone]', timeout=20000)
                except Exception:
                    pass
                pg.wait_for_timeout(4000)
                v2 = pg.locator("#grid tr[data-zone='%s'][data-seq='%s'] input.nt" % (z, s_)).first.input_value()
                dbv = q(db, "SELECT normal_time FROM model_ie_process WHERE model_id=? AND stage_id=? AND zone=? AND seq=? AND segment='stitching'",
                        M['mid'], draft, z, int(s_))
                r4.update({'格': '%s/第 %s 道' % (z, s_), '原值': old, '填': newv, '重整後畫面': v2, 'DB': dbv})
            out['④ editor'] = r4
            ctx.close()
            br.close()
        # ⑤㈢ 後端:三個角色直打 IE 寫入端點 ⇒ 403 / 405 / 409,DB 一格沒改
        before = q(db, 'SELECT id, normal_time, updated_at FROM model_ie_process WHERE model_id=? ORDER BY id', M['mid'])
        r3 = {}
        rowk = q(db, "SELECT zone, seq FROM model_ie_process WHERE model_id=? AND segment='stitching' AND normal_time IS NOT NULL LIMIT 1", M['mid'])[0]
        for role in ('manager', 'admin', 'viewer'):
            cl = LA.Client(srv, role)
            r3[role] = cl.call('PUT', '/api/model/%d/ie_row' % M['mid'], {'eolr': EOLR, 'segment': 'stitching', 'zone': rowk['zone'],
                                                                            'seq': rowk['seq'], 'normal_time': 77.7})[0]
        out['⑤㈢ 後端'] = {'碼': r3, 'DB 一格沒改': before == q(db, 'SELECT id, normal_time, updated_at FROM model_ie_process WHERE model_id=? ORDER BY id', M['mid'])}
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    return finish(out, S, 'b06_enter%s.json' % ('_' + patch if patch else ''), srv)


# ───────────────── bound(第 79 條 7-1 / 7-6 / 7-7)─────────────────
def bound():
    LA, srv, root = start(5966)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('bound')
    try:
        from playwright.sync_api import sync_playwright
        cs = cands(db)
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm = LA.Client(srv, 'manager')
        M = cs[0]
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, _ = login(br, srv, LA, 'editor')
            open_edit(pg, srv, M['mid'])
            ths = pg.evaluate("()=>[...document.querySelectorAll('#grid th, thead th')].map(t=>(t.innerText||'').trim()).filter(Boolean)")
            out['7-1 表頭'] = ths
            out['7-1 表頭含 生產目標 / 生产目标'] = [t for t in ths if re.search('生產目標|生产目标|Mục tiêu', t)]
            out['7-1 截圖'] = S.take(pg, '7-1')
            # 7-7 連點兩次存檔:攔下送往寫入端點的請求數,DB 只寫一次
            reqs = []
            pg.on('request', lambda r: reqs.append((r.method, r.url)) if r.method in ('PUT', 'POST') and '/api/model/' in r.url else None)
            loc = pg.locator("#grid tr[data-zone][data-seq] input.nt:not([readonly]):not([disabled])")
            r7 = {'可填格': loc.count()}
            if loc.count():
                tr = loc.first.locator('xpath=ancestor::tr[1]')
                z, s_ = tr.get_attribute('data-zone'), tr.get_attribute('data-seq')
                old = loc.first.input_value()
                loc.first.fill(str(round(float(old or 0) + 2.5, 2)))
                loc.first.dispatch_event('change')
                pg.wait_for_timeout(500)
                n0 = q(db, 'SELECT COUNT(*) n FROM model_ie_process WHERE model_id=?', M['mid'])[0]['n']
                pg.dblclick('#btn-save')
                pg.wait_for_timeout(5000)
                r7.update({'格': '%s/第 %s 道' % (z, s_), '寫入請求': reqs[:], 'model_ie_process 列數 前 / 後': [n0, q(db, 'SELECT COUNT(*) n FROM model_ie_process WHERE model_id=?', M['mid'])[0]['n']],
                           '同一道列數': q(db, "SELECT COUNT(*) n FROM model_ie_process WHERE model_id=? AND segment='stitching' AND zone=? AND seq=?", M['mid'], z, int(s_))[0]['n']})
            out['7-7'] = r7
            # 7-6 切越文:表頭 / 工序名 / 機種名 / 對話框 / 錯誤訊息
            pg.evaluate("()=>AtlasI18n.setLang('vi')")
            pg.wait_for_timeout(1500)
            pg.reload()
            try:
                pg.wait_for_selector('#grid tr[data-zone]', timeout=20000)
            except Exception:
                pass
            pg.wait_for_timeout(4000)
            CJK = r'[\u4e00-\u9fff]'
            ths = pg.evaluate("()=>[...document.querySelectorAll('#grid th, thead th')].map(t=>(t.innerText||'').trim()).filter(Boolean)")
            names = pg.evaluate("()=>[...document.querySelectorAll('#grid tr[data-zone][data-seq] input.pn, #grid tr[data-zone][data-seq] input.pnvi')].slice(0,8).map(e=>(e.value||e.innerText||'').trim())")
            title = pg.evaluate("()=>{const e=document.querySelector('#model-name,#mname,.model-name,h1,h2'); return e? (e.innerText||'').trim() : null}")
            zones = pg.evaluate("()=>[...document.querySelectorAll('tr.zone-h')].map(t=>(t.innerText||'').trim()).slice(0,10)")
            out['7-6'] = {'lang': pg.evaluate("()=>AtlasI18n.lang()"), '表頭': ths, '表頭含中文的': [t for t in ths if re.search(CJK, t)],
                          '工序名(前 8)': names, '工序名含中文的': [t for t in names if re.search(CJK, t)],
                          '機種名': title, '分區抬頭': zones, '分區抬頭含中文的': [t for t in zones if re.search(CJK, t)],
                          '截圖': S.take(pg, '7-6_vi')}
            # 錯誤訊息:填一個文字進數字格 → 存檔 ⇒ 訊息
            if loc.count():
                loc.first.fill('abc')
                loc.first.dispatch_event('change')
                pg.wait_for_timeout(300)
                pg.click('#btn-save')
                pg.wait_for_timeout(3000)
                msg = pg.evaluate("()=>{const c=[...document.querySelectorAll('#msg,.toast,.dlg,.atlas-dialog,[role=dialog],.err')].map(e=>(e.innerText||'').trim()).filter(Boolean); return c.slice(0,4)}")
                out['7-6']['錯誤訊息'] = msg
                out['7-6']['錯誤訊息含中文的'] = [m for m in msg if re.search(CJK, m)]
                out['7-6']['錯誤截圖'] = S.take(pg, '7-6_err')
            ctx.close()
            br.close()
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    return finish(out, S, 'b06_bound.json', srv)


# ───────────────── badge(第 85 條 ③)─────────────────
def badge():
    LA, srv, root = start(5967)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('badge')
    try:
        from playwright.sync_api import sync_playwright
        targets = [100047, 100140]
        out['ie_version 列數(站複本原樣)'] = q(db, 'SELECT COUNT(*) n FROM ie_version')[0]['n']

        def look(tag):
            with sync_playwright() as p:
                br = p.chromium.launch()
                ctx, pg, _ = login(br, srv, LA, 'manager')
                pg.goto(srv.base + '/ie-list')
                pg.wait_for_timeout(6000)
                hits = pg.evaluate("""()=>[...document.querySelectorAll('*')].filter(e=>e.children.length===0 && /待確認/.test(e.innerText||''))
                                    .map(e=>{const r=e.getBoundingClientRect(); return {tag:e.tagName, cls:e.className, w:Math.round(r.width), h:Math.round(r.height),
                                    row:(e.closest('tr')||{}).getAttribute? e.closest('tr').getAttribute('data-hid')||e.closest('tr').getAttribute('data-model') : null}})""")
                rec = {'「待確認」節點': hits[:10], '節點數': len(hits), '有面積的': sum(1 for h in hits if h['w'] > 0 and h['h'] > 0),
                       '截圖': S.take(pg, tag)}
                ctx.close()
                br.close()
            return rec
        out['站複本原樣'] = look('原樣')
        # 沙盒跑一次 backfill(產品碼沒有呼叫點)再看
        import subprocess
        code = ("import sys,os,sqlite3;sys.path.insert(0,%r);os.environ['ATLAS_DB']=%r;os.environ['SKIP_SCHEMA_GUARD']='1';import database as d;"
                "c=sqlite3.connect(%r);c.row_factory=sqlite3.Row;print(d.backfill_ie_version(c));c.commit()") % (os.path.join(root, 'flask_backend'), db, db)
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace')
        out['backfill'] = (r.stdout or r.stderr)[-400:]
        out['needs_review=1'] = [x_['header_id'] for x_ in q(db, 'SELECT header_id FROM ie_version WHERE needs_review=1')]
        out['backfill 之後'] = look('backfill後')
        out['targets'] = targets
    except Exception as e:
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
    return finish(out, S, 'b06_badge.json', srv)


if __name__ == '__main__':
    cmd = sys.argv[1]
    patch = sys.argv[sys.argv.index('--patch') + 1] if '--patch' in sys.argv else None
    fn = {'edit': edit, 'cell': cell, 'walk': walk, 'enter': enter, 'bound': bound, 'badge': badge, 'celldbg': celldbg}[cmd]
    sys.exit(fn(patch) if cmd == 'enter' else fn())
