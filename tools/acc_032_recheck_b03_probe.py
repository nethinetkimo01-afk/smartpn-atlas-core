# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 3 批:要開瀏覽器的那幾段,先在沙盒量好落檔,判定段再讀。

各件各自一次(經 heavy.py run 4 起;各件互不相依,被砍只重跑那一件):
  label3 :第 31 條 5-9-8-3 ④ 對照組 —— 掃描器 _c953_whitelist.py 原樣 vs 砍掉 label【分句 ③ 直接父層】
           那一版,在 C-953 開場落檔記的那幾頁上四個角色各掃一次,看分句 ③ 放行的欄位名翻不翻成命中。
  mp     :第 32 條 5-9-8-4 ④ 對照組 —— /models(manager)按【存 MP】,庫裡存得住。
  c2b    :第 36、37 條 5-9-10 / 5-9-10-2 —— 起站(樹複本)後真瀏覽器按 SUM_C2B,逐條抓 <li>。
  smoke  :第 34 條 5-9-9-6(同一支連跑兩趟,/ie-list × viewer)與第 38 條 5-9-12-5 ②③(/ie-list × editor)
           —— _c954_click.py 原樣跑,只把站、帳號、落檔、心跳檔改指沙盒。
  red975 :第 41 條 5-9-13-3 —— _c975_red.py 原樣重跑(R1~R9);另量第 ④ 條【拿掉 ⇒ 翻不翻紅】:
           掃描器只走 /bianche × admin 兩趟(原樣 / 拿掉第 7 類排除逐條原文那一格),比 rc 與【判】。
  empty  :第 45 條 5-10-1 —— 四層各一次真畫面(格 / 分區 0 列 / 區塊 / 頁)。

沙盒:HEAD 的 git archive 樹複本(9_待刪\\032_recheck\\b03_tree_<HEAD>)+ station.db 線上複本 + 沙盒內自建帳號。
5140 本體、產品樹、DC 的 3_過程 一律不寫(所有落檔、截圖、心跳檔改指 9_待刪\\032_recheck\\)。

用法:python tools/acc_032_recheck_b03_probe.py label3|mp|c2b|smoke|red975|empty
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
import types

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DC = r'D:\smartpn-datacenter\DC'
TOOLS = os.path.join(DC, '3_過程', '工具')
sys.path.insert(0, TOOLS)
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
ARCH = os.path.join(DC, '3_過程', '封存', '落檔_202609')
ORDER = ['editor', 'manager', 'viewer', 'admin']


def head():
    r = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8')
    return r.stdout.strip()


def tree():
    t = os.path.join(BOX, 'b03_tree_' + head())
    if not os.path.isfile(os.path.join(t, 'flask_backend', 'app.py')):
        tar = os.path.join(BOX, 'b03_tree.tar')
        r = subprocess.run(['git', 'archive', '--format=tar', '-o', tar, 'HEAD'], cwd=ROOT)
        if r.returncode != 0:
            raise SystemExit('git archive 失敗')
        os.makedirs(t, exist_ok=True)
        with tarfile.open(tar) as tf:
            tf.extractall(t)
        os.remove(tar)
    return t


def start(port, root):
    import lc_acceptance as LA
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    tempfile.tempdir = BOX
    tmp = tempfile.mkdtemp(prefix='b03_%d_' % port, dir=BOX)
    return LA, LA.Srv(root, port, tmp)


def wire(W, LA, srv, root):
    """掃描器的站、帳號、庫全部改指沙盒;判準來源檔照它自己找(_find_jim)。"""
    import _c885_page_scan as PS
    W.BASE = srv.base
    W.PW = LA.PW
    W.DB = srv.db
    W.ROLES = [(LA.USERS[r][0], r) for r in ORDER]
    PS.APP = os.path.join(root, 'flask_backend', 'app.py')
    PS.OUT = os.path.join(BOX, 'b03_pages.json')
    W.SCAN_JSON = PS.OUT

    def fake_run(*a, **k):
        PS.main()
        return types.SimpleNamespace(returncode=0, stderr=b'', stdout=b'')
    W.subprocess = types.SimpleNamespace(run=fake_run)


def save(name, obj):
    p = os.path.join(BOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1))
    print('落檔 %s' % p, flush=True)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def first_hid(db):
    return sqlite3.connect(db).execute('select id from ob_header order by id limit 1').fetchone()[0]


# ───────────────────────── label3(第 31 條 ④)─────────────────────────
CLAUSE3 = "    if (p && p.querySelector && p.querySelector('input,select,textarea')) return '3父層';\n"


def label3():
    import _c953_whitelist as W
    # before.json 是分句回報加上之前那一趟(C911 一律不帶分句);帶分句的開場落檔是 before2(同 1,064 段 / 218 種)
    before = json.load(io.open(os.path.join(ARCH, 'C953_白名單掃描_實得_before2.json'), encoding='utf-8'))
    c3 = [x for x in before['盲區字面'] if '分句3父層' in (x.get('被判成哪一類') or '')]
    urls = sorted({u for x in c3 for u in x['出現在']})
    js_norm = W.JS_SCAN
    assert js_norm.count(CLAUSE3) == 1, '分句 ③ 那一行在掃描器裡不是恰好 1 處'
    js_cut = js_norm.replace(CLAUSE3, '')
    assert js_cut != js_norm
    root = tree()
    LA, srv = start(5941, root)
    out = {'head': head(), 'tree': root, 'base': srv.base,
           'C953 開場落檔分句 ③ 放行': [{'字面': x['字面'], '出現在': x['出現在']} for x in c3],
           '走的頁': urls, '角色': {}}
    try:
        wire(W, LA, srv, root)
        rule = W.read_rule()
        hid = first_hid(srv.db)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ORDER:
                ctx = br.new_context(viewport={'width': 1440, 'height': 900})
                pg = ctx.new_page()
                st = W.login(pg, LA.USERS[role][0])
                pages = {}
                for u in urls:
                    url = re.sub(r'^/ie/1/', '/ie/%d/' % hid, u)
                    rec = {'url': url}
                    try:
                        pg.goto(srv.base + url, wait_until='domcontentloaded', timeout=20000)
                        pg.wait_for_timeout(W.WAIT_MS)
                        W.JS_SCAN = js_norm
                        rows_n, _ = W.scan(pg, rule)
                        W.JS_SCAN = js_cut
                        rows_c, _ = W.scan(pg, rule)
                    finally:
                        W.JS_SCAN = js_norm
                    by3 = [r for r in rows_n if '分句3父層' in (r.get('white') or '')]
                    cut = {}
                    for r in by3:
                        m = [x for x in rows_c if x['text'] == r['text'] and x.get('path') == r.get('path')]
                        cut[r['text']] = {'原樣': r.get('white'), '原樣命中': bool(r.get('hit')), '原樣盲區': bool(r.get('blind')),
                                          '砍掉分句③': (m[0].get('white') if m else '(撈不到)'),
                                          '砍掉分句③命中': (bool(m[0].get('hit')) if m else None)}
                    rec['分句③放行(原樣)'] = cut
                    rec['原樣命中數'] = sum(1 for r in rows_n if r.get('hit'))
                    rec['砍掉分句③命中數'] = sum(1 for r in rows_c if r.get('hit'))
                    rec['畫面上含 MP(舊層'] = any('MP（舊層' in r['text'] or 'MP(舊層' in r['text'] for r in rows_n)
                    pages[url] = rec
                out['角色'][role] = {'登入碼': st, 'pages': pages}
                ctx.close()
            br.close()
    finally:
        srv.stop()
    save('b03_label3.json', out)
    return 0


# ───────────────────────── mp(第 32 條 ④)─────────────────────────
def mp():
    import c9_acceptance as C9
    root = tree()
    LA, srv = start(5942, root)
    out = {'head': head(), 'tree': root, 'base': srv.base}
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg = C9.login(br, srv, 'manager')
            pg.goto(srv.base + '/models')
            pg.wait_for_selector('button:has-text("存 MP")', timeout=30000)
            btn = pg.locator('button:has-text("存 MP")').first
            oc = btn.get_attribute('onclick')
            mid = int(re.search(r'saveMp\((\d+)\)', oc).group(1))
            c = sqlite3.connect(srv.db)
            before = c.execute('SELECT cutting_mp FROM model WHERE id=?', (mid,)).fetchone()
            c.close()
            val = '7.25' if not (before and before[0] is not None and abs(float(before[0]) - 7.25) < 1e-9) else '6.75'
            pg.locator('#mp_cutting_mp_%d' % mid).fill(val)
            btn.click()
            pg.wait_for_timeout(2500)
            c = sqlite3.connect(srv.db)
            got = c.execute('SELECT cutting_mp FROM model WHERE id=?', (mid,)).fetchone()
            c.close()
            out.update({'model_id': mid, '按之前 cutting_mp': before[0] if before else None, '填': val,
                        '按之後 cutting_mp': got[0] if got else None,
                        '存得住': bool(got and got[0] is not None and abs(float(got[0]) - float(val)) < 1e-9)})
            br.close()
    finally:
        srv.stop()
    save('b03_mp.json', out)
    return 0


# ───────────────────────── c2b(第 36、37 條)─────────────────────────
def c2b():
    import _c953_whitelist as W
    import _c955_uat as U
    root = tree()
    dbpy = os.path.join(root, 'flask_backend', 'database.py')
    LA, srv = start(5943, root)
    out = {'head': head(), 'tree': root, 'base': srv.base,
           '站 pid': srv.p.pid, '起站時刻': time.time(), 'database.py mtime': os.path.getmtime(dbpy),
           '病字串': U.BAD, '對照組 5 條': U.KEEP, '改後 2 條': U.WANT, '角色': {}}
    shots = os.path.join(BOX, 'b03_c2b_shots')
    if os.path.isdir(shots):
        shutil.rmtree(shots)
    os.makedirs(shots)
    try:
        wire(W, LA, srv, root)
        hid = first_hid(srv.db)
        out['頁'] = '/ie/%d/detail' % hid
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ORDER:
                ctx = br.new_context(viewport={'width': 1440, 'height': 900})
                pg = ctx.new_page()
                st = W.login(pg, LA.USERS[role][0])
                r = pg.goto(srv.base + out['頁'], wait_until='domcontentloaded', timeout=20000)
                pg.wait_for_timeout(1500)
                s1 = os.path.join(shots, '%s_01_進頁.png' % role)
                pg.screenshot(path=s1, full_page=True)
                cand = pg.locator('text=SUM_C2B')
                n = cand.count()
                rec = {'登入碼': st, 'HTTP': r.status if r else None, 'SUM_C2B 候選顆數': n}
                if n:
                    cand.first.click()
                    pg.wait_for_timeout(2000)
                    s2 = os.path.join(shots, '%s_02_按完SUM_C2B.png' % role)
                    pg.screenshot(path=s2, full_page=True)
                    lis = [t.strip() for t in pg.locator('li').all_inner_texts()]
                    pend = [t for t in lis if t.startswith('Block')]
                    body = pg.locator('body').inner_text()
                    rec.update({'整頁 li 數': len(lis), '待定義清單': pend, '條數': len(pend),
                                '病字串整頁命中': {w: body.count(w) for w in U.BAD},
                                '對照組 5 條逐字在': [k for k in U.KEEP if k in pend],
                                '改後 2 條逐字在': [k for k in U.WANT if k in pend],
                                '截圖 sha256': [sha(s1)[:16], sha(s2)[:16]]})
                out['角色'][role] = rec
                ctx.close()
            br.close()
    finally:
        srv.stop()
    save('b03_c2b.json', out)
    return 0


# ───────────────────────── smoke(第 34、38 條)─────────────────────────
def smoke():
    import _c953_whitelist as W
    import _c954_click as C
    root = tree()
    LA, srv = start(5944, root)
    out = {'head': head(), 'tree': root, 'base': srv.base, '趟': {}}
    try:
        wire(W, LA, srv, root)
        C.HB = os.path.join(BOX, 'b03_c954_心跳.txt')
        C.ONLY_PAGE = '/ie-list'
        for tag, role in (('viewer_1', 'viewer'), ('viewer_2', 'viewer'), ('editor_1', 'editor')):
            C.ONLY_ROLE = LA.USERS[role][0]
            C.OUT = os.path.join(BOX, 'b03_smoke_%s.json' % tag)
            C.SHOT = os.path.join(BOX, 'b03_smoke_%s_shots' % tag)
            if os.path.isdir(C.SHOT):
                shutil.rmtree(C.SHOT)
            print('=== smoke %s(/ie-list × %s)===' % (tag, role), flush=True)
            try:
                rc = C.main()
            except C.Bad as e:
                rc = 'Bad: %s' % e
            out['趟'][tag] = {'rc': rc, 'out': C.OUT}
            print('rc=%s' % rc, flush=True)
    finally:
        srv.stop()
    save('b03_smoke_meta.json', out)
    return 0


# ───────────────────────── red975(第 41 條)─────────────────────────
def red975():
    import _c953_whitelist as W
    import _c975_red as R
    tempfile.tempdir = BOX
    R.SANDBOX = os.path.join(BOX, 'b03_c975_spec_sandbox.md')
    R.OUT = os.path.join(BOX, 'b03_red975.json')
    spec_before = sha(R.REAL_SPEC)
    print('=== _c975_red.py 原樣(R1~R9)===', flush=True)
    rc = R.main()
    out = {'head': head(), '_c975_red rc': rc, '10_SPEC sha256 改前': spec_before, '10_SPEC sha256 收尾': sha(R.REAL_SPEC)}

    # 第 ④ 條:拿掉【第 7 類排除逐條原文】那一格,看掃描器自己翻不翻紅
    root = tree()
    LA, srv = start(5945, root)
    try:
        wire(W, LA, srv, root)
        orig_build, orig_walk, orig_roles = W.build_muti, W.walk, W.ROLES
        W.ROLES = [(LA.USERS['admin'][0], 'admin')]

        def build_one():
            m = orig_build()
            m['pages'] = [x for x in m['pages'] if x['url'] == '/bianche']
            m['本支要走的頁'] = len(m['pages'])
            return m
        W.build_muti = build_one
        runs = {}
        for tag, drop in (('原樣', False), ('拿掉第④條', True)):
            def walk(pg, item, role, rule, shots, _drop=drop):
                rec = orig_walk(pg, item, role, rule, shots)
                if _drop:
                    rec.pop('C975 第7類排除', None)
                    rec.pop('C975 第7類排除數', None)
                return rec
            W.walk = walk
            W.OUT = os.path.join(BOX, 'b03_c975_d4_%s.json' % ('orig' if not drop else 'drop'))
            W.SHOT = os.path.join(BOX, 'b03_c975_d4_shots_%s' % ('orig' if not drop else 'drop'))
            if os.path.isdir(W.SHOT):
                shutil.rmtree(W.SHOT)
            try:
                rc2 = W.main()
            except W.Bad as e:
                rc2 = 'Bad: %s' % e
            d = json.load(io.open(W.OUT, encoding='utf-8')) if os.path.exists(W.OUT) else {}
            rows = (d.get('角色', {}).get('admin', {}) or {}).get('rows') or []
            runs[tag] = {'rc': rc2, '判': [r.get('判') for r in rows],
                         '合計': d.get('合計'), '第7類排除字面 種數': len(d.get('C975 第7類排除字面') or []),
                         '第7類排除字面': [x.get('字面') for x in (d.get('C975 第7類排除字面') or [])]}
            print('%s rc=%s 判=%s 第7類排除字面 %s 種' % (tag, rc2, runs[tag]['判'], runs[tag]['第7類排除字面 種數']), flush=True)
        W.build_muti, W.walk, W.ROLES = orig_build, orig_walk, orig_roles
        out['第④條'] = runs
    finally:
        srv.stop()
    save('b03_red975_meta.json', out)
    return 0


# ───────────────────────── empty(第 45 條)─────────────────────────
JS_GRID = r"""()=>{
  const t=document.querySelector('#grid'); const txt=t?t.innerText:'';
  const tds=[...document.querySelectorAll('#grid td')];
  const dash=tds.filter(td=>td.innerText.trim()==='—').length;
  const bad=tds.filter(td=>/^(undefined|NaN|null)$/.test(td.innerText.trim())).length;
  const zrows=[...document.querySelectorAll('#grid tr[data-zone]')].map(tr=>({zone:tr.getAttribute('data-zone'),
     text:tr.innerText.replace(/\s+/g,' ').slice(0,80)}));
  const empt=[...document.querySelectorAll('#grid tr')].filter(tr=>/\(無資料\)|（無資料）/.test(tr.innerText)).map(tr=>tr.innerText.replace(/\s+/g,' ').slice(0,80));
  return {dash, bad, empty_rows:empt, tri:(txt.match(/▶/g)||[]).length, down:(txt.match(/▼/g)||[]).length, zone_rows:zrows.length};}"""


def empty():
    import c9_acceptance as C9
    root = tree()
    LA, srv = start(5946, root)
    out = {'head': head(), 'tree': root, 'base': srv.base}
    try:
        c = sqlite3.connect(srv.db)
        mid = c.execute('SELECT model_id FROM model_ie_process GROUP BY model_id ORDER BY COUNT(normal_time) DESC LIMIT 1').fetchone()[0]
        z0 = c.execute("SELECT zone, COUNT(*) FROM model_ie_process WHERE model_id=? AND segment='cutting' GROUP BY zone ORDER BY 2, 1 LIMIT 1", (mid,)).fetchone()
        c.execute("DELETE FROM model_ie_process WHERE model_id=? AND segment='cutting' AND zone=?", (mid, z0[0]))
        c.commit()
        left = c.execute("SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND segment='cutting' AND zone=?", (mid, z0[0])).fetchone()[0]
        st_n = c.execute('SELECT COUNT(*) FROM sheet_types').fetchone()[0]
        c.close()
        assert left == 0, '0 列分區沒造出來'
        out['格層與分區層'] = {'model_id': mid, '刪光的分區': z0[0], '刪掉幾列': z0[1]}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg = C9.login(br, srv, 'manager')
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid)
            pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
            pg.wait_for_timeout(1500)
            out['格層與分區層']['畫面'] = pg.evaluate(JS_GRID)
            sp = os.path.join(BOX, 'b03_empty_ie-edit.png')
            pg.screenshot(path=sp, full_page=True)
            # 區塊層:5-10-3 已落地清單那一處(ie_matrix.html renderStats);複本 sheet_types 原本就是 0 列
            pg.goto(srv.base + '/ie/matrix')
            pg.wait_for_load_state('networkidle', timeout=30000)
            pg.wait_for_timeout(1500)
            bar = pg.evaluate("()=>{const b=document.getElementById('stats-bar');return b?b.innerText:null}")
            out['區塊層'] = {'頁': '/ie/matrix', 'sheet_types 列數': st_n, 'stats-bar 文字': bar,
                           'stats-bar 含數字 0': (bar is not None and bool(re.search(r'(^|\D)0(\D|$)', bar))),
                           'undefined/NaN/null': [k for k in ('undefined', 'NaN', 'null') if bar and k in bar]}
            pg.screenshot(path=os.path.join(BOX, 'b03_empty_ie-matrix.png'), full_page=True)
            # 頁層:複本 Model 全清
            c = sqlite3.connect(srv.db)
            c.execute('DELETE FROM ob_articles')
            c.execute('DELETE FROM model')
            c.commit()
            n_m = c.execute('SELECT COUNT(*) FROM model').fetchone()[0]
            c.close()
            pg.goto(srv.base + '/ie-list')
            pg.wait_for_load_state('networkidle', timeout=30000)
            pg.wait_for_timeout(2000)
            lt = pg.evaluate('()=>document.body.innerText')
            skel = pg.evaluate("()=>({grid:!!document.querySelector('#grid'), btns:[...document.querySelectorAll('button')].filter(b=>b.offsetParent!==null).length})")
            out['頁層'] = {'頁': '/ie-list', 'model 列數': n_m, '骨架 #grid': skel['grid'], '可見按鈕': skel['btns'],
                         '說明句': [ln for ln in lt.split('\n') if ('尚無' in ln or '沒有' in ln or '無資料' in ln)][:4],
                         'undefined/NaN/null': [k for k in ('undefined', 'NaN', 'null') if k in lt]}
            pg.screenshot(path=os.path.join(BOX, 'b03_empty_ie-list.png'), full_page=True)
            br.close()
    finally:
        srv.stop()
    save('b03_empty.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'label3': label3, 'mp': mp, 'c2b': c2b, 'smoke': smoke, 'red975': red975, 'empty': empty}[sys.argv[1]]())
