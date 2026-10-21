# -*- coding: utf-8 -*-
"""往來 024 · `2-03`(規格書修正單_20261005_鎖定)條 1~9 真畫面驗收 + 條 10 (a)(b)(c)(d)(g) + 紅向 RG-1。

★真畫面點擊(01_JIM做事邏輯 八 D1):送審、另存新版、確認通過、是 / 否、駁回原因、反審核一律 playwright 真的點;
  提示字面讀畫面上的 #atlas-dlg-title / #atlas-dlg-msg / #atlas-dlg-input,審核記錄讀 /ie/reviews 歷史表的格子。
  「原鎖定版一格不動」另外讀沙盒庫 model_ie_stage_approved 逐列比(畫面看不到 approved_at 的秒數)。
★對話框不用 _atlas_dlg_helper 的自動回應:每一個框由本支讀完字面再決定按哪一顆(024 要逐字比提示)。
★沙盒:station.db 線上複本 + 另一個埠(lc_acceptance.Srv,沙盒內自建五角色帳號);
  驗收用的 Model 在複本裡自建(ACC024-M1 一個 ART、ACC024-M2 兩個 ART),5140 本體不動。
  暫存一律在 DC\\9_待刪(00_中樞必讀 二:資料中心以外不得留暫存),跑完刪掉。
★記憶體:瀏覽器逐格驗收屬重活類 4(往來 025 第一項)⇒ 門檻 900 MB;每一段開始前量,低於門檻不開始、exit 75。
★分段(往來 025 第二項,A-4 第 5 條):一個檢查一段,共 16 段(SEGS);每段結果 append 進 --out(jsonl),
  被砍 ⇒ 下一輪從下一段接著跑(沙盒與跨段值存在 DC\\9_待刪\\acc024_seg);被砍那一段還原成段起點快照再跑;
  被測程式碼指紋變了 ⇒ 整份重來。全部段跑完才刪暫存。
★紅向 RG-1(024 第二項):把條 3 的提示拿掉(核准時直接換版)⇒ g-1、g-否 必須翻紅(第 16 段,獨立新沙盒)。
用法:python tools\\heavy.py run 4 acc024 -- python tools\\acc_024_lock.py --out <分段結果.jsonl> [--summary <彙總.json>] [--shots <截圖夾>]
"""
import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
TOOLS = os.path.dirname(os.path.abspath(__file__))
HERE = os.path.dirname(TOOLS)
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS)
import heavy                        # noqa: E402  avail_mb(與 018 同一個量法)
import lc_acceptance as LA          # noqa: E402  Srv / Client / USERS / PW
import c9_acceptance as C9          # noqa: E402  code_copy(紅向的程式複本)/ login

SANDBOX_PARENT = r'D:\smartpn-datacenter\DC\9_待刪'
MIN_MB = heavy.min_mb('4')                       # 025 第一項:瀏覽器逐格驗收 900 MB
RESULTS = []

# 條文逐字(`2-03`)—— 比對用,不得改
P1 = '此版本已有鎖定版,是否解除原本的鎖定版本,更改為這一版?'                  # 條 3
P2_FMT = '另一個 EOLR({})也有鎖定版,是否一併解除?'                               # 條 3a(60/120 換成實際那一個)
REJ_DEF = '已有鎖定版,manager 選擇不更換'                                         # 條 5
BANNER = '本版已核准鎖定,修改請用另存新版'                                         # 條 8
OTHER_LABEL = '因另一 EOLR 換版而解除'                                             # 條 3a
ART_CHANGED = 'ART 組成已變更,請重新送審'                                         # 條 2b

M1, M2 = 'ACC024-M1', 'ACC024-M2'
ZONE = '裁斷機'

SEED = r'''
import os, sys, json, sqlite3
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db
out = {}
for key, shoe, arts in ((%(m1)r, 'ACC024-SHOE1', ['ACC024-A1']), (%(m2)r, 'ACC024-SHOE2', ['ACC024-B1', 'ACC024-B2'])):
    r = db.create_model(key, shoe, 'lc_manager')
    assert r.get('ok'), r
    mid = r['model_id']
    for a in arts:
        x = db.add_art_to_model(mid, a, eolr=60, user='lc_manager')
        assert x.get('ok', True) is not False, x
    out[key] = mid
c = sqlite3.connect(%(db)r)
uid = c.execute("SELECT id FROM sys_users WHERE username='lc_editor'").fetchone()[0]
c.close()
for mid in out.values():
    x = db.assign_model_to_user(mid, uid, user='lc_manager')
    assert x.get('ok'), x
print('SEED ' + json.dumps(out))
'''

ADD_ART = r'''
import os, sys
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db
x = db.add_art_to_model(%(mid)d, %(art)r, eolr=60, user='lc_manager')
assert x.get('ok', True) is not False, x
print('ART_OK')
'''


def rec(fid, ok, got, phase='正向'):
    RESULTS.append({'id': fid, 'ok': bool(ok), 'got': got, 'phase': phase})
    print('%s %s %s' % ('✓' if ok else '✗', fid, got), flush=True)
    return bool(ok)


def py_in_sandbox(srv, code):
    r = subprocess.run([LA.PY, '-c', code], capture_output=True, encoding='utf-8', errors='replace',
                       env=dict(os.environ, ATLAS_DB=srv.db, SKIP_SCHEMA_GUARD='1'))
    return r.stdout + r.stderr


def approved_rows(srv, mid):
    """沙盒庫通過帳(= 鎖定版)逐列,含 approved_at —— 判「原鎖定版一格不動」用。"""
    c = sqlite3.connect(srv.db)
    try:
        cols = [r[1] for r in c.execute('PRAGMA table_info(model_ie_stage_approved)')]
        sel = ', '.join(x for x in ('eolr', 'art', 'stage_id', 'approved_by', 'approved_at') if x in cols)
        return [tuple(r) for r in c.execute('SELECT %s FROM model_ie_stage_approved WHERE model_id=? ORDER BY eolr' % sel, (mid,))]
    finally:
        c.close()


def locked_map(srv, mid):
    return {int(r[0]): int(r[2]) for r in approved_rows(srv, mid)}


def stages(cli, mid):
    st, j = cli.call('GET', '/api/model/%d/ie_stages' % mid)
    return {int(s['id']): s.get('stage_name') for s in (j.get('stages') or [])}


def review_row(srv, rid):
    c = sqlite3.connect(srv.db)
    c.row_factory = sqlite3.Row
    try:
        r = c.execute('SELECT * FROM ie_review WHERE id=?', (rid,)).fetchone()
        return dict(r) if r else None
    finally:
        c.close()


def pending_of(srv, mid, eolr):
    """這個 Model 這個 EOLR 最新一筆 pending 送審 id(畫面上點哪一張卡用)。"""
    c = sqlite3.connect(srv.db)
    try:
        r = c.execute("SELECT r.id FROM ie_review r WHERE r.status='pending' AND r.eolr=? AND r.header_id IN "
                      "(SELECT header_id FROM ob_articles WHERE model_id=?) ORDER BY r.id DESC LIMIT 1", (eolr, mid)).fetchone()
        return r[0] if r else None
    finally:
        c.close()


def part_of(cli, mid, eolr, sid=None):
    q = '/api/model/%d/ie?eolr=%d&segment=cutting' % (mid, eolr) + ('&stage_id=%d' % sid if sid else '')
    st, j = cli.call('GET', q)
    rows = [r for z in (j.get('zones') or []) if z.get('zone') == ZONE for r in z.get('rows', [])]
    return [(r.get('seq'), r.get('part_name')) for r in rows]


# ── 畫面上的對話框:讀完字面再按 ─────────────────────────────────────────────
def dlg(pg, ok=True, fill=None, timeout=10000, shots=None, name=None):
    pg.wait_for_selector('#atlas-dlg', state='visible', timeout=timeout)
    info = pg.evaluate("""()=>{const g=i=>document.getElementById(i);
        return {title:(g('atlas-dlg-title')||{}).textContent||'', msg:(g('atlas-dlg-msg')||{}).textContent||'',
                input:g('atlas-dlg-input')?g('atlas-dlg-input').value:null,
                ok:(g('atlas-dlg-ok')||{}).textContent||'', cancel:g('atlas-dlg-cancel')?g('atlas-dlg-cancel').textContent:null};}""")
    if shots and name:
        pg.screenshot(path=os.path.join(shots, name + '.png'))
    if fill is not None:
        pg.fill('#atlas-dlg-input', fill)
    pg.click('#atlas-dlg-ok' if ok else '#atlas-dlg-cancel')
    pg.wait_for_timeout(700)
    return info


def maybe_dlg(pg, wait=2500):
    """等 wait 毫秒看有沒有框;有就回字面(不按),沒有回 None。"""
    try:
        pg.wait_for_selector('#atlas-dlg', state='visible', timeout=wait)
    except Exception:
        return None
    return pg.evaluate("""()=>({title:(document.getElementById('atlas-dlg-title')||{}).textContent||'',
                               msg:(document.getElementById('atlas-dlg-msg')||{}).textContent||''})""")


def goto_edit(pg, srv, mid, eolr, sid=None):
    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (mid, eolr) + ('&stage_id=%d' % sid if sid else ''),
            wait_until='networkidle')
    pg.wait_for_timeout(1500)


def editor_submit(pg, srv, mid, eolr):
    """editor 在編輯頁按【送審】(畫面上那一版)。回訊息列字面。"""
    goto_edit(pg, srv, mid, eolr)
    b = pg.locator('#btn-submit-review')
    if not (b.count() and b.is_visible()):
        return 'NO_SUBMIT_BUTTON'
    b.click()
    dlg(pg, ok=True)
    pg.wait_for_timeout(1500)
    return pg.locator('#msg').inner_text() if pg.locator('#msg').count() else ''


def editor_change_and_save_as(pg, srv, mid, eolr, new_part, name, insert=False, sid=None):
    """editor 開鎖定版 → 改一格(或插入一列)→ 另存新版。回 {save_disabled_before, save_disabled_after, msg, opened}。
    sid:明確開哪一版(探針實得:核准後編輯頁預設可能開到被駁回的舊草稿,不是鎖定版)。"""
    goto_edit(pg, srv, mid, eolr, sid)
    out = {'save_disabled_before': pg.evaluate("()=>{const b=document.getElementById('btn-save');return !!(b&&b.disabled)}"),
           'opened': pg.evaluate("()=>{try{return {stage:STAGE_ID, locked:LOCKED}}catch(e){return null}}")}
    if insert:
        pg.locator('tr[data-zone="%s"][data-seq="1"] .btn-ins' % ZONE).first.click()
        pg.wait_for_timeout(1200)
    cell = pg.locator('tr[data-zone="%s"][data-seq="1"] input.part' % ZONE).first
    cell.click()
    cell.fill(new_part)
    cell.press('Tab')
    pg.wait_for_timeout(800)
    out['save_disabled_after'] = pg.evaluate("()=>{const b=document.getElementById('btn-save');return !!(b&&b.disabled)}")
    pg.locator('#btn-save-as').click()
    dlg(pg, ok=True, fill=name)
    pg.wait_for_timeout(2000)
    out['msg'] = pg.locator('#msg').inner_text() if pg.locator('#msg').count() else ''
    return out


def manager_approve(pg, srv, rid, answers, shots=None, tag=''):
    """manager 在 /ie/reviews 對那一張卡按【確認通過】。answers = 依序回答之後每一個框的指示:
    ('ok'|'cancel', fill或None)。回出現過的每一個框字面清單。"""
    pg.goto(srv.base + '/ie/reviews', wait_until='networkidle')
    pg.wait_for_timeout(1500)
    card = pg.locator('.qcard[data-id="%d"] .b-ok' % rid)
    if card.count() != 1:
        return [{'title': 'NO_CARD', 'msg': 'review %s 的卡 %d 張' % (rid, card.count())}]
    card.click()
    seen = [dlg(pg, ok=True, shots=shots, name=tag + '_0')]            # 「通過送審」那一框
    i = 0
    while True:
        d = maybe_dlg(pg)
        if d is None:
            break
        act, fill = answers[i] if i < len(answers) else ('ok', None)
        seen.append(dlg(pg, ok=(act == 'ok'), fill=fill, shots=shots, name='%s_%d' % (tag, i + 1)))
        i += 1
        if i > 6:
            break
    pg.wait_for_timeout(1500)
    return seen


def hist_rows(pg, srv):
    """/ie/reviews 歷史表每一列的格子字(畫面上讀)。"""
    pg.goto(srv.base + '/ie/reviews', wait_until='networkidle')
    pg.wait_for_timeout(1500)
    pg.click('#tab-hist')                         # 審核記錄在另一個頁簽(預設隱藏);照使用者的路徑先點頁簽
    pg.wait_for_timeout(800)
    return pg.evaluate("""()=>[...document.querySelectorAll('#panel-hist table.hist tbody tr')].map(
        tr=>[...tr.querySelectorAll('td')].map(td=>td.innerText.trim()))""")


def banner(pg):
    return pg.evaluate("""()=>{const b=document.getElementById('lockbar');
        return b ? {shown: b.style.display!=='none' && !!b.offsetParent, text: b.textContent.trim()} : null}""")


# ── 分段(往來 025 第二項,A-4 第 5 條)──────────────────────────────────────
# 一個檢查一段;每段跑前先把沙盒庫還原成「該段起點」的快照(上一次跑到一半被砍的段,從乾淨的起點重跑這一段),
# 每段跑完把結果 append 進結果檔、把下一段要用的值寫進 ctx.json,下一輪從下一段接著跑;已跑完的段不重跑,
# 除非被測的程式碼(flask_backend 與頁面檔)改過 —— 指紋不同就整份沙盒重建、從第 1 段來。
# 執行順序照原驗收流程(5 在 3a 之前:g 否要在 120 仍鎖定時測「按否不得跳第二個提示」);段名照 025 清單。
SEGS = ['1', 'a', '8', '7', '7a', 'b', 'g-1', 'g-是', '5', '3a', '6', 'd', '2c', 'c', '2b', 'RG-1']
SEG_DIR = os.path.join(SANDBOX_PARENT, 'acc024_seg')
PORT, RED_PORT = 5880, 5881


def code_fp(root=HERE):
    """被測程式碼指紋:flask_backend 底下 .py/.html/.js + 根目錄頁面檔(.html/.js/.css)。"""
    import hashlib
    h = hashlib.sha256()
    files = []
    for dp, dn, fn in os.walk(os.path.join(root, 'flask_backend')):
        dn[:] = [d for d in dn if d not in ('data', '__pycache__')]
        files += [os.path.join(dp, f) for f in fn if f.endswith(('.py', '.html', '.js'))]
    files += [os.path.join(root, f) for f in os.listdir(root) if f.endswith(('.html', '.js', '.css'))]
    files.append(os.path.abspath(__file__))       # 驗收程式本身改過也算(修了驗收 ⇒ 結果要重跑,不得沿用舊段)
    for f in sorted(files):
        h.update(os.path.relpath(f, root).encode('utf-8'))
        h.update(open(f, 'rb').read())
    return h.hexdigest()[:16]


class SegSrv(LA.Srv):
    """沙盒服務:庫不存在 ⇒ 照 LA.Srv 建複本與帳號;庫已在(續跑)⇒ 只起服務,不重建。"""
    def __init__(self, root, port, tmp):
        self.root = root
        db_ = os.path.join(tmp, 'sbx_%d.db' % port)
        if not os.path.exists(db_):
            super().__init__(root, port, tmp)
            return
        self.port, self.base, self.db = port, 'http://127.0.0.1:%d' % port, db_
        env = dict(os.environ, ATLAS_DB=self.db, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8',
                   ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk_%d' % port), ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share_%d' % port))
        env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
        self.log = open(os.path.join(tmp, 'srv_%d.log' % port), 'a', encoding='utf-8', errors='replace')
        self.p = subprocess.Popen([LA.PY, '-u', 'serve.py'], cwd=os.path.join(root, 'flask_backend'), env=env,
                                  stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(120):
            if self.p.poll() is not None:
                raise SystemExit('沙盒服務起不來(rc=%s),log %s' % (self.p.returncode, self.log.name))
            try:
                LA.urllib.request.urlopen(self.base + '/api/health', timeout=2).read()
                return
            except Exception:
                time.sleep(0.5)
        raise SystemExit('沙盒服務 60 秒沒起來')


class Seg:
    """一段:起沙盒服務、開瀏覽器、依需要登入角色;結束時關乾淨。"""
    def __init__(self, root, port, tmp, ctx):
        self.srv = SegSrv(root, port, tmp)
        self.ctx = ctx
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self.br = self._pw.chromium.launch()
        self.pages, self.apis = {}, {}

    def pg(self, role):
        if role not in self.pages:
            ctx_, p = C9.login(self.br, self.srv, role)
            p.on('pageerror', lambda e: self.ctx.setdefault('errs', []).append(str(e)))
            self.pages[role] = p
        return self.pages[role]

    def api(self, role):
        if role not in self.apis:
            self.apis[role] = LA.Client(self.srv, role)
        return self.apis[role]

    def close(self):
        try:
            self.br.close()
            self._pw.stop()
        finally:
            self.srv.stop()


def seg_body(name, S, shots, R):
    """各段內容。S = Seg;c = 跨段的值(存 ctx.json)。"""
    srv, c = S.srv, S.ctx
    if name == '1':
        if 'm1' not in c:
            seed = py_in_sandbox(srv, SEED % {'fb': os.path.join(srv.root, 'flask_backend'), 'db': srv.db, 'm1': M1, 'm2': M2})
            line = [x for x in seed.splitlines() if x.startswith('SEED ')]
            assert line, seed[-1500:]
            ids = json.loads(line[0][5:])
            c['m1'], c['m2'] = ids[M1], ids[M2]
            for mid in (c['m1'], c['m2']):
                for eolr, body in ((60, {'part_name': 'ACC024-P1', 'actual_operators': 2}), (120, {'actual_operators': 3})):
                    st, j = S.api('editor').call('PUT', '/api/model/%d/ie_row' % mid,
                                                 dict(body, eolr=eolr, segment='cutting', zone=ZONE, seq=1))
                    assert st == 200 and j.get('ok'), (mid, eolr, st, j)
            rec('前提:沙盒自建 %s(1 ART)/ %s(2 ART),editor 已指派、各填 1 道' % (M1, M2), True, ids, '前提')
        cnt = {}
        for who in ('manager', 'admin'):
            p = S.pg(who)
            for path in ('/ie-list', '/ie-edit?model_id=%d&eolr=60&segment=cutting' % c['m1']):
                p.goto(srv.base + path, wait_until='networkidle')
                p.wait_for_timeout(1200)
                cnt['%s %s' % (who, path.split('?')[0])] = p.evaluate(
                    """()=>[...document.querySelectorAll('button,[role=menuitem],#ctx-lock,#ctx-unlock,li')].filter(
                        b=>b.offsetParent && /^(設為鎖定版|解鎖|鎖定)$/.test((b.textContent||'').trim())).length""")
        R('1', all(v == 0 for v in cnt.values()), '看得到的「設為鎖定版 / 解鎖 / 鎖定」鈕數 %s' % cnt)
        return
    m1, m2 = c['m1'], c['m2']
    ed, mg = S.pg('editor'), S.pg('manager')
    if name == 'a':
        c['s0'] = s0 = min(stages(S.api('editor'), m1))
        msg60 = editor_submit(ed, srv, m1, 60)
        rid60 = pending_of(srv, m1, 60)
        seen60 = manager_approve(mg, srv, rid60, [], shots, 'first60') if rid60 else []
        R('前置-60 鎖定', locked_map(srv, m1).get(60) == s0 and not any(d['msg'] == P1 for d in seen60),
          'editor 訊息 %r;review %s;出現的框 %s;通過帳 %s' % (msg60, rid60, [d['title'] for d in seen60], approved_rows(srv, m1)))
        msg120 = editor_submit(ed, srv, m1, 120)
        rid120 = pending_of(srv, m1, 120)
        seen120 = manager_approve(mg, srv, rid120, [], shots, 'a120') if rid120 else []
        R('a', rid120 is not None and [d['title'] for d in seen120] == ['通過送審'] and locked_map(srv, m1) == {60: s0, 120: s0},
          'editor 訊息 %r;出現的框 %s;通過帳 %s' % (msg120, [(d['title'], d['msg']) for d in seen120], approved_rows(srv, m1)))
    elif name in ('8', '7'):
        bn, en = {}, {}
        for who in ('editor', 'manager', 'viewer', 'admin'):
            p = S.pg(who)
            goto_edit(p, srv, m1, 60)
            bn[who] = banner(p)
            en[who] = p.evaluate("()=>document.querySelectorAll('#grid input:not([disabled]),#grid select:not([disabled])').length")
        if name == '8':
            R('8', all(b and b['shown'] and b['text'] == BANNER for b in bn.values()), '橫幅 %s' % bn)
        else:
            st7, j7 = S.api('manager').call('PUT', '/api/model/%d/ie_row' % m1,
                                            dict(eolr=60, segment='cutting', zone=ZONE, seq=1, part_name='MGR-TRY'))
            R('7', en['manager'] == 0 and en['viewer'] == 0 and en['admin'] == 0 and en['editor'] > 0 and (st7 in (401, 403) or j7.get('ok') is False),
              '可鍵入格數 %s;manager 直打寫入 HTTP %s %s' % (en, st7, str(j7)[:120]))
    elif name == '7a':
        goto_edit(ed, srv, m1, 60)
        tools = ed.evaluate("""()=>{const q=s=>[...document.querySelectorAll(s)];
            const f=s=>({n:q(s).length, vis:q(s).filter(b=>b.offsetParent).length, en:q(s).filter(b=>b.offsetParent&&!b.disabled).length});
            const sv=document.getElementById('btn-save');
            return {ins:f('.btn-ins'), del:f('.btn-del'), merge:f('.btn-merge-row'), imp:f('.btn-import'), addpost:f('.btn-addpost'),
                    save_disabled: !!(sv&&sv.disabled), save_as_visible: !!(document.getElementById('btn-save-as')||{}).offsetParent}}""")
        R('7a', all(tools[k]['en'] > 0 for k in ('ins', 'del', 'merge', 'imp', 'addpost')) and tools['save_disabled'] and tools['save_as_visible'],
          '工具鈕(總 / 看得到 / 按得動)%s' % tools)
    elif name == 'b':
        s0, api = c['s0'], S.api('editor')
        before_b = part_of(api, m1, 60, s0)
        sb = editor_change_and_save_as(ed, srv, m1, 60, 'ACC024-P2', 'ACC024-V2')
        st_b = stages(api, m1)
        c['v2'] = v2 = max(st_b)
        R('b', sb['save_disabled_after'] and len(st_b) == 2 and st_b[v2] == 'ACC024-V2' and part_of(api, m1, 60, s0) == before_b
          and ('ACC024-P2' in [p for _, p in part_of(api, m1, 60, v2)]),
          '改後儲存灰 %s;版本 %s;原鎖定版 %s → %s;新版 %s;訊息 %r' % (sb['save_disabled_after'], st_b, before_b,
                                                                      part_of(api, m1, 60, s0), part_of(api, m1, 60, v2), sb['msg']))
    elif name == 'g-1':
        editor_submit(ed, srv, m1, 60)
        rid_g = pending_of(srv, m1, 60)
        c['lock_before_g'] = approved_rows(srv, m1)
        seen_g = manager_approve(mg, srv, rid_g, [('ok', None), ('cancel', None)], shots, 'g_yes') if rid_g else []
        c['seen_g'] = seen_g
        p1 = seen_g[1] if len(seen_g) > 1 else None
        R('g-1', p1 is not None and p1['msg'] == P1 and p1['ok'] == '是' and p1['cancel'] == '否',
          '核准後第二個框 %s(期望字面 %r)' % (p1, P1))
    elif name == 'g-是':
        s0, v2, seen_g = c['s0'], c['v2'], c['seen_g']
        lm = locked_map(srv, m1)
        R('g-是', lm.get(60) == v2, '按是之後通過帳 %s(原 %s;期望 60 → %s)' % (approved_rows(srv, m1), c['lock_before_g'], v2))
        p2 = seen_g[2] if len(seen_g) > 2 else None
        R('3a-提示', p2 is not None and p2['msg'] == P2_FMT.format(120), '第三個框 %s(期望 %r)' % (p2, P2_FMT.format(120)))
        R('3a-否', lm.get(120) == s0, '按否之後 120 的鎖定版 %s(期望維持 %s)' % (lm.get(120), s0))
        hr = hist_rows(mg, srv)
        names = stages(S.api('editor'), m1)
        want = '%s → %s' % (names[s0], names[v2])
        hit = [r for r in hr if len(r) > 9 and r[9] == want]
        R('4', bool(hit) and hit[0][6] == 'lc_manager' and hit[0][8] not in ('', '—') and hit[0][4] == '已通過',
          '歷史表「鎖定版換版」= %r 的列 %s(期望 誰=lc_manager、時間有值、動作=已通過)' % (want, hit[:1]))
        if shots:
            mg.screenshot(path=os.path.join(shots, 'g_yes_歷史表.png'), full_page=True)
    elif name == '5':
        editor_change_and_save_as(ed, srv, m1, 60, 'ACC024-P4', 'ACC024-V4')
        editor_submit(ed, srv, m1, 60)
        rid_n = pending_of(srv, m1, 60)
        lock_before_n = approved_rows(srv, m1)
        edited = REJ_DEF + '(驗收改過)'
        seen_n = manager_approve(mg, srv, rid_n, [('cancel', None), ('ok', edited)], shots, 'g_no') if rid_n else []
        rj = seen_n[2] if len(seen_n) > 2 else None
        R('5-預設原因', rj is not None and rj['input'] == REJ_DEF and rj['title'] == '駁回送審', '按否之後的框 %s(期望預設 %r)' % (rj, REJ_DEF))
        rr = review_row(srv, rid_n) or {}
        R('g-否', approved_rows(srv, m1) == lock_before_n and rr.get('status') == 'rejected' and rr.get('reject_reason') == edited
          and not any(d['msg'].startswith('另一個 EOLR') for d in seen_n),
          '通過帳 前 %s / 後 %s;送審 %s 狀態 %s 原因 %r;出現的框 %s' % (lock_before_n, approved_rows(srv, m1), rid_n,
                                                                   rr.get('status'), rr.get('reject_reason'), [d['title'] for d in seen_n]))
        hr = hist_rows(mg, srv)
        R('5-看得到原因', any(len(r) > 5 and r[5] == edited and r[4] == '已駁回' for r in hr),
          '歷史表駁回列 %s' % [r for r in hr if len(r) > 5 and r[4] == '已駁回'][:2])
    elif name == '3a':
        editor_change_and_save_as(ed, srv, m1, 60, 'ACC024-P5', 'ACC024-V5')
        v5 = max(stages(S.api('editor'), m1))
        editor_submit(ed, srv, m1, 60)
        c['rid_y'] = rid_y = pending_of(srv, m1, 60)
        seen_y = manager_approve(mg, srv, rid_y, [('ok', None), ('ok', None)], shots, '3a_yes') if rid_y else []
        lm = locked_map(srv, m1)
        R('3a-是', lm.get(60) == v5 and 120 not in lm, '按是 / 是之後通過帳 %s;出現的框 %s' % (approved_rows(srv, m1), [d['msg'] for d in seen_y]))
        hr = hist_rows(mg, srv)
        cn = sqlite3.connect(srv.db)
        try:
            dbrow = cn.execute("SELECT id,status,reject_reason,eolr FROM ie_review WHERE reject_reason=?", (OTHER_LABEL,)).fetchall()
        finally:
            cn.close()
        R('3a-記錄', any(OTHER_LABEL in ' '.join(r) for r in hr),
          '歷史表含「%s」的列 %s;資料庫 ie_review 該列 %s' % (OTHER_LABEL, [r for r in hr if OTHER_LABEL in ' '.join(r)][:1], dbrow))
        if shots:
            mg.screenshot(path=os.path.join(shots, '3a_歷史表.png'), full_page=True)
        goto_edit(ed, srv, m1, 120)
        sub_vis = ed.evaluate("()=>{const b=document.getElementById('btn-submit-review');return !!(b&&b.offsetParent)}")
        R('3a-可重送', sub_vis, '120 頁送審鈕看得到 %s' % sub_vis)
    elif name == '6':
        rid_y = c.get('rid_y')
        mg.goto(srv.base + '/ie/reviews', wait_until='networkidle')
        mg.wait_for_timeout(1500)
        mg.click('#tab-hist')                     # 反審核鈕在審核記錄頁簽裡
        mg.wait_for_timeout(800)
        ub =mg.locator('#btn-unapprove-%d' % rid_y) if rid_y else mg.locator('#none')
        n_ub = ub.count()
        if n_ub == 1:
            ub.click()
            dlg(mg, ok=True)
            mg.wait_for_timeout(1500)
        R('6', n_ub == 1 and 60 not in locked_map(srv, m1), '反審核鈕 %d 顆;之後通過帳 %s' % (n_ub, approved_rows(srv, m1)))
    elif name == 'd':
        api = S.api('editor')
        editor_submit(ed, srv, m1, 60)
        rid_d = pending_of(srv, m1, 60)
        if rid_d:
            manager_approve(mg, srv, rid_d, [], shots, 'd_lock')
        base_d = locked_map(srv, m1).get(60)
        n_before = len(part_of(api, m1, 60, base_d)) if base_d else -1
        sd = editor_change_and_save_as(ed, srv, m1, 60, 'ACC024-P6', 'ACC024-V6', insert=True, sid=base_d)
        v6 = max(stages(api, m1))
        n_after = len(part_of(api, m1, 60, v6))
        opened = sd.get('opened') or {}
        R('d', base_d is not None and opened.get('stage') == base_d and opened.get('locked') is True and v6 != base_d
          and n_after == n_before + 1 and len(part_of(api, m1, 60, base_d)) == n_before and sd['save_disabled_after'],
          '開的版 %s(鎖定版 %s);鎖定版道數 %s → %s;新版 %s 道數 %s;插入後儲存灰 %s;訊息 %r' % (
              opened, base_d, n_before, len(part_of(api, m1, 60, base_d)), v6, n_after, sd['save_disabled_after'], sd['msg']))
    elif name == '2c':
        goto_edit(ed, srv, m2, 120)
        p120 = ed.evaluate("()=>{const i=document.querySelector('tr[data-zone=\"%s\"][data-seq=\"1\"] input.part');return i?i.value:null}" % ZONE)
        R('2c', p120 == 'ACC024-P1', '%s 的 120 頁第 1 道部位 %r(只在 60 填過 ACC024-P1)' % (M2, p120))
    elif name == 'c':
        editor_submit(ed, srv, m2, 60)
        rid_c = pending_of(srv, m2, 60)
        mg.goto(srv.base + '/ie/reviews', wait_until='networkidle')
        mg.wait_for_timeout(1500)
        card_txt = mg.locator('.qcard[data-id="%d"]' % rid_c).inner_text() if rid_c else ''
        if rid_c:
            manager_approve(mg, srv, rid_c, [], shots, 'c')
        ap2 = approved_rows(srv, m2)
        hr = hist_rows(mg, srv)
        hrow = [r for r in hr if r and 'ACC024-B1' in r[0] and 'ACC024-B2' in r[0]]
        R('c', 'ACC024-B1' in card_txt and 'ACC024-B2' in card_txt and len(ap2) == 1 and ap2[0][1] == 'ACC024-B1,ACC024-B2' and bool(hrow),
          '待審卡 %r;通過帳 %s;歷史表兩個 ART 的列 %s' % (card_txt.replace('\n', ' ')[:160], ap2, hrow[:1]))
    elif name == '2b':
        editor_submit(ed, srv, m2, 120)
        rid_2b = pending_of(srv, m2, 120)
        o = py_in_sandbox(srv, ADD_ART % {'fb': os.path.join(srv.root, 'flask_backend'), 'db': srv.db, 'mid': m2, 'art': 'ACC024-B3'})
        seen_2b = manager_approve(mg, srv, rid_2b, [('ok', None)], shots, '2b') if rid_2b else []
        fail = [d for d in seen_2b if d['title'] == '通過失敗']
        R('2b', 'ART_OK' in o and bool(fail) and ART_CHANGED.split(',')[0] in fail[0]['msg'] and '請重新送審' in fail[0]['msg']
          and 120 not in locked_map(srv, m2),
          '加 ART %s;出現的框 %s;條文字面 %r;通過帳 %s' % ('ART_OK' in o, [(d['title'], d['msg']) for d in seen_2b], ART_CHANGED, approved_rows(srv, m2)))
        c['2b_verbatim'] = {'程式字面': fail[0]['msg'] if fail else None, '條文字面': ART_CHANGED,
                            '逐字相同': bool(fail) and fail[0]['msg'] == ART_CHANGED}
        R('Z', not c.get('errs'), '全部正向段累計 JS 例外 %s' % (c.get('errs') or [])[:3])


RED = [
    ('RG-1', '把條 3 的提示拿掉(核准時直接換版)', ['g-1', 'g-否'], [
        ('review_queue.html',
         "    const yes = await AtlasDialog.confirm({\n"
         "          title:'已有鎖定版',\n"
         "          message:'此版本已有鎖定版,是否解除原本的鎖定版本,更改為這一版?',\n"
         "          okText:'是', cancelText:'否'});\n",
         "    const yes = true;\n"),
    ]),
]


def red_seg(key, what, want, edits, R):
    """紅向段:程式複本打壞 + 獨立新沙盒,只走到 g-1 與 g-否 所需的前置(種資料 → 60、120 鎖定 → V2 送審核准 → V4 送審按否)。"""
    tmp = tempfile.mkdtemp(prefix='acc024red_', dir=SANDBOX_PARENT)
    got = {}
    try:
        root = C9.code_copy(tmp, key, edits)
        S = Seg(root, RED_PORT, tmp, {})
        try:
            def Rr(fid, ok, g):
                got[fid] = rec(fid, ok, g, '紅向 %s:%s' % (key, what))
            for n in ('1', 'a', 'b', 'g-1', '5'):
                seg_body(n, S, None, Rr)
        finally:
            S.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    flipped = [k for k in want if not got.get(k)]
    R('%s 翻紅(%s)' % (key, what), flipped == want,
      '應翻紅 %s;實際翻紅 %s;其他也紅的 %s' % (want, flipped, [k for k, v in got.items() if not v and k not in want]))
    return {'key': key, 'what': what, 'want_red': want, 'flipped': flipped, 'checks': got}


def db_copy(src, dst):
    """sqlite 線上一致複本(含 -wal 裡已提交的內容;服務被 kill 時 WAL 不一定併回主檔,不能只複製主檔)。"""
    for x in ('', '-wal', '-shm'):
        if os.path.exists(dst + x):
            os.remove(dst + x)
    s, d = sqlite3.connect(src), sqlite3.connect(dst)
    try:
        s.backup(d)
    finally:
        d.close()
        s.close()


def load_done(out, fp):
    done = []
    if os.path.exists(out):
        for ln in open(out, encoding='utf-8'):
            try:
                x = json.loads(ln)
            except ValueError:
                continue
            if x.get('fp') == fp and x.get('seg') in SEGS:
                done.append(x['seg'])
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True, help='分段結果檔(jsonl,每段一行 append)')
    ap.add_argument('--summary', help='全部段跑完後的彙總 json')
    ap.add_argument('--shots')
    a = ap.parse_args()
    fp = code_fp()
    os.makedirs(SEG_DIR, exist_ok=True)
    ctx_p = os.path.join(SEG_DIR, 'ctx.json')
    ctx = json.load(open(ctx_p, encoding='utf-8')) if os.path.exists(ctx_p) else {}
    if ctx.get('fp') != fp:                       # 被測程式碼改過(或第一次)⇒ 整份沙盒重建,從第 1 段來
        shutil.rmtree(SEG_DIR, ignore_errors=True)
        os.makedirs(SEG_DIR, exist_ok=True)          # 雲端硬碟同步偶爾留下空夾;夾裡不得還有舊沙盒
        left = [os.path.join(dp, f) for dp, _, fs in os.walk(SEG_DIR) for f in fs]   # 空的子夾(bk / share)可以留
        assert not left, '舊沙盒刪不乾淨,不得在舊庫上續跑:%s' % left
        ctx = {'fp': fp}
        json.dump(ctx, open(ctx_p, 'w', encoding='utf-8'), ensure_ascii=False)
    done = load_done(a.out, fp)
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    db_ = os.path.join(SEG_DIR, 'sbx_%d.db' % PORT)
    for i, name in enumerate(SEGS, 1):
        if name in done:
            print('第 %d 段 / 共 %d 段:%s 已跑過(同一份程式碼),跳過' % (i, len(SEGS), name), flush=True)
            continue
        mb = heavy.avail_mb()
        if mb is None or mb < MIN_MB:
            print('未開始第 %d 段 / 共 %d 段:%s —— 可用 %s MB < %d MB(A-4 第 2 條,不得硬跑);已跑完的段保留,下一輪從這一段接著跑'
                  % (i, len(SEGS), name, mb, MIN_MB), flush=True)
            return 75
        print('第 %d 段 / 共 %d 段:%s 開始(可用 %s MB)' % (i, len(SEGS), name, mb), flush=True)
        snap = os.path.join(SEG_DIR, 'before_%02d.db' % i)
        if name == '1' and os.path.exists(db_):  # 第 1 段上一次沒跑完 ⇒ 沙盒庫整個重建
            for x in ('', '-wal', '-shm'):
                if os.path.exists(db_ + x):
                    os.remove(db_ + x)
        if os.path.exists(db_):                   # 段起點快照:上一次這一段跑到一半被砍 ⇒ 還原成起點再跑
            if os.path.exists(snap):
                db_copy(snap, db_)
                print('  第 %d 段上一次沒跑完,沙盒庫還原成這一段的起點' % i, flush=True)
            else:
                db_copy(db_, snap)
        n0 = len(RESULTS)
        t0 = time.time()
        segres = {}

        def R(fid, ok, got):
            segres[fid] = rec(fid, ok, got, '紅向' if name.startswith('R') else '正向')
        work = dict(ctx)
        reds = None
        try:
            if name == 'RG-1':
                key, what, want, edits = RED[0]
                reds = red_seg(key, what, want, edits, R)
            else:
                S = Seg(HERE, PORT, SEG_DIR, work)
                try:
                    seg_body(name, S, a.shots, R)
                finally:
                    S.close()
        except Exception as e:                    # 段內出例外 = 這一段不過(照實記),不當成被砍;段照樣記為跑完
            rec('段 %s 例外' % name, False, '%s: %s' % (type(e).__name__, str(e)[:400]), '正向')
        line = {'seg': name, 'n': i, 'total': len(SEGS), 'fp': fp, 't': time.strftime('%Y-%m-%d %H:%M:%S'),
                'avail_mb_before': mb, 'secs': round(time.time() - t0, 1), 'checks': RESULTS[n0:]}
        if reds:
            line['red'] = reds
        if name == '2b':
            line['2b_verbatim'] = work.get('2b_verbatim')
        with open(a.out, 'a', encoding='utf-8') as f:
            f.write(json.dumps(line, ensure_ascii=False) + '\n')
        ctx = work
        json.dump(ctx, open(ctx_p, 'w', encoding='utf-8'), ensure_ascii=False)
        if os.path.exists(snap):
            os.remove(snap)
        print('第 %d 段 / 共 %d 段:%s 結束(%s 秒;本段 %d / %d 過)' % (
            i, len(SEGS), name, line['secs'], sum(x['ok'] for x in line['checks']), len(line['checks'])), flush=True)
    allc = []
    for ln in open(a.out, encoding='utf-8'):
        x = json.loads(ln)
        if x.get('fp') == fp:
            allc += [c for c in x['checks'] if c['phase'] in ('正向', '紅向')]   # 紅向沙盒裡的子檢查(本來就該紅)不進分母,只算「翻紅」那一條
    npass = sum(c['ok'] for c in allc)
    if a.summary:
        json.dump({'fp': fp, 'pass': npass, 'total': len(allc), 'checks': allc}, open(a.summary, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    print('全部 %d 段跑完:判定 %d / %d 過' % (len(SEGS), npass, len(allc)), flush=True)
    shutil.rmtree(SEG_DIR, ignore_errors=True)    # 暫存跑完即刪
    return 0 if npass == len(allc) else 1


if __name__ == '__main__':
    sys.exit(main())
