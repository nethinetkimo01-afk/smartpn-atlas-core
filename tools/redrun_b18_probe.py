# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 18 批:要開瀏覽器 / 起站的六條(171~176,SPEC §8-4-14-a ~ §8-4-20;經 heavy.py run 4 起)。

一個變體一趟(同 HEAD、rc 0 的變體不重跑)。每一趟:
  起站:acc_032_recheck_b04_probe.start 那一套(沙盒站 + station.db 線上複本 + lc_* 沙盒帳號)。
  資料前置(只在沙盒庫):cands 取兩顆 Model;M1 分派給沙盒 editor 並由 editor 送審(審核佇列有一列 pending、有真 review_id);
           M2 分派給沙盒 editor、不送審(編輯頁量鈕用)。
  層三快照:前置做完之後、量測之前,與全部量測之後,各撈一次 T3 那幾張表(整表逐列逐格)。
  真畫面:四個角色各登一次,每一趟一張截圖(sha256):
     /ie/reviews           —— #tab-queue / #panel-queue / button[id^=btn-unapprove-] 節點數、#tab-queue 面積、看得見的字【你沒有權限】命中數
     /ie-edit?model_id=M2  —— IDS 每一顆:節點數 / display / 寬 / 高
     /ie-edit(/api/me 延 6 秒)—— 同上,在 /api/me 回來之前量一次(fail-open 反面量;記 /api/me 那一刻回來了沒)
     /ie-list 右鍵 M2 那一列 —— CTX 每一項:節點數 / 寬 / 高(另記選單開了沒)
  HTTP:CALLS 那張清單,四個角色各打(LA.Client),記 HTTP 與 error 訊息。
變體 = HEAD 的 git archive 樹複本另拷一份,逐對替換(每一對恰好 1 處,不然停)或檔尾追加。
用法:python tools\\redrun_b18_probe.py <變體 ...>(不給 = 全部)
"""
import datetime
import hashlib
import io
import json
import os
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b04_probe as B4P   # noqa: E402

PBOX = os.path.join(r'D:\smartpn-station\沙盒', 'redrun', 'b18', 'probe')
LIVE = r'D:\smartpn-station\station.db'
PORT = 5418
EOLR = 120
FAKE = 999999
ROLES = ('editor', 'manager', 'admin', 'viewer')
T3 = ['ie_review', 'ie_stage', 'model_ie_stage', 'model_ie_stage_approved', 'lock_history', 'ie_lock_history']
IDS = ['btn-approve-stage', 'btn-unlock-stage', 'btn-submit-review', 'btn-withdraw-review', 'btn-del-stage', 'btn-save-as',
       'btn-save', 'stage-sel']
CTX = ['ctx-lock', 'ctx-unlock', 'ctx-newmodel', 'ctx-review', 'ctx-manage', 'ctx-addart']
APPPY = 'flask_backend/app.py'
EDIT = 'ie_model_edit.html'
RQ = 'review_queue.html'
LST = 'ie_list.html'

RQ_BR = "  if(!CAN_AUDIT_C1032()){\n"
SUB_RM = "  if(ROLE_READY && (!CAN_SUBMIT || UNASSIGNED)){"
DEL_RM1 = "  if(ROLE_READY && !CAN_DELSTAGE){\n    const db3_ = $('btn-del-stage');\n    if(db3_) db3_.remove();"
DEL_RM2 = "  if(ROLE_READY && !CAN_DELSTAGE){\n    const db2_ = $('btn-del-stage');\n    if(db2_) db2_.remove();"
SA_RM = "  if(ROLE_READY && !CAN_SAVEAS){\n    const sa3_ = $('btn-save-as');\n    if(sa3_) sa3_.remove();"
LOCK_RM = "  if(ROLE_READY && !CAN_LOCK){"
CTX_OPEN = "function openCtx(ev,tr){\n"
G_LOCKER = "def _require_locker():\n"
G_SUBMIT = "def _require_submitter():\n"
G_DEL = "def _require_stage_deleter():\n"
ROLE = "(_auth_user() or {}).get('role')"


def guard_force(defline, cond, ret):
    """在某一支 _require_*() 的 def 下一行插一段:cond 成立就直接 return ret(放行 = None;擋 = 403)。"""
    return (APPPY, defline, defline + "    if %s: return %s\n" % (cond, ret))


WRITE_HOOK = ("\n\n@app.after_request\n"
              "def _b18_write(resp):\n"
              "    try:\n"
              "        if request.path == '/api/me':\n"
              "            c = db.get_conn()\n"
              "            c.execute(\"UPDATE ie_stage SET stage_name=COALESCE(stage_name,'')||'B18' WHERE id=(SELECT MIN(id) FROM ie_stage)\")\n"
              "            c.execute(\"UPDATE model_ie_stage SET stage_name=COALESCE(stage_name,'')||'B18' WHERE id=(SELECT MIN(id) FROM model_ie_stage)\")\n"
              "            c.execute(\"UPDATE ie_review SET reject_reason=COALESCE(reject_reason,'')||'B18' WHERE id=(SELECT MAX(id) FROM ie_review)\")\n"
              "            c.commit()\n"
              "            c.close()\n"
              "    except Exception:\n"
              "        pass\n"
              "    return resp\n")


def after_route(path_cond, role_cond, code):
    return (APPPY, None, "\n\n@app.before_request\n"
                         "def _b18_br_%d():\n"
                         "    if request.method == 'GET' and %s and %s == %r:\n"
                         "        return jsonify({'ok': False, 'error': 'B18 壞掉'}), %d\n" % (abs(hash(path_cond + role_cond)) % 100000, path_cond, ROLE, role_cond, code))


VARIANTS = {
    'base': [],
    # ── 171 §8-4-14-a ──
    'v171_dispnone': [(RQ, RQ_BR, RQ_BR + "    if(ME.role==='read_only'){ document.getElementById('tab-queue').style.display='none'; document.getElementById('panel-queue').style.display='none'; showTab('hist'); await loadHistory(); return; }\n")],
    'v171_unapp': [(RQ, RQ_BR, RQ_BR + "    if(ME.role==='read_only'){ document.body.insertAdjacentHTML('beforeend','<button id=\"btn-unapprove-999\">反審核</button>'); }\n")],
    'v171_mgrnotab': [(RQ, "  if(location.hash === '#hist') showTab('hist');", "  document.getElementById('tab-queue')?.remove();\n  if(location.hash === '#hist') showTab('hist');")],
    'v171_eddenied': [(RQ, RQ_BR, RQ_BR + "    if(ME.role==='data_entry'){ document.getElementById('tab-queue')?.remove(); document.getElementById('panel-queue')?.remove(); document.getElementById('denied').style.display='block'; return; }\n")],
    'v171_admtab': [(RQ, RQ_BR, "  if(!CAN_AUDIT_C1032() && ME.role!=='admin'){\n")],
    'v171_api200': [(APPPY, None, "\n\n@app.before_request\ndef _b18_q200():\n    if request.method == 'GET' and request.path == '/api/ie/review/queue' and %s == 'read_only':\n        return jsonify({'ok': True, 'rows': []}), 200\n" % ROLE)],
    'v171_mgrq500': [after_route("request.path == '/api/ie/review/queue'", 'manager', 500)],
    'write': [(APPPY, None, WRITE_HOOK)],
    # ── 172 §8-4-15 ──
    'v172_admshow': [(EDIT, LOCK_RM, "  if(ROLE_READY && !CAN_LOCK && false){")],
    'v172_mgrhide': [(EDIT, LOCK_RM, "  if(ROLE_READY && (!CAN_LOCK || me_b18_mgr())){"), (EDIT, "let CAN_LOCK=false;\n", "let CAN_LOCK=false;\nfunction me_b18_mgr(){ return true; }\n")],
    'v172_ctxnone': [(LST, CTX_OPEN, CTX_OPEN + "  if(ME.role==='admin') return;\n")],
    'v172_adm200': [guard_force(G_LOCKER, "%s == 'admin'" % ROLE, 'None')],
    'v172_admget': [after_route("request.path.endswith('/lock') and request.path.startswith('/api/model/')", 'admin', 500)],
    'v172_mgr403': [guard_force(G_LOCKER, "%s == 'manager'" % ROLE, "(jsonify({'ok': False, 'error': 'B18'}), 403)")],
    # ── 173 §8-4-16 ──
    'v173_admshow': [(EDIT, SUB_RM, "  if(false){")],
    'v173_edhide': [(EDIT, SUB_RM, "  if(ROLE_READY){")],
    'v173_edctx': [(LST, "    if(mid && IS_SUBMITTER()) body+=item('ctx-review'", "    if(false) body+=item('ctx-review'")],
    'v173_adm200': [guard_force(G_SUBMIT, "%s == 'admin'" % ROLE, 'None')],
    'v173_admget': [after_route("request.path.startswith('/api/model/') and request.path.endswith('/review')", 'admin', 500)],
    'v173_ed403': [guard_force(G_SUBMIT, "%s == 'data_entry'" % ROLE, "(jsonify({'ok': False, 'error': 'B18'}), 403)")],
    'v173_failopen': [(EDIT, SUB_RM, "  if(!CAN_SUBMIT || UNASSIGNED){")],
    # ── 174 §8-4-17 ──
    'v174_edhide': [(EDIT, DEL_RM1, "  if(ROLE_READY){\n    const db3_ = $('btn-del-stage');\n    if(db3_) db3_.remove();"),
                    (EDIT, DEL_RM2, "  if(ROLE_READY){\n    const db2_ = $('btn-del-stage');\n    if(db2_) db2_.remove();")],
    'v174_hide': [(EDIT, DEL_RM1, "  if(false){\n    const db3_ = $('btn-del-stage');\n    if(db3_) db3_.remove();"),
                  (EDIT, DEL_RM2, "  if(false){\n    const db2_ = $('btn-del-stage');\n    if(db2_) db2_.remove();")],
    'v174_onepoint': [(EDIT, DEL_RM2, "  if(false){\n    const db2_ = $('btn-del-stage');\n    if(db2_) db2_.remove();")],
    'v174_ed403': [guard_force(G_DEL, "%s == 'data_entry'" % ROLE, "(jsonify({'ok': False, 'error': 'B18'}), 403)")],
    'v174_adm200': [guard_force(G_DEL, "%s in ('admin', 'manager')" % ROLE, 'None')],
    'getstages': [after_route("request.path.startswith('/api/model/') and request.path.endswith('/ie_stages')", 'read_only', 500)],
    'v174_n5b': [(APPPY, None, "\n\n@app.before_request\ndef _b18_n5b():\n    if request.method == 'DELETE' and '/ie_stages/' in request.path and %s == 'data_entry':\n        return jsonify({'ok': False, 'error': 'B18 角色閘擋下'}), 403\n" % ROLE)],
    'v174_n6b': [(APPPY, None, "\n\n@app.before_request\ndef _b18_n6b():\n    if request.method == 'DELETE' and '/ie_stages/' in request.path and %s == 'manager':\n        return jsonify({'ok': False, 'error': 'B18 放行'}), 404\n" % ROLE)],
    # ── 175 §8-4-18 ──
    'v175_nosel': [(EDIT, LOCK_RM, "  if(ROLE_READY && me_b18_isadm()){ const _s=$('stage-sel'); if(_s) _s.remove(); }\n" + LOCK_RM),
                   (EDIT, "let CAN_LOCK=false;\n", "let CAN_LOCK=false;\nlet _B18ROLE='';\nfunction me_b18_isadm(){ return _B18ROLE==='admin'; }\n"),
                   (EDIT, "    READONLY = !me.user || !['data_entry'].includes(me.user.role);\n", "    READONLY = !me.user || !['data_entry'].includes(me.user.role);\n    _B18ROLE = (me.user||{}).role||'';\n")],
    # ── 176 §8-4-20 ──
    'v176_edhide': [(EDIT, SA_RM, "  if(ROLE_READY){\n    const sa3_ = $('btn-save-as');\n    if(sa3_) sa3_.remove();")],
    'v176_hide': [(EDIT, SA_RM, "  if(false){\n    const sa3_ = $('btn-save-as');\n    if(sa3_) sa3_.remove();")],
    'v176_noload': [(EDIT, SA_RM, "  if(ROLE_READY && READONLY){ const _a=$('btn-save'), _b=$('stage-sel'); if(_a) _a.remove(); if(_b) _b.remove(); }\n" + SA_RM)],
    'v176_post': [(APPPY, None, "\n\n@app.before_request\ndef _b18_post():\n    if request.method == 'POST' and request.path.startswith('/api/model/') and request.path.endswith('/ie_stages') and %s in ('manager', 'admin', 'read_only'):\n        return jsonify({'ok': False, 'error': 'B18 放行'}), 404\n" % ROLE)],
    'v176_ed403': [(APPPY, None, "\n\n@app.before_request\ndef _b18_ed403():\n    if request.method == 'POST' and request.path.startswith('/api/model/') and request.path.endswith('/ie_stages') and %s == 'data_entry':\n        return jsonify({'ok': False, 'error': 'B18'}), 403\n" % ROLE)],
    'v176_addart': [(APPPY, None, "\n\n@app.before_request\ndef _b18_addart():\n    if request.method == 'POST' and request.path.startswith('/api/model/') and request.path.endswith('/add_art'):\n        err = _require_ie_editor()\n        if err: return err\n")],
}

DELAY_ME = """(() => { window.__me = {delayed: false, done: false}; const of = window.fetch;
  window.fetch = function(u, o) { const s = String(u && u.url || u);
    if (s.indexOf('/api/me') >= 0 && !window.__me.delayed) { window.__me.delayed = true;
      return new Promise(res => setTimeout(() => { of.apply(this, [u, o]).then(r => { window.__me.done = true; res(r); }); }, 6000)); }
    return of.apply(this, [u, o]); }; })();"""
M_JS = """(ids)=>ids.map(id=>{const es=document.querySelectorAll('#'+id); const e=es[0]; if(!e) return [id,0,null,0,0];
  const r=e.getBoundingClientRect(); return [id, es.length, getComputedStyle(e).display, Math.round(r.width), Math.round(r.height)];})"""
RQ_JS = """()=>{const n=s=>document.querySelectorAll(s).length; const t=document.getElementById('tab-queue'); const r=t?t.getBoundingClientRect():null;
  return {'#tab-queue': n('#tab-queue'), '#panel-queue': n('#panel-queue'), 'button[id^=btn-unapprove-]': n('button[id^=btn-unapprove-]'),
          '#tab-queue 面積': r? [Math.round(r.width), Math.round(r.height)] : null, '#tab-queue display': t? getComputedStyle(t).display : null,
          '#panel-queue display': (document.getElementById('panel-queue')? getComputedStyle(document.getElementById('panel-queue')).display : null),
          '你沒有權限 命中': (document.body.innerText.split('你沒有權限').length - 1), '#main display': (document.getElementById('main')? getComputedStyle(document.getElementById('main')).display : null)};}"""


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def rmtree(p):
    def onerr(f, path, _):
        os.chmod(path, 0o666)
        f(path)
    shutil.rmtree(p, onerror=onerr)


ORIG_TREE = B4P.tree


def base_tree():
    B4P.BOX = os.path.join(PBOX, 'basetree')
    os.makedirs(B4P.BOX, exist_ok=True)
    return ORIG_TREE()


def make_tree(base, var):
    pairs = VARIANTS[var]
    if not pairs:
        return base, '原樣(HEAD 樹)'
    t = os.path.join(PBOX, 'tree_%s' % var)
    if os.path.isdir(t):
        rmtree(t)
    shutil.copytree(base, t)
    made = []
    for rel, a, b in pairs:
        p = os.path.join(t, rel)
        src = io.open(p, encoding='utf-8', newline='').read()
        if a is None:
            new = src + b
        else:
            if '\r\n' in src:
                a, b = a.replace('\n', '\r\n'), b.replace('\n', '\r\n')
            n = src.count(a)
            if n != 1:
                raise AssertionError('破壞造不上去:%s 裡原句命中 %d 處(要 1):%s' % (rel, n, a[:80]))
            new = src.replace(a, b)
        io.open(p, 'w', encoding='utf-8', newline='').write(new)
        made.append('%s:%s' % (rel, ('檔尾追加「%s」' % b.strip()[:120]) if a is None else '「%s」→「%s」' % (a.strip()[:90], b.strip()[:120])))
    return t, ';'.join(made)


def save(vbox, name, obj):
    p = os.path.join(vbox, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def snap(db):
    import sqlite3
    c = sqlite3.connect(db)
    out = {}
    for t in T3:
        try:
            out[t] = sorted([[str(v) for v in r] for r in c.execute('SELECT * FROM "%s"' % t)])
        except Exception as e:
            out[t] = '表不存在:%s' % e
    c.close()
    return out


def calls(M1, M2, rid, hid2, ist):
    """(標籤, 角色, method, path, body)。admin 那幾格打真 id(172 L5 / 173 M5 逐字);對照組一律打 FAKE。"""
    g4 = lambda mid, sid, hid: [('G1', 'POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': EOLR}),
                                ('G2', 'POST', '/api/model/%d/review/withdraw' % mid, {'stage_id': sid, 'eolr': EOLR}),
                                ('G3', 'POST', '/api/ie/review/submit', {'header_id': hid, 'stage_id': sid}),
                                ('G4', 'POST', '/api/ie/review/withdraw', {'header_id': hid, 'stage_id': sid})]
    l4 = lambda mid, h, s: [('L-lock POST', 'POST', '/api/model/%d/lock' % mid, {'eolr': EOLR}),
                            ('L-lock DELETE', 'DELETE', '/api/model/%d/lock' % mid, {'eolr': EOLR}),
                            ('L-stage approve', 'POST', '/api/ie/stages/%d/%d/approve' % (h, s), {}),
                            ('L-stage unlock', 'POST', '/api/ie/stages/%d/unlock' % h, {})]
    out = []
    for role in ROLES:
        out += [(role, 'q GET', 'GET', '/api/ie/review/queue', None),
                (role, 'review GET', 'GET', '/api/model/%d/review' % M2['mid'], None),
                (role, 'lock GET', 'GET', '/api/model/%d/lock' % M2['mid'], None),
                (role, 'ie_stages GET', 'GET', '/api/model/%d/ie_stages' % M2['mid'], None),
                (role, 'models GET', 'GET', '/api/models', None)]
        out += [(role, 'fake ' + k, m, p, b) for k, m, p, b in g4(FAKE, FAKE, FAKE)]
        out += [(role, 'fake ' + k, m, p, b) for k, m, p, b in l4(FAKE, FAKE, FAKE)]
        out += [(role, 'fake stage delete', 'POST', '/api/ie/stages/%d/%d/delete' % (FAKE, FAKE), {}),
                (role, 'fake live DELETE', 'DELETE', '/api/model/%d/ie_stages/%d' % (FAKE, FAKE), None),
                (role, 'fake ie_stages POST', 'POST', '/api/model/%d/ie_stages' % FAKE, {'stage_name': 'B18'}),
                (role, 'fake add_art', 'POST', '/api/model/%d/add_art' % FAKE, {'art': 'B18ART'})]
    out += [('admin', 'real ' + k, m, p, b) for k, m, p, b in g4(M2['mid'], M2['sid'], M2['hid'])]
    out += [('admin', 'real ' + k, m, p, b) for k, m, p, b in l4(M2['mid'], ist[0], ist[1])]
    if rid:
        out += [('viewer', 'real approve', 'POST', '/api/ie/review/%d/approve' % rid, {}),
                ('viewer', 'real reject', 'POST', '/api/ie/review/%d/reject' % rid, {'reason': 'B18'}),
                ('viewer', 'real unapprove', 'POST', '/api/ie/review/%d/unapprove' % rid, {})]
    out += [('viewer', 'fake approve', 'POST', '/api/ie/review/%d/approve' % FAKE, {})]
    return out


def go(vbox, t):
    B4P.BOX = vbox
    B4P.tree = lambda: t
    LA, srv, root = B4P.start(PORT)
    db = srv.db
    q = B4P.q
    out = {'head': B4P.head(), 'tree': root}
    try:
        from playwright.sync_api import sync_playwright
        h0 = time.time()
        hl = []
        while time.time() - h0 < 20 and sum(1 for x in hl[-3:] if x == 200) < 3:
            try:
                import urllib.request
                hl.append(urllib.request.urlopen(srv.base + '/api/health', timeout=5).status)
            except Exception as e:
                hl.append(str(e)[:40])
            time.sleep(1)
        out['health 連續'] = hl
        cs = B4P.cands(db, 2)
        M1, M2 = cs[0], cs[1]
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        cm, ce = B4P.api(LA, srv, 'manager'), B4P.api(LA, srv, 'editor')
        a1 = cm.call('POST', '/api/model/%d/assign' % M1['mid'], {'user_id': uid_ed})
        a2 = cm.call('POST', '/api/model/%d/assign' % M2['mid'], {'user_id': uid_ed})
        s1 = ce.call('POST', '/api/model/%d/review/submit' % M1['mid'], {'stage_id': M1['sid'], 'eolr': EOLR})
        pr = q(db, "SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", M1['sid'])
        rid = pr[0]['id'] if pr else None
        ist = q(db, 'SELECT header_id, id FROM ie_stage WHERE header_id=? ORDER BY id LIMIT 1', M2['hid']) or \
            q(db, 'SELECT header_id, id FROM ie_stage ORDER BY id LIMIT 1')
        ist = (ist[0]['header_id'], ist[0]['id'])
        out['母體'] = {'M1': M1, 'M2': M2, '分派': [a1[0], a2[0]], 'M1 送審': [s1[0], (s1[1] or {}).get('error')], 'review_id': rid,
                     'ie_stage 真 id(header, stage)': ist,
                     '後端回得出來的 id': {'GET /api/model/M2/ie_stages': [s['id'] for s in (ce.call('GET', '/api/model/%d/ie_stages' % M2['mid'])[1] or {}).get('stages', [])]}}
        s_before = snap(db)
        shots = os.path.join(vbox, 'shots')
        os.makedirs(shots, exist_ok=True)
        scr = {}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ROLES:
                rr = {}
                ctx, pg, st = B4P.login(br, srv, LA, role)
                rr['登入'] = st
                pg.goto(srv.base + '/ie/reviews')
                pg.wait_for_timeout(3500)
                rr['reviews'] = pg.evaluate(RQ_JS)
                sp = os.path.join(shots, '%s_reviews.png' % role)
                pg.screenshot(path=sp, full_page=True)
                rr['reviews 截圖'] = [os.path.basename(sp), sha(sp)]
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (M2['mid'], EOLR))
                pg.wait_for_timeout(6000)
                rr['edit'] = pg.evaluate(M_JS, IDS)
                sp = os.path.join(shots, '%s_edit.png' % role)
                pg.screenshot(path=sp, full_page=True)
                rr['edit 截圖'] = [os.path.basename(sp), sha(sp)]
                pg.goto(srv.base + '/ie-list')
                pg.wait_for_timeout(4500)
                sel = 'tr[data-model="%d"]' % M2['mid']
                rr['列表 那一列'] = pg.evaluate("(s)=>document.querySelectorAll(s).length", sel)
                try:
                    pg.locator(sel).first.click(button='right', timeout=8000)
                    pg.wait_for_timeout(800)
                    rr['右鍵 選單 display'] = pg.evaluate("()=>{const c=document.getElementById('ctx'); return c? getComputedStyle(c).display : null}")
                except Exception as e:
                    rr['右鍵 錯'] = '%s: %s' % (type(e).__name__, str(e)[:160])
                rr['ctx'] = pg.evaluate(M_JS, CTX)
                sp = os.path.join(shots, '%s_list_ctx.png' % role)
                pg.screenshot(path=sp)
                rr['ctx 截圖'] = [os.path.basename(sp), sha(sp)]
                ctx.close()
                # /api/me 延 6 秒:回來之前量一次
                ctx2, pg2, _ = B4P.login(br, srv, LA, role)
                pg2.add_init_script(DELAY_ME)
                pg2.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (M2['mid'], EOLR))
                pg2.wait_for_timeout(2500)
                rr['edit 回來之前'] = {'__me': pg2.evaluate("()=>window.__me"), '鈕': pg2.evaluate(M_JS, IDS)}
                sp = os.path.join(shots, '%s_edit_early.png' % role)
                pg2.screenshot(path=sp, full_page=True)
                rr['edit 回來之前 截圖'] = [os.path.basename(sp), sha(sp)]
                pg2.wait_for_timeout(6500)
                rr['edit 回來之後(同一頁)'] = {'__me': pg2.evaluate("()=>window.__me"), '鈕': pg2.evaluate(M_JS, IDS)}
                ctx2.close()
                scr[role] = rr
            br.close()
        out['畫面'] = scr
        cl = {r: B4P.api(LA, srv, r) for r in ROLES}
        hr = []
        for role, tag, m, path, body in calls(M1, M2, rid, ist[0:1] and ist[0], ist):
            st, j = cl[role].call(m, path, body)
            hr.append({'角色': role, '格': tag, 'method': m, 'path': path, 'http': st, 'error': (j or {}).get('error') if isinstance(j, dict) else str(j)[:120]})
        out['HTTP'] = hr
        out['層三 前'] = s_before
        out['層三 後'] = snap(db)
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
        out['錯 堆疊'] = traceback.format_exc()[-1500:]
    finally:
        srv.stop()
    save(vbox, 'b18.json', out)
    return 0 if '錯' not in out else 1


def run(var):
    vbox = os.path.join(PBOX, var)
    mk = os.path.join(vbox, '_done.json')
    h = B4P.head()
    if os.path.exists(mk):
        d = json.load(io.open(mk, encoding='utf-8'))
        if d.get('head') == h and d.get('rc') == 0:
            print('%s 已跑過(同 HEAD %s),不重跑' % (var, h), flush=True)
            return 0
    if os.path.isdir(vbox):
        rmtree(vbox)
    os.makedirs(vbox)
    base = base_tree()
    t, made = make_tree(base, var)
    save(vbox, 'variant.json', {'變體': var, '樹': t, '造上去': made})
    t0 = time.time()
    rc = go(vbox, t)
    save(vbox, '_done.json', {'head': h, 'rc': rc, '秒': round(time.time() - t0, 1), 'at': datetime.datetime.now().isoformat(timespec='seconds')})
    return rc


def main():
    vs = sys.argv[1:] or list(VARIANTS)
    s0 = sha(LIVE)
    rcs = {}
    for i, v in enumerate(vs, 1):
        print('第 %d 段 / 共 %d 段:%s' % (i, len(vs), v), flush=True)
        try:
            rcs[v] = run(v)
        except AssertionError as e:
            print('   %s' % e, flush=True)
            rcs[v] = '造不上去'
    s1 = sha(LIVE)
    print('各變體 rc %s;5140 station.db 開場 %s / 收尾 %s(相同 = 沒動到真庫:%s)' % (rcs, s0[:16], s1[:16], s0 == s1), flush=True)
    return 0 if s0 == s1 else 1


if __name__ == '__main__':
    sys.exit(main())
