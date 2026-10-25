# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 15 批(第 211~225 條)量測工具。沿用第 13 批那支的沙盒站 / 量表複本 / 重灌母體。

本批:10_SPEC 40-4 / 41-1 / 41-4 / 第 42 部(驗收欄 = 41-5)/ 42-2 / 42-4 / 42-5 / 43-1 / 43-A / 43-2 / 43-6 / 43-6-a / 43-6-b / 45-1 / 45-2。
分段:api(只打 HTTP + 規格掃描)/ ui(類 4,真瀏覽器);落檔 `b15_<段>.json`。不截圖;真資料只記 id 與數字。
"""
import http.cookiejar
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13_probe as P13    # noqa: E402

BOX, TOOLS, TOOLS_OUT = P13.BOX, P13.TOOLS, P13.TOOLS_OUT
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv
P13.USERS['viewer'] = ('viewer', 'B15唯讀', 'read_only')
DC = P13.DC
P13.PATCH.update({'_c951_specscan.py': [
    ("ROOT = r'D:\\smartpn-datacenter\\DC\\1_規格'", "import os\nROOT = os.environ.get('B15_SPECROOT') or r'D:\\smartpn-datacenter\\DC\\1_規格'"),
    ("OUT = r'D:\\smartpn-datacenter\\DC\\3_過程\\C951_規格掃描_實得.json'", "OUT = os.path.join(os.environ['B13_OUT'], 'C951_規格掃描_實得.json')"),
]})
PAGES5 = ['/admin', '/admin/users', '/admin/equipment-types', '/admin/recalc-cutting', '/download/b15_x.xlsx']
GRAY3 = ['/api/allocation/export', '/api/ds04/export', '/api/bianche/export']


class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def raw_client(srv, role):
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj), NoRedir)
    req = urllib.request.Request(srv.base + '/api/login', data=json.dumps({'username': P13.USERS[role][0], 'password': P13.PW}).encode(),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    op.open(req, timeout=30).read()

    def get(path):
        try:
            r = op.open(urllib.request.Request(srv.base + path), timeout=60)
            return r.status, dict(r.headers), r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read().decode('utf-8', 'replace')
    return get


def page_marks(body):
    t = re.search(r'<title>(.*?)</title>', body, re.S)
    return {'len': len(body), 'title': (t.group(1).strip()[:40] if t else None), '{"': body.count('{"'), 'error': body.count('error'),
            'traceback': body.lower().count('traceback'), '你沒有權限': body.count('你沒有權限'), '<th': body.count('<th')}


def decs(v):
    if not isinstance(v, float):
        return 0
    s = repr(v)
    return len(s.split('.')[1]) if '.' in s and 'e' not in s else (99 if 'e' in s else 0)


def seg_api():
    P13.seg_banner(1, 2, 'api')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    P13.mk_tools()
    srv = Srv(stt['root'], 5988, 'b15api', src=stt['seed_db'])
    try:
        db = srv.db
        os.environ.update(P13.tool_env(srv))
        std, nm = stt['std'], stt['nm']
        mgr = Client(srv, 'manager')
        ed_id = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor'] = mgr.call('POST', '/api/model/%d/assign' % nm[0], {'user_id': ed_id})[0]
        roles = ['admin', 'manager', 'editor', 'viewer']
        G = {r: raw_client(srv, r) for r in roles}
        # 43-2 舊網址 /ie
        out['43-2 /ie'] = {}
        for r in roles:
            st, h, b = G[r]('/ie')
            out['43-2 /ie'][r] = {'http': st, 'Location': h.get('Location'), '頁面標記': page_marks(b) if st == 200 else None}
        # 43-6 / 43-6-a 那 5 支頁
        res = {}
        for p in PAGES5:
            res[p] = {}
            for r in roles:
                st, h, b = G[r](p)
                res[p][r] = dict(page_marks(b), http=st, ctype=(h.get('Content-Type') or '')[:30])
        out['43-6-a 五支頁'] = res
        st, h, b = G['viewer']('/api/users')
        try:
            js = json.loads(b)
            jok = True
        except Exception:
            js, jok = None, False
        out['43-6-a N7 /api/users viewer'] = {'http': st, '是 JSON': jok, 'ok': (js or {}).get('ok') if isinstance(js, dict) else None}
        gray = {}
        for p in GRAY3:
            st, h, b = G['viewer'](p)
            try:
                json.loads(b)
                isj = True
            except Exception:
                isj = False
            gray[p] = {'http': st, '是 JSON': isj, 'ctype': (h.get('Content-Type') or '')[:30]}
        out['43-6-a N8 灰區 export viewer'] = gray
        # 42-2 / 42-5:8 個彙總鍵(NOMERGE 四段)
        ed = Client(srv, 'editor')
        keys_z = ('zone_theory', 'zone_ie_sec', 'zone_actual', 'zone_mp')
        keys_s = ('seg_theory', 'seg_ie_sec', 'seg_actual', 'seg_mp')
        segs = {'cutting': 120, 'stitching': 120, 'assembly': 60, 'stf': 190}
        agg = {}
        for sg, e in segs.items():
            st, d = ed.call('GET', '/api/model/%d/ie?segment=%s&eolr=%d&stage_id=%d' % (nm[0], sg, e, nm[1]))
            zs = d.get('zones') or []
            zrec = []
            for z in zs:
                zrec.append({'zone': z.get('zone'), **{k: z.get(k, '〔缺鍵〕') for k in keys_z}})
            agg[sg] = {'http': st, 'eolr': e, '頂層鍵': {k: d.get(k, '〔缺鍵〕') for k in keys_s}, '分區': zrec,
                       '頂層有哪些 seg_ 鍵': sorted(k for k in d if k.startswith('seg_'))}
        out['42-2 / 42-5 彙總鍵'] = agg
        # 45-1 第 1 題:admin 直打 API 改 IE ⇒ 403;對照 editor 200;DB 逐格相同
        row = q(db, "SELECT id, seq, allowance_pct FROM model_ie_process WHERE stage_id=? AND zone='裁斷機' ORDER BY seq LIMIT 1", nm[1])[0]
        snap0 = q(db, 'SELECT * FROM model_ie_process WHERE stage_id=? ORDER BY id', nm[1])
        w = {}
        for r in ('admin', 'manager', 'viewer'):
            c = Client(srv, r)
            st, j = c.call('PUT', '/api/model/%d/ie_row' % nm[0], {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': row['seq'], 'stage_id': nm[1], 'allowance_pct': 33})
            w[r] = {'http': st, 'ok': j.get('ok')}
        snap1 = q(db, 'SELECT * FROM model_ie_process WHERE stage_id=? ORDER BY id', nm[1])
        st, j = ed.call('PUT', '/api/model/%d/ie_row' % nm[0], {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': row['seq'], 'stage_id': nm[1], 'allowance_pct': 12})
        w['editor(對照)'] = {'http': st, 'ok': j.get('ok')}
        out['45-1 ① 三層'] = {'寫入': w, '被擋那幾趟之後該版 model_ie_process 逐格相同': snap0 == snap1, '列數': len(snap0)}
        # 41-1 ① 機台字典逐段數
        out['41-1 machine_type 逐段'] = {x['segment']: x['n'] for x in q(db, 'SELECT segment, COUNT(*) AS n FROM machine_type GROUP BY segment')}
        out['41-1 machine_type 欄'] = [x['name'] for x in q(db, 'PRAGMA table_info(machine_type)')]
        # 40-4 ①:_c926_specscan.py 原地照跑(只讀、只印)
        r = subprocess.run([sys.executable, os.path.join(P13.SRC_TOOLS, '_c926_specscan.py')], capture_output=True, encoding='utf-8', errors='replace',
                           env=dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1'))
        out['40-4 ① _c926_specscan'] = {'rc': r.returncode, 'stdout 頭': (r.stdout or '')[:600], '各組小計': re.findall(r'=== (.+?) === 命中行 (\d+) / 節次 (\d+)', r.stdout or ''),
                                        '母體行': re.findall(r'母體:.*?共 (\d+) 份', r.stdout or '')}
        # 42-4 ① ②:_c951_specscan.py(複本,落檔改指沙盒)
        r2 = P13.run_tool(srv, '_c951_specscan.py', [])
        out['42-4 ① _c951_specscan'] = {'rc': r2['rc'], '母體份數': re.findall(r'母體 \.md/\.csv (\d+) 份', r2['tail']), '命中': re.findall(r'命中行 (\d+) · 命中節次 (\d+)', r2['tail'])}
        lf = P13.jload(os.path.join(TOOLS_OUT, 'C951_規格掃描_實得.json'))
        out['42-4 落檔鍵'] = list(lf.keys()) if isinstance(lf, dict) else None
        # 42-4 ③:規格複本另造一行同時含彙總鍵與精度字 ⇒【同一行兩者都有】那個數要 +1
        tmp = tempfile.mkdtemp(prefix='b15_spec_', dir=BOX)
        src_root = os.path.join(DC, '1_規格')
        for dp, dn, fn in os.walk(src_root):
            for f in fn:
                if f.endswith(('.md', '.csv')):
                    rel = os.path.relpath(os.path.join(dp, f), src_root)
                    os.makedirs(os.path.dirname(os.path.join(tmp, rel)), exist_ok=True)
                    shutil.copy2(os.path.join(dp, f), os.path.join(tmp, rel))
        pair = re.compile(r'(zone_theory|zone_ie_sec|zone_actual|zone_mp|seg_theory|seg_ie_sec|seg_actual|seg_mp)')
        prec = re.compile(r'完整精度|1e-9|四捨五入|round')

        def count_pairs(root):
            n = 0
            for dp, dn, fn in os.walk(root):
                for f in fn:
                    if f.endswith(('.md', '.csv')):
                        for ln in io.open(os.path.join(dp, f), encoding='utf-8', errors='replace'):
                            if pair.search(ln) and prec.search(ln):
                                n += 1
            return n
        p0 = count_pairs(tmp)
        io.open(os.path.join(tmp, 'M1_IE', '10_SPEC.md'), 'a', encoding='utf-8').write('\nb15 紅向:zone_theory 在輸出那一刻 round(…, 6)\n')
        p1 = count_pairs(tmp)
        r3 = P13.run_tool(srv, '_c951_specscan.py', [], {'B15_SPECROOT': tmp})
        out['42-4 ③ 同一行兩者都有'] = {'現在(複本、改前)': p0, '另造一行之後': p1, '工具在複本上重跑 命中': re.findall(r'命中行 (\d+) · 命中節次 (\d+)', r3['tail'])}
        shutil.rmtree(tmp, ignore_errors=True)
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b15_api.json', out)
    return 0


JS_MT = r"""()=>{
  const out=[];
  document.querySelectorAll('select.s-machine_type').forEach(s=>{
    const opts=[...s.querySelectorAll('option')];
    out.push({n2: opts.filter(o=>o.value!=='' && o.getAttribute('data-off')!=='1').length,
              empty: opts.filter(o=>o.value==='').length,
              og: s.querySelectorAll('optgroup').length,
              labels: [...s.querySelectorAll('optgroup')].map(g=>g.label)});
  });
  return out;
}"""


def seg_ui():
    P13.seg_banner(2, 2, 'ui')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    P13.mk_tools()
    srv = Srv(stt['root'], 5989, 'b15ui', src=stt['seed_db'])
    try:
        db = srv.db
        nm = stt['nm']
        mgr = Client(srv, 'manager')
        s7 = one(db, "SELECT id FROM sys_users WHERE username='s7ed'")
        out['分派 s7ed'] = mgr.call('POST', '/api/model/%d/assign' % nm[0], {'user_id': s7})[0]
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 's7ed')
            mt = {}
            for sg in ('cutting', 'stitching', 'assembly', 'stf'):
                pg.goto(srv.base + '/ie-edit?model_id=%d&segment=%s&eolr=120&stage_id=%d' % (nm[0], sg, nm[1]), wait_until='domcontentloaded')
                try:
                    pg.wait_for_selector('tr[data-zone][data-seq]', timeout=25000)
                except Exception:
                    pass
                pg.wait_for_timeout(1200)
                cells = pg.evaluate(JS_MT)
                mt[sg] = {'機台格數': len(cells), '第二層選項數(去重)': sorted(set(c['n2'] for c in cells)), 'optgroup 數(去重)': sorted(set(c['og'] for c in cells)),
                          '第一層標籤(去重)': sorted(set(l for c in cells for l in c['labels'])), '空值 option 每格都有': all(c['empty'] >= 1 for c in cells) if cells else None}
            out['41-4 機台下拉'] = mt
            # 41-1 ③:字典加一台(沙盒直寫)⇒ 針車頁那一格的選項數要跟著變
            seg_name = q(db, "SELECT segment FROM machine_type GROUP BY segment ORDER BY segment")
            cols = [x['name'] for x in q(db, 'PRAGMA table_info(machine_type)')]
            tgt = None
            for x in seg_name:
                if 'titch' in str(x['segment']):
                    tgt = x['segment']
            added = None
            if tgt:
                c = sqlite3.connect(db)
                base = c.execute('SELECT * FROM machine_type WHERE segment=? LIMIT 1', (tgt,)).fetchone()
                vals = dict(zip(cols, base))
                vals.pop('id', None)
                for k in list(vals):
                    if k in ('name', 'name_zh', 'machine_name', 'name_vi', 'code'):
                        vals[k] = 'B15加的一台'
                cur = c.execute('INSERT INTO machine_type(%s) VALUES(%s)' % (','.join(vals), ','.join('?' * len(vals))), list(vals.values()))
                added = cur.lastrowid
                c.commit()
                c.close()
                pg.goto(srv.base + '/ie-edit?model_id=%d&segment=stitching&eolr=120&stage_id=%d' % (nm[0], nm[1]), wait_until='domcontentloaded')
                try:
                    pg.wait_for_selector('tr[data-zone][data-seq]', timeout=25000)
                except Exception:
                    pass
                pg.wait_for_timeout(1200)
                cells = pg.evaluate(JS_MT)
                out['41-1 ③ 加一台之後 針車頁'] = {'segment': tgt, '新 id': added, '第二層選項數(去重)': sorted(set(c['n2'] for c in cells)),
                                             '字典該段': one(db, 'SELECT COUNT(*) FROM machine_type WHERE segment=?', tgt)}
            ctx.close()
            # 43-6-b:viewer 開 /ie/reviews、/backup-admin;admin 對照;非 403 的錯誤路
            rv = {}
            for role in ('viewer', 'admin'):
                ctx, pg = P13.login_pg(br, srv, role)
                for path in ('/ie/reviews', '/backup-admin'):
                    pg.goto(srv.base + path, wait_until='domcontentloaded')
                    pg.wait_for_timeout(2500)
                    t = pg.evaluate("()=>document.body ? document.body.innerText : ''")
                    rv['%s %s' % (role, path)] = {'你沒有權限': t.count('你沒有權限'), '檢視審核佇列': t.count('檢視審核佇列'), 'error': t.count('error'),
                                                  '讀取狀態失敗': t.count('讀取狀態失敗'), '讀取失敗': t.count('讀取失敗'), '內文長度': len(t)}
                ctx.close()
            ctx, pg = P13.login_pg(br, srv, 'admin')
            pg.route('**/api/backup/status*', lambda r: r.fulfill(status=500, content_type='application/json', body=json.dumps({'ok': False, 'error': 'B15假錯'})))
            pg.goto(srv.base + '/backup-admin', wait_until='domcontentloaded')
            pg.wait_for_timeout(2500)
            t = pg.evaluate("()=>document.body ? document.body.innerText : ''")
            rv['admin /backup-admin 狀態 API 假 500'] = {'讀取狀態失敗：B15假錯': t.count('讀取狀態失敗：B15假錯'), '你沒有權限': t.count('你沒有權限')}
            ctx.close()
            out['43-6-b'] = rv
            # 43-1 第 1 / 3 題:manager 在列表頁雙擊 ⇒ 進不了編輯頁;viewer 開列表與編輯頁看得到資料、匯出被擋
            ctx, pg = P13.login_pg(br, srv, 'manager')
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.wait_for_timeout(2500)
            n_rows = pg.evaluate("()=>document.querySelectorAll('#grid tr.mrow').length")
            u0 = pg.url
            if n_rows:
                pg.locator('#grid tr.mrow').first.dblclick()
                pg.wait_for_timeout(2500)
            out['43-1 #1 manager 雙擊'] = {'列數': n_rows, '雙擊前網址結尾': u0.split('/')[-1][:20], '雙擊後網址結尾': pg.url.split('/')[-1][:30],
                                          '進了 /ie-edit': '/ie-edit' in pg.url, '訊息': pg.evaluate("()=>{const m=document.getElementById('msg');return m?(m.textContent||'').trim().slice(0,60):null}")}
            ctx.close()
            ctx, pg = P13.login_pg(br, srv, 'viewer')
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.wait_for_timeout(2500)
            lr = pg.evaluate("()=>document.querySelectorAll('#grid tr.mrow').length")
            pg.goto(srv.base + '/ie-edit?model_id=%d&segment=cutting&eolr=120&stage_id=%d' % (nm[0], nm[1]), wait_until='domcontentloaded')
            try:
                pg.wait_for_selector('tr[data-zone][data-seq]', timeout=20000)
            except Exception:
                pass
            pg.wait_for_timeout(1500)
            er = pg.evaluate("()=>document.querySelectorAll('tr[data-zone][data-seq]').length")
            exp = pg.evaluate("async ()=>{const r=await fetch('/api/ie/export/capacity'); return r.status;}")
            out['43-1 #3 viewer'] = {'列表列數': lr, '編輯頁列數': er, '產能匯出 API': exp}
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b15_ui.json', out)
    return 0


PAGES9 = PAGES5 + ['/activity-log', '/agent-log', '/api/summary/import/template', '/api/lc/import/template']


def seg_pages9():
    """43-6-a:`_c972_muti.py` 今天現數 9 支 ⇒ 9 支 × 四角色逐頁量(只打 HTTP)。"""
    P13.seg_banner(1, 1, 'pages9')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    P13.mk_tools()
    srv = Srv(stt['root'], 5990, 'b15p9', src=stt['seed_db'])
    try:
        G = {r: raw_client(srv, r) for r in ('admin', 'manager', 'editor', 'viewer')}
        res = {}
        for p in PAGES9:
            res[p] = {}
            for r in G:
                st, h, b = G[r](p)
                res[p][r] = dict(page_marks(b), http=st, ctype=(h.get('Content-Type') or '')[:40])
        out['43-6-a 九支頁'] = res
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b15_pages9.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'api': seg_api, 'ui': seg_ui, 'pages9': seg_pages9}[sys.argv[1]]())
