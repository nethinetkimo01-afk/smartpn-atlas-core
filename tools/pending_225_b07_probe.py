# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 7 批(第 91~105 條 / 共 225)量表 —— 紅向線(到第 250 條)沒量過這 15 條 ⇒ 照驗收方式欄逐字自寫。

15 條是 10_SPEC 41-3 / 42-3 / 43-3 / 43-5 / 43-9 / 44-4-d / 45-3 / 46-2 / 46-3 / 第47部 / 47-2 / 47-3 / 47-4 / 48-2 / 49-4。
沙盒站借「查 · 已實作退回」第 13 批那一支(`acc_032_recheck_b13_probe.py`)的 Srv / Client,落檔全部在本批沙盒
`D:\\smartpn-station\\沙盒\\p225\\b07\\`。5140 真庫只讀(線上複本 / mode=ro);寫入一律在沙盒庫。帳號沙盒自建、密碼每趟隨機不落檔。
「錨」一律機械取:DC git(D:\\smartpn-datacenter,到 2026-10-06)裡「那一段驗收 / 那一節第一次出現」的那一顆 commit(`git log -S`)。

分段(A-4 第 5 條;每段一份落檔 `b07_<段>.json`):
  api   (沙盒站,庫 = 5140 唯讀線上複本)41-3 ③ / 43-3 ②③ API 那一層 / 45-3 ③ 回頭再走一次那條路
  ui    (類 4 瀏覽器,經 heavy.py)41-3 ① / 43-3 ①② 畫面那兩層 / 43-9 ② / 47-3 ② / 47-4(C-1112 那一支 _c1112_verify 原樣在沙盒重跑)
  pure  其餘(規格 / DC git / 工具檔 / 落檔;44-4-d 的 C-1007 驗收工具在沙盒複本上原樣重跑)
用法:python tools/pending_225_b07_probe.py <api|ui|pure>
"""
import ast
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import acc_032_recheck_b13_probe as P13     # noqa: E402

DCROOT = r'D:\smartpn-datacenter'
DC = os.path.join(DCROOT, 'DC')
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b07')
os.makedirs(MYBOX, exist_ok=True)
P13.BOX = MYBOX
LIVE = r'D:\smartpn-station\station.db'
DCT = os.path.join(DC, '3_過程', '工具')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
SPEC_REL = 'DC/1_規格/M1_IE/10_SPEC.md'
IN_REL = 'DC/2_指令/01_IN.md'
PY = sys.executable
q, one = P13.q, P13.one
P13.USERS['viewer'] = ('b07_view', 'B07唯讀', 'read_only')
B05_STATE = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b05', 'state.json')


def save(name, obj):
    p = os.path.join(MYBOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace').read()


def sha_b(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    return sha_b(io.open(p, 'rb').read())


def git(*a, cwd=DCROOT):
    r = subprocess.run(['git'] + list(a), cwd=cwd, capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


def git_bytes(spec, cwd=DCROOT):
    r = subprocess.run(['git', 'show', spec], cwd=cwd, capture_output=True)
    return r.returncode, r.stdout


def first_commit(needle, path=SPEC_REL):
    """DC git 裡 needle 第一次出現在 path 的那一顆 commit(git log -S --reverse)。"""
    rc, out = git('log', '--format=%H %ci', '--reverse', '-S', needle, '--', path)
    rows = [x for x in out.split('\n') if x.strip()]
    return rows[0].split(' ', 1) if rows else (None, None)


def spec_at(commit):
    rc, b = git_bytes('%s:%s' % (commit, SPEC_REL))
    return b.decode('utf-8', 'replace') if rc == 0 else None


def section(text, head_re, stop_re=r'^#{1,4} '):
    """從標題那一行(regex)切到下一個標題之前;回 (起行 1-based, 文字)。"""
    ls = text.split('\n')
    st = None
    for i, l in enumerate(ls):
        if re.search(head_re, l):
            st = i
            break
    if st is None:
        return None, None
    en = len(ls)
    inside = False
    for j in range(st + 1, len(ls)):
        if ls[j].strip().startswith('```'):
            inside = not inside
            continue
        if not inside and re.match(stop_re, ls[j]):      # ``` 區塊裡的 ### 不算標題
            en = j
            break
    return st + 1, '\n'.join(ls[st:en])


def fences(sec):
    """一節裡每一個 ``` 區塊的內文。"""
    out, cur, inside = [], [], False
    for l in sec.split('\n'):
        if l.strip().startswith('```'):
            if inside:
                out.append('\n'.join(cur))
                cur = []
            inside = not inside
            continue
        if inside:
            cur.append(l)
    return out


def tiao(fence, head):
    """fence 裡從「三 」開頭那一行切到下一個「一二三四五 」開頭(或 fence 尾)。"""
    ls = fence.split('\n')
    st = [i for i, l in enumerate(ls) if l.startswith(head + ' ')]
    if not st:
        return None
    i = st[0]
    j = i + 1
    while j < len(ls) and not re.match(r'^[一二三四五六] ', ls[j]):
        j += 1
    return '\n'.join(ls[i:j])


# ══ api 段 ═══════════════════════════════════════════════════════════════════
def seg_api():
    print('第 1 段 / 共 3 段:api', flush=True)
    stt = json.load(io.open(B05_STATE, encoding='utf-8'))
    out = {'5140 sha 開場': P13.live_sha(), 'tree': stt['root']}
    srv = P13.Srv(stt['root'], 5971, 'b07api', src=LIVE)
    try:
        db = srv.db
        mgr, ed, vw = P13.Client(srv, 'manager'), P13.Client(srv, 'editor'), P13.Client(srv, 'viewer')
        # ── 41-3 ③:餵一個對不上的段 ⇒ 回成功 + 空清單 ──
        r = {}
        for seg in ('cutting', 'no_such_seg', 'stitching'):
            st, j = ed.call('GET', '/api/machine_types?ie_segment=%s' % seg)
            r[seg] = {'HTTP': st, 'ok': j.get('ok'), 'options 數': len(j.get('options') or []), 'empty': j.get('empty'),
                      'machine_segment': j.get('machine_segment')}
        out['41-3 ③'] = r
        # ── 43-3 ②③ API 那一層:viewer 直接打匯出 API;對照組 manager ──
        hid = one(db, 'SELECT id FROM ie_header ORDER BY id LIMIT 1') if q(db, "SELECT name FROM sqlite_master WHERE name='ie_header'") else None
        ex = {}
        for role, c in (('viewer', vw), ('manager', mgr), ('editor', ed)):
            st, j = c.call('GET', '/api/ie/export/capacity')
            ex[role] = {'/api/ie/export/capacity': st}
            if hid:
                st2, j2 = c.call('GET', '/api/ie/export/%d' % hid)
                ex[role]['/api/ie/export/<header_id>'] = st2
        out['43-3 匯出 API'] = {'header_id': hid, '逐角色': ex}
        st, j = vw.call('GET', '/ie-list')
        st2, j2 = vw.call('GET', '/ie-edit?model_id=4&eolr=60&segment=cutting')
        out['43-3 viewer 開那兩頁 HTTP'] = {'/ie-list': st, '/ie-edit': st2}
        # ── 45-3 ③:回頭再走一次那條路(eolr=190 存不進去;對照組 eolr=60 真的寫進去)──
        uid = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        # 沙盒複本裡 editor 是本批自建的、沒有分派 ⇒ 只在沙盒庫給它一筆分派(第一顆有工序列且有 header 的 Model);5140 真庫不動
        cand = q(db, 'SELECT p.* FROM model_ie_process p WHERE EXISTS (SELECT 1 FROM ob_articles a WHERE a.model_id=p.model_id '
                     'AND a.header_id IS NOT NULL) ORDER BY p.model_id, p.id LIMIT 1')
        row = cand[0] if cand else None
        rec = {}
        if row and uid:
            hid0 = one(db, 'SELECT min(header_id) FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL', row['model_id'])
            c_ = sqlite3.connect(db)
            c_.execute('INSERT OR IGNORE INTO ie_assignments(header_id, user_id) VALUES (?, ?)', (hid0, uid))
            c_.commit()
            c_.close()
            rec['沙盒庫補一筆分派'] = {'header_id': hid0, 'user_id': uid, 'model_id': row['model_id']}
        if row:
            body = {'segment': row['segment'], 'zone': row['zone'], 'seq': row['seq'], 'stage_id': row['stage_id']}
            n190_0 = one(db, 'SELECT count(*) FROM model_ie_row_actual WHERE eolr=190')
            tot0 = one(db, 'SELECT count(*) FROM model_ie_row_actual')
            s60, j60 = ed.call('PUT', '/api/model/%d/ie_row' % row['model_id'], dict(body, eolr=60, actual_operators=7.0))
            tot1 = one(db, 'SELECT count(*) FROM model_ie_row_actual')
            hit60 = q(db, 'SELECT id, eolr, actual_operators FROM model_ie_row_actual WHERE eolr=60 AND actual_operators=7.0 '
                          'AND updated_at >= datetime("now","-5 minutes")')
            s190, j190 = ed.call('PUT', '/api/model/%d/ie_row' % row['model_id'], dict(body, eolr=190, actual_operators=2.0))
            n190_1 = one(db, 'SELECT count(*) FROM model_ie_row_actual WHERE eolr=190')
            rec.update({'樣本 model_ie_process': {k: row[k] for k in ('id', 'model_id', 'segment', 'zone', 'seq', 'stage_id')},
                        '對照組 eolr=60': {'HTTP': s60, '回': json.dumps(j60, ensure_ascii=False)[:160], '全表列數 前→後': [tot0, tot1],
                                         '剛寫進去的 eolr60 / 7.0 列': hit60[:3]},
                        'eolr=190': {'HTTP': s190, '回': json.dumps(j190, ensure_ascii=False)[:200]},
                        'eolr=190 筆數 前→後': [n190_0, n190_1]})
        else:
            rec['樣本'] = '沙盒複本裡 editor 沒有分派到任何有工序列的 Model'
        out['45-3 ③'] = rec
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b07_api.json', out)
    return 0


# ══ ui 段 ════════════════════════════════════════════════════════════════════
JS_CUT = r"""()=>{
  const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
  const ts=[...document.querySelectorAll('#grid table.zt')];
  return ts.map(t=>{
    const zh=t.querySelector('tr.zone-h');
    const hdr=[...t.querySelectorAll('thead tr')].filter(r=>!r.classList.contains('zone-h'));
    const last=hdr.length?hdr[hdr.length-1]:null;
    const cols=last?[...last.querySelectorAll('th')].map(x=>(x.textContent||'').trim()):[];
    const ph1=[...t.querySelectorAll('th[data-ph1]')];
    return {zone:(zh?(zh.textContent||'').trim().slice(0,30):''),
            zone_attr:(t.querySelector('tr[data-zone]')||{getAttribute:()=>null}).getAttribute('data-zone'),
            表頭逐欄:cols, 表頭列數:hdr.length,
            機台欄處數:cols.filter(c=>/所用工具|機器名稱|機台|機種/.test(c)).length,
            機台下拉顆數:t.querySelectorAll('select.s-machine_type').length,
            post組數:ph1.length, post欄數:ph1.reduce((a,x)=>a+(+x.getAttribute('colspan')||1),0),
            post組名:ph1.map(x=>(x.textContent||'').trim())};
  });
}"""
JS_ZONE = r"""()=>{
  const o=[];
  document.querySelectorAll('td[data-zone-ac], span[data-zone-ac], td[data-zone-th], span[data-zone-th]').forEach(e=>{
    o.push({tag:e.tagName, ac:e.getAttribute('data-zone-ac'), th:e.getAttribute('data-zone-th'),
            顯示:(e.textContent||'').trim(), full:e.getAttribute('data-full'), title:e.getAttribute('title')});
  });
  return o;
}"""
JS_LIST = r"""()=>{
  const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
  const rows=[...document.querySelectorAll('#grid tbody tr')].filter(vis);
  const b=document.getElementById('btn-export');
  return {列數:rows.length, 首列字:rows.length?(rows[0].textContent||'').trim().slice(0,60):'',
          載入中還在:!!document.getElementById('grid-loading'),
          匯出鈕存在:!!b, 匯出鈕看得到:!!(b&&vis(b)&&getComputedStyle(b).display!=='none'&&getComputedStyle(b).visibility!=='hidden'),
          匯出鈕disabled:!!(b&&b.disabled), 匯出鈕字:b?(b.textContent||'').trim():null,
          body字數:document.body.innerText.length};
}"""
JS_EDIT = r"""()=>{
  const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
  const ts=[...document.querySelectorAll('#grid table.zt')];
  const tds=ts.flatMap(t=>[...t.querySelectorAll('tbody td')]).filter(vis);
  const vals=tds.map(td=>{const i=td.querySelector('input');return (i?i.value:(td.textContent||'')).trim();}).filter(v=>/^-?[\d.,]+$/.test(v));
  const ex=[...document.querySelectorAll('button, a')].filter(vis).map(e=>(e.textContent||'').trim()).filter(t=>/匯出|下載|複製|Export|Copy/i.test(t));
  return {分區表數:ts.length, 資料格:tds.length, 有數字的格:vals.length, 匯出類鈕字:ex};
}"""


def seg_ui():
    print('第 2 段 / 共 3 段:ui', flush=True)
    stt = json.load(io.open(B05_STATE, encoding='utf-8'))
    out = {'5140 sha 開場': P13.live_sha()}
    srv = P13.Srv(stt['root'], 5972, 'b07ui', src=LIVE)
    shots = os.path.join(MYBOX, 'shots')
    os.makedirs(shots, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            # editor:裁斷那一頁(41-3 ①、47-3 ②)+ 對照組針車;43-9 ② 分區小計兩層
            ctx, pg = P13.login_pg(br, srv, 'editor')
            pg.set_default_timeout(30000)
            res = {}
            for seg in ('cutting', 'stitching'):
                pg.goto(srv.base + '/ie-edit?model_id=4&eolr=60&segment=%s' % seg, wait_until='domcontentloaded')
                pg.wait_for_selector('#grid table.zt thead th', state='attached')
                pg.wait_for_timeout(1200)
                res[seg] = {'網址': pg.url, '逐表': pg.evaluate(JS_CUT), '分區小計兩層': pg.evaluate(JS_ZONE)}
                pg.screenshot(path=os.path.join(shots, 'editor_%s.png' % seg), full_page=True)
            # 同一頁的值那一層:同一個 session 直打頁面自己用的那支 API
            api = pg.evaluate("""async ()=>{const r=await fetch('/api/model/4/ie?eolr=60&segment=cutting');const j=await r.json();
                 return {status:r.status, zones:(j.zones||[]).map(z=>({zone:z.zone, zone_actual:z.zone_actual, zone_theory:z.zone_theory}))};}""")
            res['值那一層 /api/model/4/ie cutting'] = api
            out['editor 裁斷 / 針車'] = res
            ctx.close()
            # viewer:那兩頁(43-3 ①②)+ manager 對照組
            for role in ('viewer', 'manager'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.set_default_timeout(30000)
                r = {}
                resp = pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_timeout(2500)
                r['/ie-list'] = dict(pg.evaluate(JS_LIST), HTTP=resp.status if resp else None)
                pg.screenshot(path=os.path.join(shots, '%s_ie-list.png' % role), full_page=False)
                # 按得到嗎:真的點一次匯出鈕,看有沒有開出新分頁 / 回什麼
                clicked = {'點了': False}
                try:
                    if r['/ie-list']['匯出鈕看得到']:
                        with ctx.expect_page(timeout=15000) as pi:
                            pg.click('#btn-export', timeout=8000)
                        np_ = pi.value
                        clicked = {'點了': True, '新分頁網址': np_.url}
                        try:
                            np_.wait_for_load_state(timeout=8000)
                        except Exception as e:
                            clicked['新分頁載入'] = str(e)[:120]
                        np_.close()
                except Exception as e:
                    clicked['例外'] = str(e)[:200]
                r['點匯出鈕'] = clicked
                resp = pg.goto(srv.base + '/ie-edit?model_id=4&eolr=60&segment=cutting', wait_until='domcontentloaded')
                try:
                    pg.wait_for_selector('#grid table.zt thead th', state='attached', timeout=20000)
                except Exception as e:
                    r['ie-edit 等表'] = str(e)[:120]
                pg.wait_for_timeout(1200)
                r['/ie-edit'] = dict(pg.evaluate(JS_EDIT), HTTP=resp.status if resp else None)
                pg.screenshot(path=os.path.join(shots, '%s_ie-edit.png' % role), full_page=False)
                out['%s 那兩頁' % role] = r
                ctx.close()
            br.close()
        # 47-4:C-1112 那一支(_c1112_verify)原樣在沙盒站重跑 —— 只換指向沙盒的常數,JS 判準一個字不動
        src = rd(os.path.join(DCT, '_c1112_verify.py'))
        pt = [('BASE = "http://127.0.0.1:5140"', 'BASE = os.environ["B07_BASE"]'),
              ('PW = "〔密碼不記錄 · 往來041〕"', 'PW = os.environ["B07_PW"]'),
              ('SHOT = "DC/3_過程/劇本證據/shots_20260919_C1112"', 'SHOT = os.path.join(os.environ["B07_OUT"], "c1112_shots")'),
              ('OUT = "DC/3_過程/工具/_c1112_verify_out.json"', 'OUT = os.path.join(os.environ["B07_OUT"], "_c1112_verify_out.json")')]
        hit = {}
        for a, b in pt:
            hit[a[:20]] = src.count(a)
            src = src.replace(a, b)
        tdir = os.path.join(MYBOX, 'tools')
        os.makedirs(tdir, exist_ok=True)
        tp = os.path.join(tdir, '_c1112_verify.py')
        io.open(tp, 'w', encoding='utf-8', newline='').write(src)
        env = dict(os.environ, B07_BASE=srv.base, B07_PW=P13.PW, B07_OUT=MYBOX, PYTHONIOENCODING='utf-8')
        t0 = time.time()
        r = subprocess.run([PY, tp, '--shots'], capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=MYBOX, timeout=900)
        out['47-4 _c1112_verify 沙盒重跑'] = {'改了哪幾個常數(各命中次數)': hit, 'rc': r.returncode, 'sec': round(time.time() - t0, 1),
                                         'tail': (r.stdout + r.stderr)[-1500:],
                                         '帳號': 'editor(沙盒複本裡真的那一個,密碼只在沙盒改)', 'MODEL_ID': 4}
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b07_ui.json', out)
    return 0


# ══ pure 段 ══════════════════════════════════════════════════════════════════
def seg_pure():
    print('第 3 段 / 共 3 段:pure', flush=True)
    spec = rd(SPEC)
    out = {}
    db_py = rd(os.path.join(ROOT, 'flask_backend', 'database.py'))
    dls = db_py.split('\n')
    # ── 41-3 ②:對照表裡裁斷那一格空,印檔與行 ──
    hits = [(i + 1, l) for i, l in enumerate(dls) if re.match(r"\s*'cutting'\s*:\s*None", l)]
    defl = [i + 1 for i, l in enumerate(dls) if l.startswith('IE_SEGMENT_TO_MACHINE_SEGMENT = {')]
    out['41-3 ②'] = {'檔': 'flask_backend/database.py', '對照表起行': defl, "'cutting': None 那一行": hits}
    # ── 42-3:32-5 條三 / 36-4 條三 / 40-3 與錨逐位元比 ──
    anc, anc_t = first_commit('## 42-3 ★★這一部★不動哪幾條')
    old = spec_at(anc) if anc else None

    def three(txt):
        o = {}
        _, s = section(txt, r'^## 32-5 ')
        o['32-5 條三'] = tiao(fences(s)[0], '三') if s else None
        _, s = section(txt, r'^## 36-4 ')
        o['36-4 條三'] = tiao(fences(s)[0], '三') if s else None
        _, s = section(txt, r'^## 40-3 ')
        o['40-3'] = fences(s)[0] if s else None
        return o
    now3, old3 = three(spec), three(old or '')
    cmp3 = {k: {'今天 sha': sha_b((now3[k] or '').encode('utf-8'))[:16], '錨 sha': sha_b((old3[k] or '').encode('utf-8'))[:16],
                '逐位元相同': now3[k] is not None and now3[k] == old3[k], '今天原文': now3[k], '錨原文': old3[k]} for k in now3}
    # ③ 反面:把 32-5 條三改鬆(1e-9 → 1e-6)⇒ 同一把比較必須翻紅
    loose = spec.replace(now3['32-5 條三'], now3['32-5 條三'].replace('1e-9', '1e-6'), 1) if now3['32-5 條三'] else spec
    l3 = three(loose)
    out['42-3'] = {'錨': [anc, anc_t], '三條': cmp3,
                   '③ 改鬆之後': {'改鬆真的下成(文字不同)': l3['32-5 條三'] != now3['32-5 條三'],
                                 '32-5 條三 與錨仍逐位元相同(要 False)': l3['32-5 條三'] == old3['32-5 條三']}}
    # ── 43-5 ③:那一節與錨逐位元;①② 對照表 ──
    anc5, anc5_t = first_commit('它的【驗收】= ★★**證那 19 格')
    o5 = spec_at(anc5) if anc5 else ''
    _, s_now = section(spec, r'^### ★★43-5 ')
    _, s_old = section(o5, r'^### ★★43-5 ')
    con = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    c879 = con.execute("SELECT count(*) FROM model WHERE model_key='C879-STD'").fetchone()[0]
    seed = json.load(io.open(B05_STATE, encoding='utf-8'))['seed_db']
    c2 = sqlite3.connect('file:%s?mode=ro' % seed.replace('\\', '/'), uri=True)
    seedgrp = c2.execute("SELECT count(*) FROM model_ie_process_group g JOIN model m ON m.id=g.model_id WHERE m.model_key='C879-STD'").fetchone()[0]
    c2.close()
    c913 = json.load(io.open(os.path.join(DC, '9_歸檔', '歷史實得_C編號', 'C913_對照表_實得.json'), encoding='utf-8'))
    out['43-5'] = {'③ 錨': [anc5, anc5_t], '③ 今天 sha': sha_b((s_now or '').encode())[:16], '③ 錨 sha': sha_b((s_old or '').encode())[:16],
                   '③ 逐位元相同': bool(s_now) and s_now == s_old, '③ 行數 今天/錨': [len((s_now or '').split('\n')), len((s_old or '').split('\n'))],
                   '①② 對照表今天跑得起來嗎': {'5140 C879-STD 顆數': c879, '沙盒 seed C879-STD 合併群數': seedgrp,
                                          '_c913_duizhao 樣本要求': 'c1016_yangben.men_hebing():C879-STD 恰好 1 顆且至少 1 個合併群(36-13 條三)'},
                   '①② 歸檔落檔 C913_對照表_實得.json(舊實得,只記不判)': {'n_rows': c913.get('n_rows'), 'tally': c913.get('tally'),
                                                                   '鍵': sorted(c913.keys()),
                                                                   '有沒有【Excel 空 · 系統填理論人數】這一類': any('理論人數' in json.dumps(v, ensure_ascii=False) and 'Excel 空' in json.dumps(v, ensure_ascii=False) for v in c913.values())}}
    # ── 43-9 ①③:分區小計那一路的產品碼有沒有取位那一行;點名函式 ──
    zl = [i for i, l in enumerate(dls) if "'zone_actual': z_actual" in l]
    fn = None
    if zl:
        for j in range(zl[0], -1, -1):
            if dls[j].startswith('def '):
                fn = (j + 1, dls[j])
                break
    body_zl = []
    st_zr = [i for i, l in enumerate(dls) if l.startswith('def zone_rollup(')]
    if st_zr:
        j = st_zr[0] + 1
        while j < len(dls) and not dls[j].startswith('def '):
            j += 1
        body_zl = dls[st_zr[0]:j]
    fn_body = []
    if fn:
        j = fn[0]
        while j < len(dls) and not dls[j].startswith('def '):
            j += 1
        fn_body = dls[fn[0] - 1:j]
    rnd = lambda ls: [l.strip()[:140] for l in ls if re.search(r'\bround\(', l) and not l.strip().startswith('#')]
    zrnd = [l for l in rnd(fn_body) if re.search(r'z_actual|z_theory|z_ie_sec|zone_', l)]
    out['43-9'] = {'① zone_rollup 起行': st_zr[0] + 1 if st_zr else None, '① zone_rollup 內 round( 行(非註解)': rnd(body_zl),
                   '① 輸出 zone_actual 那一行': zl[0] + 1 if zl else None, '③ 輸出 zone_actual 所在函式': fn,
                   '① 該函式內碰到 z_actual / z_theory / zone_ 的 round( 行': zrnd,
                   '① 該函式內全部 round( 行數': len(rnd(fn_body))}
    # ── 44-4-d:C-1007 那一支驗收工具在沙盒複本原樣重跑 ──
    out['44-4-d'] = run_c1007()
    # ── 45-3 ①②:C-969 那份逐份;那 6 筆 DB 現撈 ──
    c995 = json.load(io.open(os.path.join(DC, '3_過程', '封存', '落檔_202609', 'C995_第3題刪那6筆_實得.json'), encoding='utf-8'))
    keep = c995.get('步①_C969那份還在') or next((v for k, v in c995.items() if k.startswith('步①')), {})
    locs = [os.path.join(DC, '3_過程', '封存', '落檔_202609'), os.path.join(DC, '9_歸檔', '歷史實得_C編號'),
            os.path.join(DC, '5_產出', 'exports'), os.path.join(DC, '3_過程', '劇本證據', 'shots_20260906_C969_那6格'), os.path.join(DC, '3_過程')]
    f1 = {}
    for name, rec in keep.items():
        found = [os.path.join(d, name) for d in locs if os.path.isfile(os.path.join(d, name))]
        f1[name] = {'C-995 記的 bytes / sha': [rec.get('bytes'), rec.get('sha256', '')[:16]],
                    '今天找到': [{'路徑': p, 'bytes': os.path.getsize(p), 'sha256': sha_file(p)[:16], '與 C-995 記的相同': sha_file(p) == rec.get('sha256')} for p in found]}
    ids = con.execute('SELECT id FROM model_ie_row_actual WHERE eolr=190 ORDER BY id').fetchall()
    ids2 = con.execute('SELECT id FROM model_ie_row_actual WHERE id BETWEEN 767 AND 772').fetchall()
    st2 = next((v for k, v in c995.items() if k.startswith('步②')), {})
    out['45-3'] = {'①': f1, '② 5140 唯讀現撈 eolr=190': [x[0] for x in ids], '② 5140 唯讀現撈 id 767~772': [x[0] for x in ids2],
                   '② C-995 落檔記的刪前現撈': st2}
    con.close()
    # ── 46-2:_c991_step12_ 那一族機械枚舉 ──
    fam = sorted(os.path.basename(p) for p in glob.glob(os.path.join(DCT, '_c991_step12_*.py')))
    shp = re.compile(r'raise Bad\(.*(已經存在|開場就已經有|必須是空|必須不存在)')

    def shape(files, d):
        return [f for f in files if shp.search(rd(os.path.join(d, f)))]
    s1 = shape(fam, DCT)
    tdir = os.path.join(MYBOX, 'fam_copy')
    if os.path.isdir(tdir):
        shutil.rmtree(tdir)
    os.makedirs(tdir)
    for f in fam:
        shutil.copy2(os.path.join(DCT, f), tdir)
    io.open(os.path.join(tdir, '_c991_step12_b07fake.py'), 'w', encoding='utf-8').write(
        "class Bad(Exception):\n    pass\n\nif True:\n    raise Bad('母體不成立:%s 已經存在(b07 紅向假工具)' % 'X')\n")
    fam2 = sorted(os.path.basename(p) for p in glob.glob(os.path.join(tdir, '_c991_step12_*.py')))
    s2 = shape(fam2, tdir)
    _, s46 = section(spec, r'^### 46-2 ')
    m = re.search(r'開場機械現數:★★\*\*(\d+)\*\* 支', s46 or '')
    out['46-2'] = {'① 族 glob 份數': len(fam), '① 族逐檔': fam, '① 族裡有【開場斷言 = 某物必須不存在/為空】形狀的': s1,
                   '② 沙盒複本加一支同形狀假工具後:族 glob / 形狀': [len(fam2), len(s2)],
                   '③ 46-2 那一行寫的數字': m.group(1) if m else None}
    # ── 46-3 ──
    mb = rd(os.path.join(DCT, '_c991_step12_mgr_b.py'))
    orig = rd(os.path.join(DCT, '_C1018_ORIG_c991_step12_mgr_b.py'))
    rc, gb = git_bytes('be2fbaaa:DC/3_過程/工具/_c991_step12_mgr_b.py')

    def gate(src):
        ls = src.split('\n')
        i = [k for k, l in enumerate(ls) if "if RES['開場']['那個資料夾']:" in l]
        return '\n'.join(ls[i[0]:i[0] + 3]) if i else None
    bk = sorted(os.path.basename(p) for p in glob.glob(r'D:\smartpn-station\bk_c991_mgr*'))
    out['46-3'] = {'① OFFDIR 那幾行': [l.strip() for l in mb.split('\n') if re.match(r'\s*(OFFDIR|_RUNTAG)\s*=', l)],
                   '② 磁碟上 bk_c991_mgr 那一族': bk,
                   '② 46-3 點名的三個': {n: os.path.isdir(os.path.join(r'D:\smartpn-station', n)) for n in
                                      ('bk_c991_mgr', 'bk_c991_mgr_舊_20260907_1155', 'bk_c991_mgr_前一趟_20260907_C997')},
                   '③ 開場斷言 今天': gate(mb), '③ 錨一 _C1018_ORIG(換樣本前那一份)': gate(orig),
                   '③ 錨二 DC git be2fbaaa(C-1018 開場 HEAD)': gate(gb.decode('utf-8', 'replace')) if rc == 0 else 'git show 失敗',
                   '③ 與錨一逐位元相同': gate(mb) is not None and gate(mb) == gate(orig),
                   '③ 與錨二逐位元相同': rc == 0 and gate(mb) == gate(gb.decode('utf-8', 'replace'))}
    # ── 47-0 / 47-2 / 47-3 出處現切(01_IN.md 那一版在 DC git;現在的 01_IN.md 已換成別則)──
    cur_in = rd(os.path.join(DC, '2_指令', '01_IN.md'))
    c472, c472_t = first_commit('表頭:黑底白字,一列', IN_REL)
    c473, c473_t = first_commit('⑨ IE 表照 LEAN 1 那一頁改', IN_REL)
    rc, inb = git_bytes('%s:%s' % (c472, IN_REL)) if c472 else (1, b'')
    in472 = inb.decode('utf-8', 'replace')
    rc3, inb3 = git_bytes('%s:%s' % (c473, IN_REL)) if c473 else (1, b'')
    in473 = inb3.decode('utf-8', 'replace')
    _, s472 = section(spec, r'^### 47-2 ')
    f472 = fences(s472)[0] if s472 else ''
    il = in472.split('\n')
    seg_in = '\n'.join(il[59:84])
    # 出處裡同一段用內容找(行號會漂):從「### 一 · 設計基準」切到「不擋第 2~5 項。」
    a_ = in472.find('### 一 · 設計基準')
    b_ = in472.find('不擋第 2~5 項。', a_)
    blk = in472[a_:b_ + len('不擋第 2~5 項。')] if a_ >= 0 and b_ >= 0 else None
    out['47-2'] = {'① 出處那一版': [c472, c472_t], '① 現在的 01_IN.md 裡還有沒有這段': '表頭:黑底白字,一列' in cur_in,
                   '① 出處 L60~84 逐位元 = 本節框內': seg_in == f472, '① 出處同一段(用內容切)逐位元 = 本節框內': blk == f472,
                   '① sha 本節框 / 出處段': [sha_b(f472.encode())[:16], sha_b((blk or '').encode())[:16]],
                   '① 不同的行': [(i + 1, a, b) for i, (a, b) in enumerate(zip(f472.split('\n'), (blk or '').split('\n'))) if a != b][:6],
                   '① 行數 本節框 / 出處段': [len(f472.split('\n')), len((blk or '').split('\n'))]}
    subs = ['### 一 · 設計基準', '### 二 · IE 表照此改', '### 三 · 順序']
    out['47-2']['② 三個子標題在框內'] = {h: (h in f472) for h in subs}
    out['47-2']['② 框內有沒有【驗收】字樣'] = '【驗收】' in f472
    # ③ 八條在 47-4 以下找得到尺:47-4 起到第 48 部之前,逐條找「條 N」
    a4 = spec.find('### 47-4 ')
    b4 = spec.find('## ★★第 48 部')
    down = spec[a4:b4]
    out['47-2']['③ 47-4 以下逐條提到的處數'] = {n: len(re.findall(r'(條\s*%d\b|第\s*%d\s*條|條%s|【?%d\.\s)' % (n, n, '一二三四五六七八'[n - 1], n), down)) for n in range(1, 9)}
    _, s477 = section(spec, r'^### 47-7 ')
    out['47-2']['③ 47-7 逐條實得那一段在'] = bool(s477) and '逐條' in s477
    _, s4712 = section(spec, r'^### 47-12 ')
    out['47-2']['④ 47-12'] = {'在': bool(s4712), '含 C-1248': 'C-1248' in (s4712 or ''), '含【不分兩塊】': '不分兩塊' in (s4712 or ''),
                              '標題': (s4712 or '').split('\n')[0][:100]}
    # 47-3
    _, s473 = section(spec, r'^### 47-3 ')
    f473 = fences(s473)[0] if s473 else ''
    a9 = in473.find('⑨ IE 表照 LEAN 1 那一頁改')
    l9 = in473[a9:].split('\n')[:2] if a9 >= 0 else []
    out['47-3'] = {'① 出處那一版': [c473, c473_t], '① 出處那兩行': l9, '① 本節框': f473.split('\n'),
                   '① 逐位元相同(去掉框內縮排前後空白以外不動)': '\n'.join(l9) == f473,
                   '① 逐行比(只去行首空白)': [a.strip() == b.strip() for a, b in zip(l9, f473.split('\n'))]}
    # ③ 反面:⑨ 那一段逐句拆,每句在 47-2【二】【三】裡有沒有
    norm = lambda s: re.sub(r'[\s,，。;；]', '', s).replace('不得橫捲', '不橫捲')
    two = norm(f472[f472.find('### 二'):])
    claus = ['裁斷機post18欄', '分兩塊', '放同一分區', '不橫捲', '排在順序表第6項內', '與第5~11項重驗一起做', '照09-18中樞那一則的八條', 'IE表照LEAN1那一頁改']
    out['47-3']['③ ⑨ 逐句在 47-2 裡有沒有'] = {c: (norm(c) in two or norm(c).replace('同一分區', '同一分區裡') in two) for c in claus}
    out['47-3']['③ 47-2 那一句原文'] = '放不下就分兩塊(前 12 欄一塊、post 18 欄一塊),仍在同一分區裡,不得橫捲' in f472
    # 47-0(附表,不判)
    # ── 48-2 ──
    ins = [p for p in glob.glob(os.path.join(DC, '2_指令', '**', '*.md'), recursive=True)]
    hit48 = [os.path.relpath(p, DC) for p in ins if re.search(r'48-2|第 ?48 部|C-1254', rd(p))]
    rc, lg = git('log', '--format=%h %ci', '--until=2026-10-02 23:59', '-1', '--', 'deploy_129', cwd=ROOT)
    rc2, lg2 = git('log', '--format=%h %ci', '-1', '--', 'deploy_129', cwd=ROOT)
    out['48-2'] = {'① 2_指令 底下點名 48-2 / 第 48 部 / C-1254 的指令檔': hit48, '① 2_指令 掃了幾份 .md': len(ins),
                   '② 產品 git:deploy_129 落檔當天(≤10-02)最後一顆': lg.strip(), '② 產品 git:deploy_129 最新一顆': lg2.strip()}
    # ── 49-4:C-1260 重截那一輪 ──
    rj = json.load(io.open(os.path.join(DCT, '_c1260_reshot_out.json'), encoding='utf-8'))
    sd = rj.get('shot_dir')
    files = sorted(glob.glob(os.path.join(sd, '*.png'))) if sd and os.path.isdir(sd) else []
    sh = {os.path.basename(f): sha_file(f) for f in files}
    pairs = [(a, b) for i, a in enumerate(sorted(sh)) for b in sorted(sh)[i + 1:] if sh[a] == sh[b]]
    rej = [n for n in sh if n.startswith('44重截') and 'viewport' in n]
    app = [n for n in sh if n.startswith('51重截') and 'viewport' in n]
    alld = sorted(os.path.basename(p) for p in glob.glob(os.path.join(DC, '3_過程', '劇本證據', 'shots_20261003_C1260*')))
    out['49-4'] = {'那一輪資料夾': sd, '同一族資料夾': alld, '張數': len(sh),
                   '① 駁回後 / 核准後(viewport)sha': [(n, sh[n][:16]) for n in rej + app],
                   '① 兩張不同': bool(rej and app) and sh[rej[0]] != sh[app[0]],
                   '② 駁回後那一頁 innerText 含【駁回】': '駁回' in (rj.get('hist_text_reject') or ''),
                   '② 核准後那一頁 innerText 含【通過】': '通過' in (rj.get('hist_text_approve') or ''),
                   '③ 同一輪全部截圖兩兩 sha 相同的對數': len(pairs), '③ 相同的那幾對': pairs,
                   '49-12 記的兩張 sha 前 16': ['740dc6ceb2ffa020', '463c1b856cabb954'],
                   '49-12 那兩張今天在哪一個資料夾': [os.path.basename(os.path.dirname(f)) for d in alld for f in glob.glob(os.path.join(DC, '3_過程', '劇本證據', d, '*.png'))
                                                    if sha_file(f)[:16] in ('740dc6ceb2ffa020', '463c1b856cabb954')]}
    save('b07_pure.json', out)
    return 0


def run_c1007():
    """C-1007 `_c1007_verify_44_4_d.py` 原樣:在沙盒建 DC/3_過程/工具 + 11 份落檔的複本,cwd 指到沙盒;判準 0 位元。"""
    box = os.path.join(MYBOX, 'c1007')
    if os.path.isdir(box):
        shutil.rmtree(box)
    td = os.path.join(box, 'DC', '3_過程', '工具')
    os.makedirs(td)
    vsrc = os.path.join(DCT, '_c1007_verify_44_4_d.py')
    shutil.copy2(vsrc, td)
    src = rd(vsrc)
    ns = {}
    tree = ast.parse(src)
    for n in tree.body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ('ELEVEN', 'OUTJSON'):
            ns[n.targets[0].id] = ast.literal_eval(n.value)
    where = {}
    for t in ns['ELEVEN']:
        shutil.copy2(os.path.join(DCT, t + '.py'), td)
        nm = ns['OUTJSON'][t]
        cand = [os.path.join(d, nm) for d in (os.path.join(DC, '3_過程'), os.path.join(DC, '3_過程', '封存', '落檔_202609'),
                                             os.path.join(DC, '9_歸檔', '歷史實得_C編號')) if os.path.isfile(os.path.join(d, nm))]
        where[t] = cand
        if cand:
            shutil.copy2(cand[0], os.path.join(box, 'DC', '3_過程', nm))
    before = {f: sha_file(os.path.join(td, f)) for f in os.listdir(td)}
    r = subprocess.run([PY, os.path.join(td, '_c1007_verify_44_4_d.py')], cwd=box, capture_output=True,
                       encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8'), timeout=600)
    after = {f: sha_file(os.path.join(td, f)) for f in os.listdir(td)}
    res_p = os.path.join(box, 'DC', '3_過程', 'C1007_44_4_d_驗收_實得.json')
    res = json.load(io.open(res_p, encoding='utf-8')) if os.path.exists(res_p) else None
    return {'11 支落檔找到的位置': where, 'rc': r.returncode, 'tail': (r.stdout + r.stderr)[-2500:], '落檔': res,
            '真檔(DC 工具夾)沒被碰:只在沙盒複本上跑': True, '沙盒複本跑前跑後逐位元相同': before == after,
            '真檔 _c1007_verify sha 前 16': sha_file(vsrc)[:16]}


if __name__ == '__main__':
    k = sys.argv[1] if len(sys.argv) > 1 else ''
    sys.exit({'api': seg_api, 'ui': seg_ui, 'pure': seg_pure}[k]())
