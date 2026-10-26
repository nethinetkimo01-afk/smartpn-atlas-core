# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 7 批:要開瀏覽器的那幾段,先在沙盒站量好落檔,判定段(acc_032_recheck_b07.py)再讀。

各件各自一次(經 heavy.py run 4 起;互不相依,被砍只重跑那一件):
  modal [--patch NEG]:第 95 條 14-2-b ①~④ —— editor 開 /ie-edit,X >= 1 / X = 0 兩個分區各開一次匯入 modal 讀 N,
                       再真的按【執行匯入】讀訊息的 X → X+Y;NEG = 把算 N 的那一支改回【連常駐空白新增列一起數】(陰性對照)
  pr102 :第 103 條 PR-102 ①~③ —— manager 開舊頁 /ie/<h>/detail:先量【設為鎖定版】鈕節點;
          再在同一頁呼叫 approveCurrentStage()(鈕節點 0,只能這樣叫到那一支),在頁內對話框真的按【取消】/ 留白按【確定】
  vpages:第 104 條 15-6a ② —— viewer 打得開的頁由沙盒 app.py 的 route 機械枚舉,逐頁量看得見的可改入口
  list  :第 93 條 14-2【新增 Model】MP 三欄顯示「—」、【產能導出】匯出檔列數 = 畫面列數 + viewer 看不看得到那顆鈕;
          第 96 條 14-4 ②㈢ 編輯頁上的群組格(data-group-cell)與庫裡逐格對

沙盒:HEAD 的 git archive 樹複本(與 acc_032_recheck_b07_http.py 共用 9_待刪\\032_recheck\\b07_tree_<HEAD>)+ station.db 線上複本 + 沙盒內自建帳號(lc_*)。
5140 本體、產品樹、DC 的 3_過程 一律不寫(落檔、截圖都在 9_待刪\\032_recheck\\)。

用法:python tools/acc_032_recheck_b07_probe.py modal|pr102|vpages|list [--patch NEG]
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
E = 120
SEG = 'stitching'
import acc_032_recheck_b07_http as H       # noqa: E402  只借 tree / head
import acc_032_recheck_b05_http as HT      # noqa: E402  只借 routes
NEG_A = "  return document.querySelectorAll('tr[data-zone=\"'+cssq(z)+'\"][data-seq]:not([data-newrow])').length;"
NEG_B = "  return document.querySelectorAll('tr[data-zone=\"'+cssq(z)+'\"][data-seq]').length;"


def neg_tree():
    base = H.tree()
    n = 1
    while os.path.exists(os.path.join(BOX, 'b07_red_NEG_%d' % n)):
        n += 1
    t = os.path.join(BOX, 'b07_red_NEG_%d' % n)
    shutil.copytree(base, t)
    p = os.path.join(t, 'ie_model_edit.html')
    src = io.open(p, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in src else '\n'
    a, b = NEG_A.replace('\n', nl), NEG_B.replace('\n', nl)
    assert src.count(a) == 1, 'NEG:原句命中 %d 處' % src.count(a)
    io.open(p, 'w', encoding='utf-8', newline='').write(src.replace(a, b))
    assert sha(p) != sha(os.path.join(base, 'ie_model_edit.html')), '破壞沒下成功'
    return t


def start(port, patch=None):
    import lc_acceptance as LA
    root = neg_tree() if patch == 'NEG' else H.tree()
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    tempfile.tempdir = BOX
    tmp = tempfile.mkdtemp(prefix='b07_%d_' % port, dir=BOX)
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


def one(db, sql, *a):
    r = q(db, sql, *a)
    return list(r[0].values())[0] if r else None


def x(db, sql, *a):
    c = sqlite3.connect(db)
    try:
        c.execute(sql, a)
        c.commit()
    finally:
        c.close()


def pick_model(db):
    """與 HTTP 那一支同一個撈法(群組最多的那一版)。"""
    r = q(db, "SELECT s.model_id AS mid, s.id AS sid, (SELECT COUNT(*) FROM model_ie_process_group g WHERE g.stage_id=s.id) AS m"
              " FROM model_ie_stage s WHERE EXISTS(SELECT 1 FROM ob_articles a WHERE a.model_id=s.model_id AND a.header_id IS NOT NULL)"
              " ORDER BY m DESC, (SELECT COUNT(*) FROM model_ie_post_value v JOIN model_ie_process p ON p.id=v.row_id WHERE p.stage_id=s.id) DESC, s.id LIMIT 2")
    for rr in r:
        x(db, "UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B07_M%d' % rr['mid'], rr['mid'])
    return r


def login(br, srv, LA, role):
    ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
    pg = ctx.new_page()
    pg.goto(srv.base + '/login')
    st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                     [LA.USERS[role][0], LA.PW])
    return ctx, pg, st


class Shots:
    def __init__(self, tag):
        self.dir = os.path.join(BOX, 'b07_%s_shots_%s' % (tag, time.strftime('%H%M%S')))
        os.makedirs(self.dir)
        self.list = []

    def take(self, pg, name):
        p = os.path.join(self.dir, '%02d_%s.png' % (len(self.list) + 1, name))
        pg.screenshot(path=p)
        self.list.append({'名': name, 'sha256': sha(p)})
        return os.path.basename(p)


def finish(out, S, name, srv):
    try:
        srv.stop()
    except Exception:
        pass
    out['截圖'] = S.list
    save(name, out)
    return 0


def open_edit(pg, srv, mid, sid, seg=SEG, wait=4000):
    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=%s&stage_id=%d' % (mid, E, seg, sid))
    try:
        pg.wait_for_selector('#grid tr[data-zone]', timeout=25000)
    except Exception:
        pass
    pg.wait_for_timeout(wait)


# ───────────────── modal(第 95 條 14-2-b)─────────────────
ZCOUNT = """(z)=>({real: document.querySelectorAll('tr[data-zone="'+CSS.escape(z)+'"][data-seq]:not([data-newrow])').length,
                  all: document.querySelectorAll('tr[data-zone="'+CSS.escape(z)+'"][data-seq]').length,
                  newrow: document.querySelectorAll('tr[data-zone="'+CSS.escape(z)+'"][data-newrow]').length})"""


def modal(patch=None):
    LA, srv, root = start(5971 if not patch else 5972, patch)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'patch': patch, 'base': srv.base}
    S = Shots('modal_%s' % (patch or 'main'))
    try:
        from playwright.sync_api import sync_playwright
        M, M2 = pick_model(db)
        uid_ed = one(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])
        cm, ce = LA.Client(srv, 'manager'), LA.Client(srv, 'editor')
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})
        st, j = ce.call('POST', '/api/model/%d/ie_stages' % M['mid'], {'stage_name': 'B07匯入草稿', 'stage_id': M['sid']})
        D = j.get('stage_id')
        out['母體'] = {'M': M['mid'], '來源 M2': M2['mid'], 'M2 model_key': one(db, 'SELECT model_key FROM model WHERE id=?', M2['mid']), '草稿 D': D, '另存': [st, j.get('ok')]}
        # 兩個分區:X >= 1(與 M2 同名、M2 有道的那一個)與 X = 0(cutting 段裡 D 一道都沒有、而 M2 有的那一個)
        zx = q(db, "SELECT p.zone, COUNT(*) n FROM model_ie_process p WHERE p.stage_id=? AND p.segment=? GROUP BY p.zone ORDER BY n", D, SEG)
        m2z = {r['zone']: r['n'] for r in q(db, 'SELECT zone, COUNT(*) n FROM model_ie_process WHERE stage_id=? AND segment=? GROUP BY zone', M2['sid'], SEG)}
        z1 = next((r['zone'] for r in zx if r['n'] >= 1 and m2z.get(r['zone'])), None)
        out['分區'] = {'D 各分區道數': zx, 'M2 各分區道數': m2z, 'X>=1 那一個': z1}
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, _ = login(br, srv, LA, 'editor')
            res = {}
            for seg in (SEG, 'cutting', 'assembly', 'stf'):
                open_edit(pg, srv, M['mid'], D, seg)
                zs = pg.evaluate("()=>[...document.querySelectorAll('tr.zone-h')].map(t=>t.getAttribute('data-zone-h'))")
                zn = pg.evaluate("()=>[...new Set([...document.querySelectorAll('tr[data-zone]')].map(t=>t.getAttribute('data-zone')))]")
                cnts = {z: pg.evaluate(ZCOUNT, z) for z in zn}
                res[seg] = {'分區': zn, '各分區列數': cnts, 'zone-h': zs[:40]}
                if seg == SEG:
                    continue
                if not res.get('X=0'):
                    z0 = next((z for z, c in cnts.items() if c['real'] == 0), None)
                    if z0:
                        res['X=0'] = {'segment': seg, 'zone': z0}
            out['畫面上的分區'] = res

            def read_n(seg, z):
                open_edit(pg, srv, M['mid'], D, seg)
                c = pg.evaluate(ZCOUNT, z)
                # 那一個分區標題列上的【匯入】鈕(真的點)
                hdr = pg.locator('tr.zone-h', has_text=z).first
                b = hdr.locator('button.btn-import')
                nb = b.count()
                if nb:
                    b.first.click()
                else:
                    pg.evaluate('(z)=>openImportPicker(z)', z)
                pg.wait_for_selector('#imp-dlg', timeout=10000)
                txt = pg.inner_text('#imp-dlg')
                m = re.search(r'接在現有\s*(\d+)\s*筆', txt)
                return c, nb, (int(m.group(1)) if m else None), txt[:400]
            c1, nb1, n1, t1 = read_n(SEG, z1)
            S.take(pg, 'modal_X1')
            out['① X>=1'] = {'segment': SEG, 'zone': z1, '畫面列數': c1, '匯入鈕節點': nb1, 'modal 的 N': n1, 'modal 全文': t1}
            # ③ 真的按【執行匯入】:打 M2 的 model_key 找、選第一筆、按
            pg.fill('#imp-q', out['母體']['M2 model_key'] or '')
            pg.click('#imp-find')
            pg.wait_for_timeout(2500)
            rows = pg.locator('tr[data-imp-src="%d"]' % M2['mid'])
            nrow = rows.count()
            if nrow:
                rows.first.click()
                pg.click('#imp-ok')
                pg.wait_for_timeout(6000)
            msgt = pg.inner_text('#msg') if pg.locator('#msg').count() else ''
            mm = re.search(r'(\d+)\s*→\s*(\d+)\s*筆.*?新的序號\s*(\d+)\s*…\s*(\d+)', msgt)
            out['③ 執行匯入'] = {'來源列找得到': nrow, '訊息': msgt[:300], 'X→X+Y': [int(g) for g in mm.groups()] if mm else None,
                              'DB:D 這一分區道數(之後)': one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE stage_id=? AND segment=? AND zone=?', D, SEG, z1),
                              'DB:同 Model 新出現的版本(ensureScratch)': q(db, 'SELECT id, stage_name FROM model_ie_stage WHERE model_id=? ORDER BY id DESC LIMIT 2', M['mid'])}
            S.take(pg, 'after_import')
            z0 = res.get('X=0')
            if z0:
                c0, nb0, n0, t0 = read_n(z0['segment'], z0['zone'])
                S.take(pg, 'modal_X0')
                out['② X=0'] = {'segment': z0['segment'], 'zone': z0['zone'], '畫面列數': c0, '匯入鈕節點': nb0, 'modal 的 N': n0, 'modal 全文': t0}
            else:
                out['② X=0'] = '畫面上找不到 X = 0 的分區'
            ctx.close()
            br.close()
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:500], traceback.format_exc()[-800:])
    return finish(out, S, 'b07_modal_%s.json' % (patch or 'main'), srv)


# ───────────────── pr102(第 103 條)─────────────────
def pr102():
    LA, srv, root = start(5973)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('pr102')
    try:
        from playwright.sync_api import sync_playwright
        h = q(db, 'SELECT s.header_id hid, s.id sid FROM ie_stage s WHERE s.is_approved=0 AND NOT EXISTS(SELECT 1 FROM lock_history l WHERE l.stage_id=s.id)'
                  ' AND EXISTS(SELECT 1 FROM ob_articles a WHERE a.header_id=s.header_id AND a.model_id IS NOT NULL) ORDER BY s.header_id LIMIT 1')[0]
        out['母體'] = h

        def st8():
            return {'lock_history(這個 header)': one(db, 'SELECT COUNT(*) FROM lock_history WHERE header_id=?', h['hid']),
                    'ie_stage.is_approved(這一版)': one(db, 'SELECT is_approved FROM ie_stage WHERE id=?', h['sid']),
                    'lock_history 最後一列 note': q(db, 'SELECT note, typeof(note) t FROM lock_history WHERE header_id=? ORDER BY id DESC LIMIT 1', h['hid'])}
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, _ = login(br, srv, LA, 'manager')
            pg.goto(srv.base + '/ie/%d/detail' % h['hid'])
            pg.wait_for_timeout(6000)
            out['鈕節點'] = {s_: pg.evaluate("(s)=>{const e=document.querySelector(s); if(!e) return {n:0};"
                                          " const r=e.getBoundingClientRect(); return {n:1, w:r.width, h:r.height, display:getComputedStyle(e).display};}", s_)
                           for s_ in ('#btn-approve-stage', '#btn-unlock-stage', '#btn-delete-stage', '#btn-lock-hist')}
            out['頁上有 approveCurrentStage'] = pg.evaluate("()=>typeof approveCurrentStage")
            out['STAGE 是哪一版'] = pg.evaluate("()=>{try{return STAGE? {id:STAGE.id, name:STAGE.stage_name}: null}catch(e){return 'ERR '+e}}")
            S.take(pg, 'detail_manager')

            def run(label, action):
                b = st8()
                pg.evaluate("()=>{window.__p = approveCurrentStage();}")
                pg.wait_for_timeout(1200)
                dlg1 = pg.evaluate("()=>{const d=[...document.querySelectorAll('[role=dialog],.atlas-dialog,.ad-dlg')].filter(e=>e.offsetParent!==null); return d.map(e=>(e.innerText||'').slice(0,160));}")
                S.take(pg, label + '_1confirm')
                # 第一個對話框(確認設為鎖定版)按確定
                pg.get_by_role('button', name='設為鎖定版').last.click()
                pg.wait_for_timeout(1200)
                dlg2 = pg.evaluate("()=>{const d=[...document.querySelectorAll('[role=dialog],.atlas-dialog,.ad-dlg')].filter(e=>e.offsetParent!==null); return d.map(e=>(e.innerText||'').slice(0,200));}")
                vis_note = pg.evaluate("()=>{const i=[...document.querySelectorAll('input,textarea')].filter(e=>e.offsetParent!==null&&!e.disabled); return i.length;}")
                S.take(pg, label + '_2prompt')
                if action == 'cancel':
                    pg.get_by_role('button', name='取消').last.click()
                else:
                    pg.get_by_role('button', name='確定').last.click()
                pg.wait_for_timeout(2500)
                dlg3 = pg.evaluate("()=>{const d=[...document.querySelectorAll('[role=dialog],.atlas-dialog,.ad-dlg')].filter(e=>e.offsetParent!==null); return d.map(e=>(e.innerText||'').slice(0,200));}")
                S.take(pg, label + '_3after')
                try:
                    pg.get_by_role('button', name='確定').last.click(timeout=2000)
                except Exception:
                    pass
                return {'前': b, '後': st8(), '第一個對話框': dlg1, '第二個對話框(備註)': dlg2, '看得到的可填框數': vis_note, '按完之後的對話框': dlg3}
            out['① 按取消'] = run('cancel', 'cancel')
            out['② 留白確定'] = run('blank', 'ok')
            ctx.close()
            br.close()
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:500], traceback.format_exc()[-800:])
    return finish(out, S, 'b07_pr102.json', srv)


# ───────────────── vpages(第 104 條 15-6a ②)─────────────────
JS_INPUTS = """() => { const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const out = []; document.querySelectorAll('input,textarea,select,[contenteditable=true]').forEach(e => {
    const t = (e.type || '').toLowerCase(); if (t === 'hidden') return; if (e.disabled || e.readOnly) return; if (!vis(e)) return;
    out.push((e.tagName + (t ? '[' + t + ']' : '') + '#' + (e.id || '') + '.' + (e.className || '')).slice(0, 70)); }); return out; }"""
JS_WORDS = r"""(words) => { const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const hits = []; document.querySelectorAll('button,a,[role=button],.btn,input[type=button],input[type=submit]').forEach(e => {
    if (!vis(e)) return; const t = (e.innerText || e.value || '').trim(); if (!t) return;
    if (words.some(w => t.includes(w))) hits.push(t.slice(0, 30)); }); return hits; }"""
WRITE_WORDS = ['新增', '建立', '改名', '刪除', '存檔', '儲存', '送審', '審核', '通過', '駁回', '反審核', '鎖定', '解鎖', '匯入', '上傳',
               '匯出', '導出', '下載', '編輯', '合併', '解除', '還原', '備份', '指派', '分派', '套用', '另存']      # 沿用 C-885 那一份的寫入動詞(扣掉【確定】)


def vpages():
    LA, srv, root = start(5974)
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('vpages')
    try:
        from playwright.sync_api import sync_playwright
        src = io.open(os.path.join(root, 'flask_backend', 'app.py'), encoding='utf-8').read().replace('\r\n', '\n')
        rs = [r for r in HT.routes(src) if not r['path'].startswith('/api/') and 'GET' in r['methods'] and '<' not in r['path']]
        pages = sorted({r['path'] for r in rs})
        out['母體(機械枚舉:非 /api、GET、無路徑參數)'] = pages
        rows = []
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg, _ = login(br, srv, LA, 'viewer')
            for path in pages:
                if path in ('/logout',):
                    rows.append({'route': path, '略過': '登出會把這一趟的登入弄掉'})
                    continue
                try:
                    resp = pg.goto(srv.base + path, timeout=30000)
                    pg.wait_for_timeout(2500)
                    st = resp.status if resp else None
                    ct = (resp.headers.get('content-type') if resp else '') or ''
                    ins = pg.evaluate(JS_INPUTS) if 'html' in ct else []
                    ws = pg.evaluate(JS_WORDS, WRITE_WORDS) if 'html' in ct else []
                    rows.append({'route': path, 'http': st, 'content-type': ct[:40], 'landed': pg.url.replace(srv.base, ''), 'inputs': ins, 'words': ws})
                except Exception as e:
                    rows.append({'route': path, '錯': str(e)[:200]})
            ctx.close()
            br.close()
        out['逐頁'] = rows
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:500], traceback.format_exc()[-800:])
    return finish(out, S, 'b07_vpages.json', srv)


# ───────────────── list(第 93 條兩列畫面格 + 第 96 條 ②㈢)─────────────────
def listp():
    LA, srv, root = start(5975)
    db = srv.db
    out = {'head': H.head(), 'tree': root, 'base': srv.base}
    S = Shots('list')
    try:
        from playwright.sync_api import sync_playwright
        M, M2 = pick_model(db)
        uid_ed = one(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])
        cm, ce = LA.Client(srv, 'manager'), LA.Client(srv, 'editor')
        cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid_ed})
        st, j = ce.call('POST', '/api/model/%d/ie_stages' % M['mid'], {'stage_name': 'B07群組草稿', 'stage_id': M['sid']})
        D = j.get('stage_id')
        st2, j2 = cm.call('POST', '/api/model/create', {'model_key': 'B07_NEWM', 'display_name': 'B07鞋名'})
        NM = j2.get('model_id')
        out['母體'] = {'M': M['mid'], '另存 D': D, '新 Model': NM}
        with sync_playwright() as p:
            br = p.chromium.launch()
            # 96 ②㈢:editor 編輯頁上的群組格 vs 庫
            ctx, pg, _ = login(br, srv, LA, 'editor')
            open_edit(pg, srv, M['mid'], D, SEG, 5000)
            cells = pg.evaluate("""()=>[...document.querySelectorAll('td[data-group-cell]')].map(td=>{const tr=td.closest('tr');
                 const i=td.querySelector('input.ghc'); return {gid:+td.getAttribute('data-group-cell'), zone:tr.getAttribute('data-zone'), seq:+tr.getAttribute('data-seq'),
                 rowspan:+td.getAttribute('rowspan'), hc:(i? i.value: null), label: td.getAttribute('data-group-label')};})""")
            dbg = q(db, 'SELECT g.id gid, g.zone, g.seqs, (SELECT headcount FROM model_ie_group_headcount h WHERE h.group_id=g.id AND h.eolr=?) hc'
                        ' FROM model_ie_process_group g WHERE g.stage_id=? AND g.segment=? AND g.eolr IN (0, ?) ORDER BY g.id', E, D, SEG, E)
            scr = sorted((c['gid'], c['zone'], c['rowspan'], (float(c['hc']) if c['hc'] not in (None, '') else None)) for c in cells)
            dbs = sorted((r['gid'], r['zone'], len(json.loads(r['seqs'])), r['hc']) for r in dbg)
            out['96 ②㈢ 畫面群組格'] = {'畫面': scr, '庫': dbs, '逐格相同': scr == dbs, '畫面格數': len(scr), '庫列數': len(dbs)}
            S.take(pg, 'edit_groups')
            ctx.close()
            # 93【新增 Model】列表頁 MP 三欄顯示「—」;【產能導出】
            for role in ('manager', 'viewer'):
                ctx, pg, _ = login(br, srv, LA, role)
                pg.goto(srv.base + '/ie-list')
                pg.wait_for_timeout(7000)
                exb = pg.evaluate("()=>{const e=document.getElementById('btn-export'); if(!e) return {n:0}; const r=e.getBoundingClientRect();"
                                  " return {n:1, w:r.width, h:r.height, display:getComputedStyle(e).display, text:(e.innerText||'').trim()};}")
                info = {'匯出鈕': exb}
                if role == 'manager':
                    blk = pg.evaluate("""(k)=>{const hits=[...document.querySelectorAll('tr')].filter(tr=>(tr.innerText||'').includes(k));
                        return hits.slice(0,4).map(tr=>[...tr.querySelectorAll('td')].map(td=>(td.innerText||'').trim()).slice(0,20));}""", 'B07_NEWM')
                    info['新 Model 那幾列(各格字面)'] = blk
                    info['列表資料列數(tbody tr,排除空狀態)'] = pg.evaluate("()=>document.querySelectorAll('#tbl tbody tr, table tbody tr[data-mid], table tbody tr[data-model]').length")
                    info['表格 id 與各自 tbody 列數'] = pg.evaluate("()=>[...document.querySelectorAll('table')].map(t=>[t.id||t.className, t.querySelectorAll('tbody tr').length])")
                S.take(pg, 'list_' + role)
                out['93 列表頁 · ' + role] = info
                ctx.close()
            br.close()
        cap = LA.Client(srv, 'manager').op.open(srv.base + '/api/ie/export/capacity').read()
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(cap), read_only=True)
        out['93 匯出檔列數(含表頭)'] = {ws.title: ws.max_row for ws in wb.worksheets}
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:500], traceback.format_exc()[-800:])
    return finish(out, S, 'b07_list.json', srv)


if __name__ == '__main__':
    k = sys.argv[1]
    pt = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == '--patch' else None
    sys.exit({'modal': lambda: modal(pt), 'pr102': pr102, 'vpages': vpages, 'list': listp}[k]())
