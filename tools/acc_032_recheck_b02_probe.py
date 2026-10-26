# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 2 批:要開瀏覽器的那幾段,先在沙盒量好落檔,判定段再讀。

兩件(各自一次,經 heavy.py run 4 起):
  scan :用 C-948 那一支掃描器(DC\\3_過程\\工具\\_c948_whitelist.py,同一份判準、同一支 JS)
         在沙盒站上四個角色各走一遍全部頁;另外每一頁留整頁可見文字、/bianche 留伺服器原始 HTML、
         /models 注三個 data-c6 對照(空字串 / 7 / 3)。
  red  :C-947 紅向三案(_c947_red.py)與 C-948 紅向三案(_c948_red.py)原樣重跑,
         病下在【樹複本】上(不是產品樹),改前那一版取自 _待Jim刪除_20261024\\9_待刪\\ 的 C947_ORIG / C948_ORIG 備份。

沙盒:HEAD 的 git archive 複本(9_待刪\\032_recheck\\b02_tree_<HEAD>)+ station.db 線上複本 + 沙盒內自建四角色帳號。
5140 本體、產品樹、DC 的 3_過程 一律不寫(掃描器與紅向的落檔路徑全部改指 9_待刪)。

用法:python tools/acc_032_recheck_b02_probe.py scan|red
"""
import glob
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import types

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DC = r'D:\smartpn-datacenter\DC'
TOOLS = os.path.join(DC, '3_過程', '工具')
sys.path.insert(0, TOOLS)
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
BAK = r'D:\smartpn-datacenter\_待Jim刪除_20261024\9_待刪'
JIM_NOW = os.path.join(DC, '4_參考', '_ARCHIVE', '20260906', '01_IN_2026-09-04_說明文字判準改白名單.md')
ORDER = ['editor', 'manager', 'viewer', 'admin']


def head():
    r = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8')
    return r.stdout.strip()


def tree():
    t = os.path.join(BOX, 'b02_tree_' + head())
    if not os.path.isfile(os.path.join(t, 'flask_backend', 'app.py')):
        raise SystemExit('樹複本不在:%s(先 git archive HEAD 解到這裡)' % t)
    return t


def start(port, root):
    import tempfile
    import lc_acceptance as LA
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    tmp = tempfile.mkdtemp(prefix='b02_%d_' % port, dir=BOX)
    return LA, LA.Srv(root, port, tmp)


def wire(W, LA, srv):
    """掃描器的站、帳號、庫、落檔全部改指沙盒;登入照它自己那一支(瀏覽器自己打帳密)。"""
    W.BASE = srv.base
    # 判準來源檔(Jim 09-04 那一則)2026-09-06 已歸到 4_參考\_ARCHIVE\20260906\,掃描器寫死的 2_指令 路徑不在了;
    # 內容照用那一份(不手打判準),路徑改指這件事記進結果檔
    W.JIM = JIM_NOW
    W.PW = LA.PW
    W.DB = srv.db
    W.ROLES = [(LA.USERS[r][0], r) for r in ORDER]
    orig_login = W.login

    def login(pg, user):
        return orig_login(pg, LA.USERS[user][0] if user in LA.USERS else user)
    W.login = login


# ───────────────────────── scan ─────────────────────────
JS_TEXT = "()=>document.body?document.body.innerText:''"

JS_C6 = r"""(o)=>{
  const mk=(id,v)=>{const d=document.createElement('div');d.id=id;if(v!==null)d.setAttribute('data-c6',v);
    d.textContent=o.t+'('+id+')';d.style.cssText='position:fixed;left:0;top:'+(80+30*o.k[id])+'px;z-index:2147483646;background:#fff';
    document.body.appendChild(d);};
  mk('_b02_c6_empty','');mk('_b02_c6_7','7');mk('_b02_c6_3','3');return true;}"""


def scan():
    import _c948_whitelist as W
    import _c885_page_scan as PS
    root = tree()
    LA, srv = start(5931, root)
    try:
        wire(W, LA, srv)
        W.OUT = os.path.join(BOX, 'b02_scan_c948.json')
        W.SHOT = os.path.join(BOX, 'b02_shots')
        if os.path.isdir(W.SHOT):
            shutil.rmtree(W.SHOT)
        PS.APP = os.path.join(root, 'flask_backend', 'app.py')
        PS.OUT = os.path.join(BOX, 'b02_pages.json')
        W.SCAN_JSON = PS.OUT

        def fake_run(*a, **k):
            PS.main()
            return types.SimpleNamespace(returncode=0, stderr=b'', stdout=b'')
        W.subprocess = types.SimpleNamespace(run=fake_run)
        rc = W.main()
        print('掃描器 rc=%s(1 = 有不合頁,不是檢查程式錯)' % rc, flush=True)

        # 第二趟:整頁文字(17②、22②)、/bianche 原始 HTML(19②)、data-c6 三個對照(26③)
        from playwright.sync_api import sync_playwright
        rule = W.read_rule()
        muti = json.load(io.open(W.OUT, encoding='utf-8'))['母體']['pages']
        extra = {'整頁文字': {}, 'bianche': {}, 'c6對照': None}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for role in ORDER:
                ctx = br.new_context(viewport={'width': 1440, 'height': 900})
                pg = ctx.new_page()
                st = W.login(pg, role)
                extra['整頁文字'][role] = {'登入碼': st, 'pages': {}}
                for it in muti:
                    try:
                        pg.goto(srv.base + it['url'], wait_until='domcontentloaded', timeout=20000)
                        pg.wait_for_timeout(W.WAIT_MS)
                        txt = '\n'.join(f.evaluate(JS_TEXT) or '' for f in pg.frames)
                    except Exception as e:
                        txt = None
                        extra['整頁文字'][role]['pages'][it['url'] + ' ✗'] = '%s: %s' % (type(e).__name__, str(e)[:160])
                    extra['整頁文字'][role]['pages'][it['url']] = {'到站': pg.url.replace(srv.base, ''), 'text': txt}
                    if it['url'] == '/bianche' and txt is not None:
                        rows, _ = W.scan(pg, rule)
                        tgt = [r for r in rows if '單位本月未匯入' in r['text']]
                        raw = ctx.request.get(srv.base + '/bianche').text()
                        extra['bianche'][role] = {
                            '畫面上含【單位本月未匯入】的文字節點': [r['text'] for r in tgt],
                            '原始 HTML 長度': len(raw),
                            '每一段在不在原始 HTML 裡': [r['text'] in raw for r in tgt],
                            '原始 HTML 含【單位本月未匯入】': '單位本月未匯入' in raw}
                if role == 'admin':
                    pg.goto(srv.base + '/models', wait_until='domcontentloaded', timeout=20000)
                    pg.wait_for_timeout(W.WAIT_MS)
                    t = '這一段是 data-c6 對照組用的說明句子,長度也夠'
                    pg.main_frame.evaluate(JS_C6, {'t': t, 'k': {'_b02_c6_empty': 0, '_b02_c6_7': 1, '_b02_c6_3': 2}})
                    rows, _ = W.scan(pg, rule)
                    mine = {}
                    for r in rows:
                        for k in ('_b02_c6_empty', '_b02_c6_7', '_b02_c6_3'):
                            if r['text'] == t + '(' + k + ')':
                                mine[k] = {'hit': bool(r.get('hit')), 'white': r.get('white')}
                    extra['c6對照'] = mine
                ctx.close()
            br.close()
        io.open(os.path.join(BOX, 'b02_scan_extra.json'), 'w', encoding='utf-8').write(json.dumps(extra, ensure_ascii=False, indent=1))
        meta = {'head': head(), 'tree': root, 'base': srv.base, 'rc': rc}
        io.open(os.path.join(BOX, 'b02_scan_meta.json'), 'w', encoding='utf-8').write(json.dumps(meta, ensure_ascii=False, indent=1))
        print('落檔 b02_scan_c948.json / b02_scan_extra.json', flush=True)
    finally:
        srv.stop()
    return 0


# ───────────────────────── red ─────────────────────────
def orig_dir(name, tag):
    """把 _待Jim刪除 裡攤平的備份(20260919_3_過程_<tag>_<檔>)還原成紅向工具要的檔名。"""
    d = os.path.join(BOX, name)
    if os.path.isdir(d):
        shutil.rmtree(d)
    os.makedirs(d)
    got = {}
    for p in glob.glob(os.path.join(BAK, '20260919_3_過程_%s_*' % tag)):
        f = os.path.basename(p)[len('20260919_3_過程_%s_' % tag):]
        shutil.copyfile(p, os.path.join(d, f))
        got[f] = hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16]
    return d, got


def red():
    import _c947_red as R7
    import _c948_red as R8
    root = tree()
    before = {f: hashlib.sha256(open(os.path.join(root, f), 'rb').read()).hexdigest()
              for f in ('models.html', 'backup_admin.html', 'admin_users.html', 'ie_sum.html', 'login.html')}
    LA, srv = start(5932, root)
    out = {'head': head(), 'tree': root, 'base': srv.base, '樹複本改前 sha256': before}
    try:
        for tag, R, name in (('C947_ORIG', R7, 'c947'), ('C948_ORIG', R8, 'c948')):
            wire(R.W, LA, srv)
            R.PROD = root
            R.BASE = srv.base
            R.ORIG, got = orig_dir('b02_%s_orig' % name, tag)
            R.FIXED = os.path.join(BOX, 'b02_%s_fixed' % name)
            if os.path.isdir(R.FIXED):
                shutil.rmtree(R.FIXED)
            R.OUT = os.path.join(BOX, 'b02_red_%s.json' % name)
            if os.path.exists(R.OUT):
                os.remove(R.OUT)
            print('=== %s 紅向(改前那一版 %d 支,取自 %s)===' % (name, len(got), BAK), flush=True)
            try:
                rc = R.main()
            except R.Bad as e:
                rc = 'Bad: %s' % e
            print('%s rc=%s' % (name, rc), flush=True)
            out[name] = {'rc': rc, 'orig': got, 'out': R.OUT}
    finally:
        srv.stop()
    out['樹複本收尾 sha256 與改前相同'] = {f: hashlib.sha256(open(os.path.join(root, f), 'rb').read()).hexdigest() == h
                                for f, h in before.items()}
    io.open(os.path.join(BOX, 'b02_red_meta.json'), 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out['樹複本收尾 sha256 與改前相同'], ensure_ascii=False), flush=True)
    return 0


def red948r1():
    """補量:C-948 R1 寫死 /ie/1/sum,而 5140 複本 ob_header 沒有 id 1(最小 100002)⇒ 那一案母體不成立。
    只把 R1 的頁換成複本裡真的有的第一顆 header,其餘(病、病字串、判法)一字不改;與原樣結果分開落檔。"""
    import sqlite3
    import _c948_red as R8
    root = tree()
    LA, srv = start(5933, root)
    try:
        hid = sqlite3.connect(srv.db).execute('select id from ob_header order by id limit 1').fetchone()[0]
        c = list(R8.CASES[0])
        c[2] = '/ie/%d/sum' % hid
        R8.CASES = [tuple(c)]
        wire(R8.W, LA, srv)
        R8.PROD, R8.BASE = root, srv.base
        R8.ORIG, _ = orig_dir('b02_c948r1_orig', 'C948_ORIG')
        R8.FIXED = os.path.join(BOX, 'b02_c948r1_fixed')
        if os.path.isdir(R8.FIXED):
            shutil.rmtree(R8.FIXED)
        R8.OUT = os.path.join(BOX, 'b02_red_c948r1.json')
        try:
            rc = R8.main()
        except R8.Bad as e:
            rc = 'Bad: %s' % e
        print('c948 R1 補量(頁 %s)rc=%s' % (c[2], rc), flush=True)
    finally:
        srv.stop()
    return 0


if __name__ == '__main__':
    sys.exit({'scan': scan, 'red': red, 'red948r1': red948r1}[sys.argv[1]]())
